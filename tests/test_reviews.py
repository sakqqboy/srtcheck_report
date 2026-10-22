import pytest

from app.employees.models import Employee
from app.imports.adapters import MockSheetsReader
from app.imports.models import RecordRevision
from app.imports.services import stage_tab
from app.reviews.models import IssueDecision
from app.reviews.services import decide_issue
from app.validation.services import validate_revision


@pytest.mark.django_db
def test_issue_decision_requires_reason_and_current_revision():
    batch, _ = stage_tab(MockSheetsReader(), 900001)
    revision = RecordRevision.objects.get(source_snapshot__batch=batch, source_snapshot__row_number=11, channel="PID")
    run = validate_revision(revision)
    actor = Employee.objects.create(display_name="ผู้ตรวจตัวอย่าง")
    blocker = run.issues.get(rule_code="VAL-SRC-01")
    with pytest.raises(ValueError, match="Blocker"):
        decide_issue(blocker, actor, "accepted_exception", "reason", 0)
    error = run.issues.get(rule_code="VAL-CAUSE-01")
    with pytest.raises(ValueError, match="reason"):
        decide_issue(error, actor, "accepted_exception", "", 0)
    decision = decide_issue(error, actor, "accepted_exception", "ยืนยันหลังตรวจต้นทาง", 0)
    assert decision.reason == "ยืนยันหลังตรวจต้นทาง"
    assert IssueDecision.objects.count() == 1
    with pytest.raises(ValueError, match="changed"):
        decide_issue(error, actor, "accepted_exception", "ซ้ำ", 0)
    assert IssueDecision.objects.count() == 1
