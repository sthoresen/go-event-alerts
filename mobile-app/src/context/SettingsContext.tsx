// src/context/SettingsContext.tsx
import React, {
  createContext,
  useState,
  useEffect,
  useContext,
  useMemo,
  useCallback,
  ReactNode,
} from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';

import {NotificationSettings} from '../config/settingsConfig';

// Combined state shape
type SettingsState = {
  perType: NotificationSettings;
  hideUnnotified: boolean;
};

// Type for the context value
type SettingsContextProps = {
  settings: NotificationSettings;
  hideUnnotified: boolean;
  loading: boolean; // To indicate if settings are being loaded
  updateTypeSetting: (
    eventType: string,
    timeOptionKey: string,
    value: boolean,
  ) => void;
  toggleHideUnnotified: () => void;
  applyPreset: (preset: NotificationSettings) => void;
};

// Default values for the context
const defaultSettings: NotificationSettings = {}; // Start empty, load recommended later
const defaultContextValue: SettingsContextProps = {
  settings: defaultSettings,
  hideUnnotified: false,
  loading: true, // Start in loading state
  updateTypeSetting: () => console.warn('SettingsContext not yet initialized'),
  toggleHideUnnotified: () =>
    console.warn('SettingsContext not yet initialized'),
  applyPreset: () => console.warn('SettingsContext not yet initialized'),
};

// Create the context
const SettingsContext =
  createContext<SettingsContextProps>(defaultContextValue);

// --- Settings Provider Component ---
interface SettingsProviderProps {
  children: ReactNode;
  initialRecommendedSettings: NotificationSettings;
}

export const SettingsProvider = ({
  children,
  initialRecommendedSettings,
}: SettingsProviderProps) => {
  const [settingsData, setSettingsData] = useState<SettingsState>({
    perType: defaultSettings,
    hideUnnotified: false,
  });
  const [loading, setLoading] = useState(true); // Separate loading state

  // Load settings from AsyncStorage on initial mount
  useEffect(() => {
    const loadSettings = async () => {
      console.log(
        'SettingsContext: Attempting to load settings from AsyncStorage...',
      ); // Add log
      try {
        const storedSettingsJson = await AsyncStorage.getItem(
          'userNotificationSettings',
        );
        if (storedSettingsJson !== null) {
          // Parse stored data and merge with initial recommended (to add new event types not previously saved)
          const storedSettings: SettingsState = JSON.parse(storedSettingsJson);
          const mergedPerType = {...initialRecommendedSettings}; // Start with base recommended
          // Overlay saved settings
          Object.keys(storedSettings.perType || {}).forEach(type => {
            if (mergedPerType[type]) {
              // Only merge if type still exists
              mergedPerType[type] = {
                ...mergedPerType[type],
                ...(storedSettings.perType[type] || {}),
              };
            } else {
              // Handle potentially old/removed types saved in storage if necessary
              // mergedPerType[type] = storedSettings.perType[type]; // Or ignore them
            }
          });

          setSettingsData({
            perType: mergedPerType,
            hideUnnotified: storedSettings.hideUnnotified ?? false, // Use saved value or default
          });
        } else {
          // No settings saved yet, use recommended defaults
          console.log(
            'SettingsContext: No settings found in storage, using defaults.',
          ); // Add log
          setSettingsData({
            perType: initialRecommendedSettings,
            hideUnnotified: false,
          });
        }
      } catch (error) {
        console.error('Failed to load settings from AsyncStorage', error);
        // Fallback to recommended settings on error
        setSettingsData({
          perType: initialRecommendedSettings,
          hideUnnotified: false,
        });
      } finally {
        setLoading(false); // Loading finished
      }
    };

    loadSettings();
  }, [initialRecommendedSettings]); // Depend on initial settings in case they change (unlikely but possible)

  // Helper function to save settings
  const saveSettings = useCallback(async (newSettingsData: SettingsState) => {
    try {
      const jsonValue = JSON.stringify(newSettingsData);
      await AsyncStorage.setItem('userNotificationSettings', jsonValue);
    } catch (error) {
      console.error('Failed to save settings to AsyncStorage', error);
    }
  }, []);

  // Updater function for specific type/option
  const updateTypeSetting = useCallback(
    (eventType: string, timeOptionKey: string, value: boolean) => {
      setSettingsData(prevData => {
        const newPerType = {
          ...prevData.perType,
          [eventType]: {
            ...(prevData.perType[eventType] || {}),
            [timeOptionKey]: value,
          },
        };
        const newState = {...prevData, perType: newPerType};
        saveSettings(newState); // Save after state update
        return newState;
      });
    },
    [saveSettings],
  );

  // Updater function for the hide toggle
  const toggleHideUnnotified = useCallback(() => {
    setSettingsData(prevData => {
      const newState = {...prevData, hideUnnotified: !prevData.hideUnnotified};
      saveSettings(newState); // Save after state update
      return newState;
    });
  }, [saveSettings]);

  // Updater function to apply a full preset (e.g., recommended or clear)
  const applyPreset = useCallback(
    (presetPerTypeSettings: NotificationSettings) => {
      setSettingsData(prevData => {
        const newState = {...prevData, perType: presetPerTypeSettings};
        saveSettings(newState);
        return newState;
      });
    },
    [saveSettings],
  );

  // Memoize the context value to prevent unnecessary re-renders
  const contextValue = useMemo(
    () => ({
      settings: settingsData.perType,
      hideUnnotified: settingsData.hideUnnotified,
      loading,
      updateTypeSetting,
      toggleHideUnnotified,
      applyPreset,
    }),
    [
      settingsData,
      loading,
      updateTypeSetting,
      toggleHideUnnotified,
      applyPreset,
    ],
  );

  return (
    <SettingsContext.Provider value={contextValue}>
      {children}
    </SettingsContext.Provider>
  );
};

// Custom hook to easily consume the context
export const useSettings = () => {
  const context = useContext(SettingsContext);
  if (context === undefined) {
    throw new Error('useSettings must be used within a SettingsProvider');
  }
  return context;
};
