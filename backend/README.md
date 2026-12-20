# GO Event Alerts - Backend

This directory contains the Python backend for the Pokémon GO Event Notifier project. The backend is responsible for scraping event information, processing it with a series of LLMs, and storing it in DynamoDB.

## Table of Contents

- [Overview](#overview)
- [Functions](#functions)
- [Features](#features)
- [LLM Processing Pipeline](#llm-processing-pipeline)
- [Setup & Installation](#setup--installation)
- [Configuration](#configuration)
- [Running the Pipeline Locally](#running-the-pipeline-locally)
- [Deploying](#deploying)

## Overview

The backend is a data processing pipeline that performs the following steps:

1.  **Scrapes** event data from `pokemongolive.com` and `leekduck.com`.
2. **Processes** the raw HTML content using a multi-stage LLM pipeline to extract, refine, and deduplicate structured data.
3.  **Stores** the final, clean event data in an AWS DynamoDB table.

## Functions

Each folder in `functions/` is deployed as one AWS Lambda function:

| Folder | Lambda | Purpose |
| --- | --- | --- |
| `pipeline/` | `runPokemonGoEventPipeline` | Daily scrape → LLM structuring → dedup → DynamoDB (Python 3.11) |
| `get_events/` | `getPokemonGoEvents` | API behind `GET /events`, used by the app (Python 3.13) |
| `send_notifications/` | `sendEventNotifications` | Legacy push-notification approach, not in use |
| `register_device_token/` | `registerDeviceToken` | Legacy push-notification approach, not in use |

## Features

-   **Modular Design**: The pipeline is broken down into modules for scraping, AI processing, data cleaning, and cloud interaction.
-   **LLM Integration**: Leverages the power of LLMs to understand and structure unstructured text.
-   **Timezone Aware**: Correctly handles timezones for global and local events.
-   **Idempotent**: The pipeline can be run multiple times without creating duplicate entries.

## LLM Processing Pipeline

A key feature of this backend is its multi-stage approach to data refinement using several targeted LLM calls. This strategy, favoring multiple, specialized calls to smaller models over a single call to a large one, ensures both high data quality and cost-effectiveness.

### 1. Initial Structuring

- **Source-Specific Prompts:** Raw, unstructured text from each data source (pokemongolive.com and leekduck.com) is processed using unique, hand-crafted prompts. These prompts provides the LLM with extensive context, examples, and precise formatting instructions to convert the messy input into a clean, structured JSON object.

### 2. Quality Assurance & Classification

- **Type Correction:** After initial structuring, each event undergoes a quality check. A dedicated, rule-based LLM call (`correct_event_type`) analyzes the event's details to fix common classification errors (e.g., correctly identifying a "Live Event" based on a city name in the summary).
- **Importance of Classification:** Accurate event type classification is fundamental to the app's user experience, as it allows users to subscribe to notifications for the specific categories they care about (e.g., "Community Day", "Raid Day").

### 3. Semantic Deduplication

Since the same event is often announced on multiple sites with slightly different wording and timing, a sophisticated deduplication process is required.

- **Heuristic Pre-filtering:** To minimize expensive LLM calls, a cheap heuristic check is performed first. It compares the start/end times and durations of potential duplicates. Only if the events are temporally close does the process continue.
- **LLM-Powered Duplicate Detection:** If the heuristic check passes, a specialized LLM call (`are_events_duplicates_llm`) determines if the two events are semantically the same, despite differences in their descriptions.
- **Quality-Based Selection:** When a duplicate pair is confirmed, a final LLM call (`choose_better_event_llm`) compares the two JSON objects and selects the one with the most complete and specific information (e.g., preferring an exact time over a placeholder, or a more descriptive summary). This ensures the data stored in the database is of the highest possible quality.

## Setup & Installation

Uses [uv](https://docs.astral.sh/uv/) and Python 3.11 (same as the pipeline's Lambda runtime).

```bash
git clone https://github.com/sthoresen/go-event-alerts.git
cd go-event-alerts/backend
uv venv --python 3.11 .venv
source .venv/bin/activate
uv pip install -r requirements-dev.txt
```

## Configuration

- **OpenAI**: create `backend/.env` (git-ignored) with `OPENAI_API_KEY=...`.
- **AWS**: credentials are read from `~/.aws/credentials` (region `eu-north-1`).
- **Models** and other settings live in `functions/pipeline/config.py`.
  In AWS, the pipeline reads `OPENAI_API_KEY`, `EVENTS_TABLE_NAME` and `HASHES_TABLE_NAME` from the Lambda's environment variables.

## Running the Pipeline Locally

`run_local.py` runs the pipeline on your own machine. By default it only reads from the database, never writes to it, and processes just a few articles from each site.

```bash
python run_local.py                      # 3 articles per source, no DB writes
python run_local.py --limit 0            # all articles, still no DB writes
python run_local.py --ignore-processed   # re-process articles already marked as done
python run_local.py --write              # write to the production tables (asks first)
```

Results are saved to `scratch/` (git-ignored). Notebooks and experiments can live anywhere in `backend/`: only function code is ever deployed.

## Deploying

`deploy.py` builds the deployment package for a function (its top-level `*.py` files plus the pinned packages in its `requirements.txt`, built for the Lambda platform), and compares it with the code that is live in AWS.

```bash
python deploy.py pipeline --dry-run      # build and show the diff against live, upload nothing
python deploy.py pipeline                # back up live code, deploy (asks to confirm)
python deploy.py pipeline --invoke       # ...then run it once and check the logs
```

Every deploy saves the previous live version to `.build/backups/` and prints a rollback command:

```bash
python deploy.py pipeline --zip .build/backups/<backup>.zip
```

`boto3` is not bundled, since the Lambda runtime provides it.
