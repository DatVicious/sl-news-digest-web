import os
import time
import json
from google import genai

# Locally you can keep GEMINI_API_KEY in a .env file; in GitHub Actions it
# comes from the repository secret of the same name.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

_client = None

def get_client():
    # Created on first use, so importing this file never needs the key
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client

def build_stories_text(stories):
    # Convert our list of story dictionaries into plain text that Gemini can read easily
    local_stories = [s for s in stories if s["type"] == "local"]
    international_stories = [s for s in stories if s["type"] == "international"]

    text = "[LOCAL STORIES]\n\n"
    for story in local_stories:
        lang_note = " (originally in Sinhala)" if story["language"] == "si" else "(originally in Tamil)" if story["language"] == "ta" else ""
        text += f"Source: {story['source']}{lang_note}\n"
        text += f"Title: {story['title']}\n"
        text += f"Summary: {story['summary']}\n"
        text += f"Link: {story['link']}\n\n"

    text += "[INTERNATIONAL STORIES]\n\n"
    for story in international_stories:
        text += f"Source: {story['source']}\n"
        text += f"Title: {story['title']}\n"
        text += f"Summary: {story['summary']}\n"
        text += f"Link: {story['link']}\n\n"

    return text

def build_digest(stories):
    stories_text = build_stories_text(stories)
    prompt = f"""You are a strict Sri Lankan news digest editor. Your job is to process raw news stories and output a clean, structured JSON digest.

    CONTEXT:
    - Source material: RSS feeds from Sri Lankan and international news outlets
    - Some stories are in Sinhala or Tamil and need translation
    - Multiple outlets often cover the same event

    STRICT RULES:
    1. Translate any Sinhala or Tamil content into English. Note the original language and source.
    2. Merge ALL stories covering the same event into ONE entry. If multiple outlets cover the same story, that is ONE entry citing all sources.
    3. Remove ALL stories not directly about Sri Lanka or involving Sri Lankan people, institutions, or interests.
    4. Maximum 6 local stories and 6 international stories. Pick the most important ones only.
    5. Prioritise stories in this order: disasters/emergencies, governance/politics, economy/tax/finance, public services/strikes, crime, sports.
    6. Each summary must be 2-3 sentences maximum. No exceptions.
    7. Each story must appear exactly once. No duplicates.
    8. For each story, add a "tags" array of 3-5 short lowercase keywords describing the topic. Use specific terms: e.g. ["fuel", "energy crisis", "government policy"] not vague ones like ["news", "sri lanka"].
    9. For BOTH local and international stories, write a "why_it_matters" field: one sentence explaining the direct practical impact on Sri Lankan residents or diaspora regarding this international event.

    OUTPUT RULES:
    - Output ONLY raw valid JSON. No markdown, no backticks, no explanation, no preamble.
    - Every field listed below must be present on every story. Never omit a field.
    - Links must be exact URLs from the source data. Never fabricate a URL.
    - Begin your response with the opening curly brace.

    {{
    "top_stories": [
        {{"headline": "...", "source": "...", "summary": "..."}}
    ],
    "local": [
        {{"headline": "...", "source": "...", "summary": "...", "link": "...", "language": "en", "tags": ["tag1", "tag2"], "why_it_matters": "..."}}
    ],
    "international": [
        {{"headline": "...", "source": "...", "summary": "...", "link": "...", "tags": ["tag1", "tag2"], "why_it_matters": "..."}}
    ]
    }}

    FIELD RULES:
    - top_stories: exactly 3 entries, no links needed, no tags needed
    - local: maximum 6 entries
    - international: maximum 6 entries
    - language field (local stories only): "en" for English-origin, "si" for Sinhala-origin, "ta" for Tamil-origin

    --- TODAY'S STORIES ---
    {stories_text}"""

    # Retry up to 3 times if Gemini is temporarily unavailable
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = get_client().models.generate_content(
                model="gemini-2.5-flash-lite",
                contents=prompt,
                config={"max_output_tokens": 4000}
            )
            break  # success — exit the retry loop
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"Gemini error on attempt {attempt + 1}: {e}. Retrying in 30 seconds...")
                time.sleep(30)
            else:
                print(f"Gemini failed after {max_retries} attempts: {e}")
                raise  # give up and surface the error

    # Clean response and parse JSON
    raw = response.text.strip()
    # Remove markdown code fences if Gemini adds them anyway
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    data = json.loads(raw)
    return data

def format_for_telegram(data):
    # Section 1 — Top Stories
    section1 = "📍 <b>TOP STORIES</b>\n\n"
    for story in data["top_stories"]:
        section1 += f"- <b>{story['headline']}</b> ({story['source']}) — {story['summary']}\n"

    # Section 2 — Local Coverage
    section2 = "🇱🇰 <b>LOCAL COVERAGE</b>\n\n"
    for story in data["local"]:
        lang_note = ""
        if story.get("language") == "si":
            lang_note = " <i>(Originally in Sinhala)</i>"
        elif story.get("language") == "ta":
            lang_note = " <i>(Originally in Tamil)</i>"
        section2 += f"📌 <b>{story['headline']}</b>\n"
        section2 += f"🗂 <i>{story['source']}</i>{lang_note}\n"
        section2 += f"📝 {story['summary']}\n"
        section2 += f"🔗 <a href='{story['link']}'>Read more</a>\n\n"

    # Section 3 — International View
    section3 = "🌍 <b>INTERNATIONAL VIEW</b>\n\n"
    for story in data["international"]:
        section3 += f"📌 <b>{story['headline']}</b>\n"
        section3 += f"🗂 <i>{story['source']}</i>\n"
        section3 += f"📝 {story['summary']}\n"
        section3 += f"🔗 <a href='{story['link']}'>Read more</a>\n\n"

    return [section1.strip(), section2.strip(), section3.strip()]


if __name__ == "__main__":
    from rss_fetcher import fetch_all_feeds

    print("Fetching stories...")
    stories = fetch_all_feeds()
    print(f"Got {len(stories)} stories. Sending to Gemini...\n")

    data = build_digest(stories)
    print(json.dumps(data, indent=2, ensure_ascii=False))