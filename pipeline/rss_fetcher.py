import feedparser
import re
import html
from datetime import datetime, timezone
from dateutil import parser as dateparser

#News sources - a list of dictionaries
#Each dictionary has a name, url, and language
FEEDS= [
    {"name": "Daily Mirror - Breaking", "url": "https://www.dailymirror.lk/rss/breaking_news/108", "language": "en", "type": "local"},
    {"name": "NEWSWIRE", "url": "https://www.newswire.lk/feed/", "language": "en", "type": "local"},
    {"name": "Daily Mirror - Top Story", "url": "https://www.dailymirror.lk/rss/top_story/155", "language": "en", "type": "local"},
    {"name": "Ada Derana", "url": "https://sinhala.adaderana.lk/rsshotnews.php", "language": "si", "type": "local"},
    {"name": "Economy Next", "url": "https://economynext.com/feed/", "language": "en", "type": "local"},
    {"name": "The Island", "url": "https://island.lk/feed/", "language": "en", "type": "local"},
    {"name": "Divaina", "url": "https://www.divaina.lk/feed", "language": "si", "type": "local"},
    {"name": "Tamil Mirror", "url": "https://www.tamilmirror.lk/rss/news/175", "language": "ta", "type": "local"},
    {"name": "Thinakaran", "url": "https://www.thinakaran.lk/feed/", "language": "ta", "type": "local"},
    {"name": "Google News - Sri Lanka", "url": "https://news.google.com/rss/search?q=sri+lanka&hl=en-US&gl=US&ceid=US:en", "language": "en", "type": "international"},
    {"name": "BBC Sinhala - Sri Lanka", "url": "https://rss.app/feeds/29em0rXhFJ6ftzvY.xml", "language": "si", "type": "international"},
]

def clean_html(text):
    # First remove HTML tags, then decode HTML entites
    no_tags = re.sub(r'<[^>]+>', '', text).strip()
    return html.unescape(no_tags)

def is_recent(published_str, hours=36):
    # If we don't have a date, include the story to be safe
    if published_str == "Unknown date":
        return True
    try:
        # Parse whatever date format into a standard datetime
        pub_date = dateparser.parse(published_str)
        
        # Make sure both times are timezone-aware for comparison
        if pub_date.tzinfo is None:
            pub_date = pub_date.replace(tzinfo=timezone.utc)
        
        now = datetime.now(timezone.utc)
        diff = now - pub_date
        
        # Return True if story is within the last `hours` hours
        return diff.total_seconds() < (hours * 3600)
    except:
        # If date parsing fails for any reason, include the story
        return True

def fetch_all_feeds():
    all_stories = []

    # This tells websites we are a normal browser, not a robot
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    for feed_source in FEEDS:
        print(f"Fetching: {feed_source['name']}...")

        # feedparser does the heavy lifting; fetching and parsing the XML
        parsed = feedparser.parse(feed_source["url"], request_headers=headers)
        print(f" -> Got {len(parsed.entries)} entries")

        # parsed.entries is a list and each entry is one news story
        for entry in parsed.entries[:5]:  # [:5] means only first 5 stories per source
            story = {
                "source": feed_source["name"],
                "language": feed_source["language"],
                "type": feed_source["type"],
                "title": entry.get("title", "No title"),
                "link": entry.get("link", ""),
                "summary": clean_html(entry.get("summary", "No summary available")),
                "published": entry.get("published", "Unknown date"),
            }
            # Only add stories from the last 24 hours
            if is_recent(story["published"]):
                all_stories.append(story)

    return all_stories

def main():
    stories = fetch_all_feeds()

    # Split into local and international
    local_stories = [s for s in stories if s["type"] == "local"]
    international_stories = [s for s in stories if s["type"] == "international"]

    print(f"\n{'='*50}")
    print(f"Total: {len(stories)} stories ({len(local_stories)} local, {len(international_stories)} international)")
    print(f"{'='*50}\n")

    print("🇱🇰 LOCAL COVERAGE")
    print("-" * 40)
    for story in local_stories:
        lang_note = " [Sinhala]" if story["language"] == "si" else " [Tamil]" if story["language"] == "ta" else ""
        print(f"[{story['source']}{lang_note}] {story['title']}")
        print(f"  Published: {story['published']}")
        print(f"  Link: {story['link']}")
        print(f"  Summary: {story['summary'][:150]}...")
        print()

    print("🌍 INTERNATIONAL VIEW")
    print("-" * 40)
    for story in international_stories:
        print(f"[{story['source']}] {story['title']}")
        print(f"  Published: {story['published']}")
        print(f"  Link: {story['link']}")
        print(f"  Summary: {story['summary'][:150]}...")
        print()

if __name__ == "__main__":
    main()