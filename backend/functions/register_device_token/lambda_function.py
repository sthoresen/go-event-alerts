import json
import boto3
import os
from datetime import datetime, timezone

# Get table name from Lambda Environment Variables
# Set a default only for potential local testing outside Lambda env
TABLE_NAME = os.environ.get('PREFS_TABLE_NAME', 'DeviceNotificationPrefs')

# Initialize DynamoDB client/resource (outside handler)
try:
    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table(TABLE_NAME)
    print(f"Successfully initialized DynamoDB table resource for: {TABLE_NAME}")
except Exception as e:
    print(f"Error initializing DynamoDB resource: {e}")
    # If init fails, subsequent calls will fail - raise to prevent invocation
    raise e

def lambda_handler(event, context):
    """
    Lambda handler to register/update a device token and its settings.
    Triggered by API Gateway POST request (expects proxy integration).
    Expects a JSON body like: {"deviceToken": "UNIQUE_FCM_TOKEN", "notificationSettings": { ... user settings object ... }}
    """
    print("Register device token request received.")
    # Uncomment below for detailed debugging of the input event from API Gateway
    # print("DEBUG: Received event:", json.dumps(event))

    headers = {
        # Required CORS headers
        'Access-Control-Allow-Origin': '*', # Adjust in production
        'Access-Control-Allow-Headers': 'Content-Type',
        'Access-Control-Allow-Methods': 'OPTIONS,POST', # Allow POST for registration
        'Content-Type': 'application/json'
    }

    try:
        # API Gateway proxy integration passes request body as a JSON string in event['body']
        if 'body' not in event or not event['body']:
             raise ValueError("Request body is missing")

        try:
            # Parse the JSON body string
            data = json.loads(event['body'])
        except json.JSONDecodeError:
            raise ValueError("Invalid JSON format in request body")

        # --- Extract Data ---
        device_token = data.get('deviceToken')
        if not device_token or not isinstance(device_token, str):
            raise ValueError("Missing or invalid 'deviceToken' (string) in request body")

        # NotificationSettings are optional in the request, but good to store if sent
        notification_settings = data.get('notificationSettings') # This should be the user's settings object
        if notification_settings is not None and not isinstance(notification_settings, dict):
             print(f"Warning: Invalid 'notificationSettings' format received for token {device_token[:10]}... Expected object/dict, got {type(notification_settings)}. Ignoring settings.")
             notification_settings = None # Don't save invalid settings


        print(f"Attempting to register/update token: {device_token[:10]}... with settings: {'Provided' if notification_settings else 'Not Provided'}")

        # --- Prepare Item for DynamoDB ---
        item_to_save = {
            'deviceToken': device_token, # Partition Key
            'lastRegistered': datetime.now(timezone.utc).isoformat(),
            # Store the settings object if provided and valid
            # If not provided, it won't be included or will overwrite with null implicitly if needed
        }
        if notification_settings is not None:
            item_to_save['notificationSettings'] = notification_settings
        # You could add other fields like platform ('android'/'ios'), app version etc.

        # --- Write to DynamoDB ---
        # PutItem will create the item if the deviceToken doesn't exist,
        # or replace/update the entire item if it does exist.
        table.put_item(Item=item_to_save)

        print(f"Successfully registered/updated token: {device_token[:10]}...")

        # --- Return Success Response ---
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps({'message': 'Device token processed successfully'})
        }

    except ValueError as ve:
        # Handle specific input validation errors
        print(f"Validation Error: {ve}")
        return {
            'statusCode': 400, # Bad Request
            'headers': headers,
            'body': json.dumps({'error': f'Invalid request: {str(ve)}'})
        }
    except Exception as e:
        # Handle other unexpected errors (e.g., DynamoDB errors, programming errors)
        print(f"Error processing request for token {data.get('deviceToken', 'N/A')[:10]}...: {e}")
        # import traceback; traceback.print_exc() # Uncomment for detailed stack trace in logs
        return {
            'statusCode': 500, # Internal Server Error
            'headers': headers,
            'body': json.dumps({'error': 'Internal server error during registration'})
        }