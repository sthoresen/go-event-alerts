# GO Event Alerts - AWS Infrastructure

This document provides an overview of the serverless AWS infrastructure used to host the backend for the Pokémon GO Event Notifier project.

## Table of Contents

- [Architecture Diagram](#architecture-diagram)
- [Services Used](#services-used)
  - [AWS Lambda](#aws-lambda)
  - [Amazon DynamoDB](#amazon-dynamodb)
  - [Amazon API Gateway](#amazon-api-gateway)
  - [Amazon EventBridge](#amazon-eventbridge)

## Services Used

### AWS Lambda

Code for each function lives in [`backend/functions/`](../../backend/functions/) and is deployed with [`backend/deploy.py`](../../backend/README.md#deploying).

-   **`runPokemonGoEventPipeline`** (`backend/functions/pipeline`): This function contains the entire Python backend logic. It is triggered by an EventBridge Scheduler schedule once a day.
    -   **Runtime**: Python 3.11, 512 MB
    -   **Timeout**: 10 minutes
    -   **Environment Variables**: `OPENAI_API_KEY`, `EVENTS_TABLE_NAME`, `HASHES_TABLE_NAME`
-   **`getPokemonGoEvents`** (`backend/functions/get_events`): This function serves as the backend for the API. It queries the `PokemonGoEvents` DynamoDB table and returns a list of upcoming events.
    -   **Runtime**: Python 3.13
    -   **Environment Variables**: `EVENTS_TABLE_NAME`, `GSI_INDEX_NAME`
-   **`sendEventNotifications`** and **`registerDeviceToken`**: Legacy functions from an earlier server-side push-notification approach (SNS). Not in use; the app schedules notifications locally.

### Amazon DynamoDB

-   **`PokemonGoEvents`**: This table stores the structured event data.
    -   **Primary Key**: `event_id`
    -   **GSI**: `UpcomingEventsIndex` for querying future events.
    -   **TTL**: Enabled on `ttl_timestamp` (event start + 3 days) to automatically delete past events.
-   **`ProcessedContentHashes`**: A simple key-value store to track the hashes of scraped content to prevent redundant processing.

### Amazon API Gateway

-   **`/events` (GET)**: An API endpoint that triggers the `getPokemonGoEvents` Lambda function.
    -   **CORS**: Enabled to allow requests from the mobile app.

### Amazon EventBridge

-   An EventBridge Scheduler schedule (`RunPokemonEventPipelineDaily`, `cron(0 6 * * ? *)`) triggers the `runPokemonGoEventPipeline` Lambda function once a day, ensuring the event data is kept up-to-date.