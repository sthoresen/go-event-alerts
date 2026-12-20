#!/usr/bin/env python3
"""Build and deploy a Lambda function from backend/functions/<name>.

Usage (from backend/, with .venv active):
    python deploy.py pipeline --dry-run      # build + show what would change vs. live, no upload
    python deploy.py pipeline                # build, back up live code, upload (asks to confirm)
    python deploy.py pipeline --invoke       # ...then invoke once and show the result + log tail
    python deploy.py get_events --zip .build/backups/<file>.zip   # deploy a specific zip (rollback)

Only top-level *.py files in the function folder and the packages in its
requirements.txt are uploaded. Notebooks, scratch files, .env etc. never are.
"""
import argparse
import base64
import difflib
import hashlib
import io
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.config import Config

REGION = "eu-north-1"
BACKEND = Path(__file__).resolve().parent
BUILD = BACKEND / ".build"

# local folder name -> (AWS function name, Lambda Python version)
FUNCTIONS = {
    "pipeline": ("runPokemonGoEventPipeline", "3.11"),
    "get_events": ("getPokemonGoEvents", "3.13"),
    "send_notifications": ("sendEventNotifications", "3.13"),
    "register_device_token": ("registerDeviceToken", "3.13"),
}


def own_files(src: Path) -> list[Path]:
    """Function source files that get deployed (top-level .py, no tests)."""
    return sorted(p for p in src.glob("*.py") if not p.name.startswith("test_"))


def build_zip(name: str) -> bytes:
    src = BACKEND / "functions" / name
    _, py = FUNCTIONS[name]
    out = BUILD / name
    shutil.rmtree(out, ignore_errors=True)
    pkg = out / "pkg"
    pkg.mkdir(parents=True)

    req = src / "requirements.txt"
    if req.exists() and any(l.strip() and not l.startswith("#") for l in req.read_text().splitlines()):
        print(f"Installing dependencies for Python {py} / x86_64 Lambda...")
        subprocess.run(
            ["uv", "pip", "install", "--quiet", "--target", str(pkg), "-r", str(req),
             "--python-version", py, "--python-platform", "x86_64-manylinux2014", "--only-binary", ":all:"],
            check=True,
        )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(pkg.rglob("*")):
            rel = f.relative_to(pkg)
            if f.is_file() and "__pycache__" not in rel.parts and rel.parts[0] != "bin":
                z.write(f, rel.as_posix())
        for f in own_files(src):
            z.write(f, f.name)
    data = buf.getvalue()
    (out / f"{name}.zip").write_bytes(data)
    return data


def zip_sources(data: bytes) -> dict[str, str]:
    """The function's own code in a zip: top-level .py files that don't belong
    to an installed package (single-file libs like six.py are listed in a
    *.dist-info/RECORD and are skipped)."""
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    vendored = set()
    for rec in (n for n in names if n.endswith(".dist-info/RECORD")):
        for line in z.read(rec).decode("utf-8", "replace").splitlines():
            path = line.split(",", 1)[0]
            if "/" not in path:
                vendored.add(path)
    return {n: z.read(n).decode("utf-8", "replace")
            for n in names if "/" not in n and n.endswith(".py") and n not in vendored}


def show_changes(new: dict[str, str], live: dict[str, str]) -> bool:
    changed = False
    for fname in sorted(set(new) | set(live)):
        if fname not in live:
            print(f"  + {fname} (new)"); changed = True
        elif fname not in new:
            print(f"  - {fname} (removed)"); changed = True
        elif new[fname] != live[fname]:
            changed = True
            diff = list(difflib.unified_diff(live[fname].splitlines(), new[fname].splitlines(),
                                             f"live/{fname}", f"local/{fname}", lineterm="", n=1))
            print(f"  ~ {fname}")
            for line in diff[:60]:
                print("      " + line)
            if len(diff) > 60:
                print(f"      ... ({len(diff) - 60} more diff lines)")
    if not changed:
        print("  (no changes to function code)")
    return changed


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("function", choices=FUNCTIONS)
    ap.add_argument("--dry-run", action="store_true", help="build and compare only, upload nothing")
    ap.add_argument("--invoke", action="store_true", help="invoke once after deploying (pipeline = a real run)")
    ap.add_argument("--zip", type=Path, help="deploy this zip instead of building (e.g. a backup)")
    ap.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    args = ap.parse_args()

    aws_name, _ = FUNCTIONS[args.function]
    # Long read timeout + no retries: the pipeline can run ~10 min and must never be invoked twice.
    lam = boto3.client("lambda", region_name=REGION,
                       config=Config(read_timeout=900, retries={"max_attempts": 0}))

    data = args.zip.read_bytes() if args.zip else build_zip(args.function)
    print(f"\nPackage: {len(data) / 1e6:.1f} MB, sha256 {hashlib.sha256(data).hexdigest()[:12]}")

    print(f"\nComparing with live {aws_name}...")
    fn = lam.get_function(FunctionName=aws_name)
    live_data = urllib.request.urlopen(fn["Code"]["Location"]).read()
    changed = show_changes(zip_sources(data), zip_sources(live_data))

    if args.dry_run:
        print("\nDry run: nothing uploaded.")
        return
    if not changed and not args.zip:
        print("\nLive code already matches. (Dependencies may still differ.)")
    if not args.yes and input(f"\nDeploy to {aws_name}? [y/N] ").strip().lower() != "y":
        print("Cancelled.")
        return

    backups = BUILD / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = backups / f"{args.function}-live-{stamp}.zip"
    backup.write_bytes(live_data)
    print(f"Backed up live code to {backup.relative_to(BACKEND)}")

    lam.update_function_code(FunctionName=aws_name, ZipFile=data)
    lam.get_waiter("function_updated_v2").wait(FunctionName=aws_name)
    print(f"Deployed {aws_name}.")
    print(f"Rollback: python deploy.py {args.function} --zip {backup.relative_to(BACKEND)}")

    if args.invoke:
        print(f"\nInvoking {aws_name} (pipeline can take several minutes)...")
        r = lam.invoke(FunctionName=aws_name, Payload=b"{}", LogType="Tail")
        log = base64.b64decode(r.get("LogResult", "")).decode("utf-8", "replace")
        print("Status:", r["StatusCode"], "| FunctionError:", r.get("FunctionError", "none"))
        print("Response:", r["Payload"].read().decode()[:500])
        print("\n--- last 4 KB of log ---\n" + log)
        errors = sum("Error" in line for line in log.splitlines())
        if r.get("FunctionError") or errors:
            print(f"\n!! Smoke test FAILED ({errors} error lines in log tail)")
            sys.exit(1)
        print("\nSmoke test passed.")


if __name__ == "__main__":
    main()
