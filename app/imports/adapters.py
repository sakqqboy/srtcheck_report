"""Read-only source adapters. Live Google access belongs to a later phase."""

import csv
import io
import json
import os
import re
from dataclasses import dataclass
from datetime import date
from itertools import groupby
from pathlib import Path
from typing import Protocol
from urllib.parse import quote, unquote

import requests

from django.conf import settings
from django.utils import timezone

from .schema import GOOGLE_IMPORT_COLUMNS, GOOGLE_READ_COLUMNS


@dataclass(frozen=True)
class TabData:
    spreadsheet_id: str
    sheet_id: int
    title: str
    headers: dict[str, str]
    rows: list[dict]
    columns: str = "ABCDEFGHIJKLMNOPQRST"
    full_scan: bool = True
    fresh_row_numbers: frozenset[int] | None = None


class SheetsReader(Protocol):
    def list_tabs(self) -> list[dict]: ...

    def read_tab(self, sheet_id: int) -> TabData: ...


class MockSheetsReader:
    """Synthetic fixture only; never makes a network request."""

    def __init__(self, fixture_path: Path | None = None):
        self.fixture_path = fixture_path or settings.BASE_DIR / "tests" / "fixtures" / "mock_sheets.json"

    def _load(self) -> dict:
        return json.loads(self.fixture_path.read_text(encoding="utf-8"))

    def list_tabs(self) -> list[dict]:
        data = self._load()
        return [{"sheet_id": tab["sheet_id"], "title": tab["title"]} for tab in data["tabs"]]

    def read_tab(self, sheet_id: int) -> TabData:
        data = self._load()
        tab = next((tab for tab in data["tabs"] if tab["sheet_id"] == sheet_id), None)
        if tab is None:
            raise ValueError("Unknown mock sheet ID")
        return TabData(data["spreadsheet_id"], sheet_id, tab["title"], tab["headers"], tab["rows"])


class SheetsUnavailable(Exception):
    pass


def read_csv_export(spreadsheet_id, sheet_id, cell_range=None):
    url = f"https://docs.google.com/spreadsheets/d/{quote(spreadsheet_id, safe='')}/export"
    params = {"format": "csv", "gid": sheet_id}
    if cell_range:
        params["range"] = cell_range
    try:
        response = requests.get(url, params=params, timeout=45)
        response.raise_for_status()
        if not response.headers.get("Content-Type", "").lower().startswith("text/csv") or len(response.content) > 20_000_000:
            raise SheetsUnavailable("Google Sheets ไม่ส่งไฟล์ CSV ของแท็บที่เลือก")
        lines = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"), newline=""), strict=True))
    except (requests.RequestException, UnicodeError, csv.Error) as exc:
        raise SheetsUnavailable("อ่าน CSV ล่าสุดจาก Google Sheets ไม่สำเร็จ") from exc
    return response, lines


class GvizSheetsReader:
    """Read the link-accessible sheet through its read-only web data endpoint.

    Google Visualization can omit rows from a large range. A short result is
    split until each returned value has an unambiguous source row number.
    """

    _date_value = re.compile(r"Date\((\d{4}),(\d{1,2}),(\d{1,2})\)")

    def __init__(self, spreadsheet_id: str, previous_batch=None, target_date=None, selected_actor=None):
        from .source_config import current_source

        source = current_source()
        if source is None or source.spreadsheet_id != spreadsheet_id:
            raise ValueError("URL ของ Google Sheets ไม่ตรงกับการตั้งค่าปัจจุบัน")
        self.spreadsheet_id = spreadsheet_id
        self.sheet_id = source.sheet_id
        self.previous_batch = previous_batch
        self.sheet_title = previous_batch.mapping.sheet_title_observed if previous_batch else f"แท็บ {self.sheet_id}"
        self.target_date = target_date
        self.selected_actor = selected_actor
        self.refreshed_row_numbers = set()
        self.base_url = f"https://docs.google.com/spreadsheets/d/{quote(spreadsheet_id, safe='')}/gviz/tq"

    def _request_range(self, start, end):
        try:
            response = requests.get(
                self.base_url,
                params={"gid": self.sheet_id, "range": f"A{start}:O{end}", "headers": 0, "tqx": "out:json"},
                timeout=45,
            )
            response.raise_for_status()
            body = response.text
            first = body.find("{")
            if first < 0:
                raise ValueError("No data response")
            payload, _ = json.JSONDecoder().raw_decode(body[first:])
            if payload.get("status") != "ok":
                raise ValueError("Google returned a data error")
            table = payload.get("table") or {}
            if len(table.get("cols", [])) > len(GOOGLE_READ_COLUMNS):
                raise ValueError("Unexpected source column count")
            rows = table.get("rows", [])
            if not isinstance(rows, list) or len(rows) > end - start + 1:
                raise ValueError("Invalid source row count")
            return rows
        except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
            raise SheetsUnavailable("อ่านข้อมูลปัจจุบันจากหน้า Google Sheets ไม่สำเร็จ") from exc

    @classmethod
    def _decode_cell(cls, cell):
        if not cell or cell.get("v") is None:
            return None, ""
        value = cell["v"]
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if isinstance(value, str):
            match = cls._date_value.fullmatch(value)
            if match:
                year, zero_month, day = map(int, match.groups())
                value = (date(year, zero_month + 1, day) - date(1899, 12, 30)).days
        formatted = cell.get("f")
        return value, str(formatted if formatted is not None else value)

    def _decode_row(self, row_number, row):
        cells = row.get("c") or []
        if len(cells) > len(GOOGLE_READ_COLUMNS):
            raise SheetsUnavailable("Google Sheets ส่งจำนวนคอลัมน์ไม่ถูกต้อง")
        raw, formatted = {}, {}
        for column in GOOGLE_IMPORT_COLUMNS:
            index = ord(column) - ord("A")
            value, display = self._decode_cell(cells[index] if index < len(cells) else None)
            if value is not None:
                raw[column] = value
            if display:
                formatted[column] = display
        return {"row_number": row_number, "cells": raw, "formatted_cells": formatted}

    def _exact_range(self, start, end):
        if start > end:
            return {}
        rows = self._request_range(start, end)
        span = end - start + 1
        if len(rows) == span:
            return {start + offset: self._decode_row(start + offset, row) for offset, row in enumerate(rows)}
        if len(rows) == 0:
            return {}
        if start == end:
            raise SheetsUnavailable("ระบุพิกัดแถวจาก Google Sheets ไม่ได้")
        count = len(rows)
        prefix = self._request_range(start, start + count - 1)
        if prefix == rows:
            return {start + offset: self._decode_row(start + offset, row) for offset, row in enumerate(rows)}
        suffix_start = end - count + 1
        suffix = self._request_range(suffix_start, end)
        if suffix == rows:
            return {suffix_start + offset: self._decode_row(suffix_start + offset, row) for offset, row in enumerate(rows)}
        middle = (start + end) // 2
        return {**self._exact_range(start, middle), **self._exact_range(middle + 1, end)}

    def _operator_row_numbers(self):
        from .selection import matches_operator_day

        # CSV retains physical row positions, including internal blank lines.
        response, lines = read_csv_export(self.spreadsheet_id, self.sheet_id, "A9:B")
        if (not lines or lines[0] != ["ชื่อ", "วัน/เดือน/ปี"] or len(lines) > 100_000 - 8
                or any(len(line) > 2 for line in lines)):
            raise SheetsUnavailable("ตรวจพิกัดคอลัมน์ชื่อและวันที่ของแท็บที่เลือกไม่ได้")
        if self.previous_batch is None:
            disposition = response.headers.get("Content-Disposition", "")
            filename = re.search(r"filename\*=UTF-8''([^;]+)", disposition, re.IGNORECASE)
            # Sheets exports a filename of the form "<workbook> - <tab>.csv".
            parts = unquote(filename[1]).removesuffix(".csv").split(" - ") if filename else []
            if len(parts) == 2 and parts[1]:
                self.sheet_title = parts[1]
        return {
            number for number, line in enumerate(lines[1:], 10)
            if matches_operator_day(dict(zip("AB", line)), self.selected_actor, self.target_date)
        }

    def _read_selected_rows(self, numbers):
        rows = {}
        for _, group in groupby(enumerate(sorted(numbers)), key=lambda item: item[1] - item[0]):
            block = [number for _, number in group]
            rows.update(self._exact_range(block[0], block[-1]))
        return rows

    def _scan_from_existing(self):
        from .latest import latest_row_snapshots
        from .selection import matches_operator_day

        old_rows = latest_row_snapshots(self.spreadsheet_id, self.sheet_id)
        known_numbers = {
            n for n, row in old_rows.items()
            if matches_operator_day(row.formatted_cells, self.selected_actor, self.target_date)
        }
        numbers = self._operator_row_numbers()
        if known_numbers - numbers:
            raise SheetsUnavailable("ชื่อผู้บันทึกหรือวันที่ของแถววันนี้เปลี่ยน หรือ Google Sheets ไม่ส่งแถวเดิม กรุณาตรวจในชีต")
        selected_rows = self._read_selected_rows(numbers)
        if selected_rows.keys() != numbers:
            raise SheetsUnavailable("Google Sheets ไม่ส่งข้อมูลบางแถวของผู้บันทึกที่เลือก อาจมีตัวกรองซ่อนแถวอยู่")
        if any(not matches_operator_day(row["formatted_cells"], self.selected_actor, self.target_date) for row in selected_rows.values()):
            raise SheetsUnavailable("ชื่อผู้บันทึกหรือวันที่เปลี่ยนระหว่างอ่าน กรุณาลองใหม่")
        self.refreshed_row_numbers = set(selected_rows)
        changed_numbers = []
        for n, row in selected_rows.items():
            old = old_rows.get(n)
            if old is None or old.batch.coverage.get("columns") != GOOGLE_IMPORT_COLUMNS or any(
                row["cells"].get(col) != old.raw_cells.get(col)
                or row["formatted_cells"].get(col, "") != old.formatted_cells.get(col, "")
                for col in GOOGLE_IMPORT_COLUMNS
            ):
                changed_numbers.append(n)
        if changed_numbers:
            verification = self._read_selected_rows(changed_numbers)
            if any(n not in verification for n in changed_numbers):
                raise SheetsUnavailable("Google Sheets ไม่ส่งแถวที่เพิ่งเปลี่ยน กรุณาลองใหม่")
            for n in changed_numbers:
                selected_rows[n] = verification[n]
            if any(not matches_operator_day(selected_rows[n]["formatted_cells"], self.selected_actor, self.target_date) for n in changed_numbers):
                raise SheetsUnavailable("ข้อมูลชื่อผู้บันทึกหรือวันที่เปลี่ยนระหว่างอ่าน กรุณาลองใหม่")
        read_at = timezone.now().isoformat()
        return [{**selected_rows[n], "read_at": read_at} for n in sorted(changed_numbers)]

    def read_tab(self, sheet_id: int) -> TabData:
        if sheet_id != self.sheet_id:
            raise ValueError("Google Sheets tab ID ไม่ตรงกับ URL ที่ตั้งค่า")
        header_rows = self._exact_range(9, 9)
        if 9 not in header_rows:
            raise SheetsUnavailable("อ่านหัวคอลัมน์ของ Google Sheets ไม่ได้")
        headers = {column: header_rows[9]["formatted_cells"].get(column, "") for column in GOOGLE_IMPORT_COLUMNS}
        rows = self._scan_from_existing()
        return TabData(
            self.spreadsheet_id, sheet_id, self.sheet_title,
            headers, rows, columns=GOOGLE_IMPORT_COLUMNS, full_scan=False,
            fresh_row_numbers=frozenset(self.refreshed_row_numbers),
        )


class GoogleSheetsReader:
    """Read-only Google API adapter; requires explicit local environment settings."""

    scope = "https://www.googleapis.com/auth/spreadsheets.readonly"

    def __init__(self, spreadsheet_id: str):
        from .source_config import current_source

        allowed = {item.strip() for item in os.getenv("GOOGLE_SPREADSHEET_ALLOWLIST", "").split(",") if item.strip()}
        configured = current_source()
        if configured:
            allowed.add(configured.spreadsheet_id)
        credential_path = os.getenv("GOOGLE_CREDENTIALS_REF")
        if spreadsheet_id not in allowed:
            raise ValueError("ยังไม่ได้อนุญาตให้เว็บอ่าน Google Sheets URL นี้")
        if not credential_path:
            raise SheetsUnavailable("เว็บ local ยังอ่าน Google Sheets สดจาก URL นี้ไม่ได้ ข้อมูลที่นำเข้าล่าสุดยังอยู่ในฐานข้อมูล")
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2 import service_account

        try:
            credentials = service_account.Credentials.from_service_account_file(credential_path, scopes=[self.scope])
        except (OSError, ValueError) as exc:
            raise SheetsUnavailable("อ่าน credential สำหรับ Google Sheets ไม่ได้") from exc
        self.session = AuthorizedSession(credentials)
        self.spreadsheet_id = spreadsheet_id
        self.base_url = f"https://sheets.googleapis.com/v4/spreadsheets/{quote(spreadsheet_id, safe='')}"

    def _get(self, suffix: str, params: dict):
        try:
            response = self.session.get(self.base_url + suffix, params=params, timeout=20)
        except Exception as exc:
            raise SheetsUnavailable("Google Sheets could not be reached") from exc
        if response.status_code == 403:
            raise SheetsUnavailable("Google Sheets access denied (403)")
        if response.status_code == 429:
            raise SheetsUnavailable("Google Sheets rate limit (429)")
        if response.status_code >= 400:
            raise SheetsUnavailable(f"Google Sheets returned HTTP {response.status_code}")
        return response.json()

    def list_tabs(self) -> list[dict]:
        payload = self._get("", {"fields": "sheets.properties(sheetId,title,sheetType,gridProperties)"})
        return [
            {"sheet_id": sheet["properties"]["sheetId"], "title": sheet["properties"]["title"], "row_count": sheet["properties"].get("gridProperties", {}).get("rowCount", 0)}
            for sheet in payload.get("sheets", []) if sheet.get("properties", {}).get("sheetType") == "GRID"
        ]

    def _values(self, title: str, cell_range: str, render: str):
        a1 = f"'{title.replace(chr(39), chr(39) * 2)}'!{cell_range}"
        payload = self._get(f"/values/{quote(a1, safe='')}", {"valueRenderOption": render, "majorDimension": "ROWS"})
        return payload.get("values", [])

    def read_tab(self, sheet_id: int) -> TabData:
        tab = next((tab for tab in self.list_tabs() if tab["sheet_id"] == sheet_id), None)
        if tab is None:
            raise ValueError("Unknown Google sheet ID")
        if tab["row_count"] > 100_000:
            raise ValueError("Sheet exceeds configured local scan limit")
        title = tab["title"]
        header_values = self._values(title, "A9:O9", "FORMATTED_VALUE")
        headers = {col: str(header_values[0][index]) if header_values and len(header_values[0]) > index else "" for index, col in ((ord(col) - ord("A"), col) for col in GOOGLE_IMPORT_COLUMNS)}
        ranges = [(start, min(start + 499, tab["row_count"])) for start in range(10, tab["row_count"] + 1, 500)]
        rows = []
        raw_chunks = []
        formatted_chunks = []
        for start, end in ranges:
            cell_range = f"A{start}:O{end}"
            raw_values = self._values(title, cell_range, "FORMULA")
            formatted_values = self._values(title, cell_range, "FORMATTED_VALUE")
            raw_chunks.append(raw_values)
            formatted_chunks.append(formatted_values)
            read_at = timezone.now().isoformat()
            for offset in range(max(len(raw_values), len(formatted_values))):
                raw_line = raw_values[offset] if offset < len(raw_values) else []
                formatted_line = formatted_values[offset] if offset < len(formatted_values) else []
                if not raw_line and not formatted_line:
                    continue
                rows.append({
                    "row_number": start + offset,
                    "cells": {col: raw_line[index] for index, col in ((ord(col) - ord("A"), col) for col in GOOGLE_IMPORT_COLUMNS) if index < len(raw_line)},
                    "formatted_cells": {col: formatted_line[index] for index, col in ((ord(col) - ord("A"), col) for col in GOOGLE_IMPORT_COLUMNS) if index < len(formatted_line)},
                    "read_at": read_at,
                })
        if self._values(title, "A9:O9", "FORMATTED_VALUE") != header_values:
            raise SheetsUnavailable("Google Sheets header changed during scan")
        for (start, end), first_read, first_formatted in zip(ranges, raw_chunks, formatted_chunks):
            if self._values(title, f"A{start}:O{end}", "FORMULA") != first_read or self._values(title, f"A{start}:O{end}", "FORMATTED_VALUE") != first_formatted:
                raise SheetsUnavailable("Google Sheets changed during scan; retry")
        return TabData(self.spreadsheet_id, sheet_id, title, headers, rows, columns=GOOGLE_IMPORT_COLUMNS)
