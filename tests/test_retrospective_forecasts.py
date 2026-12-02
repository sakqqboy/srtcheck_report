import calendar
from datetime import date, datetime

import pytest
from django.db import DatabaseError, transaction

from app.employees.services import local_users
from app.imports.services import canonical_hash
from app.reports.models import MonthlyForecast
from app.reports.monthly import (aggregate, build_dashboard, capture_source, forecast_history,
                                 forecast_inputs, latest_captures, save_forecast)
from tests.test_monthly_analytics import payload, TZ

NOW = datetime(2026, 11, 17, 15, tzinfo=TZ)


@pytest.mark.django_db
@pytest.mark.parametrize("selected", [3, 5])
def test_expanding_history_uses_full_month_days_and_no_future_records(selected):
    for number in range(1, selected + 2):
        month = date(2026, number, 1)
        p = payload(month, read_at=NOW)
        late = p["rows"][-1].copy()
        late[1] = f"{calendar.monthrange(2026, number)[1]}/{number}/2569"
        p["rows"].append(late)
        capture_source(p, month)
    month = date(2026, selected, 1)
    dashboard = build_dashboard(month, now=NOW)
    assert len(dashboard["forecast_months"]) == selected
    assert dashboard["retrospective"] is True
    assert [m["days"] for m in dashboard["forecast_months"]] == [calendar.monthrange(2026, n)[1] for n in range(1, selected + 1)]
    assert all(m["summary"]["PID_count"] == 2 for m in dashboard["forecast_months"])
    assert all(m["month"] < f"2026-{selected+1:02d}-01" for m in dashboard["forecast_months"])
    forecast = save_forecast(month, now=NOW)
    expected = sum((2/calendar.monthrange(2026,n)[1])*calendar.monthrange(2026,selected+1)[1]*n for n in range(1,selected+1))/sum(range(1,selected+1))
    assert forecast.prediction["PID_count"]["value"] == round(expected, 1)
    assert forecast.prediction["PID_mean"]["value"] == 30  # months with <5 samples still contribute
    assert save_forecast(month, now=NOW).id == forecast.id
    future = payload(date(2026, selected+1, 1), read_at=NOW, text="ข. 31 ล่าช้า 999 นาที")
    capture_source(future, date(2026, selected+1, 1))
    assert canonical_hash(forecast_inputs(month, latest_captures(NOW), "", NOW)) == forecast.input_hash
    assert build_dashboard(month, now=NOW)["prediction"] == dashboard["prediction"]


@pytest.mark.django_db
def test_backtest_evaluation_is_separate_and_database_rejects_fake_forward():
    for number in (1, 2, 3, 4, 11):
        capture_source(payload(date(2026,number,1), read_at=NOW), date(2026,number,1))
    backtest = save_forecast(date(2026,3,1), now=NOW)
    forward = save_forecast(date(2026,11,1), now=NOW)
    assert backtest.target_month == date(2026,4,1)
    assert backtest.issued_at == NOW and backtest.kind == "retrospective"
    history = forecast_history("", now=NOW, persist=True, kind="retrospective")
    assert history["evaluated_months"] == 1
    assert history["rows"][0]["evaluation"].errors["PID_count"]["actual"] == 1
    live = forecast_history("", now=NOW, persist=True)
    assert live["versions"] == 1 and live["rows"][0]["forecast"].id == forward.id
    assert live["evaluated_months"] == 0
    with pytest.raises(DatabaseError), transaction.atomic():
        MonthlyForecast.objects.create(source_month=date(2026,3,1), target_month=date(2026,4,1),
            scope="", issued_at=NOW, model_version="test", kind="forward", input_hash="x"*64, inputs={}, prediction={})


@pytest.mark.django_db
def test_historical_page_and_auto_save_endpoint(client, monkeypatch):
    for number in (1, 2, 3, 4):
        capture_source(payload(date(2026,number,1), read_at=NOW), date(2026,number,1))
    monkeypatch.setattr("app.reports.monthly_views.timezone.now", lambda: NOW)
    session=client.session;session["selected_employee_id"]=str(local_users()[0].id);session.save()
    response=client.get("/reports/monthly/?month=2026-03&recorder=คนทดสอบ")
    assert response.status_code == 200 and response.context["target_label"] == "เมษายน 2569"
    assert 'id="forecast-save"' in response.content.decode()
    assert "มกราคม 2569 ถึง มีนาคม 2569 รวม 3 เดือน" in response.content.decode()
    assert MonthlyForecast.objects.count() == 0
    result=client.post("/reports/monthly/forecast", {"month":"2026-03", "recorder":"คนทดสอบ", "forecast_hash":response.context["forecast_hash"]})
    assert result.status_code == 200 and result.json()["saved"] is True
    assert result.json()["retrospective"] is True and result.json()["evaluated_months"] == 1
    assert "ผลทดสอบประมาณการย้อนหลัง" in result.json()["history_html"]


@pytest.mark.django_db
def test_one_month_missing_month_and_stale_partial_capture():
    january=date(2026,1,1)
    capture_source(payload(january, read_at=NOW), january)
    forecast=save_forecast(january, now=NOW)
    assert forecast is not None and forecast.prediction["PID_count"]["months"] == 1
    march=date(2026,3,1)
    capture_source(payload(march, read_at=datetime(2026,3,15,tzinfo=TZ)), march)
    inputs=forecast_inputs(march, latest_captures(NOW), "", NOW)
    assert [m["month"] for m in inputs["months"]] == ["2026-01-01","2026-03-01"]
    assert inputs["months"][1]["days"] == 15
    with pytest.raises(ValueError):
        save_forecast(date(2026,12,1), now=NOW)


@pytest.mark.django_db
def test_missing_selected_month_still_forecasts_from_available_history(client, monkeypatch):
    capture_source(payload(date(2026,1,1), read_at=NOW), date(2026,1,1))
    monkeypatch.setattr("app.reports.monthly_views.timezone.now", lambda: NOW)
    session=client.session;session["selected_employee_id"]=str(local_users()[0].id);session.save()
    response=client.get("/reports/monthly/?month=2026-02")
    assert response.status_code == 200
    assert response.context["capture"] is None
    assert response.context["prediction"][0]["value"] is not None
    assert 'id="forecast-save"' in response.content.decode()
    assert 'mr-kpis' not in response.content.decode()
