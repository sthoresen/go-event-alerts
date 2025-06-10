// src/screens/EventListScreen.tsx
import React, {useState, useEffect, useCallback, useMemo} from 'react';
import {
  SafeAreaView,
  FlatList,
  StyleSheet,
  Text,
  StatusBar,
  ActivityIndicator,
  View,
} from 'react-native';

import {
  parseISO,
  isPast,
  differenceInHours, // Import differenceInHours
} from 'date-fns';

import {useTheme} from 'react-native-paper';
import debounce from 'lodash.debounce';

import {useSettings} from '../context/SettingsContext';
import {scheduleNotificationsForEvents} from '../services/notificationScheduler';

const API_ENDPOINT =
  'https://fyzgj7u349.execute-api.eu-north-1.amazonaws.com/v1/events';

import Item, {EventItem} from '../components/EventListItem';

import {
  NotificationSettings,
  getSettingsForType,
  getLocalStartDate,
  getLocalEndDate,
} from '../config/settingsConfig';

const HIDE_ENDED_EVENTS_AFTER_HOURS = 2;

// --- Event List Screen Component ---
const EventListScreen = () => {
  // --- Use Context State ---
  const {settings, hideUnnotified, loading: settingsLoading} = useSettings();
  const theme = useTheme();

  // --- State for managing events fetched from API ---
  const [events, setEvents] = useState<EventItem[]>([]); // Holds the events fetched from API
  const [isLoadingEvents, setIsLoadingEvents] = useState<boolean>(true); // Loading state for API call
  const [fetchError, setFetchError] = useState<string | null>(null); // State to hold fetch errors
  const isLoading = settingsLoading || isLoadingEvents;

  // --- useEffect to fetch data when the component mounts ---
  useEffect(() => {
    const fetchEvents = async () => {
      setIsLoadingEvents(true); // Start loading
      setFetchError(null); // Reset errors
      console.log('Fetching events from:', API_ENDPOINT); // Log the URL being fetched
      try {
        const response = await fetch(API_ENDPOINT);
        console.log('API Response Status:', response.status); // Log status

        if (!response.ok) {
          // Throw an error if response status is not 2xx
          throw new Error(`HTTP error! status: ${response.status}`);
        }
        const data = await response.json();

        // Assuming data is an array of EventItem objects
        if (Array.isArray(data)) {
          setEvents(data);
        } else {
          console.error('API did not return an array:', data);
          throw new Error('Invalid data format received from API.');
        }
      } catch (error) {
        console.error('Failed to fetch events:', error);
        setFetchError(
          error instanceof Error ? error.message : 'An unknown error occurred',
        );
      } finally {
        setIsLoadingEvents(false); // Stop loading regardless of success/failure
      }
    };
    fetchEvents();
  }, []); // Empty dependency array means this runs once when the component mounts

  const filteredAndSortedEvents = useMemo(() => {
    if (isLoading || !settings || !events) {
      return [];
    }

    const now = new Date();

    // 1. Filter based on settings
    const filteredByNotification = hideUnnotified
      ? events.filter(event => {
          const eventSettings = getSettingsForType(event.type, settings);
          if (!eventSettings) return false;
          return Object.values(eventSettings).some(
            isEnabled => isEnabled === true,
          );
        })
      : events;

    // 2. Filter out events that ended too long ago
    const filteredByEndTime = filteredByNotification.filter(event => {
      const endDate = getLocalEndDate(event); // Get the localized end date

      // Check if the event has a valid end date and if it's in the past
      if (endDate && !isNaN(endDate.getTime()) && isPast(endDate)) {
        // Calculate how many hours ago the event ended
        const hoursSinceEnd = differenceInHours(now, endDate);
        // Keep the event only if it ended less than X hours ago
        return hoursSinceEnd < HIDE_ENDED_EVENTS_AFTER_HOURS;
      }

      // Keep the event if:
      // - It doesn't have a valid end date OR
      // - It hasn't ended yet
      return true;
    });

    // 3. Sort the filtered list based on effective local start time
    const sorted = [...filteredByEndTime].sort((a, b) => {
      try {
        const dateA = getLocalStartDate(a);
        const dateB = getLocalStartDate(b);

        // Handle cases where dates couldn't be parsed
        if (!dateA && !dateB) return 0; // Keep original relative order
        if (!dateA) return 1; // Put items without dates after items with dates
        if (!dateB) return -1; // Put items without dates after items with dates

        return dateA.getTime() - dateB.getTime();
      } catch (e) {
        console.error('Sorting error:', e, a, b);
        return 0; // Keep original order on unexpected error
      }
    });

    return sorted;
  }, [events, settings, hideUnnotified, isLoading]); // Dependencies

  // Debounced version of the scheduler call
  const debouncedScheduleNotifications = useCallback(
    debounce((evts: EventItem[], stgs: NotificationSettings) => {
      console.log('Debounced trigger: Initiating notification scheduling...');
      scheduleNotificationsForEvents(evts, stgs)
        .then(() => {
          console.log(
            'Debounced trigger: Notification scheduling process completed successfully.',
          );
        })
        .catch(error => {
          console.error(
            'Debounced trigger: Error during notification scheduling process:',
            error,
          );
          // Optionally, set some UI state here to inform the user of a failure
        });
    }, 1000),
    [],
  );

  // useEffect for Scheduling Notifications (Calls the debounced version)
  useEffect(() => {
    if (!isLoading && events.length > 0 && Object.keys(settings).length > 0) {
      console.log(
        'useEffect: Data/settings changed, calling debounced scheduler...',
      );
      debouncedScheduleNotifications(events, settings);
    }

    return () => {
      debouncedScheduleNotifications.cancel();
    };
  }, [events, settings, isLoading, debouncedScheduleNotifications]);

  // --- Render Loading State (Combine both loading states) ---
  if (isLoading) {
    return (
      <SafeAreaView
        style={[
          styles.loadingContainer,
          {backgroundColor: theme.colors.background},
        ]}>
        <ActivityIndicator animating={true} size="large" />
        <Text
          style={[styles.emptyText, {color: theme.colors.onSurfaceVariant}]}>
          Loading {settingsLoading ? 'Settings' : 'Events'}...
        </Text>
      </SafeAreaView>
    );
  }

  // --- Render Error State ---
  if (fetchError) {
    return (
      <SafeAreaView
        style={[styles.container, {backgroundColor: theme.colors.background}]}>
        <View style={styles.errorContainer}>
          {/* Use theme error color for error text */}
          <Text style={[styles.errorText, {color: theme.colors.error}]}>
            Failed to load events:
          </Text>
          <Text style={[styles.errorText, {color: theme.colors.error}]}>
            {fetchError}
          </Text>
        </View>
      </SafeAreaView>
    );
  }

  // --- Render List with Filtered Data ---
  const renderItem = ({item}: {item: EventItem}) => <Item item={item} />;

  return (
    <SafeAreaView
      style={[styles.container, {backgroundColor: theme.colors.background}]}>
      <StatusBar barStyle={theme.dark ? 'light-content' : 'dark-content'} />
      <FlatList
        data={filteredAndSortedEvents}
        renderItem={renderItem}
        keyExtractor={item => item.event_id}
        contentContainerStyle={styles.listContentContainer}
        ListEmptyComponent={
          <Text
            style={[styles.emptyText, {color: theme.colors.onSurfaceVariant}]}>
            No events match your filter criteria.
          </Text>
        } // Show message if list is empty
      />
    </SafeAreaView>
  );
};

// --- Styles ---
const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  listContentContainer: {
    paddingVertical: 8,
    paddingHorizontal: 12,
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },
  emptyText: {
    textAlign: 'center',
    marginTop: 50,
    fontSize: 16,
  },
  errorContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 20,
  },
  errorText: {
    fontSize: 16,
    textAlign: 'center',
    marginBottom: 10,
  },
});

export default EventListScreen;
