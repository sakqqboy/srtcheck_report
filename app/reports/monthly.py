"""Monthly analytics with separate forward and retrospective forecast histories.

The owner explicitly selected all source rows for this dashboard (D-54).
These captures do not grant or change acceptance in the existing DOCX workflow.
"""
import calendar
import math
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from statistics import mean, median
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from app.imports.services import canonical_hash
from app.imports.selection import THAI_MONTHS
from app.validation.services import parse_record_date
from app.validation.translation_check import THAI_DIGITS, split_pid
from .models import MonthlyCapture, MonthlyForecast, MonthlyForecastEvaluation

BANGKOK = ZoneInfo("Asia/Bangkok")
MODEL_VERSION = "expanding-weighted-daily-rate-v2"
PARSER_VERSION = "monthly-source-v1"
UNKNOWN = "ไม่ระบุ / อ่านค่าไม่ได้"
GROUP_LABELS = {"1": "ออกต้นทาง / หมุนเวียนรถ", "2": "รถจักร / รถพ่วงขัดข้อง", "3": "ชนคน / สัตว์ / ยานพาหนะ", "4": "ภัยธรรมชาติ / อุบัติเหตุ", "5": "รอทาง / รอหลีก", "6": "การโดยสาร / เดินรถ / สินค้า"}
COUNT_KEYS = ("PID_count", "TTS_count", "PID_delayed", "TTS_delayed")
METRICS = (("PID_count", "ประกาศ PID", "รายการ"), ("TTS_count", "แจ้งเหตุ TTS", "รายการ"),
           ("PID_delayed", "PID ที่ระบุว่าล่าช้า", "รายการ"), ("TTS_delayed", "TTS ที่ระบุว่าล่าช้า", "รายการ"),
           ("PID_mean", "ล่าช้าเฉลี่ย PID", "นาที"), ("TTS_mean", "ล่าช้าเฉลี่ย TTS", "นาที"))


def month_shift(month, offset):
    year, number = divmod(month.year * 12 + month.month - 1 + offset, 12)
    return date(year, number + 1, 1)


def month_label(month):
    return f"{THAI_MONTHS[month.month - 1]} {month.year + 543}"


def parse_month(value, today):
    if not value:
        return today.replace(day=1)
    if not re.fullmatch(r"\d{4}-\d{2}", value):
        raise ValueError("เลือกเดือนในรูปแบบ ปี-เดือน")
    result = date.fromisoformat(value + "-01")
    if result > today.replace(day=1) or result.year < 1900:
        raise ValueError("เลือกเดือนปัจจุบันหรือเดือนย้อนหลัง")
    return result


def _header(value):
    return re.sub(r"\s+", "", str(value or ""))


def source_schema(lines):
    if len(lines) < 9:
        raise ValueError("ชีตไม่มีหัวคอลัมน์แถว 9")
    headers = [_header(value) for value in lines[8]]
    required = {"name": ("ชื่อ",), "date": ("วัน/เดือน/ปี", "วันที่"), "PID": ("PID",),
                "PID_time": ("เวลาแจ้งประกาศ",), "train": ("เลขขบวน",), "group": ("G",), "route": ("สาย",),
                "TTS": ("TTS",), "TTS_time": ("เวลาแจ้งเหตุT",), "TTS_delay": ("ช้า(นาที)",)}
    mapping = {}
    for key, names in required.items():
        matches = [i for i, header in enumerate(headers) if header in names]
        if len(matches) != 1:
            raise ValueError(f"หัวคอลัมน์ {names[0]} หายหรือซ้ำ ต้องตรวจ mapping ก่อนนำเข้า")
        mapping[key] = chr(65 + matches[0])
    mapping["group_labels"] = {str(row[5]).strip(): str(row[6]).strip() for row in lines[2:8]
                               if len(row) > 6 and str(row[5]).strip() in GROUP_LABELS}
    return mapping


def capture_source(payload, month):
    lines = payload["rows"]
    schema = source_schema(lines)
    rows = []
    quality = Counter()
    for number, line in enumerate(lines[9:], 10):
        cells = {chr(65 + i): str(value) for i, value in enumerate(line)}
        if not (cells.get(schema["PID"], "").strip() or cells.get(schema["TTS"], "").strip()):
            if any(cells.get(col, "").strip() for col in ("A", "B", "C", "D")):
                quality["rows_without_text"] += 1
            continue
        record_date, reason = parse_record_date(cells.get(schema["date"]))
        if record_date is None:
            quality["unknown_date"] += 1
        elif record_date.replace(day=1) != month:
            quality["outside_month"] += 1
        if not cells.get(schema["name"], "").strip():
            quality["unknown_recorder"] += 1
        rows.append({"row": number, "cells": cells, "date": record_date.isoformat() if record_date else None,
                     "date_error": reason})
    known_dates = [row for row in rows if row["date"]]
    if known_dates and all(date.fromisoformat(row["date"]).replace(day=1) != month for row in known_dates):
        raise ValueError("วันที่ในแท็บไม่ตรงกับเดือนรายงาน กรุณาตรวจ URL แท็บที่เลือก")
    read_at = datetime.fromisoformat(payload["read_at"])
    if timezone.is_naive(read_at):
        raise ValueError("เวลานำเข้าต้องมีเขตเวลา")
    source_hash = canonical_hash({"schema": schema, "lines": lines, "parser": PARSER_VERSION,
                                  "observed_day": timezone.localdate(read_at, timezone=BANGKOK).isoformat()})
    capture, _ = MonthlyCapture.objects.get_or_create(
        spreadsheet_id=payload["spreadsheet_id"], sheet_id=payload["sheet_id"], source_hash=source_hash,
        defaults={"title": payload["title"], "month": month, "read_at": read_at,
                  "schema": schema, "rows": rows, "quality": dict(quality)},
    )
    return capture


def latest_captures(cutoff=None):
    captures = {}
    for capture in MonthlyCapture.objects.filter(read_at__lte=cutoff or timezone.now()).defer("rows").order_by("-read_at", "-id"):
        # One explicitly selected reporting tab per month, never concatenate repeated imports.
        captures.setdefault(capture.month, capture)
    return captures


def _delay(text, cells, schema, channel):
    if channel == "TTS":
        raw = cells.get(schema["TTS_delay"], "").strip().translate(THAI_DIGITS)
        value = float(raw) if re.fullmatch(r"\d+(?:\.\d+)?", raw) else None
        return value if value is not None and math.isfinite(value) else None
    thai, _ = split_pid(text)
    thai = thai.translate(THAI_DIGITS)
    values = re.findall(r"(?:ล่าช้า|(?<![ก-๙])ช้า)\s*(\d+)\s*นาที", thai)
    # Multiple observations, increments and approximate ranges stay unknown.
    if len(values) != 1 or re.search(r"(?:เพิ่ม|อีก)\s*\d+\s*นาที", thai):
        return None
    value = float(values[0])
    return value if math.isfinite(value) else None


def _trains(text, cells, schema, channel):
    raw = cells.get(schema["train"], "").strip().translate(THAI_DIGITS) if channel == "PID" else ""
    if channel == "TTS":
        match = re.match(r"\s*(?:ข\.|ขบวน(?:รถไฟ)?)\s*(\d+(?:\s*/\s*\d+)*)\b", text.translate(THAI_DIGITS))
        raw = match[1] if match else ""
    if not re.fullmatch(r"\d+(?:[\s/,]+\d+)*", raw):
        return []
    return sorted(set(re.findall(r"\d+", raw)))


def records_for(capture, scope="", through=None):
    if capture is None:
        return []
    records = []
    schema = capture.schema
    for row in capture.rows:
        if row["date"] is None:
            continue
        day = date.fromisoformat(row["date"])
        if day.replace(day=1) != capture.month or (through and day > through):
            continue
        cells = row["cells"]
        recorder = cells.get(schema["name"], "").strip() or UNKNOWN
        if scope and recorder != scope:
            continue
        for channel in ("PID", "TTS"):
            text = cells.get(schema[channel], "").strip()
            if not text:
                continue
            thai, _ = split_pid(text)
            reason = thai.partition("เนื่องจาก")[2].strip() or UNKNOWN
            stations = re.findall(r"คาดการณ์(?:ถึง|ออก(?:จาก)?)(?:สถานี)?\s*(.+?)\s+(?:เวลา|[0-2]?\d[:.]\d{2})", thai)
            station = stations[0].strip() if len(stations) == 1 else UNKNOWN
            time_text = cells.get(schema[channel + "_time"], "").strip().translate(THAI_DIGITS)
            time_match = re.fullmatch(r"([01]?\d|2[0-3])[:.]([0-5]\d)(?:\s*น\.?)?", time_text)
            hour = f"{int(time_match[1]):02d}:00–{int(time_match[1]):02d}:59" if time_match else UNKNOWN
            group = cells.get(schema["group"], "").strip() if channel == "PID" else ""
            records.append({"channel": channel, "day": day.isoformat(), "recorder": recorder, "text": text,
                            "delay": _delay(text, cells, schema, channel), "trains": _trains(thai, cells, schema, channel),
                            "route": cells.get(schema["route"], "").strip() or UNKNOWN if channel == "PID" else UNKNOWN,
                            "group": f"{group} · {schema['group_labels'].get(group, GROUP_LABELS[group])}" if group in GROUP_LABELS else UNKNOWN,
                            "reason": reason, "station": station, "hour": hour,
                            "row": row["row"], "cell": f"{schema[channel]}{row['row']}", "capture": str(capture.id),
                            "url": f"https://docs.google.com/spreadsheets/d/{capture.spreadsheet_id}/edit#gid={capture.sheet_id}&range={schema[channel]}{row['row']}"})
    return records


def aggregate(records, available=True):
    summary = {"total": len(records), "available": available, "days": len({r["day"] for r in records}),
               "recorders": len({r["recorder"] for r in records}), "trains": len({n for r in records for n in r["trains"]})}
    for channel in ("PID", "TTS"):
        own = [r for r in records if r["channel"] == channel]
        values = [r["delay"] for r in own if r["delay"] is not None]
        summary.update({f"{channel}_count": len(own) if available else None,
                        f"{channel}_valid": len(values), f"{channel}_unknown": len(own) - len(values),
                        f"{channel}_delayed": sum(v > 0 for v in values) if available and (values or not own) else None,
                        f"{channel}_mean": round(mean(values), 1) if values else None,
                        f"{channel}_median": round(median(values), 1) if values else None,
                        f"{channel}_max": max(values) if values else None,
                        f"{channel}_min": min(values) if values else None,
                        f"{channel}_delayed_percent": round(100 * sum(v > 0 for v in values) / len(values), 1) if values else None})
    return summary


def breakdown(records, key, limit=None):
    groups = defaultdict(list)
    for record in records:
        values = record["trains"] or [UNKNOWN] if key == "trains" else [record[key]]
        for value in values:
            groups[value].append(record)
    result = [{"label": label, **aggregate(items)} for label, items in groups.items()]
    result.sort(key=lambda item: (-item["total"], item["label"]))
    largest = max((item["total"] for item in result), default=1)
    for item in result:
        item["width"] = round(item["total"] * 100 / largest, 1)
        item["percent"] = round(item["total"] * 100 / len(records), 1) if records else 0
    return result[:limit] if limit else result


def forecast_inputs(month, captures, scope, now):
    months = []
    today = timezone.localdate(now, timezone=BANGKOK)
    periods = sorted(period for period in captures if period <= month)
    for weight, period in enumerate(periods, 1):
        capture = captures[period]
        end_day = calendar.monthrange(period.year, period.month)[1]
        read_day = timezone.localdate(capture.read_at, timezone=BANGKOK)
        # A capture made during its own month covers only that elapsed period,
        # even when revisited later. Old completed months use every calendar day.
        if read_day.replace(day=1) == period:
            end_day = min(end_day, read_day.day)
        if period == today.replace(day=1):
            end_day = min(end_day, today.day)
        records = records_for(capture, scope, date(period.year, period.month, end_day))
        months.append({"month": period.isoformat(), "weight": weight, "days": end_day,
                       "capture": str(capture.id) if capture else None, "hash": capture.source_hash if capture else None,
                       "quality": capture.quality if capture else None, "summary": aggregate(records, capture is not None)})
    return {"months": months, "scope": scope, "source_month": month.isoformat(), "parser": PARSER_VERSION,
            "kind": "retrospective" if month < today.replace(day=1) else "forward",
            "model": MODEL_VERSION, "minimum_months": getattr(settings, "MONTHLY_FORECAST_MIN_MONTHS", 1),
            "minimum_delay_samples": getattr(settings, "MONTHLY_FORECAST_MIN_DELAY_SAMPLES", 5)}


def predict(inputs):
    target = month_shift(date.fromisoformat(inputs["source_month"]), 1)
    target_days = calendar.monthrange(target.year, target.month)[1]
    output = {}
    for key, label, unit in METRICS:
        channel = key.split("_")[0]
        usable = [m for m in inputs["months"] if m["capture"] and m["summary"][key] is not None
                  and (key in COUNT_KEYS or m["summary"][channel + "_valid"] > 0)]
        values = [m["summary"][key] / m["days"] * target_days if key in COUNT_KEYS else m["summary"][key] for m in usable]
        samples = sum(m["summary"][channel + "_valid"] for m in usable)
        enough = len(usable) >= inputs["minimum_months"] and (key in COUNT_KEYS or samples >= inputs["minimum_delay_samples"])
        value = sum(v * m["weight"] for v, m in zip(values, usable)) / sum(m["weight"] for m in usable) if enough else None
        reason = ("ไม่มีค่านาทีล่าช้าที่อ่านได้เพียงพอในข้อมูลช่วงนี้" if key.endswith("_delayed") else
                  "ยังไม่มีข้อมูลจำนวนรายการเพียงพอในช่วงที่เลือก" if key in COUNT_KEYS else
                  f"ต้องมีค่านาทีที่อ่านได้รวมอย่างน้อย {inputs['minimum_delay_samples']} รายการในช่วงที่เลือก")
        output[key] = {"label": label, "unit": unit, "value": round(value, 1) if value is not None else None,
                       "low": round(min(values), 1) if enough else None, "high": round(max(values), 1) if enough else None,
                       "baseline": round(values[-1], 1) if enough else None, "months": len(usable),
                       "reason": reason if not enough else ""}
    return output


@transaction.atomic
def save_forecast(month, scope="", now=None, expected_hash=None):
    now = now or timezone.now()
    if month.day != 1 or month > timezone.localdate(now, timezone=BANGKOK).replace(day=1):
        raise ValueError("เลือกเดือนปัจจุบันหรือเดือนย้อนหลัง")
    inputs = forecast_inputs(month, latest_captures(now), scope, now)
    if expected_hash and expected_hash != canonical_hash(inputs):
        raise ValueError("ข้อมูลเปลี่ยนหลังเปิดรายงาน กรุณาโหลดหน้าใหม่ก่อนเก็บประมาณการ")
    if scope and not any(item["summary"]["total"] for item in inputs["months"]):
        return None
    prediction = predict(inputs)
    if not any(item["value"] is not None for item in prediction.values()):
        return None
    result, _ = MonthlyForecast.objects.get_or_create(source_month=month, scope=scope, model_version=MODEL_VERSION, kind=inputs["kind"],
        input_hash=canonical_hash(inputs), defaults={"target_month": month_shift(month, 1), "issued_at": now,
                                                    "inputs": inputs, "prediction": prediction})
    return result


def save_forecast_set(month, scope="", now=None, expected_hash=None):
    """Viewing the overall report preserves forecasts for each current recorder too."""
    now = now or timezone.now()
    primary = save_forecast(month, scope, now, expected_hash)
    if not scope:
        current = latest_captures(now).get(month)
        if current:
            names = {row["cells"].get(current.schema["name"], "").strip() or UNKNOWN for row in current.rows}
            for name in sorted(names):
                save_forecast(month, name, now)
    return primary


def evaluate_forecast(forecast, now=None, captures=None):
    now = now or timezone.now()
    today = timezone.localdate(now, timezone=BANGKOK)
    if month_shift(forecast.target_month, 1) > today:
        return None
    capture = (captures or latest_captures(now)).get(forecast.target_month)
    if not capture or timezone.localdate(capture.read_at, timezone=BANGKOK) < month_shift(forecast.target_month, 1):
        return None  # never compare a completed-month forecast to a mid-month capture
    actual = {"capture": str(capture.id), "source_hash": capture.source_hash, "quality": capture.quality,
              "summary": aggregate(records_for(capture, forecast.scope)), "basis": "selected_sheet_rows"}
    errors = {}
    for key, prediction in forecast.prediction.items():
        value, observed = prediction["value"], actual["summary"][key]
        if value is None or observed is None:
            continue
        delta = round(value - observed, 2)
        errors[key] = {"predicted": value, "actual": observed, "signed_error": delta, "absolute_error": abs(delta),
                       "ape": round(abs(delta) / observed * 100, 1) if observed != 0 else None,
                       "baseline_error": round(abs(prediction["baseline"] - observed), 2)}
    evaluation, _ = MonthlyForecastEvaluation.objects.get_or_create(forecast=forecast, actual_hash=canonical_hash(actual),
        defaults={"evaluated_at": now, "actual": actual, "errors": errors})
    return evaluation


def forecast_history(scope, now=None, persist=False, kind="forward"):
    now = now or timezone.now()
    forecasts = list(MonthlyForecast.objects.filter(scope=scope, kind=kind).order_by("target_month", "issued_at", "id"))
    first = {}
    for forecast in forecasts:
        first.setdefault(forecast.target_month, forecast)
    captures = latest_captures(now) if persist else None
    rows = []
    all_errors = defaultdict(list)
    for forecast in sorted(first.values(), key=lambda item: item.target_month, reverse=True):
        if persist:
            evaluate_forecast(forecast, now, captures)
        evaluation = forecast.evaluations.order_by("-evaluated_at", "-id").first()
        if evaluation:
            for key, error in evaluation.errors.items():
                all_errors[key].append(error)
        rows.append({"forecast": forecast, "month": month_label(forecast.target_month), "evaluation": evaluation,
                     "metrics": [{"label": item["label"], **evaluation.errors[key]} for key, item in forecast.prediction.items()
                                 if evaluation and key in evaluation.errors]})
    accuracy = []
    for key, label, unit in METRICS:
        errors = all_errors[key]
        actual_sum = sum(item["actual"] for item in errors)
        accuracy.append({"label": label, "unit": unit, "n": len(errors),
                         "mae": round(mean(item["absolute_error"] for item in errors), 1) if errors else None,
                         "wape": round(sum(item["absolute_error"] for item in errors) / actual_sum * 100, 1) if actual_sum else None,
                         "baseline_mae": round(mean(item["baseline_error"] for item in errors), 1) if errors else None})
    return {"rows": rows, "accuracy": accuracy, "evaluated_months": sum(bool(row["evaluation"]) for row in rows), "versions": len(forecasts), "retrospective": kind == "retrospective"}


def build_dashboard(month, scope="", now=None):
    now = now or timezone.now()
    today = timezone.localdate(now, timezone=BANGKOK)
    captures = latest_captures(now)
    capture = captures.get(month)
    through = today if month == today.replace(day=1) else None
    records = records_for(capture, scope, through)
    summary = aggregate(records, capture is not None)
    comparisons = []
    for offset in (-2, -1, 0):
        period = month_shift(month, offset)
        source = captures.get(period)
        data = records_for(source, scope, through if offset == 0 else None)
        cutoff_day = min(today.day, calendar.monthrange(period.year, period.month)[1]) if through else calendar.monthrange(period.year, period.month)[1]
        same_period = [item for item in data if int(item["day"][-2:]) <= cutoff_day]
        comparisons.append({"label": month_label(period), "summary": aggregate(data, source is not None),
                            "same_period": aggregate(same_period, source is not None), "day": cutoff_day,
                            "is_current": offset == 0, "source": source})
    changes = []
    for comp in comparisons[:2]:
        actual = comparisons[-1]["same_period"]
        previous = comp["same_period"]
        for key, label, unit in METRICS[:2]:
            old, new = previous[key], actual[key]
            delta = new - old if old is not None and new is not None else None
            changes.append({"month": comp["label"], "label": label, "delta": delta,
                            "percent": round(delta / old * 100, 1) if delta is not None and old else None})
    inputs = forecast_inputs(month, captures, scope, now)
    stored = MonthlyForecast.objects.filter(source_month=month, scope=scope, kind=inputs["kind"], model_version=MODEL_VERSION).order_by("-issued_at", "-id").first()
    prediction = predict(inputs)
    recorders = sorted({row["cells"].get(source.schema["name"], "").strip() or UNKNOWN for source in captures.values() for row in source.rows})
    daily = []
    by_day = defaultdict(list)
    for record in records:
        by_day[record["day"]].append(record)
    for day in range(1, (today.day if through else calendar.monthrange(month.year, month.month)[1]) + 1):
        day_key = month.replace(day=day).isoformat()
        daily.append({"day": day, **aggregate(by_day[day_key], capture is not None)})
    maximum = max((item["total"] for item in daily), default=0) or 1
    for item in daily:
        item["height"] = round(item["total"] / maximum * 100, 1)
    bands = []
    for channel in ("PID", "TTS"):
        own = [r for r in records if r["channel"] == channel]
        buckets = Counter(UNKNOWN if r["delay"] is None else "0 นาที" if r["delay"] == 0 else "1–30 นาที" if r["delay"] <= 30 else "31–60 นาที" if r["delay"] <= 60 else "61–120 นาที" if r["delay"] <= 120 else "มากกว่า 120 นาที" for r in own)
        bands.append({"channel": channel, "items": [{"label": label, "count": buckets[label]} for label in ("0 นาที", "1–30 นาที", "31–60 นาที", "61–120 นาที", "มากกว่า 120 นาที", UNKNOWN)]})
    return {"month": month, "month_value": month.strftime("%Y-%m"), "label": month_label(month), "scope": scope,
            "scope_label": scope or "สรุปรวมทุกผู้บันทึก", "today": today, "now": now, "current": through is not None,
            "capture": capture, "summary": summary, "comparisons": comparisons, "changes": changes, "daily": daily,
            "people": breakdown(records, "recorder"), "routes": breakdown([r for r in records if r["channel"] == "PID"], "route"),
            "causes": breakdown([r for r in records if r["channel"] == "PID"], "group"),
            "reasons": breakdown(records, "reason", 10), "trains": breakdown(records, "trains", 10),
            "stations": breakdown(records, "station", 10), "hours": sorted(breakdown(records, "hour"), key=lambda x: x["label"]),
            "bands": bands, "recorders": recorders, "prediction": list(prediction.values()), "stored": stored,
            "target_label": month_label(month_shift(month, 1)), "history": forecast_history(scope, now, kind=inputs["kind"]),
            "retrospective": inputs["kind"] == "retrospective", "training_month_count": len(inputs["months"]),
            "training_start": month_label(date.fromisoformat(inputs["months"][0]["month"])) if inputs["months"] else None,
            "forecast_hash": canonical_hash(inputs),
            "forecast_months": [{"label": month_label(date.fromisoformat(item["month"])), **item} for item in inputs["months"]],
            "source_rows": sorted(records, key=lambda x: (x["day"], x["row"], x["channel"])),
            "months": [{"value": p.strftime("%Y-%m"), "label": month_label(p)} for p in sorted(set(captures) | {today.replace(day=1)}, reverse=True)]}
