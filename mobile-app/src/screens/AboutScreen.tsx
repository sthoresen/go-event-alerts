// src/screens/AboutScreen.tsx
import React from 'react';
import {
  ScrollView,
  View,
  Text,
  StyleSheet,
  Linking,
  Button,
  SafeAreaView,
  TouchableOpacity,
} from 'react-native';

import {useTheme} from 'react-native-paper';
import packageJson from '../../package.json';

const AboutScreen = () => {
  const theme = useTheme();
  // Function to open URLs
  const openUrl = (url: string) => {
    Linking.openURL(url).catch(err => console.error("Couldn't load page", err));
  };

  // Function specifically for the email link to add a subject
  const openEmail = () => {
    const subject = encodeURIComponent('GO Event Alerts - Feedback/Bug Report');
    const email = 'LatentDreamLabs@gmail.com';
    Linking.openURL(`mailto:${email}?subject=${subject}`).catch(err =>
      console.error("Couldn't open mail client", err),
    );
  };

  return (
    <SafeAreaView
      style={[styles.safeArea, {backgroundColor: theme.colors.background}]}>
      <ScrollView
        style={[styles.container, {backgroundColor: theme.colors.surface}]}
        contentContainerStyle={styles.scrollContentContainer}>
        <View
          style={[
            styles.section,
            {backgroundColor: theme.colors.elevation.level1},
          ]}>
          <Text style={[styles.paragraph, {color: theme.colors.onSurface}]}>
            This app helps you stay updated on upcoming Pokémon GO events by
            using scraped news sources and provides notifications based on your
            preferences. Summarization and classification are performed
            automatically by AI, which means occasional errors may occur.
          </Text>
          <Text style={[styles.paragraph, {color: theme.colors.onSurface}]}>
            The app automatically synchronizes and fetches new events once daily
            in the background. If notifications seem unreliable, stop, or don't
            always arrive at the precise moment you've set, periodically opening
            the app can help ensure background tasks run. Please note that due
            to Android's battery-saving features, reminder notifications are
            delivered 'around' your chosen preference to help conserve power;
            exact timing cannot be guaranteed.
          </Text>
          <Text
            style={[
              styles.paragraph,
              {
                color: theme.colors.onSurface,
                fontStyle: 'italic',
                opacity: 0.8,
              },
            ]}>
            For the most consistent experience, you can also check your device's
            battery optimization settings for 'GO Event Alerts', as aggressive
            power saving can interfere with background updates and the
            timeliness of notifications. You can customize the sound and
            vibration for event notifications by going to your phone's Settings
            &gt; Apps &gt; GO Event Alerts &gt; Notifications.
          </Text>
          <Text
            style={[
              styles.thanks,
              {
                color: theme.colors.onSurfaceVariant,
                fontSize: 12,
                textAlign: 'center',
                marginTop: 15,
              },
            ]}>
            App Version: {packageJson.version}
          </Text>
        </View>

        <View
          style={[
            styles.section,
            {backgroundColor: theme.colors.elevation.level1},
          ]}>
          <Text style={[styles.title, {color: theme.colors.onSurfaceVariant}]}>
            Event Types
          </Text>
          <Text style={[styles.paragraph, {color: theme.colors.onSurface}]}>
            Configure which events you get notifications for in the main
            Settings screen.
          </Text>
          <View style={styles.listContainer}>
            <View style={styles.listItem}>
              <Text style={[styles.paragraph, {color: theme.colors.onSurface}]}>
                <Text style={styles.bold}>• Theme event:</Text> Typical weekly
                events like Rivals' Week, Lunar New Year, etc.
              </Text>
            </View>
            <View style={styles.listItem}>
              <Text style={[styles.paragraph, {color: theme.colors.onSurface}]}>
                <Text style={styles.bold}>• Live event:</Text> Events limited to
                real-world locations, such as Safari Zones in Taipei, Milan,
                etc.
              </Text>
            </View>
            <View style={styles.listItem}>
              <Text style={[styles.paragraph, {color: theme.colors.onSurface}]}>
                <Text style={styles.bold}>• Raid:</Text> Significant raid
                rotations, typically focused on Tier 5 bosses
              </Text>
            </View>
            <View style={styles.listItem}>
              <Text style={[styles.paragraph, {color: theme.colors.onSurface}]}>
                <Text style={styles.bold}>• GO Battle league:</Text> Events
                related to GBL. The app aims to ignore standard league rotations
                and only notify about special GBL events.
              </Text>
            </View>
            <View style={styles.listItem}>
              <Text style={[styles.paragraph, {color: theme.colors.onSurface}]}>
                <Text style={styles.bold}>• "Other":</Text> Miscellaneous
                special events not captured by other categories like Gigantamax
                events or bonus weekend events.
              </Text>
            </View>
          </View>
        </View>

        <View
          style={[
            styles.section,
            {backgroundColor: theme.colors.elevation.level1},
          ]}>
          <Text style={[styles.title, {color: theme.colors.onSurfaceVariant}]}>
            Data Sources
          </Text>
          <Text style={[styles.paragraph, {color: theme.colors.onSurface}]}>
            Event data is primarily sourced from the following official and
            community resources:
          </Text>
          <Button
            title="pokemongolive.com/news"
            onPress={() => openUrl('https://pokemongolive.com/news/?hl=en')}
          />
          <View style={{height: 10}} />
          <Button
            title="leekduck.com/events"
            onPress={() => openUrl('https://leekduck.com/events/')}
          />
          <Text style={[styles.thanks, {color: theme.colors.onSurfaceVariant}]}>
            Leek Duck is incredible. If you find the site helpful, please
            consider supporting their work.
          </Text>
        </View>

        <View
          style={[
            styles.section,
            {backgroundColor: theme.colors.elevation.level1},
          ]}>
          <Text style={[styles.title, {color: theme.colors.onSurfaceVariant}]}>
            Contact & Feedback
          </Text>
          <Text style={[styles.paragraph, {color: theme.colors.onSurface}]}>
            Found a bug? Have feedback or suggestions? We'd love to hear from
            you! Please reach out via email:
          </Text>
          <TouchableOpacity onPress={openEmail}>
            <Text style={[styles.linkText, {color: theme.colors.primary}]}>
              LatentDreamLabs@gmail.com
            </Text>
          </TouchableOpacity>
        </View>

        <Text
          style={[
            styles.disclaimerText,
            {color: theme.colors.onSurfaceDisabled},
          ]}>
          This app is an unofficial tool and is not affiliated with, endorsed,
          sponsored, or specifically approved by Niantic, Inc., The Pokémon
          Company, Nintendo, Creatures Inc., or GAME FREAK. Pokémon and Pokémon
          character names are trademarks of Nintendo.
        </Text>
      </ScrollView>
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
  },
  container: {
    padding: 15,
  },
  scrollContentContainer: {
    paddingBottom: 35, // Ensures last item isn't obscured
  },
  section: {
    marginBottom: 25,
    padding: 15,
    borderRadius: 8,
  },
  title: {
    fontSize: 20,
    fontWeight: 'bold',
    marginBottom: 10,
  },
  paragraph: {
    fontSize: 15,
    lineHeight: 21,
    marginBottom: 10,
  },
  thanks: {
    fontSize: 15,
    lineHeight: 21,
    marginTop: 10,
    fontStyle: 'italic',
  },
  bold: {
    fontWeight: 'bold',
  },
  listContainer: {
    marginTop: 10,
    marginBottom: 10,
  },
  listItem: {
    marginBottom: 5,
  },
  linkText: {
    fontSize: 15,
    lineHeight: 21,
    marginBottom: 10,
    textDecorationLine: 'underline',
  },
  disclaimerText: {
    fontSize: 13,
    lineHeight: 18,
    fontStyle: 'italic',
    marginTop: 20,
    textAlign: 'center',
    paddingBottom: 45,
  },
});

export default AboutScreen;
