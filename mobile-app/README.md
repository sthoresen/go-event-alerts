# GO Event Alerts - Mobile App

This directory contains the React Native mobile app for the Pokémon GO Event Notifier project. The app displays event information and provides local notifications to the user.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Screenshots](#screenshots)
- [Setup & Installation](#setup--installation)
- [Running the App](#running-the-app)

## Overview

The mobile app is the user-facing component of the project. It fetches event data from the backend API and presents it in a clean, easy-to-read format. Users can configure which types of events they want to be notified about.

## Features

-   **Event List**: Displays a list of upcoming Pokémon GO events.
-   **Local Notifications**: Schedules local notifications for events based on user preferences.
-   **Light & Dark Mode**: Automatically adapts to the user's system theme.
-   **Persistent Settings**: User preferences are saved to the device.
-   **Background Refresh**: Periodically fetches new event data in the background to keep notifications up-to-date.

## Screenshots

| Event List (Light) | Event List (Dark) | Configuration |
| :---: | :---: | :---: |
| ![Light Mode Screenshot](../docs/images/light.png) | ![Dark Mode Screenshot](../docs/images/dark.png) | ![Config Screen Screenshot](../docs/images/config.png) |

## Setup & Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/sthoresen/go-event-alerts.git
    cd go-event-alerts/mobile-app
    ```

2.  **Install the dependencies:**
    ```bash
    npm install
    ```

3.  **API endpoint:**
    The app reads events from the API Gateway endpoint defined in `src/screens/EventListScreen.tsx` and `src/services/backgroundService.ts`.

4.  **Release signing (only needed for release builds):**
    Signing values are not stored in the repo. Add them to your user-level `~/.gradle/gradle.properties`
    (Windows: `C:\Users\<you>\.gradle\gradle.properties`) and place the keystore in `android/app/` (git-ignored):
    ```properties
    MYAPP_RELEASE_STORE_FILE=my-release-key.keystore
    MYAPP_RELEASE_KEY_ALIAS=...
    MYAPP_RELEASE_STORE_PASSWORD=...
    MYAPP_RELEASE_KEY_PASSWORD=...
    ```
    See [MAINTENANCE.md](./MAINTENANCE.md) for emulator and release notes.

## Running the App

1.  **Start the Metro bundler:**
    ```bash
    npm start
    ```

2.  **Run on Android:**
    ```bash
    npm run android
    ```