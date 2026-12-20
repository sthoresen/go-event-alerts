import boto3
from botocore.config import Config
from datetime import datetime, timezone, timedelta
import hashlib


# --- Configuration ---
AWS_REGION = 'eu-north-1' # Your chosen region
EVENTS_TABLE_NAME = 'PokemonGoEvents'
HASHES_TABLE_NAME = 'ProcessedContentHashes'
# Consider adding constants for GSI PK value
GSI_STATUS_VALUE = 'UPCOMING'

my_config = Config(
    max_pool_connections=25,  # Increase from default 10 to 25 (since we have 20 threads)
    retries={'max_attempts': 3} # Good practice to keep retries on
)

# --- Initialize Boto3 ---
try:
    dynamodb = boto3.resource('dynamodb', region_name=AWS_REGION, config=my_config)
    events_table = dynamodb.Table(EVENTS_TABLE_NAME)
    hashes_table = dynamodb.Table(HASHES_TABLE_NAME)
    print(f"Connected to AWS tables: {EVENTS_TABLE_NAME}, {HASHES_TABLE_NAME} in {AWS_REGION}")
except Exception as e:
    print(f"Error connecting to DynamoDB: {e}")
    exit()

def calculate_content_hash(article):
    """Calculates SHA-256 hash of the scraped text."""
    if 'text' in article and article.get('text'):
        return hashlib.sha256(article.get('text').encode('utf-8')).hexdigest()
    else:
        print('WARNING: article to hash is in the wrong format')
        return 0
    
def record_processed_hash(content_hash):
    """Writes a raw content hash to the hashes table."""
    try:
        hashes_table.put_item(Item={'content_hash': content_hash, 'processed_at': datetime.now(timezone.utc).isoformat()})
    except Exception as e:
        print(f"Error recording hash {content_hash[:8]}...: {e}")


def has_hash_been_processed(content_hash):
    """Checks if a raw content hash exists in the hashes table."""
    try:
        response = hashes_table.get_item(Key={'content_hash': content_hash})
        return 'Item' in response
    except Exception as e:
        print(f"Error checking hash {content_hash[:8]}...: {e}")
        return True # Assume processed if error occurs
    
def get_all_existing_events():
    """Scans and retrieves all items from the main events table."""
    print("Scanning PokemonGoEvents table...")
    items = []
    try:
        scan_kwargs = {}
        while True:
            response = events_table.scan(**scan_kwargs)
            items.extend(response.get('Items', []))
            if 'LastEvaluatedKey' not in response:
                break
            scan_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
        print(f"Scan complete. Found {len(items)} existing events.")
        return items
    except Exception as e:
        print(f"Error scanning events table: {e}")
        return [] # Return empty list on error
    
def calculate_deterministic_event_id(event_data):
     """Calculates stable ID based on analyzed event data."""
     # Adjust fields as needed for uniqueness
     unique_str_data = f"{event_data.get('name', '')}|{event_data.get('start_time', '')}|{event_data.get('summary', '')}"
     return hashlib.sha1(unique_str_data.encode('utf-8')).hexdigest()

def delete_events_from_db(event_ids_to_delete):
    """Deletes events by their primary key (deterministic hash ID)."""
    if not event_ids_to_delete:
        return
    print(f"Attempting to delete {len(event_ids_to_delete)} events...")
    try:
        with events_table.batch_writer() as batch:
            for event_id in event_ids_to_delete:
                batch.delete_item(Key={'event_id': event_id})
        print("Deletion batch sent.")
    except Exception as e:
        print(f"Error during batch deletion: {e}")

def write_final_events_to_db(events_to_write):
    """Writes the final list of events using batch writer."""
    if not events_to_write:
        return
    print(f"Attempting to write {len(events_to_write)} events...")
    processed_count = 0
    try:
        with events_table.batch_writer() as batch:
            for event in events_to_write:
                # Ensure essential attributes are present before writing
                event['query_status'] = GSI_STATUS_VALUE
                event['last_updated_utc'] = datetime.now(timezone.utc).isoformat()

                # 3. Add TTL timestamp attribute (Based on start_time + 3 days)
                if 'start_time' in event and event['start_time']:
                    try:
                        # Parse the start_time ISO string
                        dt_start = datetime.fromisoformat(event['start_time'])

                        # Add the 2-day margin
                        expiry_dt = dt_start + timedelta(days=3)

                        # Convert the *expiry* datetime to epoch seconds.
                        # !!! IMPORTANT CAVEAT REMAINS: DynamoDB TTL uses UTC epoch seconds. !!!
                        # If dt_start was parsed without timezone info (naive),
                        # .timestamp() might not give the correct UTC epoch value.
                        # Add timezone info (e.g. .replace(tzinfo=...) or use pytz/dateutil)
                        # before calling .timestamp() for reliable TTL across systems/timezones.
                        ttl_epoch = int(expiry_dt.timestamp())

                        # Set the TTL attribute (DynamoDB expects Number type)
                        event['ttl_timestamp'] = ttl_epoch
                        # print(f"DEBUG: Setting TTL for {event.get('name')} to {expiry_dt.isoformat()} ({ttl_epoch})") # Optional debug print

                    except ValueError:
                        print(f"Warning: Could not parse start_time '{event['start_time']}' for TTL for event: {event.get('name')}")
                        if 'ttl_timestamp' in event: del event['ttl_timestamp'] # Clean up potentially bad value
                    except Exception as e_ttl:
                         print(f"Warning: Error calculating TTL for event {event.get('name')}: {e_ttl}")
                         if 'ttl_timestamp' in event: del event['ttl_timestamp'] # Clean up potentially bad value

                else:
                     # If start_time is missing, ensure no TTL field exists
                     if 'ttl_timestamp' in event: del event['ttl_timestamp']


                # Ensure event_id is the deterministic one calculated earlier
                if 'event_id' not in event:
                    print(f"Error: Event missing deterministic event_id before write: {event.get('name')}")
                    continue # Skip writing this event

                # Write using PutItem (will overwrite if event_id exists)
                batch.put_item(Item=event)
                processed_count += 1
        print(f"Write batch complete. Processed {processed_count} events.")
    except Exception as e:
        print(f"Error during batch write: {e}")