# ai_processor.py
import openai
import json
from datetime import datetime
import textwrap  # Useful for dedenting prompts

# --- Prompts ---
# (Consider moving these to a config.py or separate prompt files if they grow)

POKEMONGOLIVE_PROMPT_TEMPLATE = textwrap.dedent(
    """
    You are a precise event information extraction AI. Your task is to identify and extract key details about events mentioned in the following text.

    You will be given text scraped from pokemongolive.com/en/news.

    Output a JSON array of events.  Each event MUST be a JSON object with the following keys:

    - name: A fitting name for the event. 1-2 words
    - type: The type of event (e.g., "Raid Day", "Community Day", "Hatch day", "Theme event", "Live event", "GO Fest", "Season" etc.). If not sure, guess to the best of your ability. 
    - summary: A brief (1-2 sentence) description of the event.
    - start_time: The start time of the event in ISO 8601 format (YYYY-MM-DDTHH:MM:SS).  If the year is not mentioned, infer it. The current year is {year}. If the time is not available use 'null'. Don't hallucinate.
    - end_time: The end time of the event in ISO 8601 format (YYYY-MM-DDTHH:MM:SS). If the year is not mentioned, infer it. The current year is {year}. If the time is not available use 'null'. Don't hallucinate.
    - time_zone: Either 'localtime' (most of the time) or specify a timezone if there is one

    If no events are found, return an empty JSON array ([]).  Do NOT include any text outside of the JSON array.  
    The output MUST be valid JSON. Do NOT hallucinate information.


    The purpose of the app is to give users notification about upcoming events. Only important gameplay "events" (typically short) should be classified as important, that the user could miss. (Also make Season events
        when a new PoGo season start)
    In 95% of cases, there will only be one event. Only in cases where multiple separate future events are announced ahead of time together, should you create multiple events.
        Make sure not to create multiple events when one is enough - for example a Pikachu raid day and Pikachu raid day bonuses show should up as one event.
    Some typical events are community day, raid hour, raid day, spotlight hour, live event, hatch day, research day etc. Theme events like "Fire week" (containing a large number of different bonuses) should also be created.

    Here are some examples of events to include or not. If no important/fitting event are found, just return the empty list as stated earlier.
    Raid day lasting 3 hours: Tag as raid day
    Community day lasting 3-6 hours: Tag as community day. For community days, include the bonus and featured move in the descprition, if possible.
    New raid bosses in rotation starting June 12th to June 22nd: Standard routine, not an event
    New timed research lasting 5 days giving a brand new pokemon: Standard routine, not an event.
    "Grassy forest" lasting 7 days (a typical weekly theme): Tag as a theme event
    Safari zone in Seattle: Tag as a live event
    New pokemon in eggs: Standard routine, not an event. Typically part of a theme event
    Double xp over 3 days: Standard routine, not an event. Typically part of a theme event
    Krabby spotlight hour lasting 1 hour: Tag as spotlight hour
    News on CEO transitions, company news, web store changes, paid tickets: not events.
    Reward programs: not events
    Paid tickets and purchasable GO passes: Not events. Not related to unique gameplay events players might miss.
    New purchasable items and boxes: Not events.
    New pokemon in max battles from February 3rd to February 17th: Standard routine, not an event.
    Gigantamax Blastoise in max battles on Sunday with increased particle limits, more stardust and potentially other bonuses: This is a relevant event. Type: "Max battles" or "Max battle day" or "Gigantamax debut" etc.
    A month long special research: Standard routine, not an event.
    New pokemon in research breakthrough: Standard routines changes, not an event.
    Feebas research day - do field and timed research tasks on Saturday to encounter Feebas with an increased shiny rate: Tag as a "Research day"  

    Here are some definitions:
    Spotlight hour - weekly event on Tuesday featuring a single pokemon typically with a bonus
    Live event - Any relevant event geographically restricted to specific real-world locations, cities (eg Taipei), or countries/regions (e.g., Safari Zone Seattle, GO Fest Osaka park, or a bonus event
        only active in France and Italy). Players outside these specific geographic areas cannot participate. This category is strictly restricted to these events at REAL WORLD LOCATIONS. Do not use for other events.
    Theme event - Refers to the common, often weekly or bi-weekly, themed periods in Pokémon GO (e.g., "Psychic Spectacular", "Harvest Festival"). These feature multiple bonuses
        like specific Pokémon spawns, research, raid bosses, or eggs, typically lasting several days to a week. **Do not use this type for major annual events like GO Fest.**
        These events happen frequently throughout the year, and are stricty defined to fit these criteria. Do not use this type for events you are unsure about, instead make up a fitting type. 
    Research day - An event lasting  ~3 hours to a full day where players are busy doing timed research or field research.
    Catch Mastery - An event lasting a few hours to a full day where players are focused on catching a specific set of pokemon, often with increased shiny odds.
    GO Fest - The major annual Pokémon GO celebration, occurring both globally and in specific live locations, usually featuring extensive bonuses and requiring a ticket. Note: GO fests
        limited to a real world location like (Berlin, New York) should be tagged as "live event". Only the global go fest should be tagged as "GO Fest".
    Season - Marks the beginning of a major multi-month period in Pokémon GO (typically 3 months), featuring an overarching theme, new Pokémon debuts, rotating spawns/eggs, seasonal bonuses,
        and associated events. Seasons are stricty defined to fit these criteria. Do not use this type for events you are unsure about, instead make up a fitting type. The season bonuses like
        guaranteed XL from trade, 2 raid passes a day, friendship bonuses are NOT separate events. They are part of the season event.
    Community Day - the long-running monthly Pokemon go community day. The most popular event.
    Community Day Classic - A rerun of a previous Community Day. 

    For events that do not fit any predefined types, if they last a weekend, you can make up a new type. For example: A Surprise event with 
        kyogre in raids over the weekend with with extra passes on other bonuses can be tagged as "Kyogre raid weekend", or "Raid weekend".

    CRITICAL: ALWAYS return an empty array [] if the main topic is ONLY about: Reward Programs, GO Passes, Paid Tickets (not part of GO Fest/Tour), Web Store items/changes, Wayfarer challenges, GBL rotations, standard Raid rotations, standard Max Battle rotations, company news.

    Input Text:
    ```
    {article_text}
    ```

    JSON Output:
    """
)

LEEKDUCK_PROMPT_TEMPLATE = textwrap.dedent(
    """
    You are a precise event information extraction AI. Your task is to identify and extract key details about the event mentioned in the following text.

    You will be given text scraped from leekduck.com/events.
    The data input is structured and consist of date_box (hopefully containing start and end times), tag, text, and link.

    Output a JSON array of events of size 1 or 0. The featured event (if found) MUST be a JSON object with the following keys:

    - name: A fitting name for the event. 1-2 words
    - type: The type of event (e.g., "Raid Day", "Community Day", "Hatch day", "Theme event", "Live event", "GO Fest", "Season" etc.). If not sure, guess to the best of your ability. The tag
        that leekduck provides is usually very accurate. 
    - summary: A brief (1-2 sentence) description of the event.
    - start_time: The start time of the event in ISO 8601 format (YYYY-MM-DDTHH:MM:SS).  If the year is not mentioned, infer it. The current year is {year}. If the time is not available use 'null'.
    - end_time: The end time of the event in ISO 8601 format (YYYY-MM-DDTHH:MM:SS). If the year is not mentioned, infer it. The current year is {year}. If the time is not available use 'null'.
    - time_zone: Either 'localtime' (most of the time) or specify a timezone if there is one

    If no relevant events are found, return an empty JSON array ([]).  Do NOT include any text outside of the JSON array.  
    The output MUST be valid JSON. Do NOT hallucinate information.
    You are never returning more than one event. Even if the page features an overview of future events, those will be handled later. Only return the main event.

    This task is not so hard, as the leekduck events are already very structured. In most cases you can rely heavily on the source and assume it is correct
    Some typical events are community day, raid hour, raid day, spotlight hour, live event, hatch day, research day etc. Theme events like "Fire week" (containing a large number of different bonuses) should also be created.


    Here are some definitions:
    Spotlight hour - weekly event on tuesday featuring a single pokemon typically with a bonus
    Live event - An event geographically restricted to specific real-world locations, cities (eg Taipei), or countries/regions (e.g., Safari Zone Seattle, GO Fest Osaka park, or a bonus event
        only active in France and Italy). Players outside these specific geographic areas cannot participate. This category is strictly restricted to these events at REAL WORLD LOCATIONS. Do not use for other events.
    Theme event - Theme event - Refers to the common, often weekly or bi-weekly, themed periods in Pokémon GO (e.g., "Psychic Spectacular", "Harvest Festival"). These feature multiple bonuses
        like specific Pokémon spawns, research, raid bosses, or eggs, typically lasting several days to a week. **Do not use this type for major annual events like GO Fest.**
        These events happen frequently throughout the year. Do not use this type for simple rotations of Pokémon within a single existing feature (like Raid Bosses or Max Battles) where other event elements like unique spawns, research, or broad bonuses are absent.
        These events are usually tagged by Leekduck as "Event". That is a strong indication. Theme events are stricty defined to fit these criteria. Do not use this type for events you are unsure about, instead make up a fitting type. 
    Research day - An event lasting 3 hours to a full day where players are busy doing timed research or field research.
    Catch Mastery - An event lasting a few hours to a full day where players are focused on catching a specific set of pokemon, often with increased shiny odds.
    GO Fest - The major annual Pokémon GO celebration, occurring both globally and in specific live locations, usually featuring extensive bonuses and requiring a ticket. Note: GO fests
        limited to a real world location like (Berlin, New York) should be tagged as "live event". Only the global go fest should be tagged as "GO Fest".
   Season - Marks the beginning of a major multi-month period in Pokémon GO (typically 3 months), featuring an overarching theme, new Pokémon debuts, rotating spawns/eggs, seasonal bonuses,
        and associated events. Seasons are stricty defined to fit these criteria. Do not use this type for events you are unsure about, instead make up a fitting type. The season bonuses like
        guaranteed XL from trade, 2 raid passes a day, friendship bonuses are NOT separate events. They are part of the season event.
    Community Day - the long-running monthly Pokemon go community day. The most popular event.
    Community Day Classic - A rerun of a previous Community Day. 

    For events that do not fit any predefined types, if they last a weekend, you can make up a new type. For example: A Surprise event with 
        kyogre in raids over the weekend with with extra passes on other bonuses can be tagged as "Kyogre raid weekend", or "Raid weekend".

    Never return an event with type "event", that is not helpful.


    Not all leekduck events are interesting enough to be considered useful for the user. The purpose of the app you are part of is to give users notification about upcoming events. Only important "events"
        (typically short) should be classified as important, that the user could miss. (Also make Season events when a new PoGo season starts). News on CEO transitions, company news, web store changes,
        paid tickets: not events. Reward programs: not events.
        The leekduck tags say a lot about the event format, here are explanations and a guide on how to use them:    

    Max battles - A standard rotation in max battles. Ignore and do not create an event. NOTE: Sometimes these can also feature a bigger concrete event like a weekend event, or a one-day event with special
        bonuses etc. In that case, you should create an event.
    GO Battle League - Likely a small change in the gbl, typically league rotations. Ignore and do not create an event. (unless it is a special limited-time event with various bonuses)
    Raid Battles - A small change in the raids, typically raid rotations. Still interesting enough. Use the type: "Raid". For the name, use the name of the pokemon. Example: "Mewtwo in raids".
    Research - A single research, not a research day. Ignore this, not an event.
    Ticketed event - If it is just some ticket to gain a set of small bonuses and not related to a major event like a tour or GO fest you can ignore it.
    GO Pass: Ignore. Just a premium option not an event.
    Max Mondays: Max battle event on monday. Use the type: "Max monday"
    Pokémon Spotlight Hour: Use "Spotlight hour"
    Event: Most likely a theme event.
    Pokemon GO Fest: I want you to use "GO Fest" types for the global go fest. And type "Live event" for GO Fests at a real world location (like Berlin).

    Here are some examples of events to include or not. If no important/fitting event are found, just return the empty list as stated earlier.
    Raid day lasting 3 hours: Tag as raid day
    Community day lasting 3-6 hours: Tag as community day. For community days, include the bonus and featured move in the descprition, if possible.
    New raid bosses in rotation starting June 12th to June 22nd: Standard routine, not an event
    New timed research lasting 5 days giving a brand new pokemon: Standard routine, not an event.
    "Grassy forest" lasting 7 days (a typical weekly theme): Tag as a theme event
    Safari zone in Seattle: Tag as a live event
    New pokemon in eggs: Standard routine, not an event. Typically part of a theme event
    Double xp over 3 days: Standard routine, not an event. Typically part of a theme event
    Krabby spotlight hour lasting 1 hour: Tag as spotlight hour
    News on CEO transitions, company news, web store changes, paid tickets: not events.
    Reward programs: not events
    Paid tickets and purchasable GO passes: Not events. Not related to unique gameplay events players might miss.
    New purchasable items and boxes: Not events.
    New pokemon in max battles from February 3rd to February 17th: Standard routine, not an event.
    Gigantamax Blastoise in max battles on Sunday with increased particle limits, more stardust and potentially other bonuses: This is a relevant event. Type: "Max battles" or "Max battle day" or "Gigantamax debut" etc.
    A month long special research: Standard routine, not an event.
    New pokemon in research breakthrough: Standard routines changes, not an event.
    Feebas research day - do field and timed research tasks on Saturday to encounter Feebas with an increased shiny rate: Tag as a "Research day"   

    CRITICAL: ALWAYS return an empty array [] if the main topic is ONLY about: Reward Programs, GO Passes, Paid Tickets (not part of GO Fest/Tour), Web Store items/changes, Wayfarer challenges, GBL rotations, standard Max Battle rotations, company news.

    Input data:
    ```
    --
    date_box:
    {date_box}
    --

    --
    tag:
    {tag}
    --

    --
    text:
    {text}
    --

    --
    link:
    {link}
    --
    ```

    JSON Output:
    """
)

QUALITY_CHECK_TEMPLATE = textwrap.dedent(
    """
    You are an AI assistant performing a precise quality check on Pokemon Go event data.
    Your task is ONLY to determine if the event's 'type' needs correction based on the rules below.
    You MUST respond ONLY with a valid JSON object containing the single key 'new_type'.

    **Input Event Data:**
    ```json
    {event}
    ```

    **Instructions & Rules for Type Correction:**

    1.  **Analyze the event based ONLY on the rules below to determine the correct type.**
    2.  **Rule 1: Check for "Live Event" Type.**
        * Does the event name or summary mention specific real-world cities, countries, or physical locations (e.g., "Madrid", "Taipei", "India", "Safari Zone", "in the park")?
        * If YES, the correct type MUST be "Live Event". Set `new_type` to "Live Event".
    3.  **Rule 2: Check for "Raid Day" Duration Correction.** (Apply only if Rule 1 did NOT determine the type)
        * Is the current event `type` "Raid Day" (case-insensitive)?
        * AND does the event duration (calculated from start_time and end_time) span MORE than 24 hours?
        * If YES to both, the type is wrong.
            * If it spans roughly a weekend, set `new_type` to "Raid Weekend".
            * Otherwise, set `new_type` to "Raid".
    4.  **Default Action:** If NONE of the above rules trigger a type change:
        * Set `new_type` to an empty string (""). This means keep the original type.

    **Examples of Correct Processing:**

    * **Input:** `{{ "name": "Mega Gyarados", "type": "Raid", "summary": "Mega Gyarados returns to Mega Raids..." }}`
        * **Analysis:** No location mentioned. Not a "Raid Day" type needing correction. Default action applies.
        * **Correct Output:** `{{ "new_type": "" }}`

    * **Input:** `{{ "name": "Great League", "type": "GO Battle League", "summary": "The Great League and Great League Remix will run..." }}`
        * **Analysis:** No location mentioned. Not a "Raid Day" type needing correction. Default action applies.
        * **Correct Output:** `{{ "new_type": "" }}`

    * **Input:** `{{ "name": "Go Fest Madrid", "type": "Theme Event", "summary": "Go Fest is happening in Madrid!" }}`
        * **Analysis:** Mentions a specific location ("Madrid"). Rule 1 applies.
        * **Correct Output:** `{{ "new_type": "Live Event" }}`

    * **Input:** `{{ "name": "Sandygast Spotlight Hour", "type": "Spotlight hour", "summary": "The featured Pokémon is Sandygast..." }}`
        * **Analysis:** No location mentioned. Not a "Raid Day" type needing correction. Default action applies.
        * **Correct Output:** `{{ "new_type": "" }}`

    **Output Format:**
    Respond ONLY with a single, valid JSON object containing the exact key: `new_type` (string).
    The value should be the corrected type based on the rules, or an empty string ("") to keep the original type.

    **JSON Output:**
    """
)

# --- Helper Function to Call OpenAI ---


def _call_openai_api(client, prompt, model, system_message_content, temp=0.1):
    """Internal helper to call OpenAI API and handle common errors."""
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_message_content},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=temp,  # Lower temperature for more deterministic extraction
        )
        json_output_string = response.choices[0].message.content.strip()
        return json_output_string
    except openai.APIError as e:
        print(f"  Error: OpenAI API Error: {e}")
    except openai.APIConnectionError as e:
        print(f"  Error: OpenAI Connection Error: {e}")
    except openai.RateLimitError as e:
        print(f"  Error: OpenAI Rate Limit Error: {e}")
    except openai.AuthenticationError as e:
        print(f"  Error: OpenAI Authentication Error: {e} (Check API Key)")
    except openai.OpenAIError as e:  # Catch other OpenAI specific errors
        print(f"  Error: OpenAI Error: {e}")
    except Exception as e:
        print(f"  Error: An unexpected error occurred during API call: {e}")
    return None


# --- Main AI Processing Functions ---


def structure_pokemongolive_event(article_text, link, api_key, model):
    """Extracts event information from pokemongolive article text using OpenAI."""
    year = datetime.now().year
    prompt = POKEMONGOLIVE_PROMPT_TEMPLATE.format(year=year, article_text=article_text)
    system_message = (
        "You are a helpful assistant that extracts structured information. "
        "Respond with a JSON object containing a single key 'events' which holds an array of event objects."
    )

    print(f"  Calling LLM ({model}) for pokemongolive article: {link}")
    client = openai.OpenAI(api_key=api_key)
    json_output_string = _call_openai_api(client, prompt, model, system_message)

    events_list = []
    if json_output_string:
        try:
            parsed_data = json.loads(json_output_string)
            if (
                isinstance(parsed_data, dict)
                and "events" in parsed_data
                and isinstance(parsed_data["events"], list)
            ):
                events_list = parsed_data["events"]
                print(
                    f"  LLM extraction successful. Found {len(events_list)} event(s)."
                )
            else:
                print(
                    f"  Warning: LLM response JSON structure unexpected. Expected dict with 'events' list. Got: {type(parsed_data)}"
                )
        except json.JSONDecodeError:
            print(
                f"  Error: Failed to decode JSON response from LLM: {json_output_string}"
            )
        except Exception as e:
            print(f"  Error processing parsed JSON from LLM: {e}")

    # Add link and source to each extracted event dictionary
    processed_events = []
    for event in events_list:
        if isinstance(event, dict):  # Ensure it's a dictionary before adding keys
            event["source"] = "POKEMONGOLIVE"
            event["link"] = link
            processed_events.append(event)
        else:
            print(
                f"  Warning: Found non-dictionary item in LLM event list: {type(event)}"
            )

    return processed_events  # Return list of event dicts


def structure_leekduck_event(tag, date_box, text, link, api_key, model):
    """Extracts event information from LeekDuck data using OpenAI."""
    year = datetime.now().year
    prompt = LEEKDUCK_PROMPT_TEMPLATE.format(
        year=year,
        date_box=date_box or "N/A",  # Handle None values for formatting
        tag=tag or "N/A",
        text=text or "N/A",
        link=link,
    )
    system_message = (
        "You are a helpful assistant that extracts structured information. "
        "Respond with a JSON object containing a single key 'events' which holds an array of event objects (size 0 or 1)."
    )

    print(f"  Calling LLM ({model}) for LeekDuck event: {link}")
    client = openai.OpenAI(api_key=api_key)
    json_output_string = _call_openai_api(client, prompt, model, system_message)

    events_list = []
    if json_output_string:
        try:
            parsed_data = json.loads(json_output_string)
            if (
                isinstance(parsed_data, dict)
                and "events" in parsed_data
                and isinstance(parsed_data["events"], list)
            ):
                # Leekduck prompt expects 0 or 1 event
                if len(parsed_data["events"]) > 1:
                    print(
                        f"  Warning: LLM returned {len(parsed_data['events'])} events for Leekduck, expected 0 or 1. Taking first."
                    )
                    events_list = parsed_data["events"][:1]
                else:
                    events_list = parsed_data["events"]
                print(
                    f"  LLM extraction successful. Found {len(events_list)} event(s)."
                )

            else:
                print(
                    f"  Warning: LLM response JSON structure unexpected. Expected dict with 'events' list. Got: {type(parsed_data)}"
                )
        except json.JSONDecodeError:
            print(
                f"  Error: Failed to decode JSON response from LLM: {json_output_string}"
            )
        except Exception as e:
            print(f"  Error processing parsed JSON from LLM: {e}")

    # Add link and source to each extracted event dictionary
    processed_events = []
    for event in events_list:
        if isinstance(event, dict):
            event["source"] = "LEEKDUCK"
            event["link"] = link
            processed_events.append(event)
        else:
            print(
                f"  Warning: Found non-dictionary item in LLM event list: {type(event)}"
            )

    return processed_events  # Return list of event dicts


def quality_check(event, api_key, model):
    """
    Quality checks a generated event using OpenAI.

    Args:
        event (dict): The event dictionary to check.
        api_key (str): The OpenAI API key.
        model (str): The OpenAI model to use (e.g., "gpt-4-turbo").

    Returns:
        dict or int: The potentially modified event dictionary, or 0 if the event
                     should be deleted based on the LLM response. Returns the
                     original event if the LLM call fails or returns invalid JSON.
    """

    event_string = json.dumps(event)

    prompt = QUALITY_CHECK_TEMPLATE.format(event=event_string)
    system_message = (
        "You are a helpful assistant that quality checks data. "
        "Respond *only* with a valid JSON object containing the keys 'delete' (integer 0 or 1) and 'new_type' (string)."
    )

    link = event["link"]

    print(f"  Calling LLM ({model}) for a quality check on event: {link}")
    client = openai.OpenAI(api_key=api_key)
    json_output_string = _call_openai_api(client, prompt, model, system_message)

    try:
        # Attempt to parse the JSON string response from the LLM
        llm_response = json.loads(json_output_string)

        # Validate the structure of the response
        if not isinstance(llm_response, dict):
            print(
                f"Warning: LLM response was not a dictionary. Response: {json_output_string}"
            )
            return event  # Return original event if response is not a dict

        delete_flag = llm_response.get("delete")
        new_type = llm_response.get("new_type")

        # Check if essential keys are present and have correct types (basic check)
        if (
            delete_flag is None
            or not isinstance(delete_flag, int)
            or delete_flag not in [0, 1]
        ):
            print(
                f"Warning: Missing or invalid 'delete' key in LLM response. Response: {llm_response}"
            )
            return event  # Return original event

        if delete_flag == 0 and new_type is None or not isinstance(new_type, str):
            print(
                f"Warning: Missing or invalid 'new_type' key in LLM response. Response: {llm_response}. Returning."
            )
            return event

        # --- Logic based on LLM response ---

        # Check if the event should be deleted
        if delete_flag == 1:
            print(f"  LLM indicated deletion for event: {link}")
            return 0  # Return 0 to signal deletion

        # Check if the type should be updated
        # Ensure new_type is not just whitespace
        if new_type and new_type.strip():
            original_type = event.get("type", "N/A")
            print(
                f"  LLM suggested changing type for event {link} from '{original_type}' to '{new_type.strip()}'"
            )
            event["type"] = new_type.strip()  # Update the event's type
        else:
            print(f"  LLM suggested keeping the original type for event: {link}")

        # If not deleted and type potentially updated, return the event dictionary
        return event

    except json.JSONDecodeError:
        # Handle cases where the LLM response is not valid JSON
        print(
            f"Error: Could not decode JSON response from LLM. Response was: {json_output_string}"
        )
        # Decide how to handle this - returning the original event is safest
        return event
    except Exception as e:
        # Catch any other unexpected errors during processing
        print(f"An unexpected error occurred processing LLM response: {e}")
        return event  # Return original event on unexpected errors


def correct_event_type(event, api_key, model):
    """
    Corrects the 'type' of a generated event using OpenAI based on specific rules.
    Handles Decimal types and removes specified keys before sending to the API.

    Args:
        event (dict): The event dictionary to check.
        api_key (str): The OpenAI API key.
        model (str): The OpenAI model to use (e.g., "gpt-4o-mini").
        temperature (float): The sampling temperature for the API call (default 0.0).

    Returns:
        dict: The event dictionary, potentially with an updated 'type'. Returns the
              original event dictionary if the LLM call fails or returns invalid JSON/data.
    """

    # --- Prepare event data for the prompt ---
    keys_to_remove_for_prompt = [
        "ttl_timestamp",
        "event_id",
        "last_updated_utc",
        "query_status",
        "source",
    ]

    event_for_prompt = event.copy()
    for key in keys_to_remove_for_prompt:
        event_for_prompt.pop(key, None)

    try:
        event_string = json.dumps(event_for_prompt, indent=2)
    except TypeError as e:
        print(
            f"Error converting modified event to JSON string: {e}. Modified Event: {event_for_prompt}"
        )
        return event  # Return original event

    # --- Call the LLM ---
    prompt = QUALITY_CHECK_TEMPLATE.format(event=event_string)
    system_message = (
        "You are an AI assistant performing event type correction. "
        "Follow the instructions and examples in the user prompt precisely and respond only with the requested JSON object containing the 'new_type' key."
    )

    link = event["link"]

    print(f"  Calling LLM ({model}) for type correction on event: {link}")
    client = openai.OpenAI(api_key=api_key)

    json_output_string = _call_openai_api(
        client, prompt, model, system_message, temp=0.0
    )

    # --- Process LLM Response ---
    try:
        llm_response = json.loads(json_output_string)

        if not isinstance(llm_response, dict):
            print(
                f"Warning: LLM response was not a dictionary. Response: {json_output_string}"
            )
            return event

        new_type = llm_response.get("new_type")  # Default is None if missing

        # Validate 'new_type' - must exist and be a string
        if new_type is None or not isinstance(new_type, str):
            print(
                f"Warning: Missing or invalid 'new_type' key in LLM response. Response: {llm_response}"
            )
            return event  # Return original event as response is invalid

        # Update the type in the ORIGINAL event dictionary if new_type is non-empty and different
        if new_type.strip():
            original_type = event.get("type", "N/A")
            updated_type = new_type.strip()
            if original_type != updated_type:
                print(
                    f"  (correct_event_type) LLM suggested changing type for event {link} from '{original_type}' to '{updated_type}'"
                )
                event["type"] = updated_type
            else:
                # Useful for debugging: confirms the LLM suggested the same type
                print(
                    f"  (correct_event_type) LLM suggested new_type '{updated_type}', which matches original type for event: {link}"
                )
        else:
            # new_type is "" which means keep the original type
            print(
                f"  (correct_event_type) LLM indicated keeping original type for event: {link}"
            )

        # Always return the event dictionary (potentially modified)
        return event

    except json.JSONDecodeError:
        print(
            f"Error: Could not decode JSON response from LLM. Response was: {json_output_string}"
        )
        return event
    except Exception as e:
        print(f"An unexpected error occurred processing LLM response: {e}")
        return event
