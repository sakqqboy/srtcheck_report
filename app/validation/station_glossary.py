"""Versioned, exact Thai/English SRT station names; never transliterate guesses."""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


DATA_DIR = Path(__file__).with_name("data")
TIMETABLE = "https://ttsview.railway.co.th/SRT_Schedule2022.php"


@dataclass(frozen=True)
class StationName:
    thai: str
    english: str
    thai_source_url: str
    english_source_url: str
    source_kind: str
    source_id: str


@lru_cache(maxsize=1)
def station_names() -> tuple[StationName, ...]:
    timetable = json.loads((DATA_DIR / "srt_stations.json").read_text(encoding="utf-8"))
    supplement = json.loads((DATA_DIR / "srt_station_supplement.json").read_text(encoding="utf-8"))
    names = []
    for item in timetable["stations"]:
        line = item["lines"][0]
        names.append(StationName(
            item["thai"], item["english"],
            f"{TIMETABLE}?line={line}&ln=th&trip=1",
            f"{TIMETABLE}?line={line}&ln=en&trip=1",
            "srt_timetable", item["station_id"],
        ))
    for item in supplement["stations"]:
        source = f"{supplement['source_pdf']}#page={item['page']}"
        names.append(StationName(
            item["thai"], item["english"], source, source,
            "srt_pdf", item["code"],
        ))
    # The owner explicitly accepted the shorter name for this station. The
    # timetable cites Bang Sue Junction, not this shortened Thai expression.
    names.append(StationName(
        "บางซื่อ", "Bang Sue", "",
        f"{TIMETABLE}?line=4&ln=en&trip=1", "owner_confirmed", "D-43",
    ))
    by_thai = {}
    for name in names:
        previous = by_thai.setdefault(name.thai, name.english)
        if previous != name.english:
            raise ValueError(f"Conflicting English names for {name.thai}")
    return tuple(names)


@lru_cache(maxsize=1)
def station_by_thai() -> dict[str, StationName]:
    return {station.thai: station for station in station_names()}
