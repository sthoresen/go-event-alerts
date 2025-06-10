import notifee, {
  TriggerType,
  TimestampTrigger,
  AndroidImportance,
} from '@notifee/react-native';
import simpleStringHash from 'hash-string'; // For generating numeric IDs
import {parseISO, subMinutes, isFuture, addHours, isBefore} from 'date-fns';
import {EventItem} from '../components/EventListItem';
import {
  NotificationSettings,
  TIME_OPTIONS,
  getSettingsForType,
} from '../config/settingsConfig';

// Helper to map interval keys ('5m', '1h') to minutes
const getIntervalMinutes = (key: string): number => {
  switch (key) {
    case '5m':
      return 5;
    case '15m':
      return 15;
    case '30m':
      return 30;
    case '1h':
      return 60;
    case '2h':
      return 120;
    case '24h':
      return 1440;
    case 'start':
      return 0; // 0 minutes before
    default:
      return -1; // Indicate invalid interval
  }
};

// Define a pre-buffer for "at start" notifications to account for inexact alarm delays
const AT_START_NOTIFICATION_PRE_BUFFER_MINUTES = 2; // e.g., Schedule 2 minutes earlier
// Limit notification setups in the far future
const SCHEDULING_WINDOW_HOURS = 50;

// The main scheduling function
export const scheduleNotificationsForEvents = async (
  events: EventItem[],
  settings: NotificationSettings,
) => {
  console.log(
    `Scheduling potential notifications for ${events.length} events...`,
  );

  try {
    await notifee.cancelAllNotifications();
    console.log('Cleared all previously scheduled Notifee notifications.');
  } catch (error) {
    console.error('Error clearing notifications:', error);
  }

  await performScheduling(events, settings);
};

// --- Helper function containing the main scheduling loop ---
const performScheduling = async (
  events: EventItem[],
  settings: NotificationSettings,
) => {
  let scheduledCount = 0;
  const now = new Date(); // Get current time once
  const windowEndTime = addHours(now, SCHEDULING_WINDOW_HOURS); // Calculate end of scheduling window

  for (const event of events) {
    const eventType = event.type;
    const eventSettings = getSettingsForType(eventType, settings);

    if (
      !eventSettings ||
      !Object.values(eventSettings).some(value => value === true)
    ) {
      continue;
    }

    let baseDateForScheduling: Date | null = null;
    const startTimeString = event.start_time;
    const startTimeUtcString = event.start_time_utc; // Get the potentially added UTC string
    const timeZoneLabel = event.time_zone;
    // --- Determine the base Date object to schedule relative to ---
    try {
      if (startTimeUtcString) {
        // Global Event: Parse the unambiguous UTC string
        baseDateForScheduling = parseISO(startTimeUtcString);
        if (isNaN(baseDateForScheduling.getTime()))
          throw new Error('Invalid UTC date parsed');
        // console.log(`DEBUG: Using UTC time for ${event.name}: ${baseDateForScheduling.toISOString()}`);
      } else if (timeZoneLabel?.toLowerCase() === 'localtime') {
        // Localtime Event: Parse components and create Date in device's local timezone
        // Assuming format YYYY-MM-DDTHH:MM:SS
        const match = startTimeString.match(
          /(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})/,
        );
        if (match) {
          const [, year, month, day, hour, minute, second] = match.map(Number);
          // Create Date using local components (Month is 0-indexed)
          baseDateForScheduling = new Date(
            year,
            month - 1,
            day,
            hour,
            minute,
            second,
          );
          if (isNaN(baseDateForScheduling.getTime()))
            throw new Error('Invalid local date components');
          // console.log(`DEBUG: Using Local time for ${event.name}: ${baseDateForScheduling.toLocaleString()}`);
        } else {
          throw new Error(
            `Could not parse localtime components from ${startTimeString}`,
          );
        }
      } else {
        // Fallback/Unknown: Try parsing as ISO, might default to local or UTC depending on JS engine/format
        console.warn(
          `Warning: Event '${event.name}' has unrecognized timezone '${timeZoneLabel}'. Attempting direct parse of '${startTimeString}'.`,
        );
        baseDateForScheduling = parseISO(startTimeString); // Might be inaccurate if no offset
        if (isNaN(baseDateForScheduling.getTime()))
          throw new Error('Invalid date parsed (fallback)');
      }
    } catch (e) {
      console.error(
        `Error determining base schedule date for event '${event.name}'. Skipping. Error: ${e}`,
      );
      continue; // Skip this event if base date can't be determined
    }

    // --- Schedule notifications for enabled intervals ---
    for (const option of TIME_OPTIONS) {
      if (eventSettings[option.key] === true) {
        const intervalMinutes = getIntervalMinutes(option.key);
        if (intervalMinutes === -1) continue; // Skip invalid intervals

        try {
          let scheduleOffsetMinutes = intervalMinutes;

          if (
            option.key === 'start' &&
            AT_START_NOTIFICATION_PRE_BUFFER_MINUTES > 0
          ) {
            // We want to schedule it *earlier* than the event start time.
            scheduleOffsetMinutes = AT_START_NOTIFICATION_PRE_BUFFER_MINUTES;
          }

          const triggerDate = subMinutes(
            baseDateForScheduling!,
            scheduleOffsetMinutes,
          );

          // Schedule only if it's in the future
          if (isFuture(triggerDate) && isBefore(triggerDate, windowEndTime)) {
            const uniqueStringId = `${event.event_id}-${option.key}`;

            let timeText =
              intervalMinutes > 0
                ? `in ${option.label.replace(' before', '')}`
                : 'now';
            if (option.key === 'start') timeText = 'now';
            const message = `${event.name} (${eventType}) starts ${timeText}!`;
            const title = 'Pokemon GO Event Reminder';

            const notificationDetails = {
              id: uniqueStringId,
              title: title,
              body: message,
              android: {
                channelId: 'pokemon-event-notifications',
                importance: AndroidImportance.HIGH,
                pressAction: {
                  id: 'default',
                },
                smallIcon: 'ic_notification',
                largeIcon: 'ic_launcher', // Optional: If you want a different, larger app icon on the notification
                color: '#4A90E2',
              },
            };

            const trigger: TimestampTrigger = {
              type: TriggerType.TIMESTAMP,
              timestamp: triggerDate.getTime(),
            };

            await notifee.createTriggerNotification(
              notificationDetails,
              trigger,
            );

            scheduledCount++;
            console.log(
              `Scheduled Notifee ID ${uniqueStringId}: ${message} for ${triggerDate.toISOString()}`,
            );
          }
        } catch (scheduleError) {
          console.error(
            `Error scheduling Notifee interval '${option.key}' for event '${event.name}'. Error:`,
            scheduleError,
          );
        }
      }
    }
  }

  console.log(
    `Finished scheduling. Added/Verified ${scheduledCount} local notifications (within ${SCHEDULING_WINDOW_HOURS}hr window).`,
  );
}; // End scheduleNotificationsForEvents function
