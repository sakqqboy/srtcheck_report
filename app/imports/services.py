"""Immutable source snapshots and conservative one-to-one reconciliation."""

import hashlib
import json
from dataclasses import replace
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from .adapters import GOOGLE_IMPORT_COLUMNS, MockSheetsReader
from .latest import latest_row_snapshots
from .schema import LEGACY_COLUMNS, PID_COLUMNS, PID_HEADERS, TTS_HEADERS, channel_config, snapshot_columns
from .models import ImportBatch, LogicalRecord, ReconciliationCandidate, RecordRevision, SourceConnection, SourceMapping, SourceRowSnapshot


REQUIRED_HEADERS = {
    "A": "ชื่อ", "B": "วัน/เดือน/ปี", "C": "จำนวนประกาศ", "D": "เลขขบวน",
    "E": "PID", "F": "เวลาแจ้งประกาศ", "M": "จำนวนเหตุ", "N": "TTS", "O": "เวลาแจ้งเหตุT",
}



def required_headers(columns):
    if columns == GOOGLE_IMPORT_COLUMNS:
        return {**PID_HEADERS, **TTS_HEADERS}
    if columns == PID_COLUMNS:
        return PID_HEADERS.copy()
    if columns == "ABCDEFGHIJKLMNOPQRST":
        return REQUIRED_HEADERS
    raise ValueError("Unsupported source column scope")


def canonical_hash(value) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def review_hash(channel: str, cells: dict, formatted: dict, columns=LEGACY_COLUMNS) -> str:
    columns = channel_config(channel, columns)["content"]
    return canonical_hash({"channel": channel, "cells": {key: cells.get(key) for key in columns}, "formatted": {key: formatted.get(key) for key in columns}})


def identity_key(channel: str, cells: dict, columns=LEGACY_COLUMNS):
    sequence = cells.get(channel_config(channel, columns)["sequence"])
    if not cells.get("A") or not cells.get("B") or not sequence:
        return None
    return channel, str(cells["A"]), str(cells["B"]), str(sequence)


def _formatted_value(row, column):
    value = (row.get("formatted_cells") or {}).get(column, row["cells"].get(column))
    return "" if value is None else str(value)


def stage_tab(reader, sheet_id: int, *, tab_data=None) -> tuple[ImportBatch, bool]:
    tab = tab_data if tab_data is not None else reader.read_tab(sheet_id)
    if tab.sheet_id != sheet_id:
        raise ValueError("Adapter returned a different sheet ID")
    expected_headers = required_headers(tab.columns)
    configs = {channel: channel_config(channel, tab.columns) for channel in ("PID", "TTS")}
    active_channels = [channel for channel, config in configs.items() if config["text"] in tab.columns]
    if any(tab.headers.get(col) != name for col, name in expected_headers.items()):
        raise ValueError("Source header changed; mapping review required")
    row_numbers = [row["row_number"] for row in tab.rows]
    if any(not isinstance(number, int) or number < 1 for number in row_numbers) or len(set(row_numbers)) != len(row_numbers):
        raise ValueError("Invalid or duplicate source row locator")
    if any(number < 10 for number in row_numbers) and (set(range(1, 10)) - set(row_numbers)):
        raise ValueError("Partial source header rows are not allowed")

    for row in tab.rows:
        if not isinstance(row.get("cells"), dict):
            raise ValueError("Source row cells must be a mapping")
        if any(col not in tab.columns or len(col) != 1 for col in (*row["cells"], *row.get("formatted_cells", {}))):
            raise ValueError("Source row has an unexpected column")

    header_hash = canonical_hash(tab.headers)
    is_mock = isinstance(reader, MockSheetsReader)
    with transaction.atomic():
        source, _ = SourceConnection.objects.get_or_create(
            spreadsheet_id=tab.spreadsheet_id,
            defaults={"name": "ข้อมูลจำลอง" if is_mock else "Google Sheets", "is_mock": is_mock},
        )
        if source.is_mock != is_mock:
            raise ValueError("Source adapter type does not match registered source")
        mapping, _ = SourceMapping.objects.get_or_create(
            source=source, sheet_id=sheet_id, version=3 if tab.columns == GOOGLE_IMPORT_COLUMNS else 2 if tab.columns == PID_COLUMNS else 1,
            defaults={
                "sheet_title_observed": tab.title, "header_signature": header_hash,
                "field_columns": {column: column for column in expected_headers},
                "date_policy": "ISO fixture only; business parsing pending",
            },
        )
        if mapping.header_signature != header_hash:
            raise ValueError("Source header changed; mapping review required")
        previous_batch = ImportBatch.objects.filter(source=source, sheet_id=sheet_id, status="staged").order_by("-completed_at", "-started_at", "-id").first()
        latest = latest_row_snapshots(tab.spreadsheet_id, sheet_id) if not tab.full_scan else {}
        if not tab.full_scan:
            tab = replace(tab, rows=[row for row in tab.rows if row["row_number"] not in latest or latest[row["row_number"]].batch.coverage.get("columns") != tab.columns or any(
                row["cells"].get(col) != latest[row["row_number"]].raw_cells.get(col)
                or _formatted_value(row, col) != latest[row["row_number"]].formatted_cells.get(col, "")
                for col in tab.columns
            )])
        if not tab.full_scan and not tab.rows:
            if previous_batch is not None:
                return previous_batch, False
            if tab.fresh_row_numbers != frozenset():
                raise ValueError("No source baseline for an incremental refresh")
        snapshot_content = {"headers": tab.headers, "rows": [{"row_number": row["row_number"], "cells": row["cells"], "formatted_cells": row.get("formatted_cells")} for row in tab.rows]}
        if tab.full_scan:
            previous = list(RecordRevision.objects.select_related("source_snapshot__batch", "logical_record").filter(source_snapshot__batch=previous_batch, channel__in=active_channels)) if previous_batch else []
        else:
            previous = list(RecordRevision.objects.select_related("source_snapshot__batch", "logical_record").filter(
                source_snapshot_id__in=[snapshot.id for snapshot in latest.values()], channel__in=active_channels,
            ))
            snapshot_content["base_batch"] = str(previous_batch.id) if previous_batch else None
        snapshot_hash = canonical_hash(snapshot_content)
        now = timezone.now()
        batch, created = ImportBatch.objects.get_or_create(
            source=source, sheet_id=sheet_id, mapping=mapping, snapshot_hash=snapshot_hash,
            defaults={"started_at": now, "completed_at": now, "status": "staged", "coverage": {"mock": is_mock, "rows_read": len(tab.fresh_row_numbers) if tab.fresh_row_numbers is not None else len(tab.rows), "rows_carried": 0, "read_through_row": max(row_numbers, default=None), "full_scan": tab.full_scan, "columns": tab.columns, "channels": active_channels}},
        )
        if not created:
            return batch, False
        ignored = 0
        incoming = []
        for row in tab.rows:
            cells = row["cells"]
            raw = {col: cells.get(col) for col in tab.columns}
            observed_formatted = row.get("formatted_cells") or {}
            formatted = {col: "" if observed_formatted.get(col, raw[col]) is None else str(observed_formatted.get(col, raw[col])) for col in raw}
            read_at = datetime.fromisoformat(row["read_at"]) if row.get("read_at") else now
            snapshot = SourceRowSnapshot.objects.create(
                batch=batch, sheet_id=sheet_id, row_number=row["row_number"],
                raw_cells=raw, formatted_cells=formatted,
                source_cells={col: f"{col}{row['row_number']}" for col in raw},
                row_hash=canonical_hash({"raw": raw, "formatted": formatted}), read_at=read_at,
            )
            channels = [channel for channel in active_channels if row["row_number"] >= 10 and any(formatted.get(col, "").strip() for col in configs[channel]["presence"])]
            if not channels and row["row_number"] >= 10:
                ignored += 1
            for channel in channels:
                incoming.append((snapshot, channel, raw, formatted))

        old_hashes = {}
        old_keys = {}
        old_locators = {}
        for revision in previous:
            old_hashes.setdefault((revision.channel, revision.content_hash), []).append(revision)
            key = identity_key(revision.channel, revision.source_snapshot.raw_cells, snapshot_columns(revision.source_snapshot))
            if key:
                old_keys.setdefault(key, []).append(revision)
            old_locators[(revision.channel, revision.source_snapshot.row_number)] = revision
        new_hash_counts = {}
        new_key_counts = {}
        for _, channel, raw, formatted in incoming:
            content_hash = review_hash(channel, raw, formatted, tab.columns)
            new_hash_counts[(channel, content_hash)] = new_hash_counts.get((channel, content_hash), 0) + 1
            key = identity_key(channel, raw, tab.columns)
            if key:
                new_key_counts[key] = new_key_counts.get(key, 0) + 1

        matched_logical_ids = set()
        pending_reconciliation = 0
        for snapshot, channel, raw, formatted in incoming:
                config = configs[channel]
                content_hash = review_hash(channel, raw, formatted, tab.columns)
                hash_candidates = old_hashes.get((channel, content_hash), [])
                key = identity_key(channel, raw, tab.columns)
                key_candidates = old_keys.get(key, []) if key else []
                match = None
                if tab.full_scan and len(hash_candidates) == 1 and new_hash_counts[(channel, content_hash)] == 1:
                    match = hash_candidates[0]
                elif tab.full_scan and key and len(key_candidates) == 1 and new_key_counts[key] == 1:
                    match = key_candidates[0]
                if match is None and (not tab.full_scan or (not hash_candidates and not key_candidates)):
                    locator = old_locators.get((channel, snapshot.row_number))
                    if locator is not None:
                        old_cells = locator.source_snapshot.raw_cells
                        if old_cells.get("A") == raw.get("A") and old_cells.get("B") == raw.get("B"):
                            match = locator
                if match and match.logical_record_id in matched_logical_ids:
                    match = None
                if match:
                    logical = match.logical_record
                    matched_logical_ids.add(logical.id)
                    revision_no = match.revision_no + 1
                    if logical.current_accepted_revision_id and logical.current_accepted_revision.content_hash != content_hash:
                        logical.source_changed = True
                        logical.save(update_fields=["source_changed"])
                else:
                    ambiguous = tab.full_scan and (len(hash_candidates) > 1 or len(key_candidates) > 1)
                    logical = LogicalRecord.objects.create(channel=channel, reconciliation_status="pending" if ambiguous else "resolved")
                    revision_no = 1
                    if ambiguous:
                        pending_reconciliation += 1
                        ReconciliationCandidate.objects.create(
                            batch=batch, source_snapshot=snapshot, channel=channel, reason="ambiguous_identity",
                            candidate_logical_ids=[str(item.logical_record_id) for item in (hash_candidates or key_candidates)],
                        )
                reasons = ["employee_mapping_pending", "date_parse_pending"]
                if not formatted[config["text"]].strip():
                    reasons.append("missing_channel_text")
                RecordRevision.objects.create(
                    logical_record=logical, source_snapshot=snapshot, channel=channel,
                    revision_no=revision_no, content_hash=content_hash,
                    source_sequence=formatted[config["sequence"]] or None, raw_text=formatted[config["text"]] or None,
                    unknown_reason=", ".join(reasons),
                )
        for old in previous if tab.full_scan else []:
            if old.logical_record_id not in matched_logical_ids and old.logical_record.current_accepted_revision_id:
                old.logical_record.source_changed = True
                old.logical_record.save(update_fields=["source_changed"])
                ReconciliationCandidate.objects.create(
                    batch=batch, channel=old.channel, reason="missing_or_changed_source",
                    candidate_logical_ids=[str(old.logical_record_id)],
                )
                pending_reconciliation += 1
        batch.coverage["ignored_rows"] = ignored
        batch.coverage["reconciliation_pending"] = pending_reconciliation
        batch.save(update_fields=["coverage"])
        return batch, True
