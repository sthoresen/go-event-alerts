// src/screens/ConfigScreen.tsx
import React, {useState, useCallback} from 'react';
import {
  ScrollView,
  View,
  Text,
  StyleSheet,
  ActivityIndicator,
  Platform,
  SafeAreaView,
} from 'react-native';
import {
  Checkbox,
  Divider,
  Switch,
  Button as PaperButton,
  Menu,
  TouchableRipple,
  Icon,
  Modal,
  useTheme,
} from 'react-native-paper';
import notifee, {
  TimestampTrigger,
  TriggerType,
  AndroidImportance,
} from '@notifee/react-native';
import Toast from 'react-native-toast-message';

import {NativeStackScreenProps} from '@react-navigation/native-stack';
import {RootStackParamList} from '../../App';

import {useSettings} from '../context/SettingsContext';

import {
  EVENT_TYPES,
  TIME_OPTIONS,
  RECOMMENDED_SETTINGS,
  initializeSettings,
  NotificationSettings,
} from '../config/settingsConfig';

type ConfigScreenProps = NativeStackScreenProps<RootStackParamList, 'Settings'>;

// --- The Config Screen Component ---
const ConfigScreen = ({navigation}: ConfigScreenProps) => {
  const theme = useTheme();
  const {
    settings,
    hideUnnotified,
    loading,
    updateTypeSetting,
    toggleHideUnnotified,
    applyPreset,
  } = useSettings();

  // State for the currently selected event type
  const [selectedEventType, setSelectedEventType] = useState<string>(
    EVENT_TYPES[0],
  );
  const [menuVisible, setMenuVisible] = useState(false);

  const [overviewModalVisible, setOverviewModalVisible] = useState(false);
  const showOverviewModal = () => setOverviewModalVisible(true);
  const hideOverviewModal = () => setOverviewModalVisible(false);

  const openMenu = () => setMenuVisible(true);
  const closeMenu = () => setMenuVisible(false);

  // Handlers
  const handleCheckboxChange = useCallback(
    (eventType: string, timeOptionKey: string) => {
      const currentValue = settings[eventType]?.[timeOptionKey] ?? false;
      updateTypeSetting(eventType, timeOptionKey, !currentValue);
    },
    [settings, updateTypeSetting],
  );

  const countActiveNotificationsForType = (
    eventType: string,
    currentSettings: NotificationSettings,
  ): number => {
    const typeSpecificSettings = currentSettings[eventType];
    if (!typeSpecificSettings) {
      return 0; // No settings defined for this type
    }
    // Filter out the true values (checked boxes) and get the count
    return Object.values(typeSpecificSettings).filter(value => value === true)
      .length;
  };

  const handleUseRecommended = useCallback(() => {
    console.log('Applying Recommended Settings');
    applyPreset(initializeSettings(RECOMMENDED_SETTINGS));
    Toast.show({
      type: 'success', // success, error, info
      text1: 'Settings Updated',
      text2: 'Recommended settings applied.',
      visibilityTime: 3000, // Duration in ms
    });
  }, [applyPreset]);

  const handleClearAll = useCallback(() => {
    console.log('Clearing All Settings');
    applyPreset(initializeSettings({}));
    setSelectedEventType(EVENT_TYPES[0]); // Reset picker view
    Toast.show({
      type: 'success', // Or 'info'
      text1: 'Settings Cleared',
      text2: 'All selections cleared.',
      visibilityTime: 3000,
    });
  }, [applyPreset]);

  const handleToggleHideUnnotified = useCallback(() => {
    toggleHideUnnotified();
  }, [toggleHideUnnotified, hideUnnotified]);

  const scheduleTestNotification = async () => {
    const now = new Date();
    const triggerTime = now.getTime() + 1 * 1000;
    const triggerDate = new Date(triggerTime);
    const testNotificationIdString = 'test-notification-ditto'; // Notifee uses string IDs

    console.log(
      `Attempting to schedule Notifee TEST notification ID ${testNotificationIdString} for ${triggerDate.toLocaleString()}`,
    );

    try {
      // 1. Define the notification content
      const notificationDetails = {
        id: testNotificationIdString,
        title: 'Test Notification',
        body: "It's Ditto day!",
        android: {
          channelId: 'pokemon-event-notifications',
          importance: AndroidImportance.HIGH, // Ensure it's treated as important
          pressAction: {
            id: 'default', // Opens the app on press
          },
          smallIcon: 'ic_notification',
          largeIcon: 'ic_launcher', // Optional: If you want a different, larger app icon on the notification
          color: '#4A90E2',
        },
      };

      // 2. Define the trigger (when it should appear)
      const trigger: TimestampTrigger = {
        type: TriggerType.TIMESTAMP,
        timestamp: triggerTime, // Use the timestamp in milliseconds
      };

      // 3. Create the trigger notification
      await notifee.createTriggerNotification(notificationDetails, trigger);

      console.log(
        `Successfully scheduled Notifee TEST notification ID ${testNotificationIdString} for ${triggerDate.toLocaleString()}`,
      );
    } catch (error) {
      console.error('Error scheduling Notifee TEST notification:', error);
    }
  };

  const handleEventTypeSelect = (type: string) => {
    setSelectedEventType(type);
    closeMenu();
  };

  // Function to navigate
  const goToAbout = () => {
    navigation.navigate('About'); // Use the screen name defined in App.tsx
  };

  // Get settings for the currently selected type
  const currentTypeSettings = settings[selectedEventType] || {};

  if (loading) {
    return (
      <View
        style={[
          styles.loadingContainer,
          {backgroundColor: theme.colors.background},
        ]}>
        <ActivityIndicator
          animating={true}
          size="large"
          color={theme.colors.primary}
        />
        <Text style={{color: theme.colors.onSurface}}>Loading Settings...</Text>
      </View>
    );
  }

  const selectedTypeCount = countActiveNotificationsForType(
    selectedEventType,
    settings,
  );
  const anchorDisplayText =
    selectedTypeCount > 0
      ? `${selectedEventType} [${selectedTypeCount}]`
      : selectedEventType;

  return (
    <>
      <SafeAreaView
        style={[styles.safeArea, {backgroundColor: theme.colors.background}]}>
        <ScrollView
          style={[styles.container, {backgroundColor: theme.colors.background}]}
          contentContainerStyle={styles.scrollContentContainer}>
          {/* --- Global Actions --- */}
          <View style={styles.globalActions}>
            <PaperButton
              mode="outlined"
              onPress={handleUseRecommended}
              style={[
                styles.actionButton,
                {backgroundColor: theme.colors.elevation.level1},
              ]}
              compact={true}
              icon="star-outline">
              Use Recommended Defaults
            </PaperButton>

            <PaperButton
              mode="outlined"
              onPress={scheduleTestNotification}
              style={[
                styles.actionButton,
                {backgroundColor: theme.colors.elevation.level1},
              ]}
              compact={true}
              icon="bell-ring-outline">
              Send Test Notification
            </PaperButton>

            <PaperButton
              mode="outlined"
              onPress={handleClearAll}
              style={[
                styles.actionButton,
                {backgroundColor: theme.colors.elevation.level1},
                {borderColor: theme.colors.error},
              ]}
              textColor={theme.colors.error}
              compact={true}
              icon="notification-clear-all">
              Clear All Selections
            </PaperButton>
          </View>

          <Divider style={styles.divider} />

          {/* --- Switch for Hide Unnotified --- */}
          <View
            style={[
              styles.settingRow,
              {backgroundColor: theme.colors.surface},
            ]}>
            <Text
              style={[styles.settingLabel, {color: theme.colors.onSurface}]}>
              Hide events without notifications
            </Text>
            <Switch
              value={hideUnnotified}
              onValueChange={handleToggleHideUnnotified}
            />
          </View>

          <Divider style={styles.dividerSmall} />

          <View style={styles.quickViewAction}>
            <PaperButton
              mode="outlined"
              onPress={showOverviewModal} // Open the modal
              style={[
                styles.actionButton,
                {backgroundColor: theme.colors.elevation.level1},
              ]}
              compact={true}
              icon="eye-outline" // Example icon
            >
              Quick View
            </PaperButton>
          </View>

          <Divider style={styles.dividerSmall} />

          <View
            style={[
              styles.menuContainer,
              {backgroundColor: theme.colors.surface},
            ]}>
            <Text
              style={[
                styles.menuLabel,
                {color: theme.colors.onSurfaceVariant},
              ]}>
              Select Event Type:
            </Text>
            <Menu
              visible={menuVisible}
              onDismiss={closeMenu}
              contentStyle={{paddingBottom: 30}}
              anchor={
                <TouchableRipple
                  onPress={openMenu}
                  style={[
                    styles.menuAnchor,
                    {borderColor: theme.colors.outline},
                    {backgroundColor: theme.colors.elevation.level1},
                  ]}>
                  <View style={[styles.menuAnchorContent]}>
                    <Text
                      style={[
                        styles.menuAnchorText,
                        {color: theme.colors.onSurface},
                      ]}>
                      {selectedEventType}
                      {selectedTypeCount > 0 && (
                        <Text
                          style={[
                            styles.countText,
                            {color: theme.colors.primary},
                          ]}>
                          {' '}
                          [{selectedTypeCount}]
                        </Text>
                      )}
                    </Text>
                    <Icon
                      source="menu-down"
                      size={24}
                      color={theme.colors.onSurfaceVariant}
                    />
                  </View>
                </TouchableRipple>
              }>
              {EVENT_TYPES.map(type => {
                // *** Calculate count for this type in the list ***
                const count = countActiveNotificationsForType(type, settings);
                const displayTitle = count > 0 ? `${type} [${count}]` : type;

                return (
                  <Menu.Item
                    key={type}
                    onPress={() => handleEventTypeSelect(type)}
                    // *** Use the displayTitle with the count ***
                    title={
                      <Text style={{color: theme.colors.onSurface}}>
                        {type}
                        {count > 0 && (
                          <Text
                            style={[
                              styles.dropdownItemCountText,
                              {color: theme.colors.primary},
                            ]}>
                            {' '}
                            [{count}]
                          </Text> // Use your desired style
                        )}
                      </Text>
                    }
                  />
                );
              })}
            </Menu>
          </View>

          <Divider style={styles.divider} />

          {/* --- Checkboxes for Selected Event Type --- */}
          {selectedEventType && (
            <View
              style={[
                styles.eventTypeSection,
                {backgroundColor: theme.colors.elevation.level1},
              ]}>
              <Text
                style={[
                  styles.eventTypeHeader,
                  {color: theme.colors.onSurface},
                ]}>
                Notify me for: {selectedEventType}
              </Text>
              {TIME_OPTIONS.map(option => (
                <Checkbox.Item
                  key={`${selectedEventType}-${option.key}`}
                  label={option.label}
                  status={
                    currentTypeSettings[option.key] ? 'checked' : 'unchecked'
                  }
                  onPress={() =>
                    handleCheckboxChange(selectedEventType, option.key)
                  }
                  style={styles.checkboxItem}
                  labelStyle={styles.checkboxLabel}
                  position="trailing"
                />
              ))}
            </View>
          )}

          <View style={{height: 30}} />

          <View style={styles.aboutButtonContainer}>
            <PaperButton
              mode="text" // Use text mode for less emphasis
              icon="information-outline"
              onPress={goToAbout}>
              About This App
            </PaperButton>
          </View>
        </ScrollView>
      </SafeAreaView>
      <Modal
        visible={overviewModalVisible}
        onDismiss={hideOverviewModal}
        contentContainerStyle={[
          styles.modalContentContainer,
          {backgroundColor: theme.colors.surface},
        ]} // This styles the white box
      >
        {/* This View is the single direct child of the modal's content area */}
        <View>
          {/* No specific flex style here to start */}
          <ScrollView style={styles.modalScrollView}>
            {EVENT_TYPES.map(eventType => {
              const typeSpecificSettings = settings[eventType] || {};
              return (
                <View
                  key={eventType}
                  style={[
                    styles.overviewRow,
                    {borderBottomColor: theme.colors.outlineVariant},
                  ]}>
                  <Text
                    style={[
                      styles.overviewTypeText,
                      {color: theme.colors.onSurface},
                    ]}>
                    {eventType}
                  </Text>
                  <View style={styles.orbsContainer}>
                    {TIME_OPTIONS.map(timeOption => {
                      const isActive =
                        typeSpecificSettings[timeOption.key] ?? false;
                      return (
                        <View
                          key={timeOption.key}
                          style={[
                            styles.orbBase,
                            {borderColor: theme.colors.outline},
                            isActive
                              ? styles.orbActive
                              : [
                                  styles.orbInactive,
                                  {
                                    backgroundColor:
                                      theme.colors.surfaceDisabled,
                                    borderColor: theme.colors.outlineVariant,
                                  },
                                ],
                          ]}
                        />
                      );
                    })}
                  </View>
                </View>
              );
            })}
          </ScrollView>
          <PaperButton
            mode="contained"
            onPress={hideOverviewModal}
            style={styles.modalCloseButton}>
            Close
          </PaperButton>
        </View>
      </Modal>
    </>
  );
};

// --- Styles ---
const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
  },
  container: {
    flex: 1,
  },
  scrollContentContainer: {
    paddingBottom: 30,
  },
  globalActions: {
    flexDirection: 'column',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingVertical: 15,
    gap: 12,
  },
  actionButton: {
    borderRadius: 8,
    width: '90%', // Give buttons a width less than full
  },
  clearButton: {
    // Specific style for clear button border
    borderColor: '#FF6347', // Tomato Red border
  },
  // --- Styles for Switch Row ---
  settingRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 8,
    paddingHorizontal: 16,
    marginHorizontal: 10,
    borderRadius: 8,
    elevation: 1,
    minHeight: 50, // Ensure decent touch area
  },
  settingLabel: {
    fontSize: 16,
    flex: 1,
    marginRight: 10,
  },
  menuContainer: {
    marginHorizontal: 10,
    borderRadius: 8,
    elevation: 2,
    paddingHorizontal: 16,
    paddingVertical: 10,
    shadowColor: '#000',
    shadowOffset: {width: 0, height: 1},
    shadowOpacity: 0.1,
    shadowRadius: 1.5,
  },
  menuLabel: {
    fontSize: 16,
    fontWeight: '600',
    marginBottom: 8,
  },
  menuAnchor: {
    borderWidth: 1,
    borderRadius: 4,
    paddingVertical: Platform.OS === 'ios' ? 12 : 8,
    paddingHorizontal: 12,
  },
  menuAnchorContent: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  menuAnchorText: {
    fontSize: 16,
  },
  // --- Styles for Checkbox section ---
  eventTypeSection: {
    marginTop: 15,
    marginBottom: 15,
    marginHorizontal: 10,
    borderRadius: 8,
    paddingVertical: 10,
    paddingHorizontal: 5,
    elevation: 2,
    shadowColor: '#000',
    shadowOffset: {width: 0, height: 1},
    shadowOpacity: 0.1,
    shadowRadius: 1.5,
  },
  eventTypeHeader: {
    fontSize: 18,
    fontWeight: '600',
    marginBottom: 5,
    marginTop: 5,
    marginLeft: 15,
  },
  checkboxItem: {
    paddingHorizontal: 10,
    minHeight: 48,
    justifyContent: 'center',
  },
  checkboxLabel: {
    fontSize: 15,
  },
  divider: {
    marginVertical: 15,
    marginHorizontal: 10,
  },
  dividerSmall: {
    marginVertical: 10,
    marginHorizontal: 10,
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },
  aboutButtonContainer: {
    marginTop: 30,
    marginBottom: 20,
    alignItems: 'center',
  },
  countText: {
    fontWeight: 'normal',
    fontStyle: 'italic',
  },
  dropdownItemCountText: {
    fontStyle: 'italic',
    fontWeight: 'normal',
  },
  quickViewAction: {
    flexDirection: 'column',
    alignItems: 'center',
    paddingHorizontal: 20,
    gap: 12,
  },
  modalContentContainer: {
    padding: 20,
    margin: 30,
    borderRadius: 8,
    maxHeight: '80%',
  },
  modalTitle: {
    fontSize: 20,
    fontWeight: 'bold',
    marginBottom: 15,
    textAlign: 'center',
  },
  modalScrollView: {
    marginBottom: 5,
    marginTop: 10,
  },
  modalCloseButton: {
    marginTop: 10, // Simple margin instead of 'auto' for now
    alignSelf: 'center',
  },

  overviewRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 10,
    borderBottomWidth: 1,
  },
  overviewTypeText: {
    fontSize: 16,
    flex: 1, // Allow text to take space
    marginRight: 10,
  },
  orbsContainer: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  orbBase: {
    width: 12, // Size of the orb
    height: 12,
    borderRadius: 6, // Make it a circle
    borderWidth: 1,
    marginHorizontal: 3, // Spacing between orbs
  },
  orbActive: {
    backgroundColor: '#4CAF50', // Green for active
    borderColor: '#388E3C',
  },
  orbInactive: {
    backgroundColor: '#E0E0E0', // Light grey for inactive
    borderColor: '#BDBDBD',
  },
});

export default ConfigScreen;
