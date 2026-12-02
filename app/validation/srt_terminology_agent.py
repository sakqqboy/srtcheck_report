"""Local, read-only reviewer for sourced SRT Thai/English terminology.

This agent checks explicit terms and facts in one PID announcement. It cannot
certify a whole translation, infer an event, or change a source cell.
"""

import re
import unicodedata
from dataclasses import dataclass

from .station_glossary import station_by_thai, station_names
from .translation_check import ETA_EN, MINUTES_EN, TRAIN_EN, _normal, split_pid


SRT_PASSENGER = (
    "https://www.railway.co.th/Service/Passenger_detail?"
    "value1=0049613716F4864B9ED01F76DB703841020000009358655FD528AECF38506342F81365BD3C9908A3D9005047DD976B8353507548"
    "&value2=0049613716F4864B9ED01F76DB7038410200000068BCD47108B96FB6368C67302B16422FDC466F9B87022D3B94223CFC62D7462E"
)


@dataclass(frozen=True)
class OfficialTerm:
    thai: str
    english: str
    alternatives: tuple[str, ...]
    thai_source_url: str
    english_source_url: str
    thai_full: str | None = None
    source_kind: str = "srt"


TRAIN_FORMS = ("ข.", "ขบวน", "ขบวนรถ", "ขบวนรถไฟ")
TRAIN_TERMS = (
    # The owner defined this abbreviation. The SRT page is evidence for its
    # English use only; it is not cited as proof of the Thai expansion.
    OfficialTerm("ข.", "Train", (), "", SRT_PASSENGER, "ขบวนรถไฟ", "owner_confirmed"),
    OfficialTerm("ขบวน", "Train", (), "", SRT_PASSENGER, "ขบวนรถไฟ", "owner_confirmed"),
    OfficialTerm("ขบวนรถ", "Train", (), SRT_PASSENGER, SRT_PASSENGER),
    OfficialTerm("ขบวนรถไฟ", "Train", (), "", SRT_PASSENGER, "ขบวนรถไฟ", "owner_confirmed"),
    OfficialTerm("รถด่วนพิเศษ", "Special Express Train", ("Special Express",), SRT_PASSENGER, SRT_PASSENGER),
    OfficialTerm("ขบวนรถธรรมดา", "Ordinary Train", ("ordinary trains",), SRT_PASSENGER, SRT_PASSENGER),
    OfficialTerm("รถพิเศษชานเมือง", "Special Suburban Train", (), SRT_PASSENGER, SRT_PASSENGER),
    OfficialTerm("รถด่วน", "Express Train", ("express",), SRT_PASSENGER, SRT_PASSENGER),
)
OFFICIAL_TERMS = TRAIN_TERMS + tuple(
    OfficialTerm(
        station.thai, station.english, (), station.thai_source_url,
        station.english_source_url, source_kind=station.source_kind,
    )
    for station in station_names()
)

AGENT_VERSION = "srt-terminology-4"
ENGLISH_START = re.compile(r"(?im)^\s*(?=(?:Train|Attention|Dear|The)\b)")
THAI_TRAIN = re.compile(r"(?<![ก-๙A-Za-z])(?:ข\.|ขบวนรถไฟ|ขบวนรถ|ขบวน)\s*(?P<train>\d+(?:\s*/\s*\d+)*)")
DELAY_THAI = re.compile(
    r"(?<![ก-๙A-Za-z])(?:ข\.|ขบวนรถไฟ|ขบวนรถ|ขบวน)\s*(?P<train>\d+(?:\s*/\s*\d+)*)"
    r"\s+ล่าช้า\s*(?P<minutes>\d+)\s*นาที\s*คาดการณ์ถึง\s*"
    r"(?:สถานีรถไฟ|สถานี)?\s*(?P<station>.+?)\s+เวลา\s*(?P<eta>\d{1,2}:\d{2})\s*น\."
    r"\s*เนื่องจากเหตุ\s*(?P<reason>[^\n.]+)",
    re.S,
)
ENGLISH_STATION = re.compile(
    r"\b(?:expected|estimated)\b[^\n.]{0,100}?\bat\s+(.+?)\s+(?:at|around)\s+\d{1,2}:\d{2}",
    re.I,
)
REASON_EN = {
    "รอหลีกขบวนรถ": "waiting for another train to pass",
    "ผ่านพื้นที่ก่อสร้าง": "passing through a construction zone",
    "ผลกระทบจากการก่อสร้าง": "disruptions caused by construction work",
}
HIGH_CONFIDENCE = {"train_number": 95, "delay_minutes": 95, "arrival_time": 95, "station_name": 90}
SUGGESTION_THRESHOLD = 70


def _split_announcement(value):
    raw = str(value or "").strip()
    thai, english = split_pid(raw)
    if english:
        return thai, english
    match = ENGLISH_START.search(raw)
    if match and re.search(r"[ก-๙]", raw[:match.start()]):
        return raw[:match.start()].strip(), raw[match.start():].strip()
    return raw, ""


def _contains_english(text, phrase):
    words = [re.escape(word) for word in phrase.split()]
    pattern = r"(?<![A-Za-z])" + r"\s+".join(words) + r"(?![A-Za-z])"
    return re.search(pattern, text, re.I) is not None


def _matching_terms(thai):
    normalized = unicodedata.normalize("NFC", thai)
    occupied = []
    for term in sorted(OFFICIAL_TERMS, key=lambda item: len(item.thai), reverse=True):
        if term.thai in TRAIN_FORMS:
            designation = re.search(
                rf"(?<![ก-๙A-Za-z]){re.escape(term.thai)}\s*(?=\d)", normalized,
            )
            start = designation.start() if designation else -1
        else:
            start = normalized.find(term.thai)
        if start == -1:
            continue
        end = start + len(term.thai)
        if any(start < right and end > left for left, right in occupied):
            continue
        occupied.append((start, end))
        yield term


def review_pid_translation(value):
    """Return advisory evidence; no status means the full translation is correct."""
    thai, english = _split_announcement(value)
    result = {
        "status": "unknown", "label": "ยังตรวจคำแปลไม่ได้", "thai": thai,
        "english": english, "issues": [], "matched_terms": [], "found_terms": [],
        "unverified_terms": [],
        "suggestion": None, "suggestion_kind": None,
        "suggestion_confidence": None, "version": AGENT_VERSION,
        "detail": "ตรวจเฉพาะศัพท์ที่มีแหล่งอ้างอิงและตัวเลขในรูปแบบที่รู้จัก ไม่รับรองทั้งประโยค",
    }
    if not thai or len(str(value or "")) > 10000:
        result["detail"] = "ไม่มีข้อความ PID หรือข้อความยาวเกินขอบเขตตัวตรวจ"
        return result
    english = _normal(english)
    terms = list(_matching_terms(thai))
    result["found_terms"] = [
        {
            "thai": term.thai, "thai_full": term.thai_full or term.thai,
            "english": term.english, "source_url": term.english_source_url,
            "thai_source_url": term.thai_source_url, "source_kind": term.source_kind,
        }
        for term in terms
    ]
    if len(THAI_TRAIN.findall(thai)) > 1 or len(TRAIN_EN.findall(english)) > 1:
        result["detail"] = "มีหลายประกาศหรือหลายขบวนในเซลล์เดียว จึงยังจับคู่ไทย–อังกฤษไม่ได้แน่"
        return result
    normalized_thai = _normal(thai)
    thai_facts = DELAY_THAI.search(normalized_thai)
    if thai_facts:
        station = thai_facts.group("station").strip()
        if station and station not in station_by_thai():
            result["unverified_terms"].append(station)
    if not english:
        if not terms and thai_facts is None:
            result["detail"] = "ยังแยกคู่ข้อความไทย–อังกฤษหรือรูปแบบประกาศที่รองรับไม่ได้"
            return result
        result["status"] = "review"
        result["label"] = "ควรตรวจคำแปล"
        result["issues"].append({
            "code": "english_missing", "message": "ยังแยกข้อความภาษาอังกฤษจาก PID ไม่ได้ กรุณาตรวจที่ Google Sheets",
        })
        return result

    for term in terms:
        evidence = {
            "thai": term.thai, "thai_full": term.thai_full or term.thai,
            "english": term.english, "source_kind": term.source_kind,
            "source_url": term.english_source_url, "thai_source_url": term.thai_source_url,
        }
        if any(_contains_english(english, phrase) for phrase in (term.english, *term.alternatives)):
            result["matched_terms"].append(evidence)
        else:
            result["issues"].append({
                "code": "official_term_missing", "message": f"ไม่พบรูปภาษาอังกฤษอ้างอิงของ “{term.thai}” ในคำแปล; อาจใช้คำอื่นที่ถูกต้องได้ กรุณาตรวจเอง",
                **evidence,
            })

    compared_facts = 0
    expected_station = None
    thai_train = THAI_TRAIN.search(_normal(thai))
    english_train = TRAIN_EN.search(english)
    if thai_train and english_train:
        compared_facts += 1
        observed = re.sub(r"\s*/\s*", "/", english_train.group(1))
        expected = re.sub(r"\s*/\s*", "/", thai_train.group("train"))
        if observed != expected:
            result["issues"].append({
                "code": "train_number", "message": f"เลขขบวนในภาษาอังกฤษ ({observed}) ไม่ตรงกับภาษาไทย ({expected})",
            })
    if thai_facts:
        for code, label, thai_value, english_match in (
            ("delay_minutes", "นาทีล่าช้า", thai_facts.group("minutes"), MINUTES_EN.search(english)),
            ("arrival_time", "เวลาคาดการณ์", thai_facts.group("eta"), ETA_EN.search(english)),
        ):
            if english_match is None:
                continue
            compared_facts += 1
            observed = re.sub(r"\s*/\s*", "/", english_match.group(1))
            expected = re.sub(r"\s*/\s*", "/", thai_value)
            if observed != expected:
                result["issues"].append({
                    "code": code, "message": f"{label}ในภาษาอังกฤษ ({observed}) ไม่ตรงกับภาษาไทย ({expected})",
                })

        expected_station = station_by_thai().get(station)
        english_station = ENGLISH_STATION.search(english)
        if expected_station and english_station:
            observed_station = english_station.group(1).strip()
            if not _contains_english(observed_station, expected_station.english):
                other_known = any(
                    _contains_english(observed_station, item.english)
                    for item in station_names() if item.thai != station
                )
                if other_known:
                    result["issues"].append({
                        "code": "station_name",
                        "message": f"สถานีภาษาอังกฤษ ({observed_station}) ไม่ตรงกับภาษาไทย ({station} → {expected_station.english})",
                        "source_url": expected_station.english_source_url,
                    })

    factual_codes = set(HIGH_CONFIDENCE)
    if any(issue["code"] in factual_codes for issue in result["issues"]):
        result["status"], result["label"] = "mismatch", "สาระในคำแปลไม่ตรง"
    elif result["issues"]:
        result["status"], result["label"] = "review", "ควรตรวจศัพท์"
    elif result["matched_terms"] or compared_facts:
        result["status"], result["label"] = "partial", "ตรวจได้บางส่วน"

    confidence = max((HIGH_CONFIDENCE.get(issue["code"], 0) for issue in result["issues"]), default=0)
    complete_thai = DELAY_THAI.fullmatch(normalized_thai)
    if confidence >= SUGGESTION_THRESHOLD:
        reason_english = REASON_EN.get(complete_thai.group("reason").strip()) if complete_thai else None
        if complete_thai and expected_station and reason_english:
            result["suggestion"] = (
                f"Train {complete_thai.group('train')} is delayed by {complete_thai.group('minutes')} minutes "
                f"and is expected to arrive at {expected_station.english} at {complete_thai.group('eta')} "
                f"due to {reason_english}."
            )
            result["suggestion_kind"] = "sentence"
        else:
            issue_codes = {issue["code"] for issue in result["issues"]}
            corrections = []
            if "train_number" in issue_codes and thai_train:
                corrections.append(f"Train {thai_train.group('train')}")
            if "delay_minutes" in issue_codes and thai_facts:
                corrections.append(f"Delay: {thai_facts.group('minutes')} minutes")
            if "arrival_time" in issue_codes and thai_facts:
                corrections.append(f"Expected time: {thai_facts.group('eta')}")
            if "station_name" in issue_codes and expected_station:
                corrections.append(f"Station: {expected_station.english}")
            if corrections:
                result["suggestion"] = "; ".join(corrections)
                result["suggestion_kind"] = "facts"
        if result["suggestion"]:
            result["suggestion_confidence"] = confidence
    return result
