// App.tsx (Root component)
import React, {useCallback, useEffect, useMemo} from 'react';
import {
  PermissionsAndroid,
  Platform,
  useColorScheme,
  StatusBar,
} from 'react-native'; // Add PermissionsAndroid, Platform
import {
  NavigationContainer,
  DefaultTheme as NavigationDefaultTheme, // Import React Navigation's DefaultTheme
  DarkTheme as NavigationDarkTheme,
} from '@react-navigation/native';
import {createNativeStackNavigator} from '@react-navigation/native-stack';
import {
  Provider as PaperProvider,
  DefaultTheme as PaperDefaultTheme,
  MD3DarkTheme as PaperDarkTheme,
  IconButton,
  useTheme,
} from 'react-native-paper'; // Import IconButton
import notifee, {AndroidImportance} from '@notifee/react-native';
import Toast from 'react-native-toast-message';

// Import your screen components
import EventListScreen from './src/screens/EventListScreen';
import ConfigScreen from './src/screens/ConfigScreen';
import AboutScreen from './src/screens/AboutScreen';

import {SettingsProvider} from './src/context/SettingsContext';
import {
  RECOMMENDED_SETTINGS,
  initializeSettings,
} from './src/config/settingsConfig';

if (Platform.OS === 'android') {
  async function setupNotificationChannels() {
    try {
      await notifee.createChannel({
        id: 'pokemon-event-notifications',
        name: 'Event Notifications',
        description: 'Notifications for upcoming Pokémon GO events',
        sound: 'default',
        vibration: true,
        importance: AndroidImportance.HIGH, // Crucial for visibility and timely alerts
      });
      console.log(
        "Notifee channel 'pokemon-event-notifications' created/verified successfully.",
      );
    } catch (error) {
      console.error(
        "Error creating Notifee channel 'pokemon-event-notifications':",
        error,
      );
    }
  }

  setupNotificationChannels(); // Call the function to execute it on app startup
}

// Define the type for the stack navigator parameters
export type RootStackParamList = {
  EventList: undefined;
  Settings: undefined;
  About: undefined;
};

// Create the stack navigator instance
const Stack = createNativeStackNavigator<RootStackParamList>();

// --- Inner Component that uses the context and sets up navigation ---
function AppContent(): React.JSX.Element {
  const paperTheme = useTheme();

  // --- Define setupNotifications using useCallback ---
  // Ask for permission for notifications
  const setupNotifications = useCallback(async () => {
    console.log('Running notification permission setup...');
    let permissionGranted = false;
    if (Platform.OS === 'android') {
      console.log('Checking Android notification permission...');
      try {
        if (Platform.Version >= 33) {
          const granted = await PermissionsAndroid.request(
            PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS,
            {
              title: 'Event Notifications Permission',
              message:
                'This app needs permission to send you notifications about upcoming events.',
              buttonNeutral: 'Ask Me Later',
              buttonNegative: 'Cancel',
              buttonPositive: 'Allow',
            },
          );
          permissionGranted = granted === PermissionsAndroid.RESULTS.GRANTED;
          console.log(`POST_NOTIFICATIONS permission result: ${granted}`);
        } else {
          permissionGranted = true;
          console.log('Android version < 13, notification permission assumed.');
        }
      } catch (err) {
        console.warn('Permission request error:', err);
        permissionGranted = false;
      }
    } else {
      permissionGranted = true;
      console.log(
        'Platform is not Android, skipping specific permission request.',
      );
    }
    console.log(
      'Final Notification Permission Granted status:',
      permissionGranted,
    );
  }, []);

  useEffect(() => {
    console.log('AppContent mounted, running permission setup...');
    setupNotifications();
  }, [setupNotifications]);

  const navigationTheme = useMemo(() => {
    const baseNavFonts = paperTheme.dark
      ? NavigationDarkTheme.fonts
      : NavigationDefaultTheme.fonts;

    return {
      dark: paperTheme.dark,
      colors: {
        primary: paperTheme.colors.primary,
        background: paperTheme.colors.background,
        card: paperTheme.colors.surface,
        text: paperTheme.colors.onSurface,
        border: paperTheme.dark
          ? paperTheme.colors.surfaceVariant
          : (paperTheme.colors.elevation.level2 as string), // Or a simpler theme.colors.outline
        notification: paperTheme.colors.primary,
      },
      fonts: baseNavFonts,
    };
  }, [paperTheme]); // Recalculate if Paper theme changes

  return (
    <NavigationContainer theme={navigationTheme}>
      <StatusBar
        barStyle={paperTheme.dark ? 'light-content' : 'dark-content'}
      />
      <Stack.Navigator
        initialRouteName="EventList"
        screenOptions={{
          headerTitleStyle: {
            fontWeight: 'bold',
          },
        }}>
        <Stack.Screen
          name="EventList"
          component={EventListScreen}
          options={({navigation}) => ({
            title: 'Upcoming Events',
            headerRight: () => (
              <IconButton
                icon="cog"
                iconColor={navigationTheme.colors.text}
                size={24}
                onPress={() => navigation.navigate('Settings')}
              />
            ),
          })}
        />
        <Stack.Screen
          name="Settings"
          component={ConfigScreen}
          options={{
            title: 'Notification Settings',
          }}
        />
        <Stack.Screen
          name="About"
          component={AboutScreen}
          options={{
            title: 'About This App',
          }}
        />
      </Stack.Navigator>
    </NavigationContainer>
  );
} // End of AppContent

function App(): React.JSX.Element {
  // Calculate initial settings *once* here
  const initialSettings = initializeSettings(RECOMMENDED_SETTINGS);
  const colorScheme = useColorScheme();
  const theme = colorScheme === 'dark' ? PaperDarkTheme : PaperDefaultTheme;
  console.log('theme: ', theme);

  return (
    // Providers wrap the AppContent component
    <SettingsProvider initialRecommendedSettings={initialSettings}>
      <PaperProvider theme={theme}>
        {/* Render the component that actually uses the context */}
        <AppContent />
        <Toast />
      </PaperProvider>
    </SettingsProvider>
  );
}

export default App;
