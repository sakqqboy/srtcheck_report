import csv
import io
import uuid

import pytest
from django.urls import reverse

from app.cause_patterns.models import CauseCollectionRun, CauseObservation
from app.cause_patterns.services import CollectionConflict, CsvSheetsReader, collect_latest, extract_reason
from app.cause_patterns.statistics import build_statistics
from app.employees.models import Employee
from app.imports.source_config import set_source_url


def test_extract_reason_keeps_literal_suffix_and_unknown():
    assert extract_reason("ขบวนล่าช้า เนื่องจาก รถจักรขัดข้อง  ระหว่างทาง") == (
        "รถจักรขัดข้อง  ระหว่างทาง", "รถจักรขัดข้อง ระหว่างทาง")
    assert extract_reason("ไม่มีคำระบุสาเหตุ") == (None, None)
    assert extract_reason("เนื่องจาก  ") == (None, None)
    assert extract_reason("ช้า เนื่องจากเหตุรอหลีกขบวนรถ\n\nTrain 31 delayed") == ("เหตุรอหลีกขบวนรถ", "เหตุรอหลีกขบวนรถ")
    assert extract_reason("เนื่องจาก รถจักรเสีย TRAIN 44 delayed") == ("รถจักรเสีย", "รถจักรเสีย")
    assert extract_reason("เนื่องจาก Train 44 delayed") == (None, None)
    assert extract_reason("เนื่องจาก Training ภาคสนาม") == ("Training ภาคสนาม", "Training ภาคสนาม")


def sheet_row(number, cells):
    return {"row_number": number, "cells": cells, "formatted_cells": {key: str(value) for key, value in cells.items()}}


def test_csv_reader_preserves_rows_after_empty_gap(monkeypatch):
    table = [[""] * 20 for _ in range(13)]
    table[9][0], table[9][4], table[9][6] = "คนแรก", "เนื่องจาก เหตุหนึ่ง", "1"
    table[12][0], table[12][4], table[12][6] = "คนถัดไป", "เนื่องจาก เหตุสอง", "2"
    output = io.StringIO()
    csv.writer(output).writerows(table)

    class Response:
        content = output.getvalue().encode()
        headers = {"Content-Type": "text/csv; charset=utf-8"}

        def raise_for_status(self):
            return None

    monkeypatch.setattr("app.cause_patterns.services.requests.get", lambda *args, **kwargs: Response())
    rows, digest = CsvSheetsReader("synthetic").read_all(91)
    assert len(rows) == 13 and not rows[11]["cells"] and rows[13]["cells"]["E"] == "เนื่องจาก เหตุสอง"
    assert len(digest) == 64


@pytest.mark.django_db
def test_manual_collection_includes_all_recorders_and_unknowns():
    setting = set_source_url("https://docs.google.com/spreadsheets/d/cause-test/edit?gid=91", 0)
    actor = Employee.objects.get(display_name="เคณ")
    data = {n: sheet_row(n, {"F": n - 2, "G": f"ความหมาย {n}"}) for n in range(3, 9)}
    data.update({
        10: sheet_row(10, {"A": "เคณ", "B": "20/10/2569", "E": "ล่าช้า เนื่องจาก รถจักรขัดข้อง", "G": 2}),
        11: sheet_row(11, {"A": "ปอนด์", "B": "21/10/2569", "E": "ล่าช้า เนื่องจาก รถจักรขัดข้อง", "G": 2}),
        12: sheet_row(12, {"A": "ตั้ง", "E": "ไม่มีเหตุ", "G": 9}),
        13: sheet_row(13, {"N": "ประกาศ TTS อย่างเดียว"}),
        3901: sheet_row(3901, {"Q": "สูตรประกอบ"}),
    })

    class Reader:
        def read_all(self, sheet_id):
            assert sheet_id == 91
            return data, "a" * 64

    key = uuid.uuid4()
    run, created = collect_latest(actor=actor, expected_version=setting.lock_version, idempotency_key=key, reader_factory=lambda _: Reader())
    assert created and run.observation_count == 4
    assert list(run.master.codes.order_by("code").values_list("code", flat=True)) == [1, 2, 3, 4, 5, 6]
    observations = list(run.observations.order_by("row_number"))
    assert [item.recorder_raw for item in observations] == ["เคณ", "ปอนด์", "ตั้ง", None]
    assert [item.code for item in observations] == [2, 2, None, None]
    assert observations[0].reason_key == observations[1].reason_key == "รถจักรขัดข้อง"
    assert observations[2].reason_key is None and observations[2].unknown_reason
    assert observations[0].row_hash and observations[0].read_at and observations[0].formatted_cells["E"]
    assert observations[0].source_cells["E"] == "E10" and observations[0].source_cells["G"] == "G10"
    again, created = collect_latest(actor=actor, expected_version=setting.lock_version, idempotency_key=key, reader_factory=lambda _: 1 / 0)
    assert not created and again.id == run.id and CauseObservation.objects.count() == 4


@pytest.mark.django_db
def test_incomplete_master_aborts_without_partial_write():
    setting = set_source_url("https://docs.google.com/spreadsheets/d/cause-test/edit?gid=91", 0)
    actor = Employee.objects.get(display_name="เคณ")

    class Reader:
        def read_all(self, sheet_id):
            return {3: sheet_row(3, {"F": "bad", "G": "คำอธิบาย"})}, "b" * 64

    with pytest.raises(CollectionConflict):
        collect_latest(actor=actor, expected_version=setting.lock_version, idempotency_key=uuid.uuid4(), reader_factory=lambda _: Reader())
    assert CauseCollectionRun.objects.count() == 0


@pytest.mark.django_db
def test_changed_csv_aborts_without_partial_write():
    setting = set_source_url("https://docs.google.com/spreadsheets/d/cause-test/edit?gid=91", 0)
    actor = Employee.objects.get(display_name="เคณ")
    data = {n: sheet_row(n, {"F": n - 2, "G": f"เหตุ {n}"}) for n in range(3, 9)}
    data[10] = sheet_row(10, {"A": "เคณ", "E": "เนื่องจาก ขัดข้อง", "G": 2})

    class Reader:
        calls = 0

        def read_all(self, sheet_id):
            self.calls += 1
            return data, str(self.calls) * 64

    with pytest.raises(CollectionConflict, match="เปลี่ยนระหว่างอ่าน"):
        collect_latest(actor=actor, expected_version=setting.lock_version, idempotency_key=uuid.uuid4(), reader_factory=lambda _: Reader())
    assert CauseCollectionRun.objects.count() == 0


@pytest.mark.django_db
def test_management_page_is_ken_only(client):
    ken = Employee.objects.get(display_name="เคณ")
    other = Employee.objects.exclude(pk=ken.pk).filter(active=True).first()
    session = client.session
    session["selected_employee_id"] = str(other.pk)
    session.save()
    assert client.get(reverse("cause_patterns_index")).status_code == 404
    assert client.post(reverse("cause_patterns_collect"), {}).status_code == 404
    assert "cause-patterns/" not in client.get(reverse("sources_page")).content.decode("utf-8")
    session = client.session
    session["selected_employee_id"] = str(ken.pk)
    session.save()
    assert client.get(reverse("cause_patterns_index")).status_code == 200
    assert "cause-patterns/" in client.get(reverse("sources_page")).content.decode("utf-8")


@pytest.mark.django_db
def test_monthly_and_yearly_statistics_use_latest_tab_run_and_reparse_old_text(client):
    setting = set_source_url("https://docs.google.com/spreadsheets/d/cause-test/edit?gid=91", 0)
    actor = Employee.objects.get(display_name="เคณ")
    master = {n: sheet_row(n, {"F": n - 2, "G": f"ความหมาย {n}"}) for n in range(3, 9)}
    records = {
        10: sheet_row(10, {"A": "เคณ", "B": "01/10/2569", "E": "เนื่องจาก เหตุเก่า\nTrain 10 delayed", "G": 1}),
        11: sheet_row(11, {"A": "ปอนด์", "B": "02/10/2569", "E": "เนื่องจาก เหตุ ก\nTrain 11 delayed", "G": 1}),
        12: sheet_row(12, {"A": "เจมส์", "B": "03/11/2569", "E": "เนื่องจาก เหตุ ข\nTrain 12 delayed", "G": 1}),
        13: sheet_row(13, {"A": "ตั้ง", "B": "ไม่ทราบ", "E": "เนื่องจาก เหตุ ค\nTrain 13 delayed", "G": 1}),
        14: sheet_row(14, {"A": "บังนัน", "B": "04/10/2569", "E": "เนื่องจาก เหตุอื่น\nTrain 14 delayed", "G": 9}),
    }

    class Reader:
        def read_all(self, sheet_id):
            return {**master, **records}, "c" * 64

    first, _ = collect_latest(actor=actor, expected_version=setting.lock_version, idempotency_key=uuid.uuid4(), reader_factory=lambda _: Reader())
    first_row = first.observations.get(row_number=10)
    first_row.reason_key = "เหตุเก่า Train 10 delayed"  # legacy parse stays untouched by reporting
    first_row.save(update_fields=["reason_key"])
    records[10] = sheet_row(10, {"A": "เคณ", "B": "01/10/2569", "E": "เนื่องจาก เหตุ ก\nTrain 10 delayed", "G": 1})
    second, _ = collect_latest(actor=actor, expected_version=setting.lock_version, idempotency_key=uuid.uuid4(), reader_factory=lambda _: Reader())
    second.observations.filter(row_number=10).update(reason_key="เหตุ ก Train 10 delayed")

    month = build_statistics(period="month", year="2569", month="10")
    assert month["selected_rows"] == 3 and month["reason_rows"] == 2 and month["unknown_codes"] == 1
    assert month["unknown_dates"] == 1 and month["source_count"] == 1
    code_one = next(group for group in month["groups"] if group["code"] == 1)
    assert code_one["total"] == 2 and code_one["top_reasons"][0]["text"] == "เหตุ ก"
    assert code_one["top_reasons"][0]["count"] == 2, code_one
    year = build_statistics(period="year", year="2026")
    assert year["selected_rows"] == 4 and year["reason_rows"] == 3
    all_time = build_statistics(period="all")
    assert all_time["selected_rows"] == 5 and all_time["reason_rows"] == 4
    assert CauseObservation.objects.filter(run=first, row_number=10).get().reason_key == "เหตุเก่า Train 10 delayed"

    session = client.session
    session["selected_employee_id"] = str(actor.pk)
    session.save()
    response = client.get(reverse("cause_patterns_index"), {"period": "month", "year": "2026", "month": "10"})
    assert response.status_code == 200 and response.context["statistics"]["selected_rows"] == 3
    assert "เหตุ ก" in response.content.decode("utf-8")
