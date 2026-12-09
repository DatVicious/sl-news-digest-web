"""
Lanka Lens — one digest run.

Replaces the always-on Railway bot + Supabase database with a job that
GitHub Actions runs twice a day (see .github/workflows/digest.yml):

  1. Fetch the RSS feeds                 (rss_fetcher.py, unchanged)
  2. Ask Gemini for a structured digest   (digest_builder.py, unchanged prompt)
  3. Save it as JSON files in /data       (replaces the Supabase "digests" table)
  4. Post it to a Telegram channel        (optional; replaces per-user subscribers)

The website is static and reads the JSON files directly, so no server is needed.

Run locally:  cd pipeline && python run_digest.py
"""

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from digest_builder import build_digest, format_for_telegram
from rss_fetcher import fetch_all_feeds

SLT = timezone(timedelta(hours=5, minutes=30))  # Sri Lanka time
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SITE_URL = "https://datvicious.github.io/sl-news-digest-web/"


def edition_for(now_slt):
    # The 7 AM run is the morning edition, the 6 PM run the evening edition
    return "morning" if now_slt.hour < 12 else "evening"


def save_digest(data, date_str, edition, generated_at):
    """Writes the digest and keeps the archive index up to date."""
    digests_dir = DATA_DIR / "digests"
    digests_dir.mkdir(parents=True, exist_ok=True)

    record = {
        "date": date_str,
        "edition": edition,
        "generated_at": generated_at,
        "content": data,
    }

    # One file per edition, e.g. data/digests/2026-12-09-morning.json
    (digests_dir / f"{date_str}-{edition}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # The homepage always loads this one
    (DATA_DIR / "latest.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # archive.json: list of {date, edition}, newest first (same shape the old /archive API returned)
    archive_path = DATA_DIR / "archive.json"
    archive = json.loads(archive_path.read_text(encoding="utf-8")) if archive_path.exists() else []
    archive = [e for e in archive if not (e["date"] == date_str and e["edition"] == edition)]
    archive.append({"date": date_str, "edition": edition})
    archive.sort(key=lambda e: (e["date"], e["edition"] == "evening"), reverse=True)
    archive_path.write_text(json.dumps(archive, indent=2), encoding="utf-8")


def post_to_telegram(data):
    """Posts the digest to a Telegram channel if both secrets are set."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")  # e.g. @lankalens_digest or -100123...
    if not token or not chat_id:
        print("Telegram secrets not set, skipping Telegram.")
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    sections = format_for_telegram(data)
    sections.append(f"🌐 <a href='{SITE_URL}'>Read the full digest online</a>")

    for section in sections:
        section = section.strip()
        if not section:
            continue
        r = requests.post(url, json={
            "chat_id": chat_id,
            "text": section[:4096],
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }, timeout=30)
        if not r.ok:
            # Same fallback as the old bot: if the HTML breaks, send plain text
            print(f"HTML send failed ({r.status_code}), retrying as plain text")
            requests.post(url, json={"chat_id": chat_id, "text": section[:4096]}, timeout=30)


def main():
    now_slt = datetime.now(SLT)
    date_str = now_slt.date().isoformat()
    edition = os.getenv("EDITION") or edition_for(now_slt)

    print(f"Lanka Lens — {date_str} {edition} edition")
    stories = fetch_all_feeds()
    print(f"Fetched {len(stories)} recent stories")
    if not stories:
        print("No stories fetched; keeping the previous digest.")
        sys.exit(1)

    data = build_digest(stories)
    save_digest(data, date_str, edition, datetime.now(timezone.utc).isoformat())
    print(f"Saved data/digests/{date_str}-{edition}.json")

    post_to_telegram(data)


if __name__ == "__main__":
    main()
