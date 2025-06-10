// src/services/backgroundService.ts
import AsyncStorage from '@react-native-async-storage/async-storage';
import {scheduleNotificationsForEvents} from './notificationScheduler';
import {NotificationSettings} from '../config/settingsConfig';
import {EventItem} from '../components/EventListItem';
import axios from 'axios';

const API_ENDPOINT =
  'https://fyzgj7u349.execute-api.eu-north-1.amazonaws.com/v1/events';
// Key used to store settings in AsyncStorage
const SETTINGS_STORAGE_KEY = 'userNotificationSettings';
const REQUEST_TIMEOUT_MS = 30000; // 30 seconds timeout for the fetch request

// Define the structure expected from AsyncStorage
type StoredSettings = {
  perType: NotificationSettings;
  hideUnnotified: boolean; // Keep track of this even if not used directly by scheduler
};

export async function runBackgroundUpdate() {
  console.log('[runBackgroundUpdate] Starting background update task...');

  // Empty settings in case loading fails or nothing is stored
  let currentSettings: NotificationSettings = {};
  let fetchedEvents: EventItem[] = [];

  try {
    // --- 1. Fetch latest events ---
    console.log('[runBackgroundUpdate] Fetching events...');
    const response = await axios.get(API_ENDPOINT, {
      timeout: REQUEST_TIMEOUT_MS, // Axios timeout config
    });

    console.log(
      `[runBackgroundUpdate] Axios response status: ${response.status}`,
    );

    fetchedEvents = response.data;

    console.log(
      `[runBackgroundUpdate] Fetched ${fetchedEvents?.length || 0} events.`,
    );

    // Basic validation that we got an array
    if (!Array.isArray(fetchedEvents)) {
      // Reset if format is wrong, but don't throw necessarily unless critical
      console.error(
        '[runBackgroundUpdate Error] Invalid event data format from API.',
        fetchedEvents,
      );
      fetchedEvents = []; // Treat as no events fetched
    }

    // --- 2. Load CURRENT settings directly from AsyncStorage ---
    console.log('[runBackgroundUpdate] Loading settings from AsyncStorage...');
    const storedSettingsJson = await AsyncStorage.getItem(SETTINGS_STORAGE_KEY);
    console.log(
      '[runBackgroundUpdate] Raw settings from storage:',
      storedSettingsJson,
    );

    if (storedSettingsJson) {
      try {
        console.log('[runBackgroundUpdate] Parsing stored settings JSON...');
        const storedData: StoredSettings = JSON.parse(storedSettingsJson);
        if (storedData && storedData.perType) {
          currentSettings = storedData.perType;
          console.log('[runBackgroundUpdate] Successfully parsed settings.');
        } else {
          console.log(
            '[runBackgroundUpdate] Loaded data invalid format, using empty settings.',
          );
        }
      } catch (e) {
        console.error(
          '[runBackgroundUpdate Error] Failed to parse stored settings, using empty.',
          e,
        );
      }
    } else {
      console.log(
        '[runBackgroundUpdate] No settings found in AsyncStorage, using empty settings.',
      );
    }

    // --- 3. Schedule Notifications (only if events were fetched) ---
    if (fetchedEvents.length > 0) {
      console.log(
        '[runBackgroundUpdate] Calling scheduleNotificationsForEvents...',
      );
      // Pass fetched events and loaded settings
      await scheduleNotificationsForEvents(fetchedEvents, currentSettings);
      console.log(
        '[runBackgroundUpdate] scheduleNotificationsForEvents has COMPLETED.',
      );
    } else {
      console.log(
        '[runBackgroundUpdate] No events fetched, skipping scheduling.',
      );
    }

    console.log(
      '[runBackgroundUpdate] Background update task logic finished successfully.',
    );
  } catch (error) {
    // Use Axios type guards to check the error type safely
    if (axios.isCancel(error)) {
      // Request was cancelled (less likely with timeout, but possible)
      console.error(
        '[runBackgroundUpdate Error] Axios request cancelled',
        error.message,
      );
    } else if (axios.isAxiosError(error)) {
      // Check if it was a timeout error (ECONNABORTED is common for timeout)
      if (error.code === 'ECONNABORTED') {
        console.error(
          `[runBackgroundUpdate Error] Axios request timed out after ${REQUEST_TIMEOUT_MS}ms`,
          error.message,
        );
      } else {
        // Handle other Axios errors (network issues, non-2xx status codes, etc.)
        console.error(
          '[runBackgroundUpdate Error] Axios error:',
          error.message,
        );
        // Log response details if available (for 4xx/5xx errors)
        if (error.response) {
          console.error('Axios error response status:', error.response.status);
          console.error('Axios error response data:', error.response.data);
        } else if (error.request) {
          // Request was made but no response received
          console.error(
            'Axios error: No response received for request',
            error.request,
          );
        }
      }
      // console.error('Full Axios Error Object:', error.toJSON()); // Log full Axios error structure if needed
    } else if (error instanceof Error) {
      console.error(
        '[runBackgroundUpdate Error] Non-Axios Error:',
        error.message,
        error.stack,
      );
    } else {
      // Handle cases where something that isn't an Error object was thrown
      console.error(
        '[runBackgroundUpdate Error] Caught a non-Error value:',
        error,
      );
    }
  }
}
