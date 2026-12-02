"""Conservative, read-only checks of facts shared by Thai and English PID text.

Only a small, explicit announcement template can produce a full English draft.
The draft is advice for a human reviewer, never an automatic source correction.
"""

import re


BRACKETS = str.maketrans({symbol: " " for symbol in "()[]{}（）［］｛｝"})

THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
DELAY_THAI = re.compile(
    r"ข\.\s*(?P<train>\d+(?:\s*/\s*\d+)*)\s+ล่าช้า\s*(?P<minutes>\d+)\s*นาที"
    r"\s*คาดการณ์ถึงสถานี(?P<station>.+?)\s+เวลา\s*(?P<eta>\d{1,2}:\d{2})\s*น\."
    r"\s*เนื่องจากเหตุ(?P<reason>[^\n.]+)",
    re.S,
)
TRAIN_EN = re.compile(r"\bTrain\s+(?:No\.?\s*)?(\d+(?:\s*/\s*\d+)*)\b", re.I)
MINUTES_EN = re.compile(r"\bdelay(?:ed)?\s+(?:by\s+)?(\d+)\s*(?:min(?:utes?)?)\b", re.I)
ETA_EN = re.compile(r"\b(?:expected|estimated)\b[^\n.]*?\b(\d{1,2}:\d{2})\b", re.I)

# Explicit draft vocabulary for the common announcement template. It is not a
# complete station alias authority and does not validate unrelated prose.
STATION_EN = {
    "คลองขนาน": "Khlong Khanan",
    "เพชรบุรี": "Phetchaburi",
    "หัวหิน": "Hua Hin",
    "ประจวบคีรีขันธ์": "Prachuap Khiri Khan",
    "บางสะพานใหญ่": "Bang Saphan Yai",
    "ชุมทางทุ่งสง": "Thung Song Junction",
    "ควนเนียง": "Khuan Niang",
    "ห้วยสามพาด": "Huai Sam Phat",
    "ปากช่อง": "Pak Chong",
}
REASON_EN = {
    "รอหลีกขบวนรถ": "waiting for another train to pass",
    "ผ่านพื้นที่ก่อสร้าง": "passing through a construction zone",
}


def _normal(value):
    return re.sub(r"\s+", " ", str(value or "").translate(THAI_DIGITS).translate(BRACKETS)).strip()


def split_pid(value):
    text = str(value or "").strip()
    if not text:
        return "", ""
    # Keep all Thai paragraphs; a blank line alone does not mark English.
    for match in re.finditer(r"(?m)^.*\S.*$", text):
        line = match.group().strip()
        if re.search(r"[ก-๙]", text[:match.start()]) and re.search(r"[A-Za-z]{2,}", line) and not re.search(r"[ก-๙]", line):
            return text[:match.start()].strip(), text[match.start():].strip()
    boundary = re.search(r"(?<![A-Za-z])(?:Trains?|Passengers?|Attention|Dear|Please|The train|Special Express|Rapid Train|Express Train)\b", text, re.I)
    if boundary and re.search(r"[ก-๙]", text[:boundary.start()]):
        return text[:boundary.start()].strip(), text[boundary.start():].strip()
    return text, ""



def inspect_pid_translation(value):
    thai, english = split_pid(value)
    result = {"thai": thai, "english": english, "status": "unknown", "issues": [], "suggestion": None}
    if not thai:
        return result

    match = DELAY_THAI.search(_normal(thai))
    if match is None:
        if not english:
            result["issues"] = ["ยังไม่มีคำแปลภาษาอังกฤษ"]
            result["status"] = "mismatch"
        return result

    facts = {key: _normal(item) for key, item in match.groupdict().items()}
    facts["train"] = re.sub(r"\s*/\s*", "/", facts["train"])
    station_en = STATION_EN.get(facts["station"])
    reason_en = REASON_EN.get(facts["reason"].rstrip(" "))
    if station_en and reason_en:
        result["suggestion"] = (
            f"Train {facts['train']} is delayed by {facts['minutes']} minutes and is expected "
            f"to arrive at {station_en} at {facts['eta']} due to {reason_en}."
        )

    if not english:
        result["issues"] = ["ยังไม่มีคำแปลภาษาอังกฤษ"]
        result["status"] = "mismatch"
        return result

    english = _normal(english)
    issues = []
    english_train = TRAIN_EN.search(english)
    english_minutes = MINUTES_EN.search(english)
    english_eta = ETA_EN.search(english)
    if not english_train:
        issues.append("ไม่พบเลขขบวนในคำแปล")
    elif re.sub(r"\s*/\s*", "/", english_train.group(1)) != facts["train"]:
        issues.append("เลขขบวนในคำแปลไม่ตรงกับภาษาไทย")
    if not english_minutes:
        issues.append("ไม่พบนาทีล่าช้าในคำแปล")
    elif english_minutes.group(1) != facts["minutes"]:
        issues.append("นาทีล่าช้าในคำแปลไม่ตรงกับภาษาไทย")
    if not english_eta:
        issues.append("ไม่พบเวลาคาดการณ์ในคำแปล")
    elif english_eta.group(1) != facts["eta"]:
        issues.append("เวลาคาดการณ์ในคำแปลไม่ตรงกับภาษาไทย")
    other_station = any(name.casefold() in english.casefold() for name in STATION_EN.values() if name != station_en)
    if station_en and station_en.casefold() not in english.casefold() and other_station:
        issues.append("ชื่อสถานีในคำแปลไม่ตรงกับรายการที่ตรวจได้")
    other_reason = any(phrase.casefold() in english.casefold() for phrase in REASON_EN.values() if phrase != reason_en)
    if reason_en and reason_en.casefold() not in english.casefold() and other_reason:
        issues.append("เหตุล่าช้าในคำแปลไม่ตรงกับรูปแบบที่ตรวจได้")

    if issues:
        result.update(status="mismatch", issues=issues)
    elif (english_train and english_minutes and english_eta and station_en and reason_en
          and station_en.casefold() in english.casefold() and reason_en.casefold() in english.casefold()):
        result["status"] = "checked_facts"
        result["suggestion"] = None
    return result
