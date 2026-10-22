# สถาปัตยกรรมและสัญญาข้อมูล

## องค์ประกอบ

```mermaid
flowchart LR
  U[ผู้ใช้ในฝ่าย] --> G[HTTPS และช่องทางเข้าใช้งานภายใน]
  G --> W[Django Web และ Domain Services]
  W --> DB[(PostgreSQL)]
  W --> Q[Celery และ Redis]
  Q --> WK[Import Validation Report Workers]
  WK --> GS[Google Sheets read only]
  WK --> DB
  WK --> OBJ[(Private object storage)]
  XLSX[Master XLSX] --> WK
  DOCX[ต้นแบบ DOCX] --> WK
  U -->|แก้ต้นทางด้วยสิทธิ์ Google ของตนเอง| GS
```

ข้อเสนอใช้ Django 5.2 LTS, Python รุ่นที่รองรับ, PostgreSQL 17, Django templates + HTMX + CSS ที่ build ภายใน, Celery/Redis, openpyxl สำหรับอ่าน XLSX และ python-docx/OOXML สำหรับ Word ใช้ renderer แยก process/container พร้อมฟอนต์ไทยที่มีสิทธิ์ใช้งาน

ล็อกเวอร์ชัน dependency และ container digest ณ implementation อ้างอิง [Django supported versions](https://www.djangoproject.com/download/) และ [PostgreSQL version policy](https://www.postgresql.org/support/versioning/) ไม่ถือว่าเวอร์ชันในเอกสารนี้ได้รับการ patch โดยอัตโนมัติ

ใช้ modular monolith เพราะ workflow มี transaction ร่วมกันระหว่าง review, accepted data และ audit; ไม่ต้องแยก microservices ในรุ่นแรก ตัว adapter Google Sheets แยก interface เพื่อทดสอบโดยไม่ใช้ network

## โมดูล

| โมดูล | ความรับผิดชอบ |
| --- | --- |
| employees | รายชื่อ สถานะใช้งาน aliases และการรับรองชื่อใหม่ |
| masterdata | upload, parse, quality checks, preview, activate master version |
| imports | source registry, mapping, snapshots, reconcile, retries |
| validation | deterministic parsers/rules, issue evidence, advisory interface |
| reviews | issue decisions, freshness, acceptance, supersede, revoke |
| reports | eligibility query, aggregation, versioned template, DOCX, manifest |
| audit | append-only application events และหลักฐานการเปลี่ยนแปลง |

web endpoints เรียก domain services เดียวกับ workers; ห้ามทำ business rule ซ้ำใน JavaScript และ backend

## แบบจำลองฐานข้อมูล

ทุก PK ใช้ UUID เว้นแต่ระบุเป็น lookup code; timestamp ใช้ timestamptz/UTC และแสดง Asia/Bangkok; `record_date` ใช้ DATE ค.ศ.; train/station codes ใช้ text เพื่อรักษาศูนย์นำหน้า

| Entity | Fields/constraints สำคัญ |
| --- | --- |
| employee | id, display_name, active; ชื่อแสดงไม่ unique โดยบังคับ |
| employee_alias | raw_name_normalized, employee_id, verified_at, verified_by; ห้าม active alias เดียวชี้หลายคน |
| master_version | file_hash, object_key, imported_at, status, parser_version, quality_summary; activation แบบ atomic |
| route | id, code, name_th; alias เช่น อีสาน/ตะวันออกเฉียงเหนือใช้ mapping ที่รับรอง |
| train_reference | master_version_id, train_no, train_type nullable, route_id nullable, source_block, source_cells; unique ตาม source occurrence ไม่ dedup หลักฐานทิ้ง |
| station_reference | master_version_id, abbreviation, name_th, station_code, source_cells |
| station_route | station_reference_id, route_id; รองรับสถานีร่วมหลายสาย |
| station_alias | station identity, language, alias, verified flag, provenance; อังกฤษไม่สร้างจากการเดา |
| cause_main | master_version_id, text_th, text_en, source_cells |
| cause_group | master_version_id, code 1–6, label_th |
| cause_detail | master_version_id, group_id, text_th, text_en, entry_kind phrase/example, source_cells |
| source_connection | spreadsheet_id allowlisted, credential_ref; ไม่เก็บ secret value ใน row |
| source_mapping | version, sheet_id, sheet_title_observed, header_signature, field_columns, date_policy |
| import_batch | source/mapping, requested_scope, started_at/completed_at, snapshot_hash, status, coverage, scan_generation |
| source_row_snapshot | batch_id, sheet_id, row_number, raw JSONB, formatted JSONB, row_hash, source_cells; unique(batch,sheet,row) |
| logical_record | stable internal id, source_stream PID/TTS, current_accepted_revision_id nullable, reconciliation_status, source_changed |
| record_revision | logical_record_id, source_snapshot_id, revision_no, content_hash, employee_id, record_date, source_sequence, raw_text, normalized JSONB, parse_status, status, lock_version, accepted_at/superseded_at/revoked_at nullable |
| announcement_segment | revision_id, ordinal, text_th/text_en nullable, source_spans, parsing_confidence; หน่วยย่อยไม่เพิ่มยอด report อัตโนมัติ |
| record_train | revision_id/segment_id, train_no, role subject/related/unknown, matched_reference nullable; หลายขบวนต่อ record |
| record_time | revision_id/segment_id, role published/incident_report/eta/origin_departure, local_time, date nullable, timezone, interpretation_status, source_span |
| delay_observation | revision_id/segment_id, value_minutes nullable, increment_minutes nullable, kind PID_estimate/TTS_reported, raw_text, interpretation_status |
| validation_run | revision_id, input_hash, master_version_id, rule_version, parser_version, completed_at, status |
| validation_issue | run_id, rule_code, severity, field, source_cells, observed JSONB, expected JSONB, message_th, suggestion, evidence, certainty |
| issue_decision | issue_id, action, reason, selected_actor_id, session_id, gateway_subject nullable, decided_at; immutable history |
| acceptance | revision_id unique, validation_run_id, actor, acknowledged_at, last_source_check_at, source_hash_at_check, manifest_hash, accepted_at, idempotency_key |
| report_job | employee_id, period_type, period_start/end_exclusive, cutoff, params_hash, template_version, status, file_key, checksum, coverage, error |
| report_item | report_job_id, accepted_revision_id, channel, order_no; unique(report_job,accepted_revision_id) |
| audit_event | actor metadata, action, target, before_hash/after_hash, reason, timestamp, correlation_id; append-only สำหรับ app role |

เก็บ accepted content ผ่าน immutable record_revision และ acceptance ไม่จำเป็นต้อง copy เป็นอีกตารางที่เสี่ยงไม่ตรงกัน read model `eligible_report_records` รวมเฉพาะ acceptance ที่ใช้ได้ ณ cutoff โดยใช้ `accepted_at <= cutoff` และ `superseded_at/revoked_at` เป็น null หรือหลัง cutoff ห้าม query จาก current status เพียงอย่างเดียวเมื่อสร้างรายงานแบบ as-of ย้อนเวลา การเปลี่ยน lifecycle timestamps ทำผ่าน domain transaction พร้อม audit เท่านั้น เนื้อหา accepted ไม่เปลี่ยน

ต้องมี foreign keys, check constraints เวลาและค่าจำนวนนาที, unique acceptance/revision, unique idempotency key ต่อ action และ index `(employee_id, record_date, status)`, `(logical_record_id, revision_no)`, `(batch_id, row_number)`

ห้าม unique(train_no,date) เพราะขบวนเดียวมีหลายประกาศต่อวันได้ และห้าม unique(employee,date,sequence) เป็น identity ตายตัวเพราะต้นทางอาจแก้ลำดับ

## Import และการจับคู่ข้อมูลเดิม

1. อ่าน metadata หา sheet ID จริงก่อน ใช้ allowlisted spreadsheet ID; ไม่รับ URL arbitrary เพื่อ fetch
2. ตรวจ header signature/mapping แถว 9 ของ tab ที่ยืนยันแล้ว หาก layout เปลี่ยนให้หยุดที่ mapping review ไม่เดาคอลัมน์ตามตำแหน่งเก่า
3. อ่าน bounded chunks รวมคอลัมน์ที่เกี่ยวข้องและ identity context ให้ครบ เก็บช่วงเวลาที่อ่านทุก chunk; ล้มเหลวบางส่วนให้ batch partial
4. เปรียบเทียบ source change marker ก่อน/หลัง scan ถ้ามีให้ใช้งาน; สำหรับ multi-read ให้ re-read/hash manifest ของ scope เพื่อจับความไม่สอดคล้อง แล้ว retry แบบจำกัด ไม่อ้างว่า Sheets เป็น transactional snapshot
5. source row มี E หรือ N หรือ fields ที่ชี้ว่ากำลังกรอก PID/TTS จึงเข้าสู่ staging แถวที่มีเพียงค่า default checkbox/status ไม่สร้างธุรกิจ record
6. E ไม่ว่างสร้าง PID candidate; N ไม่ว่างสร้าง TTS candidate; แถวที่มีเลขลำดับ/เวลาแต่ไม่มีข้อความสร้าง issue incomplete record ให้คนตรวจ ไม่ทิ้งเงียบ
7. หนึ่ง row ที่มีทั้งสองชนิดแยก logical records และแชร์ source snapshot/provenance ไม่อนุมานว่าทั้งคู่เป็นเหตุเดียวกัน
8. สำหรับ row ที่ขาด A/B ให้ inherit ได้เฉพาะเมื่อมี merged region จริงหรือ mapping rule ที่ domain reviewer รับรอง มิฉะนั้น blocker; ห้าม forward-fill ช่องว่างทั่วไป
9. การนำเข้าซ้ำ snapshot scope/hash เดิมคืน batch/result เดิมหรือบันทึกการ refresh โดยไม่สร้าง accepted ซ้ำ

### Identity เมื่อไม่มี source ID ถาวร

ใช้ internal UUID พร้อม registry และ reconciliation algorithm ไม่สามารถพิสูจน์ identity ได้ทุกกรณีจากแถวและข้อความเพียงอย่างเดียว

- พิจารณา sheet ID + stream + content hash + employee/date/sequence + บริบทแถวข้างเคียงร่วมกัน
- exact match ต้องจับคู่แบบ one-to-one รักษา multiplicity: ถ้าสองแถวข้อความเหมือนกัน ต้องเก็บเป็นสอง candidate จนคนยืนยันว่าซ้ำจริง
- ถ้าย้าย/แทรกแถวและ unique candidate ชัดเจนให้ update locator ภายใต้ snapshot ใหม่พร้อม audit
- ถ้าเนื้อหาเปลี่ยนและ candidate logical record มีได้หลายตัว ให้ผู้ใช้เลือก “ฉบับแก้ไขของรายการเดิม / รายการใหม่ / ซ้ำ / ยังไม่ตัดสิน” ห้ามแก้ cell ผ่านหน้าจอนี้
- แถวหายจาก scan ถือ deleted candidate ได้เฉพาะเมื่อ scope scan เดิมครบ; อย่าตีความวันที่ที่ไม่ได้เลือกนำเข้าว่าเป็นรายการถูกลบ
- ทางเลือกในอนาคตคือผู้ดูแลเพิ่ม source ID column ด้วยตนเอง ไม่อยู่ใน MVP และระบบไม่มีสิทธิ์เพิ่มคอลัมน์เอง

## การตรวจ freshness และยืนยัน

รับ `revision_ids`, `expected_hashes`, `lock_versions`, `validation_run_ids`, `issue_decision_ids`, `selected_actor_id`, `idempotency_key` จาก UI จากนั้น server:

1. ตรวจ scope access และรายการ decisions จากฐานข้อมูล ไม่เชื่อ accepted status ที่ client ส่ง
2. ตรวจ completed validation ตรง revision/hash/rule/master ที่กำลังใช้งาน ถ้า master/rules เปลี่ยนให้ revalidate ก่อน
3. refresh/reconcile scope ล่าสุดและเทียบ canonical review hash ซึ่งครอบคลุมชื่อ วันที่ และทุก field ที่ใช้ตรวจ/รายงาน หาก row ย้ายต้องหาใหม่อย่างไม่กำกวม ถ้า source unreachable หรือ content เปลี่ยนให้ 409/503 และไม่ commit
4. เปิด DB transaction, lock logical records ตามลำดับ UUID เพื่อกัน deadlock, ตรวจ lock versions ซ้ำ แล้ว insert acceptance, supersede accepted เดิม, update current pointer และ audit ใน transaction เดียว
5. คืน receipt พร้อม revision, source checked time และ acceptance time ใช้ idempotency key เดิมซ้ำต้องได้ผลเดิม ไม่บันทึกซ้ำ

ไม่สามารถ lock การแก้ Google Sheets ร่วมกับ DB transaction ได้ จึงรับรอง **snapshot ที่อ่านและผู้ใช้เห็น** ไม่รับรองว่า live sheet จะไม่เปลี่ยนหลังเวลาตรวจ source ต้องระบุเวลาและ hash ในหลักฐาน และการนำเข้าครั้งถัดไปต้องตรวจจับการเปลี่ยนใหม่

## API contract ที่เสนอ

ทุก mutation ใช้ CSRF/session และตรวจสิทธิ์ฝั่ง server; GET ไม่เปลี่ยนข้อมูล; async คืน 202/job_id; errors มี code, message_th, field_errors, correlation_id

| Method/path | Input และผลลัพธ์ |
| --- | --- |
| GET /api/sources/tabs | รายการ tab ID/title และ mapping status |
| POST /api/imports | source_id, sheet_id, date range, idempotency_key → job_id |
| GET /api/jobs/{id} | state, progress counts, retryable error; progress ไม่ใช้ร้อยละที่คาดเดา |
| GET /api/revisions | filters employee/date/channel/state/severity, cursor, limit≤100 |
| GET /api/revisions/{id} | source, parse, issues, diff, source URL, revision hash |
| POST /api/revisions/{id}/refresh | queued scoped re-import/revalidate |
| POST /api/issues/{id}/decisions | action, reason, expected_revision, selected_actor_id |
| POST /api/reconciliations/{id}/decision | same/new/duplicate/unresolved พร้อม evidence และ actor |
| POST /api/acceptances | manifest และ concurrency fields ตามขั้นตอนด้านบน |
| POST /api/acceptances/{id}/revoke | reason, expected_version; จำกัดผู้ดูแลตาม access design |
| POST /api/master/imports | validated XLSX upload → preview job |
| POST /api/master/versions/{id}/activate | expected_active_version และ reviewed conflicts |
| GET /api/reports/preview | employee, period, coverage policy → counts/exclusions/metrics |
| POST /api/reports | employee, period, template_version, cutoff, expected_manifest_hash → job_id |
| GET /api/reports/{id}/download | stream private DOCX หลังตรวจสิทธิ์; ไม่มี permanent public URL |

สร้าง OpenAPI จากโค้ดเมื่อ implementation และตรวจ request/response schema ใน tests ใช้ 422 สำหรับข้อมูลรูปแบบผิด, 409 conflict/stale, 403 access denied, 429 throttled, 503 upstream unavailable

## Worker และรายงาน

Celery task ต้อง idempotent และมี timeout/retry จำกัดตามชนิด error ใช้ PostgreSQL เป็นแหล่งสถานะ job ไม่พึ่ง Redis เพื่อเก็บ business data อย่างถาวร มี outbox table/dispatcher เพื่อให้ DB commit แล้วงานไม่หายเมื่อ enqueue ล้มเหลว

report job ต้อง freeze `report_item` manifest ใน transaction ก่อนออก Word แล้วสร้างจาก manifest เดิมทุก retry อัปโหลดไฟล์สำเร็จและตรวจ checksum ก่อนเปลี่ยนเป็น succeeded ไม่ query latest data ใหม่กลาง render รายงานเดิมจึง reproducible ด้วย manifest/template/version เดิม (binary timestamps อาจต่างกันหากไม่กำหนด deterministic metadata)

อ้างอิงเรื่อง task idempotency และ retries: [Celery Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html)
