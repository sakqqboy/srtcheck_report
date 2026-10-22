"""Read-only full-tab sampling, followed by one atomic manual capture."""

import csv
import hashlib
import io
import re
import uuid
from datetime import timedelta

import requests
from django.db import transaction
from django.utils import timezone

from app.imports.adapters import SheetsUnavailable
from app.imports.latest import latest_row_snapshots
from app.imports.models import ImportSourceSetting
from app.imports.services import canonical_hash
from app.imports.source_config import current_source

from .models import CauseCode, CauseCollectionRun, CauseMasterVersion, CauseObservation


class CollectionConflict(ValueError):
    pass


def extract_reason(value):
    """Take the text after เนื่องจาก, ending before the standalone word Train."""
    text = str(value or "")
    _, marker, suffix = text.partition("เนื่องจาก")
    if not marker or not suffix.strip():
        return None, None
    train = re.search(r"(?<![A-Za-z])Train(?![A-Za-z])", suffix, flags=re.IGNORECASE)
    if train:
        suffix = suffix[:train.start()]
    raw = suffix.strip()
    if not raw:
        return None, None
    return raw, " ".join(raw.split())


def _master_values(rows):
    values = []
    for number in range(3, 9):
        row = rows.get(number)
        if not row:
            raise CollectionConflict(f"อ่าน master data แถว {number} ไม่ครบ")
        formatted = row["formatted_cells"]
        code_text = str(formatted.get("F", "")).strip()
        label = str(formatted.get("G", "")).strip()
        if not label or not re.fullmatch(r"[1-6]", code_text):
            raise CollectionConflict(f"ข้อมูล F{number}:G{number} ไม่ใช่รหัส 1 ถึง 6 พร้อมความหมาย")
        values.append({"code": int(code_text), "label": label, "label_cell": f"G{number}", "code_cell": f"F{number}"})
    if {item["code"] for item in values} != set(range(1, 7)):
        raise CollectionConflict("รหัสใน F3:G8 ซ้ำหรือไม่ครบ 1 ถึง 6")
    return values


class CsvSheetsReader:
    """Public, read-only whole-tab export; CSV includes positional empty rows."""

    def __init__(self, spreadsheet_id):
        self.spreadsheet_id = spreadsheet_id

    def read_all(self, sheet_id):
        url = f"https://docs.google.com/spreadsheets/d/{self.spreadsheet_id}/export"
        try:
            response = requests.get(url, params={"format": "csv", "gid": sheet_id}, timeout=45)
            response.raise_for_status()
            payload = response.content
            if not response.headers.get("Content-Type", "").lower().startswith("text/csv") or len(payload) > 20_000_000:
                raise CollectionConflict("Google Sheets ไม่ส่งไฟล์ CSV ของแท็บที่เลือก")
            lines = list(csv.reader(io.StringIO(payload.decode("utf-8-sig"))))
        except (requests.RequestException, UnicodeError, csv.Error) as exc:
            raise SheetsUnavailable("อ่าน CSV ล่าสุดจาก Google Sheets ไม่สำเร็จ") from exc
        if not 9 <= len(lines) <= 100_000 or any(len(line) > 26 for line in lines):
            raise CollectionConflict("ขนาดหรือโครงสร้าง CSV ของชีตไม่ถูกต้อง")
        rows = {}
        for number, line in enumerate(lines, 1):
            cells = {chr(65 + index): value for index, value in enumerate(line) if value != ""}
            rows[number] = {"row_number": number, "cells": cells, "formatted_cells": cells.copy()}
        return rows, hashlib.sha256(payload).hexdigest()


def collect_latest(*, actor, expected_version, idempotency_key, reader_factory=CsvSheetsReader):
    if not actor or actor.display_name != "เคณ" or not actor.active:
        raise CollectionConflict("เมนูนี้ใช้ได้เฉพาะเมื่อเลือกผู้บันทึกชื่อ เคณ")
    try:
        key = uuid.UUID(str(idempotency_key))
    except (ValueError, AttributeError, TypeError):
        raise CollectionConflict("คำสั่งเก็บข้อมูลไม่ถูกต้อง กรุณาโหลดหน้าใหม่") from None
    existing = CauseCollectionRun.objects.filter(idempotency_key=key).first()
    if existing:
        return existing, False
    source = current_source()
    if source is None or str(source.lock_version) != str(expected_version):
        raise CollectionConflict("แหล่งข้อมูลเปลี่ยนแล้ว กรุณาโหลดหน้าใหม่")
    reader = reader_factory(source.spreadsheet_id)
    read_at = timezone.now()
    rows, source_hash = reader.read_all(source.sheet_id)
    master_values = _master_values(rows)
    known = latest_row_snapshots(source.spreadsheet_id, source.sheet_id)
    missing_known = [n for n, snapshot in known.items() if n >= 10 and (snapshot.raw_cells or snapshot.formatted_cells) and
                     (n not in rows or not rows[n]["cells"] and not rows[n]["formatted_cells"])]
    if missing_known:
        raise CollectionConflict(f"CSV ไม่มีแถวเดิมที่เคยนำเข้า ({len(missing_known)} แถว; เริ่มที่ {min(missing_known)})")
    record_columns = set("ABCDEFGHMNOP")
    data_rows = [row for n, row in sorted(rows.items()) if n >= 10 and any(
        str(row["formatted_cells"].get(col, "")).strip() for col in record_columns
    )]
    if not data_rows:
        raise CollectionConflict("ไม่พบแถวข้อมูลในชีต")
    _, verification_hash = reader.read_all(source.sheet_id)
    if verification_hash != source_hash:
        raise CollectionConflict("ชีตเปลี่ยนระหว่างอ่าน กรุณาสั่งใหม่")
    master_hash = canonical_hash(master_values)
    with transaction.atomic():
        locked = ImportSourceSetting.objects.select_for_update().get(pk=1)
        existing = CauseCollectionRun.objects.filter(idempotency_key=key).first()
        if existing:
            return existing, False
        if (locked.spreadsheet_id, locked.sheet_id, locked.lock_version) != (source.spreadsheet_id, source.sheet_id, source.lock_version):
            raise CollectionConflict("แหล่งข้อมูลเปลี่ยนระหว่างอ่าน กรุณาสั่งใหม่")
        master, created = CauseMasterVersion.objects.get_or_create(
            spreadsheet_id=source.spreadsheet_id, sheet_id=source.sheet_id, content_hash=master_hash,
            defaults={"read_at": read_at},
        )
        if created:
            CauseCode.objects.bulk_create([CauseCode(master=master, **item) for item in master_values])
        completed_at = timezone.now()
        previous = CauseCollectionRun.objects.filter(
            spreadsheet_id=source.spreadsheet_id, sheet_id=source.sheet_id,
        ).order_by("-completed_at").first()
        if previous and completed_at <= previous.completed_at:
            completed_at = previous.completed_at + timedelta(microseconds=1)
        run = CauseCollectionRun.objects.create(
            idempotency_key=key, master=master, spreadsheet_id=source.spreadsheet_id,
            sheet_id=source.sheet_id, source_setting_version=source.lock_version,
            source_hash=source_hash,
            selected_actor=actor, requested_at=read_at, completed_at=completed_at,
            last_scanned_row=len(rows), observation_count=len(data_rows),
            coverage_note="อ่าน CSV ทั้งแท็บแบบมีพิกัดแถว รวมแถวว่างที่คั่นกลาง และตรวจไฟล์ซ้ำก่อนบันทึก",
        )
        observations = []
        for row in data_rows:
            raw, formatted = row["cells"], row["formatted_cells"]
            code_raw = str(formatted.get("G", "")).strip() or None
            code = int(code_raw) if code_raw and re.fullmatch(r"[1-6]", code_raw) else None
            reason_raw, reason_key = extract_reason(formatted.get("E"))
            unknown = []
            if code is None:
                unknown.append("missing_or_unknown_code")
            if reason_key is None:
                unknown.append("no_reason_after_keyword")
            observations.append(CauseObservation(
                run=run, row_number=row["row_number"], read_at=read_at,
                row_hash=canonical_hash({"raw": raw, "formatted": formatted}),
                raw_cells=raw, formatted_cells=formatted,
                source_cells={col: f"{col}{row['row_number']}" for col in sorted(set(raw) | {"A", "E", "G"})},
                recorder_raw=str(formatted.get("A", "")).strip() or None,
                code_raw=code_raw, code=code, reason_raw=reason_raw, reason_key=reason_key,
                unknown_reason=",".join(unknown) or None,
            ))
        CauseObservation.objects.bulk_create(observations, batch_size=500)
    return run, True
