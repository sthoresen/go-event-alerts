import os
print("Loading config from environment variables...")

# Read the OpenAI key
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')

# Read other variables
AWS_REGION = os.environ.get('AWS_REGION', 'eu-north-1') # Default if not set
EVENTS_TABLE_NAME = os.environ.get('EVENTS_TABLE_NAME') 
HASHES_TABLE_NAME = os.environ.get('HASHES_TABLE_NAME')

# Add a check for the essential key
if not OPENAI_API_KEY:
    print("ERROR in config.py: OPENAI_API_KEY environment variable not found or empty!")
    raise ValueError("Missing required environment variable: OPENAI_API_KEY")
else:
     print("Successfully loaded OPENAI_API_KEY.")

if not EVENTS_TABLE_NAME or not HASHES_TABLE_NAME:
     print(f"WARNING in config.py: Table name env vars not fully set (EVENTS: {EVENTS_TABLE_NAME}, HASHES: {HASHES_TABLE_NAME})")
     raise ValueError("Missing required environment variables")


# --- Model Names ---
# Model for structuring event data (choose one based on testing)
# Options: "gpt-4o-mini", "gpt-3.5-turbo", "gpt-4o", "o1" (if using specific provider)
EVENT_STRUCTURING_MODEL_LEEK = "gpt-6-luna"
EVENT_STRUCTURING_MODEL_LIVE = "gpt-6-luna"
# Reasoning for pokemongolive articles: "none", "low", "medium" (default), "high"
EVENT_STRUCTURING_REASONING_LIVE = "medium"
# Model for deduplication checks (often cheaper models are sufficient)
DEDUPLICATION_MODEL = "gpt-6-luna"
QUALITY_CHECK_MODEL = "gpt-6-luna"

# --- Event types ---
# Official spelling of each event type. Keep in sync with EVENT_TYPES in
# mobile-app/src/config/settingsConfig.ts. Types from the LLM that match one
# of these (ignoring case) are rewritten to this exact spelling.
EVENT_TYPES = [
    'Community Day', 'Community Day Classic', 'Theme Event', 'Live Event',
    'GO Fest', 'Research Day', 'Catch Mastery', 'Raid Day', 'Raid Hour', 'Raid',
    'GO Battle League', 'Max Battle Day', 'Max Battles', 'Max Monday',
    'Spotlight Hour', 'Other',
]

# --- Scraping ---
POKEMONGO_NEWS_URL = "https://pokemongolive.com/news/?hl=en"
LEEKDUCK_EVENTS_URL = "https://leekduck.com/events/"
REQUESTS_TIMEOUT = 15 # Seconds

# --- Data Cleaning ---
# How many days ago an event must have *ended* to be removed
EVENT_CLEANUP_BUFFER_DAYS = 1
