from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from django.db import DatabaseError, transaction
from django.utils import timezone

from app.employees.services import local_users
from app.reports.models import MonthlyCapture, MonthlyForecast, MonthlyForecastEvaluation
from app.reports.monthly import (aggregate, build_dashboard, capture_source, evaluate_forecast,
                                 forecast_history, month_shift, records_for, save_forecast, save_forecast_set)

TZ = ZoneInfo("Asia/Bangkok")


def payload(month, *, legacy=False, text="ข. 31 ล่าช้า 30 นาที", delay="40", recorder="คนทดสอบ", read_at=None):
    header = ["ชื่อ", "วันที่", "จำนวนประกาศ", "เลขขบวน", "PID", "เวลาแจ้งประกาศ", "G", "สาย", "เช็ค", "สถานะ", "คอลัมน์ 11"]
    if legacy:
        header.append("อีกคอลัมน์")
    header += ["จำนวนเหตุ", "TTS", "เวลาแจ้งเหตุT", "ช้า\n (นาที)"]
    data = [recorder, f"1/{month.month}/{month.year + 543}", "99", "31/45", text, "07:30", "1", "ใต้", "", "", ""]
    if legacy:
        data.append("")
    data += ["90", "ข. 31 ล่าช้า 40 นาที", "08.00", delay]
    return {"spreadsheet_id": "monthly-test-source", "sheet_id": month.month, "title": f"เดือน {month.month}",
            "read_at": (read_at or datetime(2026, 11, 17, 12, tzinfo=TZ)).isoformat(), "rows": [[""] for _ in range(8)] + [header, data]}


@pytest.mark.django_db
def test_layouts_counts_unknown_values_multiplicity_and_provenance():
    october = date(2026, 10, 1)
    p = payload(october, legacy=True, delay="28 (เพิ่ม5)")
    p["rows"].append(p["rows"][-1].copy())  # identical rows are not evidence of a duplicate incident
    cap = capture_source(p, october)
    assert capture_source(p, october).id == cap.id
    assert cap.schema["TTS"] == "N"
    records = records_for(cap)
    result = aggregate(records)
    assert result["PID_count"] == result["TTS_count"] == 2  # not SUM(C/M), nor train count
    assert result["PID_mean"] == 30 and result["TTS_mean"] is None
    assert result["TTS_unknown"] == 2 and result["TTS_delayed"] is None
    assert records[0]["cell"] == "E10" and "range=E10" in records[0]["url"]
    assert records[1]["route"].startswith("ไม่ระบุ")
    november = capture_source(payload(date(2026, 11, 1)), date(2026, 11, 1))
    assert november.schema["TTS"] == "M"
    assert aggregate(records_for(november))["TTS_mean"] == 40


@pytest.mark.django_db
def test_unknown_dates_wrong_month_and_future_dates_are_excluded_visibly():
    month = date(2026, 11, 1)
    p = payload(month)
    for value in ("ไม่ทราบ", "1/10/2569", "30/11/2569"):
        row = p["rows"][-1].copy(); row[1] = value; p["rows"].append(row)
    cap = capture_source(p, month)
    assert cap.quality["unknown_date"] == cap.quality["outside_month"] == 1
    data = build_dashboard(month, now=datetime(2026, 11, 17, 12, tzinfo=TZ))
    assert data["summary"]["total"] == 2
    assert data["comparisons"][0]["summary"]["PID_count"] is None
    assert aggregate(records_for(cap, "คนอื่น"))["PID_count"] == 0


@pytest.mark.django_db
def test_comparison_same_elapsed_days_and_year_rollover():
    october = payload(date(2026, 10, 1))
    late = october["rows"][-1].copy(); late[1] = "30/10/2569"; october["rows"].append(late)
    capture_source(october, date(2026, 10, 1))
    capture_source(payload(date(2026, 11, 1)), date(2026, 11, 1))
    data = build_dashboard(date(2026, 11, 1), now=datetime(2026, 11, 17, 12, tzinfo=TZ))
    assert data["comparisons"][1]["summary"]["PID_count"] == 2
    assert data["comparisons"][1]["same_period"]["PID_count"] == 1
    assert month_shift(date(2026, 1, 1), -2) == date(2025, 11, 1)
    assert month_shift(date(2026, 12, 1), 1) == date(2027, 1, 1)


@pytest.mark.django_db
def test_forecast_freezes_inputs_no_hindsight_and_evaluates_only_closed_month():
    now = datetime(2026, 11, 17, 12, tzinfo=TZ)
    for month in (date(2026, 9, 1), date(2026, 10, 1), date(2026, 11, 1)):
        capture_source(payload(month, read_at=now), month)
    forecast = save_forecast(date(2026, 11, 1), now=now)
    assert forecast.target_month == date(2026, 12, 1)
    assert forecast.prediction["PID_count"]["value"] == round((31/30 + 2*31/31 + 3*31/17)/6, 1)
    assert save_forecast(date(2026, 11, 1), now=now).id == forecast.id
    assert save_forecast(date(2026, 11, 1), scope="คนอื่น", now=now) is None
    original = forecast.prediction.copy()
    historical = save_forecast(date(2026, 10, 1), now=now)
    assert historical.kind == "retrospective" and forecast.kind == "forward"
    assert historical.issued_at == now
    december = date(2026, 12, 1)
    capture_source(payload(december, read_at=datetime(2026, 12, 20, tzinfo=TZ)), december)
    assert evaluate_forecast(forecast, now=datetime(2026, 12, 25, tzinfo=TZ)) is None
    assert evaluate_forecast(forecast, now=datetime(2027, 1, 2, tzinfo=TZ)) is None  # stale mid-month capture
    capture_source(payload(december, read_at=datetime(2027, 1, 2, tzinfo=TZ)), december)
    evaluation = evaluate_forecast(forecast, now=datetime(2027, 1, 2, tzinfo=TZ))
    assert evaluation.errors["PID_count"]["actual"] == 1
    assert evaluate_forecast(forecast, now=datetime(2027, 1, 2, tzinfo=TZ)).id == evaluation.id
    forecast.refresh_from_db()
    assert forecast.prediction == original
    assert forecast_history("", now=datetime(2027, 1, 2, tzinfo=TZ))["evaluated_months"] == 1


@pytest.mark.django_db
def test_stale_forecast_preview_rejected_and_station_departure_parsed():
    now = datetime(2026, 11, 17, 12, tzinfo=TZ)
    month = date(2026, 11, 1)
    capture_source(payload(date(2026, 10, 1)), date(2026, 10, 1))
    cap = capture_source(payload(month, text="ข. 31 ล่าช้า 20 นาที คาดการณ์ออกจากสถานีปาดังเบซาร์ เวลา 10:38 น."), month)
    assert records_for(cap)[0]["station"] == "ปาดังเบซาร์"
    preview = build_dashboard(month, now=now)
    later = datetime(2026, 11, 17, 13, tzinfo=TZ)
    capture_source(payload(month, text="ข. 31 ล่าช้า 50 นาที", read_at=later), month)
    with pytest.raises(ValueError, match="ข้อมูลเปลี่ยน"):
        save_forecast(month, now=later, expected_hash=preview["forecast_hash"])
    assert MonthlyForecast.objects.count() == 0


@pytest.mark.django_db
def test_multiple_delay_values_and_insufficient_history():
    month = date(2026, 11, 1)
    cap = capture_source(payload(month, text="ข. 31 ล่าช้า 30 นาที ข. 45 ล่าช้า 60 นาที", delay=""), month)
    summary = aggregate(records_for(cap))
    assert summary["PID_mean"] is None and summary["PID_unknown"] == 1
    forecast = save_forecast(month, now=datetime(2026, 11, 17, 12, tzinfo=TZ))
    assert forecast.prediction["PID_count"]["value"] is not None
    assert forecast.prediction["PID_mean"]["value"] is None


@pytest.mark.django_db
def test_dashboard_defaults_filters_pagination_get_readonly_and_post_security(client):
    assert client.get("/reports/monthly/").status_code == 302
    user = local_users()[0]
    session = client.session; session["selected_employee_id"] = str(user.id); session.save()
    today = timezone.localdate(timezone=TZ)
    # Match the clock; November-specific fixtures are used by the deterministic domain tests above.
    p = payload(today.replace(day=1), read_at=timezone.now())
    p["rows"][-1][0] = "<script>alert(1)</script>"
    capture_source(p, today.replace(day=1))
    response = client.get("/reports/monthly/")
    assert response.status_code == 200
    assert response.context["month"] == today.replace(day=1)
    assert response.context["scope"] == ""
    assert "&lt;script&gt;" in response.content.decode()
    assert MonthlyForecast.objects.count() == 0
    assert client.get("/reports/monthly/forecast").status_code == 405
    assert client.get("/reports/monthly/?month=not-a-month").status_code == 302
    assert client.get("/reports/monthly/?month=2026-01&recorder=คนอื่น").context["scope"] == "คนอื่น"
    from django.test import Client
    csrf = Client(enforce_csrf_checks=True)
    csrf.cookies = client.cookies
    assert csrf.post("/reports/monthly/forecast").status_code == 403


@pytest.mark.django_db
def test_frozen_capture_and_forecast_cannot_be_overwritten():
    now = datetime(2026, 11, 17, 12, tzinfo=TZ)
    for month in (date(2026, 10, 1), date(2026, 11, 1)):
        cap = capture_source(payload(month, read_at=now), month)
    forecast = save_forecast(date(2026, 11, 1), now=now)
    for model, pk, updates in ((MonthlyCapture, cap.pk, {"rows": []}), (MonthlyForecast, forecast.pk, {"prediction": {}})):
        with pytest.raises(DatabaseError), transaction.atomic():
            model.objects.filter(pk=pk).update(**updates)


@pytest.mark.django_db
def test_overall_saves_individual_forecasts_and_wrong_month_rejected(client, monkeypatch):
    now = datetime(2026, 11, 17, 12, tzinfo=TZ)
    for month in (date(2026, 10, 1), date(2026, 11, 1)):
        capture_source(payload(month, read_at=now), month)
    with pytest.raises(ValueError, match="วันที่ในแท็บ"):
        capture_source(payload(date(2026, 10, 1)), date(2026, 12, 1))
    primary = save_forecast_set(date(2026, 11, 1), now=now)
    assert set(MonthlyForecast.objects.values_list("scope", flat=True)) == {"", "คนทดสอบ"}
    assert save_forecast_set(date(2026, 11, 1), now=now).id == primary.id
    monkeypatch.setattr("app.reports.monthly_views.timezone.now", lambda: now)
    user = local_users()[0]
    session = client.session; session["selected_employee_id"] = str(user.id); session.save()
    response = client.post("/reports/monthly/forecast", {"month": "2026-11"})
    assert response.status_code == 200 and response.json()["saved"] is True
    assert "history_html" in response.json() and "เก็บ 1 รุ่น" in response.json()["history_html"]


@pytest.mark.django_db
def test_non_finite_source_minutes_are_unknown():
    month = date(2026, 11, 1)
    enormous = "9" * 400
    cap = capture_source(payload(month, text=f"ข. 31 ล่าช้า {enormous} นาที", delay=enormous), month)
    values = aggregate(records_for(cap))
    assert values["PID_mean"] is None and values["TTS_mean"] is None


@pytest.mark.django_db
def test_multiple_stations_do_not_silently_select_first():
    month = date(2026, 11, 1)
    text = "ข. 31 คาดการณ์ถึงสถานีชุมพร เวลา 10:00 น. ข. 45 คาดการณ์ถึงสถานีสวี เวลา 11:00 น."
    cap = capture_source(payload(month, text=text), month)
    assert records_for(cap)[0]["station"] == "ไม่ระบุ / อ่านค่าไม่ได้"
