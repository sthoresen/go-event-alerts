# In data_cleaner.py

import json
import openai
import textwrap
import dateutil.parser
from datetime import datetime, timezone, timedelta # Ensure these are imported

from collections import defaultdict
from dateutil import parser as date_parser
from ai_processor import supports_temperature

def clean_old_events(event_list, cleanup_buffer_days=2):
    """
    Filters a list of event dictionaries, removing events that ended significantly
    in the past or lack valid start/end times.

    Args:
        event_list: List of event dictionaries. Each dict MUST have 'start_time',
                    'end_time', 'name' (optional), 'source' (optional).
        cleanup_buffer_days: How many days in the past an event must have ended
                             to be removed. Defaults to 2.

    Returns:
        A new list containing event dictionaries that are not definitively old or invalid.
    """
    # Get current time dynamically in UTC
    current_time_utc = datetime.now(timezone.utc)
    # Calculate the cutoff time: events ending before this will be removed
    cutoff_time_utc = current_time_utc - timedelta(days=cleanup_buffer_days)

    # --- Determine Local Timezone for Interpreting Naive Event Times ---
    # (Naive times typically come from 'localtime' in extraction)
    # Using fixed CEST based on Oslo context from system info.
    # Replace this with dynamic detection (e.g., tzlocal) if server location varies
    # or a fixed known timezone of the server.
    local_offset_hours = 2 # CEST offset UTC+2 (Adjust manually if needed for CET/winter)
    local_tz = timezone(timedelta(hours=local_offset_hours), f"UTC{local_offset_hours:+03.0f}")

    print(f"Cleaning events ending before: {cutoff_time_utc} (UTC)")
    print(f"(Assuming naive 'localtime' event times are in {local_tz})")

    cleaned_ai_responses = []
    removed_old_count = 0
    removed_invalid_count = 0

    for event in event_list:
        source = event.get('source')
 
        should_keep = False # Default to removing unless criteria met
        try:
            # Basic validation
            if not isinstance(event, dict) or 'end_time' not in event or 'start_time' not in event:
                removed_invalid_count += 1
                continue

            end_time_str = event.get('end_time')
            start_time_str = event.get('start_time')

            # --- Filter 1: Remove events without a valid end_time ---
            if end_time_str is None or end_time_str == 'null':
                removed_invalid_count += 1
                continue

            # --- Filter 1: Remove events without a valid end_time ---
            if start_time_str is None or start_time_str == 'null':
                removed_invalid_count += 1
                continue

            # --- Filter 2: Remove events staring more than X days ago ---
            try:
                # Parse the end_time string
                event_start_time = datetime.fromisoformat(start_time_str.replace('Z', '+00:00'))

                # Handle 'localtime': If parsed time is naive, assume local TZ
                if event_start_time.tzinfo is None or event_start_time.tzinfo.utcoffset(event_start_time) is None:
                    event_start_time = event_start_time.replace(tzinfo=local_tz) # Make it aware

                # Convert event start time to UTC for comparison
                event_start_time_utc = event_start_time.astimezone(timezone.utc)

                # Keep if the event started *after* the cutoff time
                if event_start_time_utc >= cutoff_time_utc:
                    should_keep = True
                else: # Event started before the cutoff
                    print(f"Debug: Removing old event '{event.get('name', 'N/A')}' (Started: {event_start_time_utc})")


            except ValueError:
                # Treat unparseable end time as invalid
                print(f"Warning: Could not parse end_time '{start_time_str}' for event '{event.get('name', 'N/A')}' from {source}. Skipping.")
                removed_invalid_count += 1
                continue

        except json.JSONDecodeError:
            print(f"Warning: Failed to decode JSON for an item from source '{source}'. Skipping.")
            removed_invalid_count += 1
            continue
        except Exception as e:
            print(f"Warning: Unexpected error processing item from source '{source}': {e}. Skipping.")
            removed_invalid_count += 1
            continue

        # Append to the list if it passed the checks
        if should_keep:
            cleaned_ai_responses.append(event)
        else:
            removed_old_count +=1 # Count events removed specifically because they were too old

    print(f"\nCleanup complete.")
    print(f" - Kept {len(cleaned_ai_responses)} events.")
    print(f" - Removed {removed_old_count} events ending before {cutoff_time_utc}.")
    print(f" - Removed {removed_invalid_count} events due to missing/invalid end times or parsing errors.")
    return cleaned_ai_responses

def are_events_duplicates_llm(event1_dict, event2_dict, source1, source2, client, model="gpt-4o-mini"):
    """
    Uses an LLM to determine if two event dictionaries represent the same event,
    after passing an updated heuristic check based on start/end times and durations.

    Args:
        event1_dict: Dictionary representing the first event.
        event2_dict: Dictionary representing the second event.
        client: Initialized OpenAI client.
        model: The OpenAI model to use.

    Returns:
        True if determined to be duplicates by LLM, False otherwise.
    """
    if not client:
        print("Warning: LLM client not available for duplicate check.")
        return False

    # --- Heuristic Pre-Check (Start/End Times and Duration) ---
    start_time1_str = event1_dict.get("start_time")
    start_time2_str = event2_dict.get("start_time")
    end_time1_str = event1_dict.get("end_time")
    end_time2_str = event2_dict.get("end_time")

    start_time1, start_time2, end_time1, end_time2 = None, None, None, None

    # Attempt to parse start and end times using dateutil.parser for flexibility
    try:
        if start_time1_str and start_time1_str != 'null':
            start_time1 = dateutil.parser.parse(start_time1_str)
    except (ValueError, TypeError): # Catch potential parsing errors
        pass
    try:
        if start_time2_str and start_time2_str != 'null':
            start_time2 = dateutil.parser.parse(start_time2_str)
    except (ValueError, TypeError):
        pass
    try:
        if end_time1_str and end_time1_str != 'null':
            end_time1 = dateutil.parser.parse(end_time1_str)
    except (ValueError, TypeError):
        pass
    try:
        if end_time2_str and end_time2_str != 'null':
            end_time2 = dateutil.parser.parse(end_time2_str)
    except (ValueError, TypeError):
        pass

    # Check if start and end times are within a 1-day range
    time_threshold = timedelta(days=1)
    start_times_close = start_time1 and start_time2 and abs(start_time1 - start_time2) <= time_threshold
    end_times_close = end_time1 and end_time2 and abs(end_time1 - end_time2) <= time_threshold

    # Calculate durations in seconds if possible
    duration1 = (end_time1 - start_time1).total_seconds() if start_time1 and end_time1 else None
    duration2 = (end_time2 - start_time2).total_seconds() if start_time2 and end_time2 else None

    # Calculate duration difference percentage
    duration_diff_percentage = None
    # Ensure durations are valid positive numbers before calculating percentage
    if duration1 is not None and duration2 is not None and duration1 > 0 and duration2 > 0:
        longer_duration = max(duration1, duration2)
        shorter_duration = min(duration1, duration2)
        # Avoid division by zero if shorter_duration is somehow zero
        if shorter_duration > 0:
            duration_diff_percentage = (longer_duration - shorter_duration) / shorter_duration

    # Define duration thresholds
    long_event_threshold = timedelta(days=25).total_seconds() # Use timedelta for clarity
    short_duration_threshold = timedelta(hours=12).total_seconds() # 12 hours in seconds

    long_event1 = duration1 is not None and duration1 > long_event_threshold
    long_event2 = duration2 is not None and duration2 > long_event_threshold

    # --- Heuristic Logic ---
    # Proceed to LLM check if:
    # 1. Both start AND end times are within the 1-day threshold.
    # OR
    # 2. Both events are longer than 25 days (regardless of start/end time closeness).
    proceed_to_llm = (start_times_close and end_times_close) or (long_event1 and long_event2)

    # If we are NOT proceeding to the LLM check based on the above criteria,
    # then check the duration difference as a final heuristic filter.
    if not proceed_to_llm:
        # Check if the duration difference is > 120%
        is_duration_diff_high = duration_diff_percentage is not None and duration_diff_percentage > 1.2

        # Check if BOTH durations are >= 12 hours
        both_durations_long_enough = (duration1 is not None and duration1 >= short_duration_threshold and
                                      duration2 is not None and duration2 >= short_duration_threshold)

        # Only apply the high duration difference filter if both durations are long enough
        if is_duration_diff_high and both_durations_long_enough:
            # print(f"DEBUG: Heuristic diff found: Duration difference > 120% ({duration_diff_percentage:.2f}) and both durations >= 12h")
            return False
        # If not proceeding to LLM and the duration filter didn't apply or didn't trigger,
        # it means the events failed the initial time closeness / long event checks.
        # In this scenario, consider them non-duplicates without calling the LLM.
        # print(f"DEBUG: Heuristic diff found: Failed initial time/long event checks, and duration filter not applicable or not triggered.")
        return False # Explicitly return False if not proceeding to LLM and duration check didn't filter

    # If heuristic checks pass (or are bypassed), proceed to LLM comparison.
    # print(f"DEBUG: Heuristic check passed for '{event1_dict.get('name', 'N/A')}' vs '{event2_dict.get('name', 'N/A')}'")

    # --- Prepare details for LLM ---
    details1 = {k: event1_dict.get(k, "N/A") for k in ["name", "type", "summary", "start_time", "end_time", "time_zone"]}
    details2 = {k: event2_dict.get(k, "N/A") for k in ["name", "type", "summary", "start_time", "end_time", "time_zone"]}

    prompt = textwrap.dedent(f"""
        **Objective:** Determine if the following two Pokémon GO event descriptions, potentially from different sources ({source1} vs {source2}), refer to the exact same single real-world event instance.

        Event 1:
        Name: {details1['name']}
        Type: {details1['type']}
        Summary: {details1['summary']}
        Start Time: {details1['start_time']}
        End Time: {details1['end_time']}
        Time Zone: {details1['time_zone']}
        (Source: {source1})

        Event 2:
        Name: {details2['name']}
        Type: {details2['type']}
        Summary: {details2['summary']}
        Start Time: {details2['start_time']}
        End Time: {details2['end_time']}
        Time Zone: {details2['time_zone']}
        (Source: {source2})

        **Analysis Rules - Apply Strictly:**

        1.  **Core Event Match (Date & Type Meaning):**
            * Do the events share the primary **Date(s)**? (If dates differ significantly, answer NO immediately).
            * Do the events share the same **core event category** based on the `Type` field's *meaning*? (Ignore minor wording differences like 'Max Battles' vs 'Max Battle Weekend' if date/subject align. If core categories differ fundamentally like 'Community Day' vs 'Raid Hour', answer NO).

        2.  **Subject Match (If Applicable):**
            * If both events specify a featured Pokémon or GO Fest location, do they match? (If specified in both and different, answer NO).

        3.  **Identifying Duplicates Based on Common Patterns (If Core Event Matches):** Check for these strong indicators of duplication:
            * **(A) Time Window vs Full Day:** Does one event use a typical short time window (e.g., 14:00-17:00) while the other uses a full-day placeholder (e.g., 00:00-23:59) for the **same date and core event type**? If YES, this strongly suggests a duplicate.
            * **(B) Specific vs General Name/Summary:** Does one event have a specific name/summary while the other is general for the **same date and core event type**? If YES, this strongly suggests a duplicate.
            * **(C) Main Event + Bonuses:** Does one event describe a main activity and the other bonuses explicitly tied to it? If YES, this strongly suggests a duplicate.

        4.  **Source Consideration:**
            * Are the sources different (e.g., {source1} vs {source2})? Note this. **Crucially, different sources often describe the SAME event.**

        5.  **Final Decision Logic:**
            * **IF** Rule 1 or 2 show a fundamental mismatch (different dates, types, subjects) -> **Answer NO**.
            * **ELSE IF** (Rule 1 & 2 suggest a match or general/specific pair) **AND** (Rule 3A applies **OR** Rule 3B applies **OR** Rule 3C applies) -> **Answer YES**.
                * *Confirmation:* The fact that sources might be different (Rule 4) aligns with this being a duplicate (different announcements for the same event) and reinforces the YES decision.
            * **ELSE IF** (Rule 1 & 2 suggest a match) AND details are highly consistent across both descriptions (even if Rule 3 patterns don't apply) -> **Answer YES**.
            * **ELSE** (Rules 1 & 2 seem okay but significant unexplained differences remain beyond the patterns in Rule 3) -> **Answer NO**.

        **Output Format:** Respond with only YES or NO.
    """)

    system_prompt = textwrap.dedent("""
        You are a highly precise Pokémon GO event duplicate detection bot.
        Your task is to determine if two event descriptions refer to the
        exact same real-world event instance by strictly following the
        provided Analysis Rules. Focus on matching Date and core Event Type meaning.
        Actively identify duplicates when common patterns occur: specific details vs. general announcement,
        specific time window vs. full-day placeholder. **Recognize that different sources
        (like LEEK vs POKEMONGOLIVE) reporting on the same date/event type very often means
        it IS a duplicate.** Prioritize identifying these duplicates based on the rules.
        Respond with only "YES" if they are the same event, and only "NO"
        if they are different events. Do not provide explanations.
    """)

    # --- Call LLM ---
    try:
        # print(f"DEBUG: Calling LLM (Dup Check) for '{details1['name']}' vs '{details2['name']}'")
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            reasoning_effort="none",
            max_completion_tokens=16, # Keep low for YES/NO response
            **({"temperature": 0.0} if supports_temperature(model) else {}),
        )
        llm_response = response.choices[0].message.content.strip().upper()
        # print(f"DEBUG: LLM (Dup Check) response: {llm_response}")
        return llm_response == "YES"
    except Exception as e:
        # Log the specific error for debugging
        print(f"Warning: Error calling LLM (Dup Check) for '{details1.get('name', 'N/A')}' vs '{details2.get('name', 'N/A')}': {e}")
        # Decide on fallback behavior: False assumes non-duplicate on error
        return False

# --- LLM Helper Function: Choose Better Event ---


def choose_better_event_llm(event1_dict, event2_dict, client, model="gpt-4o-mini"):
    """
    Uses an LLM to determine which of two event descriptions (known duplicates)
    has more specific and complete details.

    Args:
        event1_dict: Dictionary representing the first event.
        event2_dict: Dictionary representing the second event.
        client: Initialized OpenAI client.
        model: The OpenAI model to use.

    Returns:
        1 if Event 1 is better/more detailed, 2 if Event 2 is better/more detailed.
        Defaults to 1 if LLM fails or gives invalid response.
    """
    if not client:
        print("Warning: LLM client not available for quality check.")
        return 1 # Default to keeping the first one if client fails

    details1 = {k: event1_dict.get(k, "N/A") for k in ["name", "type", "summary", "start_time", "end_time"]}
    details2 = {k: event2_dict.get(k, "N/A") for k in ["name", "type", "summary", "start_time", "end_time"]}

    prompt = textwrap.dedent(f"""\
        Event 1:
        Name: {details1['name']}
        Type: {details1['type']}
        Summary: {details1['summary']}
        Start Time: {details1['start_time']}
        End Time: {details1['end_time']}\n

        Event 2:
        Name: {details2['name']}
        Type: {details2['type']}
        Summary: {details2['summary']}
        Start Time: {details2['start_time']}
        End Time: {details2['end_time']}\n

        Which event description provides more specific and complete details
        about the event (e.g., specific Pokémon names, exact times,
        concrete bonuses vs. vague placeholders like 'TBA' or 'stay tuned')?
        Respond with only the number "1" if Event 1 has better details, or
        only the number "2" if Event 2 has better details. If they are
        similar, prefer the one with a more informative summary or name.
        
        Note: Events with start time 00:00 and end time 23:59 tend to be incorrect,
        so tend to deprioritize those if that is a difference.
        """)


    system_prompt = textwrap.dedent("""\
        You are an expert event analysis assistant comparing two descriptions
        of the same Pokémon GO event. Your task is to choose the description
        with more specific, complete, and useful details. Respond with
        only "1" or "2". Do not provide explanations.""")

    try:
        # print(f"DEBUG: Calling LLM (Quality Check) for '{details1['name']}' vs '{details2['name']}'")
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            reasoning_effort="none",
            max_completion_tokens=16,
            **({"temperature": 0.1} if supports_temperature(model) else {}),
        )
        llm_response = response.choices[0].message.content.strip()
        # print(f"DEBUG: LLM (Quality Check) response: {llm_response}")
        if llm_response == "2":
            return 2
        elif llm_response == "1":
            return 1
        else:
            print(f"Warning: LLM (Quality Check) returned unexpected response: '{llm_response}'. Defaulting to keep Event 1.")
            return 1 # Default to 1 if response is not "1" or "2"
    except Exception as e:
        print(f"Warning: Error calling LLM (Quality Check) for '{details1['name']}' vs '{details2['name']}': {e}")
        return 1 # Default to keeping the first one if LLM fails


# --- Main Deduplication Function---
def deduplicate_events_with_llm(all_event_dicts, api_key, openai_model="gpt-4o-mini"):
    """
    Deduplicates events using heuristics and LLM comparison, keeping the
    version with the best details.
    Accepts a list of event dictionaries via the 'all_responses_tuples' parameter.
    Deduplicates events using Month-Bucketing to avoid O(N^2) complexity.

    Args:
        all_event_dicts: A list of event dictionaries. Each dictionary
                              should contain event details including 'name',
                              'type', 'source', 'link'.
        api_key: Your OpenAI API key.
        openai_model: The OpenAI model name to use for comparisons.

    Returns:
        A new list containing only unique event dictionaries, optimized for details.
    """

    try:
        client = openai.OpenAI(api_key=api_key)
        print(f"Using model for deduplication: {openai_model}")
    except Exception as e:
        print(f"Error: Failed to initialize OpenAI client: {e}. Aborting deduplication.")
        return all_event_dicts

    # --- Step 1: Validate & Pre-process ---
    print("Step 1: Validating and pre-processing items...")
    validated_items = []
    
    for i, event in enumerate(all_event_dicts):
        if isinstance(event, dict) and 'name' in event and 'type' in event:
            # OPTIMIZATION: Pre-parse the date ONCE here, store it in the dict temporarily
            # This prevents parsing the same string thousands of times during comparison
            try:
                if event.get('start_time'):
                    # Parse and ensure UTC for consistent comparison
                    dt = date_parser.parse(event['start_time'])
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    event['_dt_object'] = dt
                else:
                    event['_dt_object'] = datetime.min.replace(tzinfo=timezone.utc) # Fallback
                validated_items.append(event)
            except:
                # If date fails, treat as valid but with min date
                event['_dt_object'] = datetime.min.replace(tzinfo=timezone.utc)
                validated_items.append(event)
        else:
            print(f"Warning: Item {i} invalid structure. Skipping.")

    if len(validated_items) <= 1:
        return validated_items

    # --- Step 2: Bucketed Comparison ---
    # We store unique items in a dictionary keyed by "YYYY-MM" to group them by month
    unique_buckets = defaultdict(list)
    unique_items_flat = [] # To preserve order and return final list

    print(f"\nStep 2: Comparing {len(validated_items)} items using Time Buckets...")
    comparisons_made = 0
    llm_dup_calls_made = 0
    llm_quality_calls_made = 0

    for current_event in validated_items:
        is_duplicate = False
        duplicate_reference_evt = None
        
        # 1. Determine which buckets to check (Current Month + Previous Month)
        # This handles events that might fall on month boundaries.
        dt = current_event['_dt_object']
        current_bucket_key = dt.strftime('%Y-%m')
        
        # Calculate previous month key
        # (Replace day with 1, subtract 1 day to get prev month, format it)
        prev_month_key = (dt.replace(day=1) - timedelta(days=1)).strftime('%Y-%m')
        
        # Also check next month key (for events at end of month matching next month start)
        next_month_key = (dt.replace(day=28) + timedelta(days=4)).strftime('%Y-%m')

        candidates = []
        candidates.extend(unique_buckets[current_bucket_key])
        candidates.extend(unique_buckets[prev_month_key])
        if next_month_key != current_bucket_key:
             candidates.extend(unique_buckets[next_month_key])

        # 2. Compare against CANDIDATES only (Drastically smaller list than checking all)
        for unique_event in candidates:
            comparisons_made += 1
            
            # --- CRITICAL OPTIMIZATION: Hard Date Filter ---
            # Even within the same month, if they are > 3 days apart, they are NOT duplicates.
            # This simple Python check skips the heavy heuristic/LLM logic for 90% of pairs.
            delta = abs(current_event['_dt_object'] - unique_event['_dt_object'])
            if delta.days > 3: 
                continue

            # Call your existing logic (Heuristics -> LLM)
            llm_dup_calls_made += 1 # We count this as a "potential" call
            if are_events_duplicates_llm(
                event1_dict=unique_event,
                event2_dict=current_event,
                source1=unique_event.get('source', 'N/A'),
                source2=current_event.get('source', 'N/A'),
                client=client,
                model=openai_model
            ):
                is_duplicate = True
                duplicate_reference_evt = unique_event
                break

        if is_duplicate:
            # Call Quality Check to pick the best one
            llm_quality_calls_made += 1
            preferred = choose_better_event_llm(
                event1_dict=duplicate_reference_evt,
                event2_dict=current_event,
                client=client,
                model=openai_model
            )
            
            if preferred == 2:
                # The NEW event is better. Replace the OLD one in our lists.
                try:
                    # 1. Replace in flat list (Order matters)
                    idx = unique_items_flat.index(duplicate_reference_evt)
                    unique_items_flat[idx] = current_event
                    
                    # 2. Replace in Buckets
                    # We must remove the old event reference from its bucket
                    bucket_key_old = duplicate_reference_evt['_dt_object'].strftime('%Y-%m')
                    if duplicate_reference_evt in unique_buckets[bucket_key_old]:
                        unique_buckets[bucket_key_old].remove(duplicate_reference_evt)
                    
                    # And add the new one to its correct bucket
                    unique_buckets[current_bucket_key].append(current_event)
                except ValueError:
                    pass 
            # If preferred == 1, we keep the old one and discard the current one.
        else:
            # Not a duplicate. Add to flat list and correct bucket.
            unique_items_flat.append(current_event)
            unique_buckets[current_bucket_key].append(current_event)

    # --- Cleanup ---
    # Remove the temporary _dt_object key before returning so it doesn't mess up DB writes
    for evt in unique_items_flat:
        evt.pop('_dt_object', None)

    print(f"\nStep 3: Deduplication finished.")
    print(f" - Comparisons actually performed: {comparisons_made}")
    print(f" - Valid input items: {len(validated_items)}")
    print(f" - Unique items final: {len(unique_items_flat)}")

    return unique_items_flat