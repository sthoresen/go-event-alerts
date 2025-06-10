// backgroundTask.js
import BackgroundFetch from 'react-native-background-fetch';
import {runBackgroundUpdate} from './src/services/backgroundService';

const backgroundFetchHeadlessTask = async event => {
  const taskId = event.taskId;
  console.log('[BackgroundFetch HeadlessTask] start: ', taskId);

  if (event.timeout) {
    console.log('[BackgroundFetch HeadlessTask] TIMEOUT: ', taskId);
    BackgroundFetch.finish(taskId);
    return;
  }

  try {
    // *** Call the shared logic function ***
    console.log(
      '[BackgroundFetch HeadlessTask] Calling runBackgroundUpdate...',
    );
    await runBackgroundUpdate();
    console.log(
      '[BackgroundFetch HeadlessTask] runBackgroundUpdate completed.',
    );

    // Signal completion
    console.log(
      '[BackgroundFetch HeadlessTask] finished successfully: ',
      taskId,
    );
    BackgroundFetch.finish(taskId);
  } catch (error) {
    console.error(
      '[BackgroundFetch HeadlessTask] MAIN CATCH BLOCK error: ',
      error,
    );
    console.log(
      '[BackgroundFetch HeadlessTask] finishing task after error: ',
      taskId,
    );
    BackgroundFetch.finish(taskId);
  }
};

export default backgroundFetchHeadlessTask;
