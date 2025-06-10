# scraper.py
import requests
from bs4 import BeautifulSoup
import uuid
import re

# Moved this utility here as it's used directly in scrape_pokemon_go_news
def remove_lines_matching_words(text, words_to_remove):
    """Removes lines from a string that exactly match any word in a given list.
    Comparison is case-sensitive and ignores leading/trailing whitespace on each line.
    Only removes the line if the *entire* content (after stripping) matches a word.
    """
    words_set = set(words_to_remove)
    original_lines = text.splitlines()
    kept_lines = [
        line for line in original_lines if line.strip() not in words_set
    ]
    return "\n".join(kept_lines)

def scrape_pokemon_go_news():
    """Scrapes the official Pokemon Go news page for article content."""
    url = "https://pokemongolive.com/news/?hl=en"
    print(f"Scraping news list from: {url}")
    try:
        response = requests.get(url, timeout=15) # Added timeout
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching news list {url}: {e}")
        return []

    soup = BeautifulSoup(response.content, 'html.parser')
    articles_data = []
    articles = soup.find_all('a', class_='blogList__post')
    print(f"Found {len(articles)} potential articles on news page.")

    for article in articles:
        try:
            if not article.has_attr('href'):
                print("Warning: Found article tag without href. Skipping.")
                continue

            link = "https://pokemongolive.com" + article['href']
            print(f" - Processing article: {link}")

            article_response = requests.get(link, timeout=15) # Added timeout
            article_response.raise_for_status()
            article_soup = BeautifulSoup(article_response.content, 'html.parser')

            # --- Text Extraction and Cleaning ---
            text = article_soup.get_text()
            # Remove common footer/boilerplate text
            unwanted_phrase = 'Please be aware of your surroundings and follow guidelines from local health authorities'
            text = re.split(re.escape(unwanted_phrase), text, maxsplit=1)[0]
            # Normalize line breaks
            text = re.sub(r"(\r\n|\r|\n){2,}", "\n", text)
            # Remove specific lines (like nav items)
            words_to_remove = ['News', 'Seasons', 'EVENTS', 'LEADERBOARD', 'Store', 'Community Day Map', 'UPDATES']
            text = remove_lines_matching_words(text, words_to_remove)
            text = text.strip() # Remove leading/trailing whitespace from the whole text

            article_info = {
                'event_id': str(uuid.uuid4()), # Unique ID for this scrape instance
                'text': text,
                'link': link
                # Removed 'soup': article_soup - usually better not to pass complex objects
            }
            articles_data.append(article_info)

        except requests.exceptions.RequestException as e:
            print(f"  Error fetching article content {link}: {e}")
        except Exception as e:
            print(f"  Error processing article {link}: {e}")
            # Continue to the next article

    print(f"Successfully scraped data for {len(articles_data)} articles from pokemongolive.")
    return articles_data


def scrape_leek_duck():
    """Scrapes LeekDuck upcoming events page for event details."""
    url = "https://leekduck.com/events/"
    print(f"Scraping upcoming events from: {url}")
    try:
        response = requests.get(url, timeout=15) # Added timeout
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching events list {url}: {e}")
        return []

    soup = BeautifulSoup(response.content, 'html.parser')
    events_data = []

    upcoming_header = soup.find('h2', class_='events-list-header', string=re.compile(r'\s*Upcoming Events\s*'))

    if upcoming_header:
        articles = upcoming_header.find_all_next('a', class_='event-item-link')
        print(f"Found {len(articles)} potential upcoming events after header.")
    else:
        print("Warning: Could not find 'Upcoming Events' header. Falling back to all event links.")
        articles = soup.find_all('a', class_='event-item-link')
        print(f"Found {len(articles)} potential events via fallback.")

    for article in articles:
        try:
            if not article.has_attr('href'):
                print("Warning: Found event tag without href. Skipping.")
                continue

            link = "https://leekduck.com" + article['href']
            print(f" - Processing event: {link}")

            article_response = requests.get(link, timeout=15) # Added timeout
            article_response.raise_for_status()
            article_soup = BeautifulSoup(article_response.content, 'html.parser')

            # --- Extract specific fields ---
            date_box_tag = article_soup.find('div', {'id': 'event-time-date-box'})
            date_box = date_box_tag.get_text(strip=True) if date_box_tag else None

            tag_tag = article_soup.find('div', {'class': 'page-tags'})
            # Handle multiple tags if they exist, join them? Or take first? Let's join.
            tag = ', '.join(t.get_text(strip=True) for t in tag_tag.find_all('a')) if tag_tag else None

            # Clean the html of menu items
            menus = article_soup.find_all('header', {'class': 'main-header'})
            for sub in menus:
                for c in sub.find_all():
                    c.extract()

            text = article_soup.get_text()

            # Remove header/footer etc. based on known text patterns
            unwanted_phrase = 'Hey, I\'m LeekDuck. I create Pok'
            text = re.split(re.escape(unwanted_phrase), text, maxsplit=1)[0]
            # Normalize whitespace and line breaks more aggressively for LeekDuck
            text = re.sub(r"(\r\n|\r|\n)+", "\n", text) # Replace multiple newlines with one
            text = re.sub(r"[ \t]+", " ", text)       # Replace multiple spaces/tabs with one
            text = "\n".join([line.strip() for line in text.splitlines() if line.strip()]) # Remove empty lines and strip others

            event_info = {
                'event_id': str(uuid.uuid4()), # Unique ID for this scrape instance
                'date_box': date_box,
                'tag': tag,
                'text': text,
                'link': link
                # Removed 'soup': article_soup
            }
            events_data.append(event_info)

        except requests.exceptions.RequestException as e:
            print(f"  Error fetching event detail {link}: {e}")
        except Exception as e:
            print(f"  Error processing event {link}: {e}")
            # Continue to the next event

    print(f"Successfully scraped data for {len(events_data)} events from LeekDuck.")
    return events_data