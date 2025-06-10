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
| ![Light Mode Screenshot](./docs/images/light.png) | ![Dark Mode Screenshot](./docs/images/dark.png) | ![Config Screen Screenshot](./docs/images/config.png) |

## Setup & Installation

1.  **Clone the repository:**
    ```bash
    git clone [https://github.com/sthoresen/go-event-alerts.git](https://github.com/sthoresen/go-event-alerts.git)
    cd go-event-alerts/mobile-app
    ```

2.  **Install the dependencies:**
    ```bash
    npm install
    ```

3.  **Configure the API endpoint:**
    In `src/api/events.js`, update the `API_URL` to point to your API Gateway endpoint.

4.  **Set up Android:**
    -   Place your `google-services.json` file in the `android/app/` directory.
    -   Configure your release keystore by creating a `keystore.properties` file in the `android/` directory with the following content:
        ```properties
        MYAPP_UPLOAD_STORE_FILE=my-release-key.keystore
        MYAPP_UPLOAD_KEY_ALIAS=my-key-alias
        MYAPP_UPLOAD_STORE_PASSWORD=*****
        MYAPP_UPLOAD_KEY_PASSWORD=*****
        ```

## Running the App

1.  **Start the Metro bundler:**
    ```bash
    npm start
    ```

2.  **Run on Android:**
    ```bash
    npm run android
    ```