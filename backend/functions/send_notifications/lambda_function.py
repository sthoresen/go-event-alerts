import json
import boto3
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal

# Helper class for JSON encoding Decimals (if reading from DB again)
class DecimalEncoder(json.JSONEncoder):
    # This def line MUST be indented from the class line
    def default(self, obj):
        # This if line MUST be indented from the def line
        if isinstance(obj, Decimal):
            # This nested if line MUST be indented from the 'if isinstance...' line
            if obj % 1 == 0:
                # This return MUST be indented from the 'if obj % 1...' line
                return int(obj)
            # This else MUST be aligned with the 'if obj % 1...' line
            else:
                # This return MUST be indented from the else line
                return float(obj)
        # This return MUST be aligned with the 'if isinstance...' line
        return json.JSONEncoder.default(self, obj)

# --- Configuration ---
EVENTS_TABLE_NAME = os.environ.get('EVENTS_TABLE_NAME', 'PokemonGoEvents')
EVENTS_GSI_NAME = os.environ.get('EVENTS_GSI_NAME', 'UpcomingEventsIndex')
PREFS_TABLE_NAME = os.environ.get('PREFS_TABLE_NAME', 'DeviceNotificationPrefs')
# You'll need the ARN of the SNS Platform Application you created
SNS_PLATFORM_APP_ARN = os.environ.get('SNS_PLATFORM_APP_ARN', 'YOUR_SNS_PLATFORM_APPLICATION_ARN') # IMPORTANT: Set this env var!

GSI_PK_VALUE = 'UPCOMING'
SUPPORTED_INTERVALS = [5, 15, 30, 60, 120, 1440] # Check intervals in minutes (5m, 15m, 30m, 1h, 2h, 24h)
# Map intervals to keys used in settings object
INTERVAL_KEY_MAP = {
    5: '5m', 15: '15m', 30: '30m', 60: '1h', 120: '2h', 1440: '24h', 0: 'start'
}
TIME_WINDOW_MINUTES = 2 # Check events +/- N minutes around the target interval

# --- Initialize AWS Clients ---
try:
    dynamodb = boto3.resource('dynamodb')
    events_table = dynamodb.Table(EVENTS_TABLE_NAME)
    prefs_table = dynamodb.Table(PREFS_TABLE_NAME)
    sns_client = boto3.client('sns') # Use SNS client, not resource
    print("Initialized DynamoDB tables and SNS client.")
except Exception as e:
    print(f"Error initializing AWS clients: {e}")
    raise e

# --- Main Handler ---
def lambda_handler(event, context):
    """
    Checks for upcoming events and sends notifications via SNS/FCM
    based on user preferences stored in DynamoDB.
    Triggered by EventBridge schedule.
    """
    print("Starting notification check...")
    now = datetime.now(timezone.utc)
    notifications_to_send = [] # List to hold { 'token': ..., 'message': ... }

    # --- 1. Query Upcoming Events for Each Interval ---
    print(f"Checking intervals: {SUPPORTED_INTERVALS}")
    events_to_notify = {} # Dict to store { event_id: event_data } for relevant events
    relevant_event_ids = set()

    for interval_minutes in SUPPORTED_INTERVALS:
        # Calculate target time window (e.g., for 15m check, look between 13m and 17m from now)
        # Note: Use a small window to avoid sending too early/late if Lambda runs slightly off schedule
        start_window = now + timedelta(minutes=interval_minutes - TIME_WINDOW_MINUTES)
        end_window = now + timedelta(minutes=interval_minutes + TIME_WINDOW_MINUTES)
        # Special case for "start" notification (interval 0)
        if interval_minutes == 0:
             start_window = now - timedelta(minutes=TIME_WINDOW_MINUTES) # Check a few mins before now
             end_window = now + timedelta(minutes=TIME_WINDOW_MINUTES) # Check a few mins after now

        print(f"Querying events starting between {start_window.isoformat()} and {end_window.isoformat()} (Interval: {interval_minutes}m)")

        try:
            query_kwargs = {
                'IndexName': EVENTS_GSI_NAME,
                'KeyConditionExpression': '#qs = :qs_val AND #st BETWEEN :start_w AND :end_w',
                'ExpressionAttributeNames': {'#qs': 'query_status', '#st': 'start_time'},
                'ExpressionAttributeValues': {
                    ':qs_val': GSI_PK_VALUE,
                    ':start_w': start_window.isoformat(),
                    ':end_w': end_window.isoformat()
                }
            }
            response = events_table.query(**query_kwargs) # Assuming result fits in one page for simplicity now
            found_events = response.get('Items', [])
            print(f" -> Found {len(found_events)} events for {interval_minutes}m interval window.")

            for evt in found_events:
                 # Store event data if we haven't seen it already for this run
                 evt_id = evt['event_id']
                 if evt_id not in relevant_event_ids:
                     events_to_notify[evt_id] = evt
                     relevant_event_ids.add(evt_id)

        except Exception as e:
            print(f"ERROR querying events for interval {interval_minutes}m: {e}")
            # Continue to next interval on error

    if not events_to_notify:
        print("No relevant upcoming events found in the time windows.")
        return {'statusCode': 200, 'body': json.dumps('No relevant events.')}

    # --- 2. Get All Device Preferences ---
    # WARNING: Scanning can be inefficient/costly for large tables!
    # Consider alternative data modeling or targeted queries for production scale.
    print(f"Fetching all device preferences from {PREFS_TABLE_NAME}...")
    try:
        all_prefs = []
        scan_kwargs = {}
        while True:
            response = prefs_table.scan(**scan_kwargs)
            all_prefs.extend(response.get('Items', []))
            if 'LastEvaluatedKey' not in response: break
            scan_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
        print(f"Found {len(all_prefs)} device preference records.")
    except Exception as e:
        print(f"ERROR fetching device preferences: {e}")
        return {'statusCode': 500, 'body': json.dumps('Failed to fetch preferences.')}


    # --- 3. Match Events to Preferences and Prepare Notifications ---
    print("Matching events to preferences...")
    # TODO: Implement duplicate prevention logic here!
    # (e.g., check/update a 'sent_notifications' map in the event item or pref item)

    for device_pref in all_prefs:
        token = device_pref.get('deviceToken')
        settings = device_pref.get('notificationSettings') # This is the map like {'Raid Day': {'1h': true}}

        if not token or not settings or not isinstance(settings, dict):
            continue # Skip devices with missing token or invalid settings

        for event_id, event_data in events_to_notify.items():
            event_type = event_data.get('type')
            start_time_str = event_data.get('start_time')
            event_name = event_data.get('name', 'Event')

            if not event_type or not start_time_str:
                continue # Skip event if type or start time missing

            try:
                start_time_dt = datetime.fromisoformat(start_time_str.replace('Z','+00:00')) # Handle Z for UTC
                time_diff_minutes = round((start_time_dt - now).total_seconds() / 60)

                # Check which interval this event falls into relative to 'now'
                interval_key = None
                for interval in SUPPORTED_INTERVALS:
                    # If the event starts within +/- TIME_WINDOW_MINUTES of the interval target
                    if abs(time_diff_minutes - interval) <= TIME_WINDOW_MINUTES:
                        interval_key = INTERVAL_KEY_MAP.get(interval)
                        break
                 # Check "start" interval specifically
                if interval_key is None and abs(time_diff_minutes) <= TIME_WINDOW_MINUTES:
                     interval_key = INTERVAL_KEY_MAP.get(0)


                if interval_key and settings.get(event_type, {}).get(interval_key) is True:
                    # This device wants a notification for this event type at this interval!
                    print(f"MATCH: Token {token[:10]}... wants '{event_type}'/'{interval_key}' for event '{event_name}' starting in {time_diff_minutes}m")

                    # Construct message (customize as needed)
                    time_description = f"starts in {time_diff_minutes} minutes"
                    if interval_key == 'start': time_description = "is starting now"
                    elif interval_key == '5m': time_description = "starts in 5 minutes"
                    elif interval_key == '15m': time_description = "starts in 15 minutes"
                    elif interval_key == '30m': time_description = "starts in 30 minutes"
                    elif interval_key == '1h': time_description = "starts in 1 hour"
                    elif interval_key == '2h': time_description = "starts in 2 hours"
                    elif interval_key == '24h': time_description = "starts in 24 hours"

                    message_body = f"{event_name} ({event_type}) {time_description}!"
                    message_title = "Pokémon GO Event Alert"

                    # Prepare payload for SNS publish (FCM format)
                    # See: https://docs.aws.amazon.com/sns/latest/dg/sns-send-custom-platform-specific-payloads-mobile-devices.html
                    fcm_payload = {
                        "notification": {
                            "title": message_title,
                            "body": message_body
                        }
                        # Optionally add "data": { ... } for custom data handling in app
                    }
                    message = json.dumps({"GCM": json.dumps(fcm_payload)}) # Needs to be double JSON encoded for SNS->FCM

                    # Add to list to send later (avoids sending one-by-one in loop)
                    notifications_to_send.append({'token': token, 'message': message, 'event_id': event_id, 'interval_key': interval_key})

            except Exception as e_match:
                print(f"ERROR matching event {event_id} for token {token[:10]}...: {e_match}")


    # --- 4. Send Notifications via SNS ---
    print(f"\nPrepared {len(notifications_to_send)} notifications to send.")
    sent_count = 0
    failed_tokens = []

    for notification in notifications_to_send:
        token = notification['token']
        message = notification['message']
        # In production, create/use Platform Endpoint ARN for better management & delivery feedback
        # target_arn = create_or_get_platform_endpoint(token) # Placeholder for helper function
        # if not target_arn: continue
        try:
            # Simplest way: Direct publish to token (less feedback than using endpoints)
            # This requires SNS platform app to have direct publish enabled (often default)
            # response = sns_client.publish(
            #     # TargetArn=target_arn, # Preferred method
            #     PhoneNumber=token # This is for SMS, wrong param!
            #     # Need to create platform endpoint or use specific target ARN for token
            #     Message=message,
            #     MessageStructure='json'
            # )

            # --- Correct approach often involves Platform Endpoints ---
            # 1. Create Platform Endpoint (do this once per token, store ARN with prefs)
            endpoint_arn = None
            try:
                 # Use a consistent way to get/create endpoint ARN based on token
                 # This is simplified, robust handling needed (cache results etc)
                 create_endpoint_response = sns_client.create_platform_endpoint(
                     PlatformApplicationArn=SNS_PLATFORM_APP_ARN,
                     Token=token
                 )
                 endpoint_arn = create_endpoint_response['EndpointArn']
                 print(f"  Using endpoint {endpoint_arn} for token {token[:10]}...")
            except sns_client.exceptions.InvalidParameterException as e_endpoint:
                 # Handle case where endpoint might already exist but is disabled
                 # Potentially needs get_endpoint_attributes + set_endpoint_attributes
                 print(f"  WARN: Could not create/get endpoint for token {token[:10]}... {e_endpoint}. Trying to publish directly if possible, or skipping.")
                 # Attempting to find existing endpoint ARN might be needed here based on error message parsing
                 # For simplicity, we might skip if creation fails robustly
                 # continue # Skip if we rely *only* on endpoints

            # 2. Publish to the endpoint ARN
            if endpoint_arn: # Only publish if we have an endpoint ARN
                 publish_response = sns_client.publish(
                     TargetArn=endpoint_arn,
                     Message=message,
                     MessageStructure='json'
                 )
                 print(f"  SNS Publish successful for token {token[:10]}... MessageId: {publish_response.get('MessageId')}")
                 sent_count += 1
                 # TODO: Mark this notification as sent (e.g., update DynamoDB event/pref item)
            else:
                 print(f"  Skipping publish for token {token[:10]} as endpoint ARN not available.")


        except sns_client.exceptions.EndpointDisabledException:
            print(f"  Endpoint disabled for token: {token[:10]}... Marking for removal.")
            failed_tokens.append(token)
        except sns_client.exceptions.InvalidParameterException as e_param:
             print(f"  Invalid parameter for token {token[:10]}... Likely bad token. Marking for removal. Error: {e_param}")
             failed_tokens.append(token)
        except Exception as e_sns:
            print(f"ERROR sending notification to token {token[:10]}...: {e_sns}")
            # Optionally add token to failed list for inspection/retry
            # failed_tokens.append(token)


    # --- 5. Optional: Clean up invalid/disabled tokens ---
    if failed_tokens:
        print(f"\nFound {len(failed_tokens)} potentially invalid/disabled tokens to clean up.")
        # Implement logic here to delete items from PREFS_TABLE_NAME
        # using batch_writer and the failed_tokens list.

    print(f"Notification check finished. Sent {sent_count} notifications.")
    return {'statusCode': 200, 'body': json.dumps(f'Finished processing. Sent {sent_count} notifications.')}

# --- Optional Helper for Endpoints (Needs robust implementation) ---
# def create_or_get_platform_endpoint(token):
#      # Logic to check if endpoint exists, if disabled enable it, or create it.
#      # Cache results to avoid calling SNS excessively.
#      # Returns endpoint ARN or None
#      pass