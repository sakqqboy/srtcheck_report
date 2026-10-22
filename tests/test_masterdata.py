import io

import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from openpyxl import Workbook

from app.masterdata.models import CauseReference, MasterQualityIssue, MasterVersion, StationReference, TrainReference
from app.masterdata.services import activate_master, preview_master


def workbook_bytes():
    workbook = Workbook()
    cause = workbook.active
    cause.title = "ศูนย์เหตุ"
    cause["A7"] = "เหตุหลักจำลอง"
    cause["B7"] = "Synthetic main cause"
    cause.merge_cells("D8:D9")
    cause["D8"] = 1
    cause["E8"] = "สาเหตุจำลองหนึ่ง"
    cause["E9"] = "สาเหตุจำลองสอง"
    train = workbook.create_sheet("ขบวนรถ")
    train["A3"] = 37
    train["B3"] = "ด่วน"
    train["D3"] = 37
    train["E3"] = "เร็ว"
    train["P3"] = 486
    train["Q3"] = "ใต้"
    train["R3"] = "รวม"
    train["P4"] = 912
    train["Q4"] = "ใต้"
    train["R4"] = "นำเที่ยว"
    train["P5"] = 999
    station = workbook.create_sheet("จอรหัสสถานี")
    station["A3"] = "สจ."
    station.merge_cells("B3:B4")
    station["B3"] = "สถานีจำลอง"
    station["C3"] = "001"
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


@pytest.mark.django_db
def test_preview_reads_all_blocks_and_keeps_uncertainty(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "BASE_DIR", tmp_path)
    data = workbook_bytes()
    version, created = preview_master(data)
    assert created
    assert MasterVersion.objects.count() == 1
    assert TrainReference.objects.filter(version=version).count() == 5
    assert TrainReference.objects.get(version=version, train_no="486").route == "ใต้"
    assert TrainReference.objects.get(version=version, train_no="912").train_type == "นำเที่ยว"
    unknown = TrainReference.objects.get(version=version, train_no="999")
    assert unknown.route is None and unknown.train_type is None
    assert unknown.source_cells == ["P5", "Q5", "R5"]
    assert StationReference.objects.filter(version=version).count() == 1
    assert CauseReference.objects.filter(version=version, kind="detail", group_code="1").count() == 2
    assert MasterQualityIssue.objects.filter(version=version, code="TRAIN_CONFLICT").exists()
    assert (tmp_path / "private" / version.object_key).read_bytes() == data
    same, created_again = preview_master(data)
    assert not created_again and same.id == version.id


@pytest.mark.django_db
def test_master_conflict_requires_review_and_stale_activation_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "BASE_DIR", tmp_path)
    version, _ = preview_master(workbook_bytes())
    with pytest.raises(ValueError, match="explicit review"):
        activate_master(version.id, None)
    activate_master(version.id, None, acknowledge_conflicts=True)
    assert MasterVersion.objects.get(id=version.id).status == "active"
    with pytest.raises(ValueError, match="changed"):
        activate_master(version.id, None, acknowledge_conflicts=True)


@pytest.mark.django_db
def test_rejects_missing_sheets_without_database_change(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "BASE_DIR", tmp_path)
    wb = Workbook()
    output = io.BytesIO()
    wb.save(output)
    with pytest.raises(ValueError, match="three expected sheets"):
        preview_master(output.getvalue())
    assert MasterVersion.objects.count() == 0


@pytest.mark.django_db
def test_local_upload_preview_and_activation_require_conflict_acknowledgement(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "BASE_DIR", tmp_path)
    upload = SimpleUploadedFile("synthetic.xlsx", workbook_bytes(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response = client.post(reverse("master_upload"), {"file": upload}, follow=True)
    assert response.status_code == 200
    assert MasterVersion.objects.count() == 1
    version = MasterVersion.objects.get()
    activate_url = reverse("master_activate", args=[version.id])
    client.post(activate_url, {"expected_active_id": ""})
    version.refresh_from_db()
    assert version.status == "preview"
    client.post(activate_url, {"expected_active_id": "", "acknowledge_conflicts": "on"})
    version.refresh_from_db()
    assert version.status == "active"
