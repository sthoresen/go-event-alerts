# lambda_function.py (for GET /events endpoint)

import json
import boto3
import os
from datetime import datetime, timezone, timedelta
from decimal import Decimal
# Using zoneinfo (Python 3.9+) for timezone handling
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
# import pytz # Alternative for Python < 3.9

# --- Helper class for JSON encoding Decimals ---
class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            # Convert Decimal to int if it's a whole number, else float
            if obj % 1 == 0: return int(obj)
            else: return float(obj)
        return json.JSONEncoder.default(self, obj)

# --- Configuration ---
TABLE_NAME = os.environ.get('EVENTS_TABLE_NAME', 'PokemonGoEvents')
INDEX_NAME = os.environ.get('GSI_INDEX_NAME', 'UpcomingEventsIndex') # GSI for querying upcoming events
GSI_PK_VALUE = 'UPCOMING' # Partition key value for the GSI 'query_status' attribute

# --- Define Timezone Objects ---
# These ZoneInfo objects are used to interpret timezone labels from event data.
# Ensure 'tzdata' package is available in the Lambda deployment environment.
try:
    TZ_LOCAL = ZoneInfo("Europe/Oslo")      # For 'localtime' events, adjust as per primary local audience
    TZ_PT = ZoneInfo("America/Los_Angeles") # Pacific Time (PST/PDT)
    TZ_ET = ZoneInfo("America/New_York")    # Eastern Time (EST/EDT)
    TZ_CT = ZoneInfo("America/Chicago")     # Central Time (CST/CDT)
    TZ_MT = ZoneInfo("America/Denver")      # Mountain Time (MST/MDT)
    TZ_CET = ZoneInfo("Europe/Berlin")      # Central European Time (CET/CEST)
    TZ_BST = ZoneInfo("Europe/London")      # British Summer Time (GMT/BST)

except ZoneInfoNotFoundError:
    print("CRITICAL ERROR: zoneinfo.ZoneInfoNotFoundError. Ensure 'tzdata' package is in Lambda deployment.")
    # Fallback to UTC if specific timezones cannot be loaded. This may lead to incorrect time conversions.
    TZ_LOCAL = TZ_PT = TZ_ET = TZ_CT = TZ_MT = TZ_CET = TZ_BST = timezone.utc
except Exception as e_tz:
    print(f"CRITICAL ERROR initializing ZoneInfo objects: {e_tz}")
    TZ_LOCAL = TZ_PT = TZ_ET = TZ_CT = TZ_MT = TZ_CET = TZ_BST = timezone.utc

# --- Timezone Conversion Helper ---
def get_utc_datetime(time_str, original_tz_str):
    """
    Parses a time string, applies its original timezone, and converts to an aware UTC datetime.
    Returns None if parsing or conversion fails.
    """
    if not time_str:
        # print(f"Debug: Received empty time_str for tz '{original_tz_str}'.") # Optional debug log
        return None
    try:
        naive_dt = None
        # Attempt 1: Parse as ISO 8601 format (handles 'Z' or offsets like +02:00)
        try:
            aware_dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
            if aware_dt.tzinfo: # If already timezone-aware (e.g., contained 'Z' or offset)
                return aware_dt.astimezone(timezone.utc)
            naive_dt = aware_dt # If parsed as ISO but was naive (no tzinfo)
        except ValueError:
            # Attempt 2: Parse as a common naive format if ISO fails (YYYY-MM-DDTHH:MM:SS)
            try:
                naive_dt = datetime.strptime(time_str, '%Y-%m-%dT%H:%M:%S')
            except ValueError:
                print(f"ERROR: Could not parse date string '{time_str}' with expected formats.")
                return None

        # If a naive datetime was parsed, determine and apply its source timezone
        source_tz = None
        tz_str_upper = (original_tz_str or '').strip().upper()

        if not tz_str_upper:
             # print(f"Debug: Missing timezone label for time '{time_str}'. Assuming UTC.") # Optional debug log
             source_tz = timezone.utc
        elif tz_str_upper in ("PT", "PST", "PDT"): source_tz = TZ_PT
        elif tz_str_upper in ("ET", "EST", "EDT"): source_tz = TZ_ET
        elif tz_str_upper in ("CT", "CST", "CDT"): source_tz = TZ_CT
        elif tz_str_upper in ("MT", "MST", "MDT"): source_tz = TZ_MT
        elif tz_str_upper in ("CET", "CEST"): source_tz = TZ_CET
        elif tz_str_upper == "BST": source_tz = TZ_BST
        elif tz_str_upper == "LOCALTIME": source_tz = TZ_LOCAL
        elif tz_str_upper in ("UTC", "GMT"): source_tz = timezone.utc
        else:
            print(f"Warning: Unrecognized timezone label '{original_tz_str}' for time '{time_str}'. Assuming UTC.")
            source_tz = timezone.utc # Fallback for unrecognized timezone labels

        if naive_dt and source_tz:
            aware_dt = naive_dt.replace(tzinfo=source_tz)
            return aware_dt.astimezone(timezone.utc)
        elif naive_dt: # Fallback if source_tz couldn't be determined but naive_dt exists
             print(f"Warning: Parsed naive_dt for '{time_str}' but could not determine source_tz '{original_tz_str}'. Assuming UTC.")
             return naive_dt.replace(tzinfo=timezone.utc)
        
        return None # Should be unreachable if logic is correct

    except Exception as e:
        print(f"ERROR converting time '{time_str}' with zone '{original_tz_str}' to UTC: {e}")
        return None

# --- Initialize DynamoDB client (outside handler for reuse) ---
try:
    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table(TABLE_NAME)
    print(f"Successfully initialized DynamoDB table resource for: {TABLE_NAME}")
except Exception as e:
    print(f"CRITICAL ERROR initializing DynamoDB resource: {e}. Lambda will likely fail on execution.")
    raise e # Fail fast if DDB connection isn't established

# --- Main Lambda Handler ---
def lambda_handler(event, context):
    print(f"Request received. Fetching events from GSI: {INDEX_NAME}, PK: {GSI_PK_VALUE}")
    now_utc = datetime.now(timezone.utc)

    # Define the start time for GSI query: ~48 hours ago.
    # This fetches a broader set from DDB; precise filtering happens later in Python.
    # Adding a small buffer (e.g., 10 mins) to the lookback for safety with DDB string comparisons.
    gsi_query_start_lookback_utc = now_utc - timedelta(hours=48, minutes=10)
    # Format for DynamoDB string comparison (assumes 'start_time' in DDB is YYYY-MM-DDTHH:MM:SS)
    gsi_query_start_time_str_for_ddb = gsi_query_start_lookback_utc.strftime('%Y-%m-%dT%H:%M:%S')

    items_from_gsi = []
    query_kwargs = {
        'IndexName': INDEX_NAME,
        'KeyConditionExpression': '#qs = :qs_val AND #st >= :st_val', # Query GSI by status and start time
        'ExpressionAttributeNames': {
            '#qs': 'query_status', # GSI partition key attribute name
            '#st': 'start_time'    # GSI sort key attribute name
        },
        'ExpressionAttributeValues': {
            ':qs_val': GSI_PK_VALUE,
            ':st_val': gsi_query_start_time_str_for_ddb # Query events from ~48h ago onwards
        }
    }

    try:
        # --- Query DynamoDB GSI ---
        print(f"Querying GSI '{INDEX_NAME}' for PK '{GSI_PK_VALUE}' and SK 'start_time' >= '{gsi_query_start_time_str_for_ddb}'")
        page_count = 0
        while True:
            page_count += 1
            # print(f"Fetching page {page_count} from GSI...") # Optional: for very verbose logging
            response = table.query(**query_kwargs)
            fetched_page_items = response.get('Items', [])
            items_from_gsi.extend(fetched_page_items)
            # print(f"Page {page_count} fetched {len(fetched_page_items)} items. Total fetched: {len(items_from_gsi)}.") # Optional
            if 'LastEvaluatedKey' not in response: # Check if pagination is complete
                break
            # print("Paginating query for next page...") # Optional
            query_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
        
        print(f"GSI query complete. Fetched {len(items_from_gsi)} potential events.")

        # --- Process and Filter Results (Python-side) ---
        # Apply precise 48-hour filtering using actual datetime objects.
        print("Applying Python filter: event start_time must be within the last 48 hours.")
        processed_items_for_response = []
        
        # Strict cutoff: events must have started at or after this UTC time.
        python_filter_cutoff_utc = now_utc - timedelta(hours=48)

        for item_detail in items_from_gsi:
            start_time_str = item_detail.get('start_time')
            end_time_str = item_detail.get('end_time')
            tz_label = item_detail.get('time_zone')
            event_name = item_detail.get('name', 'N/A') # For logging

            utc_start_dt = get_utc_datetime(start_time_str, tz_label)

            if utc_start_dt:
                # Apply the precise 48-hour filter
                if utc_start_dt >= python_filter_cutoff_utc:
                    # Event is within the 48-hour window (or future), keep it.
                    processed_event_data = dict(item_detail) # Use a copy for modification

                    # Convert end time to UTC and add explicit UTC fields if original TZ wasn't 'localtime'
                    utc_end_dt = get_utc_datetime(end_time_str, tz_label)
                    if tz_label and tz_label.lower() != 'localtime':
                        processed_event_data['start_time_utc'] = utc_start_dt.isoformat().replace('+00:00', 'Z')
                        processed_event_data['end_time_utc'] = utc_end_dt.isoformat().replace('+00:00', 'Z') if utc_end_dt else None
                    
                    processed_items_for_response.append(processed_event_data)
                else:
                    # Event fetched by GSI but is older than the strict 48h Python filter.
                    # print(f"DEBUG: Event '{event_name}' (Start UTC: {utc_start_dt}) filtered out (older than {python_filter_cutoff_utc}).") # Optional debug
                    pass # Silently filter out, or log if needed
            else:
                # Event skipped due to an error converting its start time.
                print(f"Warning: Event '{event_name}' (Raw start: '{start_time_str}') skipped due to start time conversion error.")
        
        print(f"Processing complete. Returning {len(processed_items_for_response)} events after Python filtering.")

        return {
            'statusCode': 200,
            'headers': {
                'Access-Control-Allow-Origin': '*', # Consider restricting in production
                'Access-Control-Allow-Headers': 'Content-Type',
                'Access-Control-Allow-Methods': 'OPTIONS,GET', 
                'Content-Type': 'application/json'
            },
            'body': json.dumps(processed_items_for_response, cls=DecimalEncoder)
        }

    except Exception as e:
        print(f"FATAL ERROR during Lambda execution: {e}")
        import traceback 
        traceback.print_exc() # Log detailed stack trace to CloudWatch
        return {
            'statusCode': 500,
            'headers': {
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type',
                'Access-Control-Allow-Methods': 'OPTIONS,GET',
                'Content-Type': 'application/json'
            },
            'body': json.dumps({'error': 'Internal server error while retrieving events.', 'details': str(e)})
        }
