📝 The "Keep My Developer Account Active" Update Guide

1\. Preparation

Open Project: Open VS Code by win + R -> cmd -> cd C:\\Dev\\PEN -> code .



Sync Versioning: 1. Open package.json and bump the "version" string (e.g., "1.0.1" ➡️ "1.0.2").

2\. Open android/app/build.gradle. In the defaultConfig block, increment versionCode by 1 and update versionName to match your package.json.



2\. The Build Workflow (PowerShell)

Run these commands sequentially inside your VS Code terminal:



PowerShell

\# Navigate to the android directory

cd android



\# Step A: Reset the C++ compiler/codegen state for Release architecture

.\\gradlew generateReleaseBuildConfig



\# Step B: Clean out old Gradle cache structures safely

.\\gradlew clean



\# Step C: Compile the production Android App Bundle (.aab)

.\\gradlew bundleRelease

3\. Deployment

Locate Bundle: android/app/build/outputs/bundle/release/app-release.aab



Console Upload: Drop this file into Release > Production in the Google Play Console, write a quick maintenance note, and roll it out.



🏃 Running the App Locally (Testing Before Release)

1. Start an emulator (or plug in a physical device with USB debugging on):

PowerShell
# List available emulators
& "$env:LOCALAPPDATA\Android\Sdk\emulator\emulator.exe" -list-avds

# Boot one (Medium_Phone_API_36 matches our current target SDK)
& "$env:LOCALAPPDATA\Android\Sdk\emulator\emulator.exe" -avd Medium_Phone_API_36

2. In a separate terminal, build/install/launch in one step:

PowerShell
cd C:\Dev\PEN
npx react-native run-android

This starts Metro (the JS dev server), builds a debug APK, installs it, and
launches the app automatically. Open the dev menu with Ctrl+M in the emulator
to reload or enable fast refresh.

3. Gotcha — "running scripts is disabled on this system":

PowerShell blocks npm's .ps1 wrapper scripts by default. Fix once, per user
account (no admin rights needed):

PowerShell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned

(Or skip the policy change entirely by calling `npx.cmd` instead of `npx`.)

4. Gotcha — "signatures do not match" on install:

If the emulator/device already has a build installed that was signed with a
different key (e.g. an old release build), install will fail with:
`INSTALL_FAILED_UPDATE_INCOMPATIBLE: ... signatures do not match`.
Fix by uninstalling the old copy first, then re-running:

PowerShell
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" uninstall com.pokemongonotifier
npx react-native run-android

5. Stopping: close the Metro terminal (Ctrl+C) and close the emulator window.


## Release signing setup (per machine)

Signing values are not stored in the repo. On each machine that builds releases, add them to the user-level Gradle file
(`C:\Users\<you>\.gradle\gradle.properties` on Windows, `~/.gradle/gradle.properties` on Linux):

```
MYAPP_RELEASE_STORE_FILE=my-release-key.keystore
MYAPP_RELEASE_STORE_PASSWORD=...
MYAPP_RELEASE_KEY_ALIAS=...
MYAPP_RELEASE_KEY_PASSWORD=...
```

The keystore file itself goes in `mobile-app/android/app/` (git-ignored). Keep a backup of it outside this machine.
