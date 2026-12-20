# main.py
import time
import concurrent.futures
from datetime import datetime, timedelta, timezone
from dateutil import parser as date_parser

# Import functions from our modules
import config # Loads config and validates API key
from scraper import scrape_pokemon_go_news, scrape_leek_duck
from ai_processor import structure_pokemongolive_event, structure_leekduck_event, correct_event_type, api_stats
from data_cleaner import clean_old_events, deduplicate_events_with_llm # Assuming you pasted your implementations here
from cloud import (calculate_content_hash,
                   record_processed_hash,
                   has_hash_been_processed,
                   get_all_existing_events,
                   write_final_events_to_db,
                   calculate_deterministic_event_id,
                   delete_events_from_db)

def _has_ended(event, buffer_days=1):
    """True if the event's end time (or start time, if no end) is more than
    buffer_days in the past. Unparseable dates count as not ended (kept)."""
    when = event.get('end_time') or event.get('start_time')
    if not when or when == 'null':
        return False
    try:
        dt = date_parser.parse(when)
    except (ValueError, OverflowError, TypeError):
        return False
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt < datetime.now(timezone.utc) - timedelta(days=buffer_days)


_CANONICAL_TYPES = {t.lower(): t for t in config.EVENT_TYPES}


def _canonical_type(event_type):
    """Returns the official spelling of a known type; unknown types are kept as they are."""
    if not isinstance(event_type, str):
        return event_type
    return _CANONICAL_TYPES.get(event_type.strip().lower(), event_type)


def process_article_concurrently(item, source_type):
    """
    Helper to process a single item in a separate thread.
    """
    # 1. Determine links and text
    link = item.get('link')
    text = item.get('text')

    # 2. Validation
    if not item or not text:
        return [], None

    # 3. Check Hash (Deduplication)
    signature = calculate_content_hash(item)
    if has_hash_been_processed(signature):
        # Optional: Print less to keep logs clean
        print(f'Skipping. Already processed: {link}')
        return [], None

    # 4. Run AI Analysis
    try:
        if source_type == 'pokemongolive':
            events = structure_pokemongolive_event(
                article_text=text,
                link=link,
                api_key=config.OPENAI_API_KEY,
                model=config.EVENT_STRUCTURING_MODEL_LIVE
            )
        else:
            events = structure_leekduck_event(
                tag=item.get('tag'),
                date_box=item.get('date_box'),
                text=text,
                link=link,
                api_key=config.OPENAI_API_KEY,
                model=config.EVENT_STRUCTURING_MODEL_LEEK
            )
        if events is None:
            # OpenAI call failed: don't record the hash, so it is retried next run
            return [], None
        return events, signature
    except Exception as e:
        print(f"Error processing {link}: {e}")
        return [], None


def run_event_pipeline(): #
    """Runs the full pipeline: scrape, structure, clean, deduplicate."""

    start_time = time.time()
    print("--- Starting Pokémon GO Event Pipeline ---")

    if not config.OPENAI_API_KEY:
         print("Pipeline aborted: OpenAI API key is missing.")
         return 'Abort'

    pokemongolive_articles = []
    leekduck_events_raw = []
    all_structured_events = []

    # --- 1b. Performing Live Scraping ---
    print("\n--- Step 1b: Scraping Websites ---")
    pokemongolive_articles = scrape_pokemon_go_news()
    leekduck_events_raw = scrape_leek_duck()

    # --- 2. AI Processing (Structuring) ---
    print("\n--- Step 2: Structuring Data with AI (parellell) ---")
    # Clear list before processing, in case this run loaded scraped data
    all_structured_events = []
    processed_hashes_to_record = []

    # OPTIMIZED FOR GPT-5-MINI:
    # We use 20 workers. 
    # - TPM Limit is 500k (Plenty of room)
    # - Latency is high (Reasoning takes time), so we need high parallelism.
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
        
        futures = []
        
        print(f"Queueing {len(pokemongolive_articles)} pokemongolive articles...")
        for article in pokemongolive_articles:
            futures.append(executor.submit(process_article_concurrently, article, 'pokemongolive'))
            
        print(f"Queueing {len(leekduck_events_raw)} leekduck events...")
        for event in leekduck_events_raw:
            futures.append(executor.submit(process_article_concurrently, event, 'leekduck'))

        print(f"Processing {len(futures)} tasks in parallel... please wait.")
        
        # as_completed yields results as soon as they finish
        for future in concurrent.futures.as_completed(futures):
            try:
                structured_data, signature = future.result()
                if structured_data:
                    all_structured_events.extend(structured_data)
                if signature:
                    processed_hashes_to_record.append(signature)
            except Exception as e:
                print(f"Thread exception: {e}")

    print(f"\nTotal structured events generated: {len(all_structured_events)}")

    # Fail loudly if OpenAI is broken, instead of reporting success with 0 events
    calls, failures = api_stats()
    if failures:
        print(f"OpenAI Error summary: {failures}/{calls} structuring calls failed (will be retried next run)")
    if calls and failures == calls:
        raise RuntimeError(f"All {calls} OpenAI structuring calls failed - check model/API errors above")

    # --- Check if we have any structured events before proceeding ---
    if not all_structured_events:
        print("\nNo structured events available (No new events or error). Aborting further steps.")
        return 'Abort'

    # --- 3. Cleaning Old Events ---
    print("\n--- Step 3: Cleaning Old/Invalid Events ---")
    current_events = clean_old_events(
        all_structured_events,
        config.EVENT_CLEANUP_BUFFER_DAYS
    )
    print(f"Events remaining after cleaning: {len(current_events)}")

    if len(current_events) == 0:
        print("\nNo events left after cleaning. Aborting further steps.")
        return 'Abort'

    # --- 3.5. Fixing type classifications ---
    quality_checked = [
        correct_event_type(event, config.OPENAI_API_KEY, config.QUALITY_CHECK_MODEL)
        for event in current_events
    ]
    current_events = quality_checked

    # Add event_ids
    for event in current_events:
        if 'event_id' not in event or not event['event_id']:
            event['event_id'] = calculate_deterministic_event_id(event)

    print("\n--- Fetching Existing Events for Comparison ---")
    all_existing_events = get_all_existing_events()
    # Only dedup against events that haven't ended. Ended events are left untouched
    # in the table (DynamoDB TTL on ttl_timestamp removes them), and are not deleted here.
    existing_events = [e for e in all_existing_events if not _has_ended(e)]
    print(f"Comparing against {len(existing_events)} current/upcoming events "
          f"(skipped {len(all_existing_events) - len(existing_events)} ended ones)")
    combined_events = current_events + existing_events

    # Use the app's exact spelling for known types (e.g. "Live event" -> "Live Event")
    for event in combined_events:
        event['type'] = _canonical_type(event.get('type'))

    # --- 4. Deduplication ---
    print("\n--- Step 4: Deduplicating Events ---")
    unique_events = deduplicate_events_with_llm(
        combined_events,
        config.OPENAI_API_KEY,
        config.DEDUPLICATION_MODEL
    )
    print(f"Final unique events: {len(unique_events)}")

    # --- 5. Save Final Results to database, and deleting present dupes ---
    print("\n--- Identifying Events to Delete ---")
    kept_ids = {event['event_id'] for event in unique_events if 'event_id' in event}
    existing_ids = {event['event_id'] for event in existing_events if 'event_id' in event}
    ids_to_delete = list(existing_ids - kept_ids) # Events in existing but not in final list

    # --- Perform Deletions ---
    if ids_to_delete:
        print(f"\n--- Deleting {len(ids_to_delete)} Obsolete Events ---")
        delete_events_from_db(ids_to_delete)
    else:
        print("\n--- No events to delete ---")

    # --- Stage 6: Write Final Set (Adds/Updates) ---
    if unique_events:
        print(f"\n--- Stage 6: Writing/Updating {len(unique_events)} Final Events ---")
        # Ensure IDs are set before writing (double-check or calculate)
        for event in unique_events:
                if 'event_id' not in event or not event['event_id']:
                    event['event_id'] = calculate_deterministic_event_id(event)
        write_final_events_to_db(unique_events)
    else:
        print("\n--- Stage 6: No final events to write ---")

    
    # Mark analysed articles to skip them in the future
    for h in processed_hashes_to_record:
        record_processed_hash(h)

    # --- Finish ---
    end_time = time.time()
    print("\n--- Pokémon GO Event Pipeline Finished ---")
    print(f"Total execution time: {end_time - start_time:.2f} seconds")

    return unique_events
