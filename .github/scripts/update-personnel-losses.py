#!/usr/bin/env python3
"""Fetch the personnel estimate from the Ukrainian Ministry of Defence daily page."""
import argparse
import calendar
import html
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_URL = "https://mod.gov.ua/en/news/total-russian-combat-losses-in-ukraine-as-of-"
SOURCE_NAME = "Міністерство оборони України (дані Генерального штабу ЗСУ)"

class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

def fetch(url: str) -> str:
    request = Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; LEMBERG-INFO/1.0)",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    })
    with urlopen(request, timeout=35) as response:
        return response.read().decode("utf-8", errors="replace")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    today = datetime.now(timezone.utc).date()
    page_text = None
    article_date = None
    article_url = None
    last_error = None

    # Try today's page first; allow a short publication delay.
    for offset in range(3):
        candidate = today - timedelta(days=offset)
        month = calendar.month_name[candidate.month].lower()
        url = BASE_URL + f"{month}-{candidate.day}-{candidate.year}"
        try:
            raw_html = fetch(url)
            extractor = TextExtractor()
            extractor.feed(raw_html)
            text = re.sub(r"\s+", " ", html.unescape(" ".join(extractor.parts))).strip()
            if "Total russian combat losses in Ukraine" not in text:
                continue

            match = re.search(
                r"Personnel\s*:\s*approximately\s*([0-9][0-9\s,]*)\s*\(\+\s*([0-9][0-9\s,]*)\)\s*persons",
                text,
                flags=re.IGNORECASE,
            )
            if not match:
                raise RuntimeError("Ministry page found, but personnel figures were not readable.")

            total = int(re.sub(r"\D", "", match.group(1)))
            daily = int(re.sub(r"\D", "", match.group(2)))
            if not (100000 <= total <= 5000000 and 0 <= daily <= 50000):
                raise RuntimeError("The personnel figures failed sanity checks.")

            page_text = text
            article_date = candidate
            article_url = url
            break
        except (HTTPError, URLError) as error:
            last_error = error
            continue

    if page_text is None:
        raise RuntimeError(f"No current Ministry of Defence daily page found: {last_error or 'page format changed'}")

    output = Path(args.output)
    previous = {}
    if output.exists():
        try:
            previous = json.loads(output.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = {}

    current_date = article_date.strftime("%d.%m.%Y")
    history = previous.get("history", [])
    if not isinstance(history, list):
        history = []
    history = [
        item for item in history
        if isinstance(item, dict) and item.get("date") != current_date
    ]
    history.append({
        "date": current_date,
        "personnel_total": total,
        "daily_change": daily,
    })
    history = history[-365:]

    result = {
        "date": current_date,
        "personnel_total": total,
        "daily_change": daily,
        "source": SOURCE_NAME,
        "source_url": article_url,
        "history": history,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Read Ministry of Defence personnel estimate: {result['date']}, {total:,} (+{daily:,}); history: {len(history)} days".replace(",", " "))

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise
