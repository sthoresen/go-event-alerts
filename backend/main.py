# main.py
import time


# Import functions from our modules
import config  # Loads config and validates API key
from scraper import scrape_pokemon_go_news, scrape_leek_duck
from ai_processor import (
    structure_pokemongolive_event,
    structure_leekduck_event,
    correct_event_type,
)
from data_cleaner import (
    clean_old_events,
    deduplicate_events_with_llm,
)  # Assuming you pasted your implementations here
from cloud import (
    calculate_content_hash,
    record_processed_hash,
    has_hash_been_processed,
    get_all_existing_events,
    write_final_events_to_db,
    calculate_deterministic_event_id,
    delete_events_from_db,
)


def run_event_pipeline():  #
    """Runs the full pipeline: scrape, structure, clean, deduplicate."""

    start_time = time.time()
    print("--- Starting Pokémon GO Event Pipeline ---")

    if not config.OPENAI_API_KEY:
        print("Pipeline aborted: OpenAI API key is missing.")
        return "Abort"

    pokemongolive_articles = []
    leekduck_events_raw = []
    all_structured_events = []

    # --- 1b. Performing Live Scraping ---
    print("\n--- Step 1b: Scraping Websites ---")
    pokemongolive_articles = scrape_pokemon_go_news()
    leekduck_events_raw = scrape_leek_duck()

    # --- 2. AI Processing (Structuring) ---
    print("\n--- Step 2: Structuring Data with AI ---")
    # Clear list before processing, in case this run loaded scraped data
    all_structured_events = []
    processed_hashes_to_record = []

    print(f"\nProcessing {len(pokemongolive_articles)} pokemongolive articles...")
    for article in pokemongolive_articles:
        link = article.get("link")
        if article and article.get("text"):
            signature = calculate_content_hash(article)
            if has_hash_been_processed(signature) == False:
                # LLM analysis
                structured = structure_pokemongolive_event(
                    article_text=article["text"],
                    link=article.get("link", "N/A"),
                    api_key=config.OPENAI_API_KEY,
                    model=config.EVENT_STRUCTURING_MODEL_LIVE,
                )
                all_structured_events.extend(structured)
                processed_hashes_to_record.append(signature)
            else:
                print(f"Skipping article. Already processed: {link}")
        else:
            print(
                f"  Skipping potentially invalid pokemongolive article data: {article}"
            )

    print(f"\nProcessing {len(leekduck_events_raw)} leekduck events...")
    for event_raw in leekduck_events_raw:
        link = event_raw.get("link")
        if event_raw and event_raw.get("text") and link:
            signature = calculate_content_hash(event_raw)
            if has_hash_been_processed(signature) == False:
                # LLM analysis
                structured = structure_leekduck_event(
                    tag=event_raw.get("tag"),
                    date_box=event_raw.get("date_box"),
                    text=event_raw["text"],
                    link=event_raw["link"],
                    api_key=config.OPENAI_API_KEY,
                    model=config.EVENT_STRUCTURING_MODEL_LEEK,
                )
                all_structured_events.extend(structured)
                processed_hashes_to_record.append(signature)
            else:
                print(f"Skipping article. Already processed: {link}")
        else:
            print(f"  Skipping potentially invalid leekduck event data: {event_raw}")

    print(f"\nTotal structured events generated: {len(all_structured_events)}")

    # --- Check if we have any structured events before proceeding ---
    if not all_structured_events:
        print(
            "\nNo structured events available (No new events or error). Aborting further steps."
        )
        return "Abort"

    # --- 3. Cleaning Old Events ---
    print("\n--- Step 3: Cleaning Old/Invalid Events ---")
    current_events = clean_old_events(
        all_structured_events, config.EVENT_CLEANUP_BUFFER_DAYS
    )
    print(f"Events remaining after cleaning: {len(current_events)}")

    if len(current_events) == 0:
        print("\nNo events left after cleaning. Aborting further steps.")
        return "Abort"

    # --- 3.5. Fixing type classifications ---
    quality_checked = [
        correct_event_type(event, config.OPENAI_API_KEY, config.QUALITY_CHECK_MODEL)
        for event in current_events
    ]
    current_events = quality_checked

    # Add event_ids
    for event in current_events:
        if "event_id" not in event or not event["event_id"]:
            event["event_id"] = calculate_deterministic_event_id(event)

    print("\n--- Fetching Existing Events for Comparison ---")
    existing_events = get_all_existing_events()
    combined_events = current_events + existing_events

    # --- 4. Deduplication ---
    print("\n--- Step 4: Deduplicating Events ---")
    unique_events = deduplicate_events_with_llm(
        combined_events, config.OPENAI_API_KEY, config.DEDUPLICATION_MODEL
    )
    print(f"Final unique events: {len(unique_events)}")

    # --- 5. Save Final Results to database, and deleting present dupes ---
    print("\n--- Identifying Events to Delete ---")
    kept_ids = {event["event_id"] for event in unique_events if "event_id" in event}
    existing_ids = {
        event["event_id"] for event in existing_events if "event_id" in event
    }
    ids_to_delete = list(
        existing_ids - kept_ids
    )  # Events in existing but not in final list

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
            if "event_id" not in event or not event["event_id"]:
                event["event_id"] = calculate_deterministic_event_id(event)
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
