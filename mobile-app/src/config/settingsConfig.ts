import {parseISO} from 'date-fns';
import {EventItem} from '../components/EventListItem';

export const EVENT_TYPES = [
  'Community Day',
  'Community Day Classic',
  'Theme Event',
  'Live Event',
  'GO Fest',
  'Research Day',
  'Catch Mastery',
  'Raid Day',
  'Raid Hour',
  'Raid',
  'GO Battle League',
  'Max Battle Day',
  'Max Battles',
  'Max Monday',
  'Spotlight Hour',
  'Other',
];

// --- Color Coding ---
// Define colors for event types
export const eventTypeColorsLight: {[key: string]: string} = {
  'Raid Day': '#D9534F', // Original Darker Red
  'Community Day': '#5BC0DE', // Original Info Blue
  'Community Day Classic': '#428BCA', // Original Darker Blue
  'GO Battle League': '#F0AD4E', // Original Orange/Warning
  'Max Monday': '#E4D00A', // Original Darker Yellow/Gold
  'Spotlight Hour': '#F89406', // Original Darker Orange
  'Theme Event': '#8A63D2', // Original Purple
  'Raid Hour': '#D95B96', // Original Darker Pink
  'Max Battle Day': '#EEB422', // Original Dark Gold/Orange
  'Max Battles': '#DAA520', // Original Goldenrod
  Raid: '#E67E22', // Original Darker Coral/Orange
  'Live Event': '#1ABC9C', // Original Greener Teal
  'GO Fest': '#2ECC71', // Original Emerald Green
  'Research Day': '#A0522D', // Original Sienna Brown
  'Catch Mastery': '#1E90FF', // Original Dodger Blue
  Other: '#A9A9A9', // Original Dark Grey
};

export const eventTypeColorsDark: {[key: string]: string} = {
  'Raid Day': '#B8403C', // Deeper Red
  'Community Day': '#3A8F8A', // Darker Teal
  'Community Day Classic': '#2A70A5', // Deeper Blue
  'GO Battle League': '#D95B00', // Darker Orange
  'Max Monday': '#B8860B', // DarkGoldenrod (Yellows are tricky, more amber)
  'Spotlight Hour': '#D35400', // Deeper Burnt Orange
  'Theme Event': '#6A1B9A', // Deeper Purple
  'Raid Hour': '#C2185B', // Deeper Pink/Magenta
  'Max Battle Day': '#C79100', // Darker Gold
  'Max Battles': '#B8860B', // DarkGoldenrod
  Raid: '#CD6A15', // Deeper Coral
  'Live Event': '#117A65', // Darker Teal/Green
  'GO Fest': '#1E8449', // Darker Emerald
  'Research Day': '#793D22', // Darker Sienna
  'Catch Mastery': '#1565C0', // Deeper Dodger Blue
  Other: '#757575', // Medium Grey (good contrast with white text on dark bg)
};

export const TIME_OPTIONS = [
  {key: '24h', label: '24 hours before'},
  {key: '2h', label: '2 hours before'},
  {key: '1h', label: '1 hour before'},
  {key: '30m', label: '30 minutes before'},
  {key: '15m', label: '15 minutes before'},
  {key: '5m', label: '5 minutes before'},
  {key: 'start', label: 'When it starts'},
];

// Define your "Recommended" settings structure
export const RECOMMENDED_SETTINGS = {
  'GO Battle League': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: false,
  },
  'Raid Day': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: true,
  },
  'Max Monday': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: false,
  },
  'Spotlight Hour': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: true,
  },
  'Theme Event': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: true,
  },
  'Raid Hour': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: true,
  },
  'Max Battle Day': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: true,
  },
  'Max Battles': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: false,
  },
  Raid: {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: true,
  },
  'Community Day': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': true,
    '5m': false,
    start: false,
  },
  'Community Day Classic': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': true,
    '5m': false,
    start: false,
  },
  'Live Event': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: false,
  },
  'GO Fest': {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': true,
    '15m': false,
    '5m': false,
    start: false,
  },
  Other: {
    '24h': false,
    '2h': false,
    '1h': false,
    '30m': false,
    '15m': false,
    '5m': false,
    start: false,
  },
};

// Define the structure for the notification times for ONE event type
export type TimeOptionSettings = {
  [key: string]: boolean; // Allows keys like '24h', '1h', etc., value is boolean
};

// Define the structure for the overall settings object
// Keys are event types (strings), values are TimeOptionSettings
export type NotificationSettings = {
  [eventType: string]: TimeOptionSettings;
};

// Helper to initialize state - ensures all types/options exist
export const initializeSettings = (
  initialValue: Partial<NotificationSettings> = {},
): NotificationSettings => {
  // Explicitly type the settings object we are building
  const settings: NotificationSettings = {};

  EVENT_TYPES.forEach(type => {
    // Initialize the inner object for the event type
    settings[type] = {};
    TIME_OPTIONS.forEach(option => {
      // Check if the initial value exists for this type and option, otherwise default to false
      // The '?? false' handles cases where initialValue[type] or initialValue[type][option.key] is undefined
      settings[type][option.key] = initialValue[type]?.[option.key] ?? false;
    });
  });
  return settings;
};

//Find settings case-insensitively for a type
export const getSettingsForType = (
  // Allow string, null, or undefined as input
  eventType: string | null | undefined,
  // Use the specific type for the whole settings object
  settingsMap: NotificationSettings,
  defaultKey: string = 'Other',
  // Specify the exact return type (or null)
): TimeOptionSettings | null => {
  // Use optional chaining ?. for safer access and normalize
  const normalizedEventType = eventType?.toLowerCase();

  // Find the key case-insensitively
  const foundKey = normalizedEventType // Only search if we have a normalized type
    ? Object.keys(settingsMap).find(
        key => key.toLowerCase() === normalizedEventType,
      )
    : undefined; // No key found if input was null/undefined

  // If a specific matching key was found, return its settings
  if (foundKey && settingsMap.hasOwnProperty(foundKey)) {
    // TypeScript now knows this should be TimeOptionSettings
    return settingsMap[foundKey];
  }

  // If no specific match, try returning the default settings directly
  // Check if the defaultKey exists and has a value in the map
  const defaultSettings = settingsMap[defaultKey];
  if (defaultSettings) {
    // Checks for existence and non-null/undefined
    // TypeScript knows this should be TimeOptionSettings
    return defaultSettings;
  }

  // If no specific match and no valid default, return null
  return null;
};

export const getLocalStartDate = (event: EventItem): Date | null => {
  if (event.start_time_utc) {
    // Global event: Parse the accurate UTC time string.
    // The resulting Date object correctly represents this instant.
    return parseISO(event.start_time_utc);
  } else if (
    event.time_zone?.toLowerCase() === 'localtime' &&
    event.start_time
  ) {
    // Localtime event: Construct Date from components using device timezone.
    // Assumes format YYYY-MM-DDTHH:MM:SS
    const match = event.start_time.match(
      /(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})/,
    );
    if (match) {
      const [, year, month, day, hour, minute, second] = match.map(Number);
      // new Date(Y, M-1, D, H, M, S) is interpreted in local timezone
      return new Date(year, month - 1, day, hour, minute, second);
    }
  }
  // Fallback or handle other timezones if necessary - potentially parse event.start_time directly?
  // For now, return null if we can't determine a comparable date.
  console.log('Unrecognized timezone found!');
  try {
    // Attempt direct parse as last resort (might be inaccurate if no offset)
    return parseISO(event.start_time);
  } catch {
    return null;
  }
};

export const getLocalEndDate = (event: EventItem): Date | null => {
  if (event.end_time_utc) {
    // Global event: Parse the accurate UTC time string.
    // The resulting Date object correctly represents this instant.
    return parseISO(event.end_time_utc);
  } else if (event.time_zone?.toLowerCase() === 'localtime' && event.end_time) {
    // Localtime event: Construct Date from components using device timezone.
    // Assumes format YYYY-MM-DDTHH:MM:SS
    const match = event.end_time.match(
      /(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})/,
    );
    if (match) {
      const [, year, month, day, hour, minute, second] = match.map(Number);
      // new Date(Y, M-1, D, H, M, S) is interpreted in local timezone
      return new Date(year, month - 1, day, hour, minute, second);
    }
  }
  // Fallback or handle other timezones if necessary - potentially parse event.end_time directly?
  // For now, return null if we can't determine a comparable date.
  console.log('Unrecognized timezone found!');
  try {
    // Attempt direct parse as last resort (might be inaccurate if no offset)
    return parseISO(event.end_time);
  } catch {
    return null;
  }
};
