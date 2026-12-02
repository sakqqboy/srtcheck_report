from copy import deepcopy
from datetime import date

import pytest
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, transaction
from django.utils import timezone

from app.employees.models import MonthlyShiftSchedule, ShiftScheduleRevision
from app.employees.services import local_users
from app.employees.shifts import (ROSTER, CoverageWarning, ScheduleConflict, ScheduleValidation,
                                 calendar_days, latest_revision, parse_schedule_month,
                                 report_schedule, save_schedule, validate_grid)
from app.reports.models import MonthlyWordReport
from app.reports.monthly_word import create_word_report, make_manifest, report_path
from tests.test_monthly_word import fixture_source

MONTH = date(2026, 10, 1)


def actors():
    people = local_users()
    return next(p for p in people if p.can_view_all_reports), next(p for p in people if not p.can_view_all_reports)


def grid_for(month=MONTH):
    return {p["key"]: {d["value"]: shift for d in calendar_days(month)}
            for p, shift in zip(ROSTER, ("1", "2", "3", "0", "4"))}


def form_for(grid, month=MONTH, version=0):
    return {"month": month.strftime("%Y-%m"), "version": str(version),
            **{f"shift_{key}_{day}": value for key, row in grid.items() for day, value in row.items()}}


def select(client, actor):
    session = client.session
    session["selected_employee_id"] = str(actor.pk)
    session.save()


def test_calendar_real_month_lengths_weekdays_and_strict_numeric_values():
    for month, length in [(date(2027, 2, 1), 28), (date(2028, 2, 1), 29), (date(2026, 11, 1), 30), (MONTH, 31)]:
        days = calendar_days(month)
        assert len(days) == length and days[-1]["number"] == length
        assert validate_grid(month, grid_for(month)) == []
    assert calendar_days(date(2026, 11, 1))[0]["weekday"] == "อา."
    assert calendar_days(date(2026, 11, 1))[1]["weekday"] == "จ."
    assert parse_schedule_month("2030-01") == date(2030, 1, 1)
    for raw in ("2569/11", "2026-13", "2026-1", "0001-01"):
        with pytest.raises(ValueError): parse_schedule_month(raw)
    for value in ("", "5", "-1", "1.0", "12", "e", "๑", " 1", 1, None):
        grid = grid_for(); grid["james"]["2026-10-01"] = value
        with pytest.raises(ScheduleValidation) as error: validate_grid(MONTH, grid)
        assert error.value.cells == ["shift_james_2026-10-01"]
    grid = grid_for(); grid["james"]["2026-11-01"] = "1"
    with pytest.raises(ValueError): validate_grid(MONTH, grid)


@pytest.mark.django_db
def test_complete_save_month_isolation_conflict_idempotency_and_immutable_history():
    reviewer, recorder = actors()
    grid = grid_for()
    with pytest.raises(PermissionDenied): save_schedule(MONTH, grid, recorder, 0)
    first, created = save_schedule(MONTH, grid, reviewer, 0)
    assert created and first.version == 1 and first.saved_by == reviewer
    assert first.roster[0]["full_name"] == "นายชัชนันท์ ไชยยะ"
    same, created = save_schedule(MONTH, grid, reviewer, 0)
    assert same.pk == first.pk and not created
    changed = deepcopy(grid); changed["ken"]["2026-10-01"] = "0"
    with pytest.raises(ScheduleConflict): save_schedule(MONTH, changed, reviewer, 0)
    second, _ = save_schedule(MONTH, changed, reviewer, 1)
    assert second.version == 2 and first.assignments["ken"]["2026-10-01"] == "4"
    with pytest.raises(DatabaseError), transaction.atomic():
        ShiftScheduleRevision.objects.filter(pk=first.pk).update(assignments={})
    with pytest.raises(DatabaseError), transaction.atomic():
        ShiftScheduleRevision.objects.filter(pk=first.pk).delete()
    next_month = date(2026, 11, 1)
    assert latest_revision(next_month) is None
    third, _ = save_schedule(next_month, grid_for(next_month), reviewer, 0)
    assert third.version == 1 and ShiftScheduleRevision.objects.count() == 3


@pytest.mark.django_db
def test_warning_happens_before_save_and_confirmation_is_bound_to_entire_grid():
    reviewer, _ = actors()
    grid = grid_for(); grid["james"]["2026-10-02"] = "4"; grid["tang"]["2026-10-02"] = "0"
    with pytest.raises(CoverageWarning) as error: save_schedule(MONTH, grid, reviewer, 0)
    assert error.value.missing == [{"date": "2026-10-02", "shifts": ["1", "2"]}]
    token = error.value.token
    assert not ShiftScheduleRevision.objects.exists() and not MonthlyShiftSchedule.objects.exists()
    changed = deepcopy(grid); changed["pond"]["2026-10-03"] = "0"
    with pytest.raises(CoverageWarning): save_schedule(MONTH, changed, reviewer, 0, token)
    with pytest.raises(CoverageWarning): save_schedule(MONTH, grid, reviewer, 0, "forged")
    saved, _ = save_schedule(MONTH, grid, reviewer, 0, token)
    assert saved.missing_shifts == error.value.missing and saved.version == 1
    with pytest.raises(ScheduleConflict): save_schedule(MONTH, changed, reviewer, 0, token)


@pytest.mark.django_db
def test_web_grid_order_permissions_validation_warning_confirmation_and_month_selection(client):
    url = "/shifts/"
    assert client.get(url).status_code == 302
    reviewer, recorder = actors()
    select(client, recorder)
    page = client.get(url, {"month": "2028-02"})
    assert page.status_code == 200 and len(page.context["days"]) == 29
    assert [p["name"] for p in page.context["rows"]] == ["เจม", "ตั้ง", "ปอน", "บัง", "เคณ"]
    assert not page.context["can_manage"] and 'data-shift-cell' not in page.content.decode()
    assert client.post(url, form_for(grid_for())).status_code == 403
    select(client, reviewer)
    page = client.get(url)
    assert page.context["month_value"] == timezone.localdate().strftime("%Y-%m")
    assert page["Cache-Control"] == "no-store"
    data = form_for(grid_for()); data["shift_ken_2026-10-01"] = "5"
    page = client.post(url, data)
    assert page.status_code == 400 and 'aria-invalid="true"' in page.content.decode()
    assert not ShiftScheduleRevision.objects.exists()
    data["shift_ken_2026-10-01"] = "0"; data["shift_james_2026-10-31"] = "0"
    page = client.post(url, data)
    assert page.status_code == 200 and page.context["warning_days"][0]["number"] == 31
    assert not ShiftScheduleRevision.objects.exists()
    data["confirmation"] = page.context["confirmation"]
    page = client.post(url, data, follow=True)
    assert page.status_code == 200 and page.context["revision"].version == 1
    assert page.context["rows"][0]["cells"][-1]["shift"] == "0"
    next_page = client.get(url, {"month": "2026-11"})
    assert next_page.context["filled"] == 0 and next_page.context["revision"] is None
    stale = form_for(grid_for()); stale["shift_ken_2026-10-02"] = "0"
    assert client.post(url, stale).status_code == 409


@pytest.mark.django_db
def test_report_uses_current_roster_without_old_overrides_holiday_filter_or_stale_save(client, tmp_path, settings):
    settings.MONTHLY_WORD_STORAGE = tmp_path
    reviewer, recorder = actors(); select(client, recorder)
    source = fixture_source()
    old = create_word_report(source, "", {"2026-10-01": "3"}, str(source["capture"].pk), {"PID:10": "4"})
    old_bytes = report_path(old).read_bytes()
    grid = grid_for()
    first, _ = save_schedule(MONTH, grid, reviewer, 0)
    assert report_schedule(MONTH, "เจม") == report_schedule(MONTH, "เจมส์")
    assert report_schedule(MONTH, "บัง") == report_schedule(MONTH, "บังนัน")
    assert report_schedule(MONTH, "ปอน") == report_schedule(MONTH, "ปอนด์")
    assert report_schedule(MONTH, "unmapped") is None
    page = client.get("/reports/monthly/word/", {"month": "2026-10", "recorder": "เจมส์"})
    assert page.context["days"][0]["shift"] == "1"
    assert not any(r["override"] for r in page.context["records"])
    form = {"month": "2026-10", "recorder": "เจมส์", "capture": str(source["capture"].id),
            "shift_2026-10-01": "1", "schedule_revision": str(first.pk)}
    assert client.post("/reports/monthly/word/generate", form).status_code == 302
    report = MonthlyWordReport.objects.exclude(pk=old.pk).get()
    assert all(r["shift"] == "1" for r in report.manifest["records"])
    assert report.manifest["shift_schedule"]["revision_id"] == str(first.pk)
    grid["james"]["2026-10-01"] = "0"; grid["ken"]["2026-10-01"] = "1"
    save_schedule(MONTH, grid, reviewer, 1)
    assert client.post("/reports/monthly/word/generate", form).status_code == 400
    page = client.get("/reports/monthly/word/", {"month": "2026-10", "recorder": "เจมส์"})
    assert page.context["days"][0]["shift"] == "0"
    assert "ตารางระบุวันหยุดแต่มีข้อมูลบันทึก" in page.content.decode()
    context = {key: page.context[key] for key in source}
    manifest = make_manifest(context, "", {"2026-10-01": "0"})
    assert len(manifest["records"]) == 6 and manifest["unassigned_records"] == 6
    assert manifest["pid"] == manifest["tts"] == 3
    assert report_path(old).read_bytes() == old_bytes
    report.refresh_from_db()
    assert report.manifest["shift_schedule"]["revision_id"] == str(first.pk)
