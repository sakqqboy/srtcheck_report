"""Read-only train/route lookup against an explicitly active master version."""

import re

from .models import MasterVersion, TrainReference


THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
STATUS_LABELS = {
    "match": "ตรงกับสาย",
    "mismatch": "ไม่ตรงกับสาย",
    "ambiguous": "หลายสาย",
    "unknown": "ตรวจไม่ได้",
}


def train_numbers(value):
    """Column D can contain multiple train numbers, for example 38/46."""
    return list(dict.fromkeys(re.findall(r"\d+", str(value or "").translate(THAI_DIGITS))))


def active_master():
    return MasterVersion.objects.filter(status="active").first()


def reference_index(master, numbers):
    if master is None or not numbers:
        return {}
    result = {}
    for ref in TrainReference.objects.filter(version=master, train_no__in=numbers).only("train_no", "route"):
        result.setdefault(ref.train_no, []).append(ref.route)
    return result


def assess_route(train_value, source_route, *, references, master_available):
    numbers = train_numbers(train_value)
    route = str(source_route or "").strip()
    if not numbers:
        return {"status": "unknown", "label": STATUS_LABELS["unknown"], "detail": "ไม่มีเลขขบวนในคอลัมน์ D", "trains": [], "suggestion": None}
    if not master_available:
        return {"status": "unknown", "label": STATUS_LABELS["unknown"], "detail": "ยังไม่มี masterdata ที่เปิดใช้งาน", "trains": numbers, "suggestion": None}

    parts = []
    statuses = []
    suggestible_routes = []
    for number in numbers:
        candidates = references.get(number, [])
        known_routes = sorted({candidate for candidate in candidates if candidate})
        if len(known_routes) == 1 and all(candidates):
            suggestible_routes.append(known_routes[0])
        if not candidates:
            status, detail = "unknown", f"ขบวน {number}: ไม่พบใน masterdata"
        elif len(known_routes) > 1:
            status, detail = "ambiguous", f"ขบวน {number}: masterdata ระบุหลายสาย ({', '.join(known_routes)})"
        elif not known_routes or any(not candidate for candidate in candidates):
            status, detail = "unknown", f"ขบวน {number}: masterdata ระบุสายไม่ครบ"
        elif not route:
            status, detail = "unknown", f"ขบวน {number}: ไม่ระบุสายในคอลัมน์ H (masterdata: {known_routes[0]})"
        elif route == known_routes[0]:
            status, detail = "match", f"ขบวน {number}: {known_routes[0]}"
        else:
            status, detail = "mismatch", f"ขบวน {number}: คอลัมน์ H ระบุ {route}; masterdata ระบุ {known_routes[0]}"
        statuses.append(status)
        parts.append(detail)

    status = next((candidate for candidate in ("mismatch", "ambiguous", "unknown") if candidate in statuses), "match")
    suggestion = None
    label = STATUS_LABELS[status]
    if len(suggestible_routes) == len(numbers) and len(set(suggestible_routes)) == 1:
        expected_route = suggestible_routes[0]
        if not route:
            label = "ยังไม่ระบุสาย"
            suggestion = f"กรุณากลับไปกรอกสาย “{expected_route}” ในคอลัมน์ H ของ Google Sheets (ตาม masterdata)"
        elif route != expected_route:
            suggestion = f"กรุณาตรวจและแก้สายเป็น “{expected_route}” ในคอลัมน์ H ของ Google Sheets (ตาม masterdata)"
    return {"status": status, "label": label, "detail": "; ".join(parts), "trains": numbers, "suggestion": suggestion}
