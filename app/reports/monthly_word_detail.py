"""One presentation of section 2 shared by the web preview and Word export."""
from collections import defaultdict
from datetime import date
from .monthly_word_text import display_text, text_tokens

DETAIL_HEADERS = ("จำนวน\nประกาศ", "ระบบประกาศ PID", "เวลาประกาศ", "สาย",
                  "จำนวนเหตุ", "ระบบแจ้งเหตุ TTS", "เวลาแจ้งเหตุ")


def assign_records(source, assignments, overrides=None):
    valid_days = {d["value"] for d in source["days"]}
    if any(day not in valid_days or shift not in {"0", "1", "2", "3", "4"} for day, shift in assignments.items()):
        raise ValueError("ข้อมูลผลัดหรือวันที่ไม่ตรงกับรายการในรายงาน")
    overrides = overrides or {}
    valid_keys = {r["key"] for r in source["records"]}
    if any(key not in valid_keys or shift not in {"1", "2", "3", "4", "unknown"} for key, shift in overrides.items()):
        raise ValueError("ผลัดรายรายการไม่ตรงกับข้อมูลในรายงาน")
    records = []
    for record in source["records"]:
        shift = overrides.get(record["key"], assignments.get(record["day"]))
        records.append({**record, "shift": None if shift in {"unknown", "0"} else shift})
    return records


def detail_groups(records, label, shift_times):
    grouped = defaultdict(dict)
    for record in records:
        grouped[(record["day"], record["shift"] or "9")].setdefault(record["row"], {})[record["channel"]] = record
    numbering = {"PID": 0, "TTS": 0}
    previous_day = None
    groups = []
    month_name, year = label.rsplit(" ", 1)
    for (day, shift_key), source_rows in sorted(grouped.items()):
        if day != previous_day:
            numbering["PID"] = 0
            previous_day = day
        shift = shift_key if shift_key != "9" else None
        day_label = f"{date.fromisoformat(day).day} {month_name} พ.ศ. {year}"
        heading = (f"ผลัดที่ {shift} | วันที่ {day_label} (เวลา {shift_times[shift]})" if shift
                   else f"ยังไม่ระบุผลัด | วันที่ {day_label} (ยังไม่ระบุเวลาผลัด)")
        if shift == "4":
            heading += " · ผู้คุม/ตรวจ"
        rows = []
        for source_row, channels in sorted(source_rows.items()):
            pid, tts = channels.get("PID"), channels.get("TTS")
            for channel in channels:
                numbering[channel] += 1
            values = [numbering["PID"] if pid else "", pid["text"] if pid else "",
                      pid["raw_time"] if pid else "", (pid["raw_route"] or "ไม่ระบุ") if pid else "",
                      numbering["TTS"] if tts else "", tts["text"] if tts else "", tts["raw_time"] if tts else ""]
            cleaned = [display_text(v) for v in values]
            # PID display only: remove the blank separator line, retaining the line break.
            cleaned[1] = cleaned[1].replace("\n\n", "\n")
            rows.append({"source_row": source_row, "keys": [r["key"] for r in channels.values()],
                         "values": cleaned, "cells": [{"text": v, "tokens": text_tokens(v)} for v in cleaned]})
        groups.append({"day": day, "shift": shift, "heading": heading, "rows": rows})
    return groups
