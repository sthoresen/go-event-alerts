# GO Event Alerts

A full-stack mobile application that scrapes, processes, and displays Pokémon GO event information, providing users with local notifications for upcoming events.

[<img src="https://play.google.com/intl/en_us/badges/static/images/badges/en_badge_web_generic.png" alt="Get it on Google Play" height="80">](https://play.google.com/store/apps/details?id=com.pokemongonotifier)

## Table of Contents

* [Project Overview](#project-overview)
* [Screenshots](#screenshots)
* [Features](#features)
* [Technology Stack](#technology-stack)
* [Repository Structure](#repository-structure)
* [Getting Started](#getting-started)
* [License](#license)

## Project Overview

This project is a comprehensive system designed to keep Pokémon GO players informed about in-game events. The main product is the Android app available on the Google Play Store.

The system consists of three main components:

1.  **Python Backend**: A data processing pipeline that scrapes event information, uses a series of LLMs to structure the data, and stores it in a cloud database.
2.  **AWS Serverless Infrastructure**: The backend is hosted on a serverless AWS infrastructure, providing scalability and automation.
3.  **React Native Mobile App**: The Android application that displays the event information and allows users to configure and receive local notifications.

For more detailed information on each component, please refer to the README files in their respective directories:

* [Backend README](./backend/README.md)
* [Mobile App README](./mobile-app/README.md)
* [AWS Infrastructure README](./docs/aws/README.md)

## Screenshots

| Event List (Light) | Event List (Dark) | Configuration |
| :---: | :---: | :---: |
| ![Light Mode Screenshot](./docs/images/light.png) | ![Dark Mode Screenshot](./docs/images/dark.png) | ![Config Screen Screenshot](./docs/images/config.png) |

## Features

* **Automated Event Scraping**: Daily scraping of Pokémon GO event information from multiple sources.
* **AI-Powered Data Processing**: A chain of LLMs are used to convert unstructured event descriptions into clean, structured JSON data.
* **Smart Deduplication**: A multi-stage deduplication process to avoid redundant data and identify semantic duplicates.
* **Cross-Platform Mobile App**: A React Native app for Android
* **Customizable Local Notifications**: Users can configure notifications for the type of events they are interested in.
* **Light & Dark Mode**: The app respects the user's system theme.
* **Background Data Refresh**: Ensures event information and notifications are always up-to-date.

## Technology Stack

**Backend:**

* Python
* `requests`, `beautifulsoup4` for scraping
* `openai` for LLM integration
* `boto3` for AWS integration
* `python-dateutil`, `pytz` for timezone handling

**Infrastructure:**

* AWS Lambda
* AWS DynamoDB
* AWS API Gateway
* AWS EventBridge

**Mobile App:**

* React Native
* `react-native-paper` for UI components
* `@react-native-async-storage/async-storage` for local storage
* `react-navigation` for navigation
* `@notifee/react-native` for local notifications
* `react-native-background-fetch` for background tasks

## Repository Structure

```
go-event-alerts/
├── backend/
│   ├── functions/                # One folder per AWS Lambda function
│   │   ├── pipeline/             # Daily scrape → LLM → DynamoDB pipeline
│   │   ├── get_events/           # API: returns upcoming events to the app
│   │   ├── send_notifications/   # (legacy, unused)
│   │   └── register_device_token/# (legacy, unused)
│   ├── deploy.py                 # Build, diff against live, deploy, smoke test
│   ├── run_local.py              # Run the pipeline locally (no DB writes by default)
│   ├── requirements-dev.txt
│   └── README.md
├── mobile-app/                   # React Native app (Android)
│   ├── android/
│   ├── ios/
│   ├── src/
│   │   ├── components/
│   │   ├── config/
│   │   ├── context/
│   │   ├── screens/
│   │   └── services/
│   ├── App.tsx
│   ├── backgroundTask.js         # Headless JS task for background fetch
│   ├── MAINTENANCE.md            # Emulator, release and signing notes
│   └── README.md
├── docs/
│   ├── aws/README.md             # AWS infrastructure overview
│   └── images/
├── privacy-policy.md
└── LICENSE.md
```


## Getting Started

To get started with this project, you will need to set up the backend, the AWS infrastructure, and the mobile app. Or you could experiment with each part individually. Please refer to the detailed instructions in each component's README file.

Backend changes are deployed with `backend/deploy.py`, which builds the Lambda package, shows a diff against the live code, backs up the current version, deploys, and can run a smoke test. See the [Backend README](./backend/README.md#deploying).

## License

This project is licensed under the MIT License - see the [LICENSE.md](LICENSE.md) file for details.