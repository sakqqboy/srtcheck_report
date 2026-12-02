"""Rebuild the reviewed station-name snapshot from SRT's bilingual timetables.

Run manually during development; the web request path never calls this script.
Station IDs, rather than row order or approximate spelling, pair the languages.
"""

import json
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

import requests
from lxml import html


BASE = "https://ttsview.railway.co.th/SRT_Schedule2022.php"
LINES = range(1, 7)
OUTPUT = Path(__file__).resolve().parents[1] / "app" / "validation" / "data" / "srt_stations.json"


def source_url(line: int, language: str) -> str:
    return f"{BASE}?line={line}&ln={language}&trip=1"


def fetch_station_names(line: int, language: str) -> dict[str, str]:
    response = requests.get(source_url(line, language), timeout=25)
    response.raise_for_status()
    tree = html.fromstring(response.content)
    names = {}
    for anchor in tree.xpath('//a[contains(@href,"station=")]'):
        query = parse_qs(urlparse(anchor.get("href", "")).query)
        station_id = query.get("station", [None])[0]
        name = " ".join(anchor.text_content().split())
        if station_id and name:
            if station_id in names and names[station_id] != name:
                raise ValueError(f"Conflicting {language} station {station_id} on line {line}")
            names[station_id] = name
    if not names:
        raise ValueError(f"No {language} station IDs found on line {line}")
    return names


def build() -> dict:
    stations = {}
    for line in LINES:
        thai = fetch_station_names(line, "th")
        english = fetch_station_names(line, "en")
        if thai.keys() != english.keys():
            raise ValueError(f"Bilingual station ID sets disagree on line {line}")
        for station_id, thai_name in thai.items():
            english_name = english[station_id]
            current = stations.setdefault(station_id, {
                "station_id": station_id, "thai": thai_name,
                "english": english_name, "lines": [],
            })
            if (current["thai"], current["english"]) != (thai_name, english_name):
                raise ValueError(f"Station {station_id} disagrees between lines")
            current["lines"].append(line)
    return {
        "source": BASE, "retrieved_on": datetime.now(ZoneInfo("Asia/Bangkok")).date().isoformat(),
        "pairing": "same SRT station ID in Thai and English departure tables",
        "stations": sorted(stations.values(), key=lambda item: int(item["station_id"])),
    }


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result = build()
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(result['stations'])} station pairs to {OUTPUT}")
