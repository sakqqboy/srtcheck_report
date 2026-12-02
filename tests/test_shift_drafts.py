from copy import deepcopy
from datetime import date

import pytest
from django.core.exceptions import PermissionDenied

from app.employees.models import ShiftScheduleDraft, ShiftScheduleRevision
from app.employees.shifts import (CoverageWarning, ScheduleConflict, ScheduleValidation, latest_revision,
                                 report_schedule, save_draft, save_schedule)
from tests.test_shift_schedule import MONTH, actors, form_for, grid_for, select


def partial_grid():
    grid = {key: {day: "" for day in row} for key, row in grid_for().items()}
    grid["ken"]["2026-10-01"] = "0"
    grid["ken"]["2026-10-02"] = "4"
    return grid


@pytest.mark.django_db
def test_partial_draft_persists_blanks_zero_permissions_and_never_enters_reports():
    reviewer, recorder = actors()
    grid = partial_grid()
    with pytest.raises(PermissionDenied): save_draft(MONTH, grid, recorder, 0)
    draft, created = save_draft(MONTH, grid, reviewer, 0)
    assert created and draft.version == 1 and draft.saved_by == reviewer
    assert draft.assignments == grid and draft.active
    assert latest_revision(MONTH) is None and report_schedule(MONTH, "เคณ") is None
    assert not ShiftScheduleRevision.objects.exists()
    repeated, created = save_draft(MONTH, grid, reviewer, 0, 0)
    assert repeated.pk == draft.pk and not created and repeated.version == 1
    assert not ShiftScheduleDraft.objects.filter(schedule__month=date(2026, 11, 1)).exists()
    for bad in ("5", "-1", "2.0", "x"):
        invalid = deepcopy(grid); invalid["james"]["2026-10-01"] = bad
        with pytest.raises(ScheduleValidation): save_draft(MONTH, invalid, reviewer, 0, 1)
    with pytest.raises(ScheduleValidation): save_schedule(MONTH, grid, reviewer, 0, expected_draft_version=1)
    draft.refresh_from_db()
    assert draft.assignments == grid


@pytest.mark.django_db
def test_draft_conflicts_final_publication_warning_and_same_content_retirement():
    reviewer, _ = actors()
    initial, _ = save_schedule(MONTH, grid_for(), reviewer, 0)
    draft, _ = save_draft(MONTH, partial_grid(), reviewer, 1)
    assert report_schedule(MONTH, "เคณ")["planned"]["2026-10-01"] == "4"
    changed = partial_grid(); changed["ken"]["2026-10-03"] = "2"
    with pytest.raises(ScheduleConflict): save_draft(MONTH, changed, reviewer, 0, 1)
    with pytest.raises(ScheduleConflict): save_draft(MONTH, changed, reviewer, 1, 0)
    second, _ = save_draft(MONTH, changed, reviewer, 1, 1)
    full = grid_for(); full["james"]["2026-10-01"] = "0"
    with pytest.raises(ScheduleConflict): save_schedule(MONTH, full, reviewer, 1, expected_draft_version=1)
    with pytest.raises(CoverageWarning) as warning:
        save_schedule(MONTH, full, reviewer, 1, expected_draft_version=2)
    second.refresh_from_db()
    assert second.active and latest_revision(MONTH).pk == initial.pk
    final, _ = save_schedule(MONTH, full, reviewer, 1, warning.value.token, expected_draft_version=2)
    assert final.version == 2
    second.refresh_from_db()
    assert not second.active and second.version == 3
    with pytest.raises(ScheduleConflict): save_draft(MONTH, changed, reviewer, 1, 2)
    same_draft, _ = save_draft(MONTH, full, reviewer, 2, 3)
    same_final, created = save_schedule(MONTH, full, reviewer, 2, expected_draft_version=same_draft.version)
    assert not created and same_final.pk == final.pk
    same_draft.refresh_from_db()
    assert not same_draft.active


@pytest.mark.django_db
def test_web_save_draft_reload_edit_final_validation_and_other_viewers(client):
    reviewer, recorder = actors(); select(client, reviewer)
    data = {**form_for(partial_grid()), "action": "draft", "draft_version": "0"}
    response = client.post("/shifts/", data, follow=True)
    assert response.status_code == 200 and response.context["draft"].active
    assert response.context["filled"] == 2 and response.context["revision"] is None
    assert "บันทึกฉบับร่าง (Save draft)" in response.content.decode() and "formnovalidate" in response.content.decode()
    response = client.get("/shifts/", {"month": "2026-10"})
    assert response.context["rows"][4]["cells"][0]["shift"] == "0"
    assert response.context["rows"][0]["cells"][0]["shift"] == ""
    assert response.context["draft_version"] == 1
    data["draft_version"] = "1"
    assert client.post("/shifts/", {**data, "action": "publish"}).status_code == 400
    invalid = {**data, "shift_ken_2026-10-03": "5"}
    assert client.post("/shifts/", invalid).status_code == 400
    select(client, recorder)
    assert client.post("/shifts/", data).status_code == 403
    response = client.get("/shifts/", {"month": "2026-10"})
    assert response.context["draft"] is None and response.context["filled"] == 0
    select(client, reviewer)
    full = {**form_for(grid_for()), "draft_version": "1"}
    response = client.post("/shifts/", full, follow=True)
    assert response.status_code == 200 and response.context["revision"].version == 1
    assert response.context["draft"] is None and response.context["filled"] == 155
    assert report_schedule(MONTH, "เคณ")["planned"]["2026-10-01"] == "4"
