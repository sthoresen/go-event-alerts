import React, {useState, useEffect, useCallback} from 'react';
import {StyleSheet, Text, View, TouchableOpacity, Linking} from 'react-native';
import {useTheme} from 'react-native-paper';
import {parseISO, isPast, format, differenceInMinutes} from 'date-fns';

import {
  eventTypeColorsLight,
  eventTypeColorsDark,
  getLocalStartDate,
  getLocalEndDate,
} from '../config/settingsConfig';

export type EventItem = {
  name: string;
  type: string;
  summary: string;
  start_time: string;
  end_time: string;
  time_zone: string;
  source: string;
  link: string;
  event_id: string;
  start_time_utc?: string;
  end_time_utc?: string;
};

const formatSourceName = (source: string): string => {
  switch (source.toUpperCase()) {
    case 'LEEKDUCK':
      return 'Leekduck';
    case 'POKEMONGOLIVE':
      return 'Pokemongolive';
    default:
      return source;
  }
};

const getColorForType = (eventType: string, isDarkTheme: boolean): string => {
  const activeColorMap = isDarkTheme
    ? eventTypeColorsDark
    : eventTypeColorsLight;
  const normalizedEventType = eventType.toLowerCase();
  const foundKey = Object.keys(activeColorMap).find(
    key => key.toLowerCase() === normalizedEventType,
  );
  // Fallback to 'Other' in the active map, then to a hardcoded theme-aware grey
  return foundKey
    ? activeColorMap[foundKey]
    : activeColorMap['Other'] || (isDarkTheme ? '#757575' : '#A9A9A9');
};

const Item = ({item}: {item: EventItem}) => {
  const theme = useTheme();
  const [isExpanded, setIsExpanded] = useState(false);
  const [countdown, setCountdown] = useState('');

  let startDate = getLocalStartDate(item);
  let endDate = getLocalEndDate(item);
  let endDatePrint: Date | null = item.end_time
    ? parseISO(item.end_time)
    : null;

  let startDatePrint: Date | null = item.start_time
    ? parseISO(item.start_time)
    : null;

  const updateCountdown = useCallback(() => {
    const now = new Date();

    if (!startDate || isNaN(startDate.getTime())) {
      setCountdown('Invalid Date');
      return;
    }

    if (isPast(startDate)) {
      if (endDate && !isPast(endDate) && !isNaN(endDate.getTime())) {
        setCountdown('Ongoing');
      } else {
        setCountdown('Ended');
      }
    } else {
      // --- Event is in the future ---
      const totalMinutesRemaining = differenceInMinutes(startDate, now);

      if (totalMinutesRemaining < 1) {
        setCountdown('in <1m');
      } else {
        const parts: string[] = [];

        const days = Math.floor(totalMinutesRemaining / (60 * 24));
        const remainingMinutesAfterDays = totalMinutesRemaining % (60 * 24);
        const hours = Math.floor(remainingMinutesAfterDays / 60);
        const minutes = remainingMinutesAfterDays % 60;

        if (days > 0) {
          parts.push(`${days}d`);
        }

        parts.push(`${hours}h`);
        parts.push(`${minutes}m`);
        setCountdown(`in ${parts.join(' ')}`);
      }
    }
  }, [startDate, endDate]);
  useEffect(() => {
    updateCountdown();
    const intervalId = setInterval(updateCountdown, 60000);
    return () => clearInterval(intervalId);
  }, [updateCountdown]);

  const toggleExpansion = () => {
    setIsExpanded(!isExpanded);
  };

  const eventColor = getColorForType(item.type, theme.dark);
  const formattedStartTime = startDatePrint
    ? format(startDatePrint, 'MMM d, HH:mm')
    : 'N/A';
  const formattedEndTime = endDatePrint
    ? format(endDatePrint, 'MMM d, HH:mm')
    : 'N/A';
  const timeZoneDisplay =
    item.time_zone !== 'localtime' ? ` (${item.time_zone})` : '';
  const formattedSource = formatSourceName(item.source);

  // Define border widths
  const thickBorderWidth = 10;
  const thinBorderWidth = 2;
  const topBorderWidth = 20; // Make top border thicker for the text
  const typeTagWidth = 170;

  return (
    // Outer container defines the border
    <View
      style={[
        styles.itemOuterContainer,
        {
          borderColor: eventColor,
          backgroundColor: theme.colors.elevation.level1,
          borderLeftWidth: thickBorderWidth,
          borderTopWidth: topBorderWidth,
          borderRightWidth: thinBorderWidth,
          borderBottomWidth: thinBorderWidth,
        },
      ]}>
      {/* Absolutely positioned Type Tag VIEW */}
      <View
        style={[
          styles.typeTagContainer,
          {
            backgroundColor: eventColor,
            width: typeTagWidth, // Apply fixed width
            top: -8,
            left: 0, // Start from absolute left
          },
        ]}>
        <Text style={styles.typeTagText} numberOfLines={1} ellipsizeMode="clip">
          {item.type.toUpperCase()}
        </Text>
      </View>
      {/* Inner Touchable container for content and padding */}
      <TouchableOpacity
        activeOpacity={0.7}
        onPress={toggleExpansion}
        style={[
          styles.itemInnerContainer,
          {paddingTop: topBorderWidth + 8}, // Push content below the tag
        ]}>
        {/* Main Content Area */}
        <View style={styles.mainContent}>
          <View style={styles.leftColumn}>
            <Text
              style={[styles.name, {color: theme.colors.onSurface}]}
              numberOfLines={1}
              ellipsizeMode="tail">
              {item.name}
            </Text>
            <Text
              style={[
                styles.startTime,
                {color: theme.colors.onSurfaceVariant},
              ]}>
              Starts: {formattedStartTime}
              {timeZoneDisplay}
            </Text>
          </View>
          <View style={styles.rightColumn}>
            <Text style={[styles.countdownBase, {color: eventColor}]}>
              {countdown}
            </Text>
          </View>
        </View>

        {/* Expanded View Content */}
        {isExpanded && (
          <View
            style={[
              styles.expandedContent,
              {borderTopColor: theme.colors.outlineVariant},
            ]}>
            <Text
              style={[styles.summary, {color: theme.colors.onSurfaceVariant}]}>
              {item.summary}
            </Text>
            <Text
              style={[
                styles.expandedTimes,
                {color: theme.colors.onSurfaceVariant},
              ]}>
              {formattedStartTime} - {formattedEndTime}
              {timeZoneDisplay}
            </Text>
            <TouchableOpacity onPress={() => Linking.openURL(item.link)}>
              <Text style={styles.link}>Read more at {formattedSource}</Text>
            </TouchableOpacity>
          </View>
        )}
      </TouchableOpacity>
    </View>
  );
};

const styles = StyleSheet.create({
  itemOuterContainer: {
    marginVertical: 6,
    borderRadius: 6,
    elevation: 3,
    shadowColor: '#000',
    shadowOffset: {width: 0, height: 1},
    shadowOpacity: 0.2,
    shadowRadius: 1.41,
  },
  typeTagContainer: {
    position: 'absolute',
    paddingVertical: 2,
    paddingHorizontal: 8,
    borderBottomRightRadius: 6,
    zIndex: 1,
  },
  typeTagText: {
    color: '#FFFFFF',
    fontSize: 10,
    fontWeight: 'bold',
    textTransform: 'uppercase',
    textAlign: 'left',
  },
  itemInnerContainer: {
    paddingHorizontal: 12,
    paddingBottom: 10,
  },
  mainContent: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
  },
  leftColumn: {
    flex: 1,
    marginRight: 10,
  },
  rightColumn: {
    alignItems: 'flex-end',
    flexShrink: 0,
  },
  name: {
    fontSize: 17,
    fontWeight: 'bold',
    marginBottom: 8,
  },
  startTime: {
    fontSize: 13,
  },
  countdownBase: {
    fontSize: 15,
    fontWeight: '600',
    textAlign: 'right',
  },
  expandedContent: {
    marginTop: 12,
    paddingTop: 10,
    borderTopWidth: 1,
  },
  summary: {
    fontSize: 14,
    lineHeight: 20,
    fontStyle: 'normal',
    fontWeight: '400',
    marginBottom: 8,
  },
  expandedTimes: {
    fontSize: 13,
    marginBottom: 10,
  },
  link: {
    fontSize: 14,
    color: '#007AFF',
    marginTop: 5,
    textDecorationLine: 'underline',
  },
});

export default Item;
