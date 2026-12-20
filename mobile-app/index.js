// index.js
import {AppRegistry} from 'react-native';
import App from './App';
import {name as appName} from './app.json';
import BackgroundFetch from 'react-native-background-fetch';
import backgroundFetchHeadlessTask from './backgroundTask';

console.log('App initialized, configuring BackgroundFetch...');

// --- BackgroundFetch Configuration ---
BackgroundFetch.configure(
  {
    minimumFetchInterval: 60 * 24, // Minimum interval in minutes (24 hours = 1440, but Android minimum is 15!)
    stopOnTerminate: false, // Keep background task running even if app is terminated
    startOnBoot: true, // Attempt to restart background task after device reboot
    enableHeadless: true, // Enable the Headless JS task functionality
    requiredNetworkType: BackgroundFetch.NETWORK_TYPE_ANY, // Connect requirement
    requiresCharging: false, // Don't require charging
    requiresDeviceIdle: false, // Don't require device to be idle
    requiresBatteryNotLow: false, // Run even if battery is low (consider changing this)
    requiresStorageNotLow: false, // Run even if storage is low
  },
  // --- Task Callback (App in Foreground/Background) ---
  async taskId => {
    console.log('[BackgroundFetch] Event received while app active:', taskId);
    // DO NOTHING HERE except finish immediately. Rely on the headless task.
    console.log(
      '[BackgroundFetch App Active] Finishing task immediately.',
      taskId,
    );
    BackgroundFetch.finish(taskId); // Finish successfully without doing work
  },
  // --- Timeout Callback ---
  taskId => {
    // This timeout callback should ideally never be hit now for the active task
    console.warn(
      '[BackgroundFetch] TIMEOUT (App Active Callback - Should not happen often):',
      taskId,
    );
    BackgroundFetch.finish(taskId);
  },
)
  .then(() => {
    console.log('[BackgroundFetch] configure successful');
  })
  .catch(error => {
    console.error('[BackgroundFetch] configure failed:', error);
  });

// --- Register the Headless Task ---
BackgroundFetch.registerHeadlessTask(backgroundFetchHeadlessTask);

AppRegistry.registerComponent(appName, () => App);
