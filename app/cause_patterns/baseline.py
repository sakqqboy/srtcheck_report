"""Read-only monthly cause corpus and explicit local vocabulary decisions."""

import re
from collections import Counter, defaultdict
from datetime import date

from django.db import transaction
from django.core.paginator import Paginator
from django.utils import timezone

from app.imports.latest import latest_row_snapshots
from app.imports.models import SourceRowSnapshot
from app.imports.source_config import current_source
from app.validation.services import parse_record_date

from .models import CauseBaselineObservation, CauseBaselineTab, CauseLexiconDecision, CauseLexiconEntry, CauseLexiconResolution
from .services import CollectionConflict, CsvSheetsReader, _master_values


SPREADSHEET_ID = "1gOQbczq_HBKzppOdNRxcgegCKAcBA3NPG-kWoKcZB24"
MONTH_TABS = (
    ("ม.ค.69", 1282090407), ("ก.พ.69", 2118591951), ("มี.ค.69", 623370180),
    ("เม.ย.69", 647220218), ("พ.ค.69", 273599385), ("มิ.ย.69", 1745547074),
    ("ก.ค. 69", 521342944), ("ส.ค. 69", 1810440656), ("ก.ย. 69", 781075131),
    ("ต.ค. 69", 674540540),
)
BASELINE_START = date(2026, 1, 1)
BASELINE_END = date(2026, 10, 23)
CHECK_START = date(2026, 1, 24)
_THAI_CAUSE = re.compile(r"เนื่องจาก\s*([\u0E00-\u0E7F][^\s]*)")
_ENGLISH_CAUSE = re.compile(r"\bdue\s+to\s+([^\r\n.]+)", re.IGNORECASE)


def parse_cause_and_english(text):
    """Use the Thai token after เนื่องจาก only when clauses agree."""
    text = str(text or "")
    matches = list(_THAI_CAUSE.finditer(text))
    if not matches:
        return None, None
    if len({match.group(1).strip(".,;:!?。") for match in matches}) > 1:
        return None, None
    match = matches[0]
    cause = match.group(1).strip(".,;:!?。")
    if not cause:
        return None, None
    english = _ENGLISH_CAUSE.search(text[match.end():])
    return cause, english.group(1).strip() if english else None


def _candidate_rows(rows):
    output = []
    for number, row in sorted(rows.items()):
        if number < 10:
            continue
        cells = row["formatted_cells"]
        if not any(str(cells.get(column, "")).strip() for column in "ABCDEFGH"):
            continue
        record_date, date_error = parse_record_date(cells.get("B"))
        if record_date is not None and not BASELINE_START <= record_date <= BASELINE_END:
            continue
        code_raw = str(cells.get("G", "")).strip() or None
        code = int(code_raw) if code_raw in {"1", "2", "3", "4", "5", "6"} else None
        cause, english = parse_cause_and_english(cells.get("E"))
        multiple_causes = len({match.group(1).strip(".,;:!?。") for match in _THAI_CAUSE.finditer(str(cells.get("E", "")))}) > 1
        unknown = [part for part, failed in (
            (date_error, bool(date_error)), ("unknown_code", code is None),
            ("multiple_distinct_causes" if multiple_causes else "cause_not_found", cause is None),
        ) if failed]
        output.append({
            "row_number": number, "record_date": record_date,
            "date_raw": str(cells.get("B", "")) or None,
            "text_raw": str(cells.get("E", "")) or None,
            "code_raw": code_raw, "code": code, "cause_key": cause,
            "english_cause": english, "unknown_reason": ",".join(unknown) or None,
        })
    return output


def _latest_tabs():
    selected = {}
    for tab in CauseBaselineTab.objects.order_by("-read_at", "-id"):
        selected.setdefault(tab.sheet_id, tab)
    return list(selected.values())


def rebuild_lexicon():
    """Derive proposals only; never change a person's confirmed assignment."""
    groups = defaultdict(Counter)
    english = defaultdict(Counter)
    counts = Counter()
    for tab in _latest_tabs():
        for observation in tab.observations.filter(record_date__range=(BASELINE_START, BASELINE_END)).iterator(chunk_size=500):
            if not observation.cause_key or observation.code is None:
                continue
            key = observation.cause_key
            groups[key][observation.code] += 1
            counts[key] += 1
            if observation.english_cause:
                english[key][observation.english_cause] += 1
    CauseLexiconEntry.objects.filter(status__in=("proposed", "conflict")).exclude(cause_key__in=groups).delete()
    for key, codes in groups.items():
        code = next(iter(codes)) if len(codes) == 1 else None
        entry, _ = CauseLexiconEntry.objects.select_for_update().get_or_create(
            cause_key=key, defaults={"group_code": code, "status": "proposed" if code else "conflict"},
        )
        if entry.status != "confirmed":
            entry.group_code = code
            entry.status = "proposed" if code else "conflict"
        entry.evidence_count = counts[key]
        entry.observed_groups = [{"code": c, "count": n} for c, n in sorted(codes.items())]
        entry.english_variants = [{"text": t, "count": n} for t, n in english[key].most_common()]
        entry.save(update_fields=["group_code", "status", "evidence_count", "observed_groups", "english_variants"])
    return len(groups)


def collect_baseline(reader_factory=CsvSheetsReader):
    """Verify all ten tab exports before one database transaction."""
    reader = reader_factory(SPREADSHEET_ID)
    prepared = []
    expected_labels = None
    for title, sheet_id in MONTH_TABS:
        rows, source_hash = reader.read_all(sheet_id)
        labels = _master_values(rows)
        names = {item["code"]: item["label"] for item in labels}
        if expected_labels is None:
            expected_labels = names
        elif names != expected_labels:
            raise CollectionConflict(f"F3:G8 ของแท็บ {title} ต่างจากแท็บก่อน กรุณาตรวจความหมายกลุ่มก่อนรวบรวม")
        parsed = _candidate_rows(rows)
        _, verification_hash = reader.read_all(sheet_id)
        if verification_hash != source_hash:
            raise CollectionConflict(f"แท็บ {title} เปลี่ยนระหว่างอ่าน กรุณาลองใหม่")
        prepared.append((title, sheet_id, source_hash, labels, len(rows), parsed))
    read_at = timezone.now()
    with transaction.atomic():
        for title, sheet_id, source_hash, labels, scanned, parsed in prepared:
            tab, created = CauseBaselineTab.objects.get_or_create(
                spreadsheet_id=SPREADSHEET_ID, sheet_id=sheet_id, source_hash=source_hash,
                defaults={"title": title, "read_at": read_at, "code_labels": labels, "scanned_rows": scanned},
            )
            if created:
                CauseBaselineObservation.objects.bulk_create(
                    [CauseBaselineObservation(tab=tab, **item) for item in parsed], batch_size=500,
                )
            else:
                # A parser correction may change derived values; source text stays intact.
                existing = {item.row_number: item for item in tab.observations.all()}
                changed = []
                for item in parsed:
                    old = existing.get(item["row_number"])
                    if old is None:
                        raise CollectionConflict(f"ข้อมูลที่เก็บของแท็บ {title} ไม่ครบ กรุณาตรวจฐานข้อมูล")
                    fields = ("cause_key", "english_cause", "unknown_reason")
                    if any(getattr(old, field) != item[field] for field in fields):
                        for field in fields:
                            setattr(old, field, item[field])
                        changed.append(old)
                if changed:
                    CauseBaselineObservation.objects.bulk_update(changed, fields, batch_size=500)
        entries = rebuild_lexicon()
    return {"tabs": len(prepared), "entries": entries, "read_at": read_at}


def assess_cause(text, code_raw, record_date):
    if record_date is None or record_date < CHECK_START:
        return None
    cause, _ = parse_cause_and_english(text)
    code_text = str(code_raw or "").strip()
    if not cause or code_text not in {"1", "2", "3", "4", "5", "6"}:
        return None
    code = int(code_text)
    entry = CauseLexiconEntry.objects.filter(cause_key=cause).first()
    if entry is None:
        return {"cause": cause, "code": code, "suggested_code": None, "version": 0,
                "message": f"สาเหตุ “{cause}” ยังไม่อยู่ในฐานกลุ่ม {code} อาจระบุสาเหตุผิด กรุณาตรวจสอบ"}
    if entry.group_code == code:
        return None
    suggested = entry.group_code if entry.status != "conflict" else None
    detail = f" พบในกลุ่ม {suggested}; แนะนำให้ตรวจกลุ่ม {suggested}" if suggested else " พบในหลายกลุ่มเดิม จึงยังแนะนำหมายเลขไม่ได้"
    return {"cause": cause, "code": code, "suggested_code": suggested, "version": entry.lock_version,
            "message": f"สาเหตุ “{cause}” อาจระบุกลุ่ม {code} ผิด กรุณาตรวจสอบอีกครั้ง;{detail}"}


class ConfirmationConflict(ValueError):
    pass


@transaction.atomic
def resolve_baseline_conflict(*, entry_id, code_raw, actor, expected_version):
    code_text = str(code_raw or "").strip()
    if code_text not in {"1", "2", "3", "4", "5", "6"}:
        raise ConfirmationConflict("หมายเลขกลุ่มต้องเป็น 1–6")
    entry = CauseLexiconEntry.objects.select_for_update().get(pk=entry_id)
    if entry.status != "conflict" or str(entry.lock_version) != str(expected_version):
        raise ConfirmationConflict("สถานะสาเหตุเปลี่ยนแล้ว กรุณาโหลดหน้าใหม่")
    code = int(code_text)
    if code not in {group["code"] for group in entry.observed_groups}:
        raise ConfirmationConflict("กลุ่มนี้ไม่มีหลักฐานในข้อมูลเดิม กรุณาตรวจต้นทางก่อน")
    previous = entry.group_code
    entry.group_code = code
    entry.status = "confirmed"
    entry.confirmed_by = actor
    entry.confirmed_at = timezone.now()
    entry.lock_version += 1
    entry.save(update_fields=["group_code", "status", "confirmed_by", "confirmed_at", "lock_version"])
    CauseLexiconResolution.objects.create(
        entry=entry, actor=actor, previous_code=previous, confirmed_code=code,
        decided_at=entry.confirmed_at, expected_version=int(expected_version),
    )
    return entry


@transaction.atomic
def confirm_snapshot_cause(*, snapshot_id, actor, expected_version):
    snapshot = SourceRowSnapshot.objects.select_related("batch__source").get(pk=snapshot_id)
    source = current_source()
    if source is None or (snapshot.batch.source.spreadsheet_id, snapshot.sheet_id) != (source.spreadsheet_id, source.sheet_id):
        raise ConfirmationConflict("แถวนี้ไม่ใช่ชีตปัจจุบัน กรุณาโหลดหน้าใหม่")
    current = latest_row_snapshots(snapshot.batch.source.spreadsheet_id, snapshot.sheet_id).get(snapshot.row_number)
    if current is None or current.pk != snapshot.pk:
        raise ConfirmationConflict("แถวนี้มี snapshot ใหม่แล้ว กรุณาโหลดหน้าใหม่")
    record_date, _ = parse_record_date(snapshot.formatted_cells.get("B"))
    result = assess_cause(snapshot.formatted_cells.get("E"), snapshot.formatted_cells.get("G"), record_date)
    if result is None:
        raise ConfirmationConflict("แถวนี้ไม่มีสาเหตุที่ต้องยืนยัน")
    entry, _ = CauseLexiconEntry.objects.select_for_update().get_or_create(
        cause_key=result["cause"], defaults={"status": "proposed", "lock_version": 0},
    )
    if entry.lock_version != int(expected_version):
        raise ConfirmationConflict("ฐานสาเหตุเปลี่ยนแล้ว กรุณาโหลดหน้าใหม่")
    if CauseLexiconDecision.objects.filter(snapshot=snapshot, entry=entry).exists():
        return entry
    previous = entry.group_code
    entry.group_code = result["code"]
    entry.status = "confirmed"
    entry.confirmed_by = actor
    entry.confirmed_at = timezone.now()
    entry.lock_version += 1
    entry.save(update_fields=["group_code", "status", "confirmed_by", "confirmed_at", "lock_version"])
    CauseLexiconDecision.objects.create(
        entry=entry, snapshot=snapshot, actor=actor, previous_code=previous,
        confirmed_code=result["code"], decided_at=entry.confirmed_at,
    )
    return entry


def baseline_summary(page=1):
    tabs = _latest_tabs()
    entries = list(CauseLexiconEntry.objects.order_by("group_code", "cause_key"))
    by_key = {entry.cause_key: entry for entry in entries}
    labels = {item["code"]: item["label"] for item in tabs[0].code_labels} if tabs else {}
    groups = [{"code": code, "label": labels.get(code, ""), "entries": [e for e in entries if e.group_code == code]} for code in range(1, 7)]
    unknown = 0
    observation_count = 0
    checked = 0
    review = []
    for tab in tabs:
        for observation in tab.observations.all().iterator(chunk_size=500):
            observation_count += 1
            if observation.unknown_reason:
                unknown += 1
            entry = by_key.get(observation.cause_key)
            if entry and not hasattr(entry, "example_url"):
                entry.example_url = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/edit#gid={tab.sheet_id}&range=E{observation.row_number}:G{observation.row_number}"
                local_read_at = timezone.localtime(tab.read_at)
                entry.example_label = f"{tab.title} · E{observation.row_number}/G{observation.row_number} · อ่าน {local_read_at:%d/%m/%Y %H:%M}"
            if observation.record_date is None or observation.record_date < CHECK_START or not entry or observation.code is None:
                continue
            checked += 1
            if entry.group_code == observation.code:
                continue
            review.append({
                "date": observation.record_date, "title": tab.title, "row": observation.row_number,
                "cause": observation.cause_key, "code": observation.code,
                "suggested_code": entry.group_code,
                "status": "หลายกลุ่ม" if entry.group_code is None else "กลุ่มไม่ตรง",
                "url": f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/edit#gid={tab.sheet_id}&range=E{observation.row_number}:G{observation.row_number}",
                "read_at": tab.read_at, "sheet_id": tab.sheet_id,
            })
    review.sort(key=lambda item: (item["date"], item["sheet_id"], item["row"]))
    review_page = Paginator(review, 50).get_page(page)
    return {"tabs": tabs, "groups": groups, "conflicts": [e for e in entries if e.status == "conflict"],
            "unique_causes": len(entries), "unknown_rows": unknown,
            "observation_count": observation_count, "checked_rows": checked,
            "review_count": len(review), "review_page": review_page}
