#!/usr/bin/env python3
"""Read only the personnel total from the official General Staff infographic."""
import argparse
import html
import json
import re
import sys
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlparse
from urllib.request import Request, urlopen

from PIL import Image
import pytesseract

PAGE_URLS = [
    "https://www.zsu.gov.ua/oriientovni-vtraty-protyvnyka",
    "https://www.zsu.gov.ua/?p=206",
]
SOURCE_URL = "https://www.zsu.gov.ua/oriientovni-vtraty-protyvnyka"
SOURCE_NAME = "Генеральний штаб ЗСУ"

def download(url: str) -> bytes:
    request = Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "uk-UA,uk;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://www.zsu.gov.ua/",
    })
    with urlopen(request, timeout=40) as response:
        return response.read()

def find_image_url(page: str, page_url: str) -> str:
    page = html.unescape(page).replace(r"\u0026", "&").replace(r"\\u0026", "&")
    matches = re.findall(r"""(?:https?://|/)[^"'\s<>]*kill-statistic[^"'\s<>]*""", page, flags=re.I)
    if not matches:
        raise RuntimeError("The official page did not expose its current loss infographic.")
    for candidate in sorted(matches, key=len, reverse=True):
        candidate = urljoin(page_url, candidate)
        parsed = urlparse(candidate)
        source = parse_qs(parsed.query).get("url", [None])[0]
        if source:
            source = unquote(source)
        else:
            source = candidate
        if source.startswith("//"):
            source = "https:" + source
        host = urlparse(source).hostname or ""
        if host == "s3-bucket.mil.gov.ua" and "kill-statistic" in source:
            return source
    raise RuntimeError("Could not safely identify the official infographic image URL.")

def extract_values(ocr_text: str):
    lines = [line.strip() for line in ocr_text.splitlines() if line.strip()]
    label_index = next(
        (i for i, line in enumerate(lines)
         if "personnel" in line.lower() or "особового" in line.lower() or "складу" in line.lower()),
        None,
    )
    if label_index is None:
        raise RuntimeError("OCR could not identify the personnel label.")
    nearby = lines[max(0, label_index - 3):label_index + 1]
    number_match = None
    for line in nearby:
        match = re.search(r"~?\s*([0-9][0-9\s.,]{4,})\s*\+\s*([0-9][0-9\s.,]{0,8})", line)
        if match:
            number_match = match
            break
    if not number_match:
        raise RuntimeError("OCR could not reliably read both personnel figures.")
    total = int(re.sub(r"\D", "", number_match.group(1)))
    daily = int(re.sub(r"\D", "", number_match.group(2)))
    if not (100000 <= total <= 5000000 and 0 <= daily <= 50000):
        raise RuntimeError("The OCR result failed sanity checks.")

    dates = re.findall(r"\b\d{2}\.\d{2}\.\d{4}\b", ocr_text)
    if not dates:
        raise RuntimeError("OCR could not read the infographic date.")
    date_text = dates[-1]
    report_date = datetime.strptime(date_text, "%d.%m.%Y").date()
    today = datetime.now(timezone.utc).date()
    if (today - report_date).days > 2 or report_date > today:
        raise RuntimeError(f"The official infographic date looks stale or invalid: {date_text}")
    return date_text, total, daily

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    page = None
    page_url_used = None
    last_error = None
    for page_url in PAGE_URLS:
        try:
            page = download(page_url).decode("utf-8", errors="replace")
            page_url_used = page_url
            break
        except Exception as error:
            last_error = error
    if page is None:
        raise RuntimeError(f"Could not access the official General Staff website: {last_error}")

    image_url = find_image_url(page, page_url_used)
    image_bytes = download(image_url)
    image = Image.open(BytesIO(image_bytes)).convert("RGB")
    ocr_text = pytesseract.image_to_string(image, lang="ukr+eng", config="--psm 6")
    date_text, total, daily = extract_values(ocr_text)

    result = {
        "date": date_text,
        "personnel_total": total,
        "daily_change": daily,
        "source": SOURCE_NAME,
        "source_url": SOURCE_URL,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Read official personnel estimate: {date_text}, {total:,} (+{daily:,})".replace(",", " "))

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise
