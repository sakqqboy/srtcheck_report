from urllib.parse import unquote

import pytest

from app.imports.adapters import GoogleSheetsReader, SheetsUnavailable


class FakeResponse:
    status_code = 200

    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, changed=False):
        self.changed = changed
        self.chunk_reads = 0
        self.ranges = []

    def get(self, url, params, timeout):
        assert timeout == 20
        decoded = unquote(url)
        if "/values/" not in decoded:
            return FakeResponse({"sheets": [{"properties": {"sheetId": 900001, "title": "ข้อมูลจำลอง", "sheetType": "GRID", "gridProperties": {"rowCount": 11}}}]})
        self.ranges.append(decoded.split("/values/", 1)[1])
        if "A9:O9" in decoded:
            headers = ["ชื่อ", "วัน/เดือน/ปี", "จำนวนประกาศ", "เลขขบวน", "PID", "เวลาแจ้งประกาศ", "G", "สาย", "", "", "", "จำนวนเหตุ", "TTS", "เวลาแจ้งเหตุT", "ช้า\n (นาที)"]
            return FakeResponse({"values": [headers]})
        assert "A10:O11" in decoded
        if params["valueRenderOption"] == "FORMULA":
            self.chunk_reads += 1
            value = "changed" if self.changed and self.chunk_reads == 2 else "ข้อมูลจำลอง PID"
            return FakeResponse({"values": [["คนตัวอย่าง", "2026-10-17", 1, "37", value, "08:00", "1", "ใต้", "ignore-I", "ignore-J", "ignore-K", "2", "เหตุ TTS", "09:00", "0"]]})
        return FakeResponse({"values": [["คนตัวอย่าง", "17/10/2569", "1", "37", "ข้อมูลจำลอง PID", "08:00", "1", "ใต้", "ignore-I", "ignore-J", "ignore-K", "2", "เหตุ TTS", "09:00", "0"]]})


def reader(session):
    instance = GoogleSheetsReader.__new__(GoogleSheetsReader)
    instance.session = session
    instance.spreadsheet_id = "allowed-id"
    instance.base_url = "https://sheets.googleapis.com/v4/spreadsheets/allowed-id"
    return instance


def test_google_adapter_preserves_raw_formatted_and_tab_locator():
    session = FakeSession()
    tab = reader(session).read_tab(900001)
    assert tab.sheet_id == 900001
    assert tab.rows[0]["row_number"] == 10
    assert tab.rows[0]["cells"]["E"] == "ข้อมูลจำลอง PID"
    assert set(tab.headers) == set(tab.rows[0]["cells"]) == set(tab.rows[0]["formatted_cells"]) == set("ABCDEFGHLMNO")
    assert all(":O" in cell_range for cell_range in session.ranges)
    assert tab.rows[0]["formatted_cells"]["B"] == "17/10/2569"
    assert tab.rows[0]["cells"]["M"] == "เหตุ TTS"
    assert tab.rows[0]["cells"]["O"] == "0"
    assert tab.rows[0]["read_at"]


def test_google_adapter_rejects_inconsistent_scan():
    with pytest.raises(SheetsUnavailable, match="changed during scan"):
        reader(FakeSession(changed=True)).read_tab(900001)
