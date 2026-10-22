# สถานะการพัฒนา

วันที่ 2026-10-17 เขตเวลา Asia/Bangkok

## Phase 0 — เอกสาร (ทำแล้ว)

- จัดเก็บชุดวิเคราะห์ทั้งหมดใน `C:\Users\sakna\Documents\myTools\srtcheck_report` ตามคำสั่งผู้ใช้ เป็นโครงการแยกจาก `srt-website` และกำหนดขอบเขตนี้ไว้ใน AGENTS.md/START_HERE.md

- อ่านโครงสร้างและข้อมูลไฟล์ master Excel, ผลตรวจเดิม และ Word ตัวอย่างแบบ read-only
- อ่าน Google Sheets metadata และตัวอย่างสองช่วงใน tab เป้าหมาย
- ยืนยันกับผู้ใช้ว่าต้องแก้ข้อมูลใน Google Sheets แล้วเว็บไซต์ตรวจใหม่
- จัดทำเอกสารข้อกำหนด สถาปัตยกรรม กฎตรวจ รายงาน UX security operations และ acceptance tests
- เพิ่มเครื่องมือ `tools/inspect_sources.py` สำหรับอ่านไฟล์ในเครื่องและเก็บผลวิเคราะห์ใน private/inspection ซึ่งไม่เข้า Git

## Phase 1 — Foundation (ทำแล้วในขอบเขต development)

- สร้าง Django 5.2.18 บน Python 3.11.9 พร้อม dependency lock ที่ `requirements.lock`; แยกค่า `APP_ENV=dev/test/prod`, อ่าน config จาก environment และปฏิเสธค่า production ที่จำเป็นไม่ครบ
- สร้าง PostgreSQL 17 cluster แยกเฉพาะโครงการใน `.local/pgdata` บน 127.0.0.1:55432 และ migration เริ่มต้นสำหรับ employees, masterdata, imports, validation, reviews, reports, audit รวมถึง sessions ไม่มีการใช้ฐานข้อมูลหรือไฟล์ของโครงการอื่น
- สร้าง raw row snapshots, logical records, revisions, validation runs/issues, decisions, acceptance, report manifest และ audit schema แยกตาราง; มี FK, unique/check constraints และ index ที่เกี่ยวข้อง ขณะนี้ schema ของ phase หลังยังไม่มี workflow ใช้งาน
- สร้าง mock Sheets reader แบบอ่านไฟล์ fixture ในโครงการเท่านั้นและ staging service ที่ตรวจ header, เก็บ tab ID/row/cell/raw/formatted/read time, แยก PID/TTS, เก็บ TTS-only, รักษาแถวข้อความเหมือนกันสองแถว และไม่นำเข้า snapshot เดิมซ้ำ
- สร้างหน้าเว็บภาษาไทยจากข้อมูลใน PostgreSQL พร้อมปุ่มนำเข้าจำลอง, CSRF, ป้ายระบุข้อมูลจำลอง, จำนวน PID/TTS, แถวรอตรวจ และ health endpoints; ข้อความต้นทางถูก escape ก่อนแสดง
- เพิ่ม PowerShell script เปิด/ปิด PostgreSQL เฉพาะโครงการ, README คำสั่งเปิด/ทดสอบจริง และ VS Code task เปิดเว็บแบบโหลดใหม่เมื่อแก้โค้ด; Dockerfile/Compose/CI ที่เคยเตรียมถูกนำออกตาม D-11

### คำสั่งทดสอบและผลจริง 2026-10-17

| คำสั่ง/การตรวจ | ผลที่สังเกต |
| --- | --- |
| `./tools/start-local-db.ps1` | local PostgreSQL พร้อมที่ 127.0.0.1:55432 |
| `.venv/Scripts/python.exe manage.py migrate --noinput` | migrations ทุก app สำเร็จ |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe -m pytest -q` | 5 passed บน PostgreSQL จริง: TTS-only, PID+TTS, ignored/default row, duplicate content multiplicity, idempotent import, header drift/invalid locator และ CSRF/XSS |
| เปิด `runserver --noreload 127.0.0.1:8000` แล้ว GET `/`, POST `/mock/import`, GET `/health/ready` | HTTP 200 ทั้งหน้าและ import; ready=`ready`; หน้าแสดงข้อความจำลอง |
| SQL นับหลัง HTTP import | 1 batch, 5 snapshots, 3 PID revisions, 2 TTS revisions |
| VS Code Problems หลังแก้ไฟล์ | ไม่พบ errors |
| `.venv/Scripts/python.exe tools/verify_docs.py` | ตรวจ Markdown 13 ไฟล์, errors=[] และ source fingerprints ไม่เปลี่ยน |
| ตั้ง `APP_ENV=prod` โดยไม่ให้ secret/database/access/storage config แล้ว `manage.py check` | ปฏิเสธการเริ่มด้วย `ImproperlyConfigured: Production security and storage settings are incomplete` ตามที่ตั้งใจ |
| VS Code task `Start local website` เรียก `tools/start-local.ps1` | เปิด PostgreSQL, migrate โดยไม่มี migration ค้าง, Django 5.2.18 เริ่มที่ 127.0.0.1:8000 พร้อม `Watching for file changes with StatReloader` |
| หลังปรับเป็น local-only: GET `/`, GET `/health/ready`, `manage.py check`, `makemigrations --check --dry-run`, `pytest -q` | HTTP 200, ready=`ready`, system check 0 issues, no changes, 5 passed บน PostgreSQL |
| ตรวจการรันอัตโนมัติหลังผู้ใช้แจ้งปัญหา | VS Code task ตั้ง `runOn=folderOpen`; เรียก `tools/start-local.ps1` ซ้ำแล้วตรวจพบเว็บเดิมโดยไม่เปิดซ้ำ; แตะเวลาแก้ไข `app/config/urls.py` แล้ว Django StatReloader เปลี่ยน process PID 3184 → 18684 และ `/health/ready` ยังเป็น `ready`; เปิดหน้าเว็บใน integrated browser ได้ |

### ข้อจำกัดของ Phase 1

- ตาม D-11 งานนี้ใช้ local เท่านั้น ไม่มีตัว deploy/Compose/CI ใน workspace และยังไม่ได้ commit; ขั้นตอน production รอคำสั่งแยก
- mock adapter ใช้ fixture สังเคราะห์; ยังไม่มี credential หรือการอ่าน Google Sheets production และไม่มีการเขียนกลับ Sheets
- records ยังเป็น imported/unparsed; employee/date เป็น null พร้อมเหตุผลที่ต้อง mapping/parse; ยังไม่มี master import, validation rules, review/acceptance, report generation หรือการพิสูจน์ identity ข้าม import ที่เปลี่ยนแถว
- UI เป็น skeleton สำหรับตรวจว่าฐานและ mock import ทำงาน ไม่ใช่ workflow ใช้งานจริง; ไม่อ้าง production readiness, Word UAT หรือความถูกต้องของข้อมูลเดินรถ
- trust authentication ของ local PostgreSQL ใช้เฉพาะ loopback development และห้ามใช้สำหรับ production

## Phase 2 — Master data (local implementation 2026-10-17)

- `app/masterdata/services.py` นำเข้า XLSX ทั้ง 3 sheets รวม train blocks P:R, merged station/cause rows, พิกัดเซลล์, quality issues และสำเนาใน `private/master/` โดยไม่แก้ไฟล์ต้นฉบับ
- preview กับ activate แยกกัน ใช้ transaction และตรวจ active version ที่คาดไว้; conflict ต้องรับทราบชัดก่อนเปิดใช้ มีหน้าเว็บ `/master/` และ master จำลอง
- `tests/test_masterdata.py` มี 4 tests สำหรับ blocks/P:R, conflict/activate, sheet หาย และหน้าเว็บ upload/activate ผ่าน PostgreSQL

## Phase 3 — Source import (local implementation 2026-10-17)

- `app/imports/adapters.py` มี mock และ Google Sheets adapter ที่ใช้ readonly scope พร้อม allowlist ของ spreadsheet ID จาก environment; อ่าน metadata/tab ID, ช่วงละไม่เกิน 500 แถว และตรวจความสอดคล้องของการอ่านซ้ำ ไม่มี write API
- snapshot เก็บ raw/formatted, tab ID, ทุกพิกัด A:T และเวลาอ่าน; reconciliation ไม่จับคู่จากเลขแถวหรือ hash อย่างเดียวเมื่อกำกวม แยก pending candidate, เก็บ TTS-only และ PID+TTS; import snapshot เดิมไม่เพิ่มซ้ำ
- `tests/test_google_adapter.py` 2 tests ของ adapter จำลอง response ผ่าน; `tests/test_foundation.py` 6 tests ครอบคลุม import/refresh/multiplicity และ UI ผ่าน
- **ยังไม่ตรวจ live Sheets** เพราะไม่มี credential/authorized staging source ในเครื่องนี้ ผล Phase 3 จึงยังไม่ผ่านเกณฑ์ staging จริง

## Phase 4 — Validation and review (local implementation 2026-10-17)

- `app/validation/services.py` ตรวจ alias/date พ.ศ.–ค.ศ./Thai digits, source text, train subject กับ D/master/route, PID cause/bilingual, TTS delay ambiguity, เวลาและสถานะ พร้อม run/version/source evidence
- UI `/review/` แสดงรายการ, diff ฉบับก่อน, snapshot/cells/เวลาอ่าน, issue และเหตุผล; issue decision แยกตาราง ใช้ lock version; ไม่แก้ Sheets หรือ auto-fix
- `tests/test_validation.py` 8 tests และ `tests/test_reviews.py` 1 test ผ่าน; finalized revisions ห้าม revalidate เพื่อคงหลักฐาน accepted
- **ยังไม่ครบกฎทั้งหมดใน docs/04** เช่น station, cross-language slot, sequence gap, source duplicate, multi-segment semantics; ยังไม่อ้างว่า rule coverage ครบ Phase 4

## Phase 5 — Acceptance (local implementation 2026-10-17)

- `app/reviews/acceptance.py` ตรวจ batch/full scan, validation run/rule/master ล่าสุด, blocker/decision, source freshness แบบอ่านซ้ำและ unique hash ก่อน transaction; lock logical/revision, idempotency key, supersede/revoke และ audit
- หน้า detail มีปุ่มยืนยัน/เพิกถอน เลือกชื่อผู้ดำเนินการเองพร้อมคำเตือนว่าไม่ใช่ authentication; pending ไม่เข้ารายงาน
- `tests/test_acceptance.py` 4 tests ผ่าน ครอบคลุม retry, stale/unreachable source, supersede หลังยืนยัน และ finalized immutability; **ยังไม่มี concurrent process stress test** จึงยังไม่ผ่าน exit gate concurrency เต็ม

## Phase 6 — Reports (local implementation 2026-10-17)

- `app/reports/services.py` freeze manifest ณ cutoff โดยเลือก accepted ที่ยังไม่ superseded/revoked ในเวลานั้น; แยกรายคนตาม record date, สร้างรายวัน/เดือน/ปี, summary buckets และ DOCX ตาราง 7 คอลัมน์ รายงาน partial ต้องกดรับทราบ
- แต่ละ `ReportJob` เก็บ manifest, coverage, checksum, file key, generated time, replacement link และ `ReportItem`; ไฟล์ใน `private/reports/` ดาวน์โหลดผ่าน endpoint เฉพาะ local ที่ตรวจ checksum และไม่ cache; คำสั่ง `manage.py process_report_jobs` ใช้ประมวลผล queued jobs ที่ค้าง แต่หน้าเว็บยังประมวลผลใน request โดยตรง
- `tests/test_reports.py` 3 tests ผ่าน: cutoff/revoke ย้อนหลัง, DOCX structure/yod ตรง manifest/private download, เดือน/ปีใช้ยอดเดียวกัน; ในเว็บจริงสร้างรายงาน mock 1 TTS ได้รหัส `04311ea1-e786-4175-814a-b964629ba8c9` และแสดง download
- **ยังไม่ผ่าน visual QA/UAT**: เรียก `render_docx.py` กับตัวอย่าง empty/long ครั้งแรกขาด `pdf2image`; ติดตั้งแล้วลองใหม่พบว่าไม่มี `soffice.exe` สำหรับแปลง DOCX; ลอง Microsoft Word COM export แต่ค้างก่อนสร้าง PDF จึงยุติ process ที่เริ่มเอง ยังไม่มีภาพทุกหน้า/การเปิด Word แบบ UAT; รูปแบบเดือน/ปีและหน่วยนับยังเป็น proposed, ยังไม่มี full coverage proof หรือ background worker ภายนอก request

### คำสั่งและผลตรวจล่าสุด 2026-10-17

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe manage.py migrate --noinput` | migration ของ imports/masterdata/reports สำเร็จ |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `28 passed in 3.45s` บน PostgreSQL หลังปรับหน้าแรกให้แสดงเฉพาะชุดล่าสุด |
| `.venv/Scripts/python.exe manage.py process_report_jobs` | `Processed 0 queued report jobs` (ไม่มีงานค้าง ณ เวลาตรวจ) |
| GET `http://127.0.0.1:8000/health/ready` หลังแก้ไฟล์ | HTTP 200, `{"status": "ready"}`; Django StatReloader ยังคงให้เว็บตอบหลังแก้ |
| browser E2E mock: โหลดชื่อ → เปิดใช้ master → import/validate → ยืนยัน TTS row 10 → สร้าง daily report | หน้าเว็บแสดง `accepted`, หลักฐาน acceptance และ daily DOCX 1 TTS |
| `render_docx.py` กับ empty/long sample | ครั้งแรกขาด `pdf2image`; หลังติดตั้งแล้ว retry ไม่สำเร็จ: `FileNotFoundError: LibreOffice soffice.exe was not found on PATH`; ไม่มี PNG ให้ตรวจ |
| Microsoft Word COM open/export QA samples | ค้างก่อนออก PDF; ยุติ process Word ที่เริ่มจากการทดสอบ ไม่มีหลักฐาน Word UAT |
| `.venv/Scripts/python.exe tools/verify_docs.py` | Markdown 13 ไฟล์, `errors=[]`, fingerprints ของไฟล์ต้นฉบับทั้ง 3 ไม่เปลี่ยน |

## ยังไม่ได้ทำและข้อจำกัดรวม

- ผ่าน workflow local ด้วย mock; ยังไม่พิสูจน์การเชื่อม authorized staging Google Sheets จริงและไม่เคยเขียนกลับ Sheets
- กฎตรวจทั้งหมด, reconciliation/manual review สำหรับกรณีซับซ้อน, concurrency/retry stress, report coverage เต็ม, visual Word QA และรูปแบบรายงานที่เจ้าของระบบรับรองยังไม่ครบ
- Phase 7–8, deploy/CI, load/security/recovery UAT และการใช้ production ยังไม่ทำตามคำสั่ง local-only; ไม่ commit

## หลักฐานการตรวจในรอบเอกสาร

- Local reader: openpyxl และ python-docx จาก bundled runtime อ่านไฟล์สำเร็จ
- Source workbook inspection: เก็บ hashes/rows/merge structure ไว้ใน private/inspection/summary.json และไฟล์ประกอบ
- Google connector read-only: metadata และ `ต.ค. 69!A1:T24`, `A900:T940` สำเร็จ
- เอกสารและ relative links: ตรวจด้วย tools/verify_docs.py หลังเขียนไฟล์ครบ ผลจริงบันทึกใน private/inspection/docs-verification.json

สถานะ tests ของเว็บใน Phase 1 ดูตารางผลจริงด้านบน; การตรวจ Markdown ของ Phase 0 ไม่ใช่หลักฐาน functional tests

## งานถัดไป

ทำกฎ Phase 4 ที่ยังขาดและทดสอบ concurrent acceptance, ต่อ authorized staging Sheets แบบอ่านอย่างเดียวเมื่อมี credential, เพิ่ม report worker/coverage policy และ render/Word UAT ทุกหน้า ก่อนเรียก Phase 2–6 ว่าออกจาก phase ครบ; คงเว็บ local/autoreload และไม่สร้างตัว deploy จนกว่าจะสั่ง

## อัปเดตตามคำสั่งหน้าแรกและรายงาน 2026-10-17

- หน้าแรกบังคับเลือกชื่อ เคณ/บัง/ตั้ง/ปอน/เจมส์ก่อนเข้าหน้าข้อมูล; ชื่อผู้บันทึกอ้างจากคอลัมน์ A และวันที่รายงานจากคอลัมน์ B การเลือกชื่อเป็น local self-declaration ไม่ใช่ authentication
- หน้า report รองรับชนิดรายวัน/เดือน/ปีและช่วงวัน inclusive; ผู้ใช้ทั่วไปสร้างและดูรายงานของชื่อตัวเอง ส่วน เคณ กรองรายงานเป็นรายคนหรือทุกคนและสร้างรายงานให้ผู้บันทึกที่เลือกได้ การกรองนี้เป็นขอบเขต workflow ในเครื่องเท่านั้น
- real import ใช้ Google Sheets readonly adapter; หลังอ่าน full scan จะบันทึก acceptance เป็น `owner_assumed` แยก audit และไม่อ้างว่า validation ผ่าน ใช้เฉพาะแถวที่ map ชื่อและวันที่ได้ มีข้อความ และไม่มี reconciliation ค้าง ผู้ดำเนินการเลือกคนเดียวกับผู้บันทึกได้
- อัปเดต `.env.example` ให้ใช้ ID ชีตที่ระบุในเอกสารและ `MOCK_SHEETS=0`; `tools/start-local.ps1` โหลด `.env` โดยไม่ execute ค่าเพื่อให้ใส่ path credential เฉพาะเครื่องได้
- ไฟล์ `.env` local มี spreadsheet ID ใน allowlist แล้ว แต่ยังขาด service-account credential (`GOOGLE_CREDENTIALS_REF` ว่าง/ไม่มีไฟล์) ดังนั้นเว็บ local ยังไม่ได้ดึงข้อมูลจริงและไม่แสดง mock แหล่ง Google connector ในแชตอ่านได้เพียง metadata/ตัวอย่าง read-only; ไม่ใช่ credential ที่เว็บนำไปใช้ได้

### ผลตรวจจริงของการอัปเดตนี้

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q` | `30 passed in 3.27s` บนฐานข้อมูลทดสอบ |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| GET `http://127.0.0.1:8000/health/ready` | HTTP 200, `{"status": "ready"}` |
| Browser GET `/` ก่อนเลือกชื่อ และเลือก เคณ | หน้าเริ่มด้วยตัวเลือก 5 ชื่อ; หลังเลือก เคณ แสดงว่า service-account credential ขาดและไม่แสดง mock rows |
| Browser GET `/reports/` ในฐานะ เคณ | แสดงตัวกรองรายคน/ทุกคน ชนิดรายงาน 3 แบบ และ date range |
| Google Sheets adapter / local environment | พบแหล่งชีตใน docs; ไม่มี credential path ที่ใช้งานได้ในเครื่อง จึงยังไม่ได้ import live data ผ่านเว็บและไม่มีการเขียนต้นทาง |

ยังไม่ถือว่าการเชื่อม live data ผ่านเว็บเสร็จจนกว่าจะมี service-account JSON แบบอ่านอย่างเดียวอยู่นอกโครงการและแชร์ spreadsheet เป็น Viewer; หลังติดตั้ง credential ต้อง restart task/server, import tab จริง, ตรวจ row counts/acceptance และทดสอบ report บน snapshot จริง

## เปิด Google Chrome อัตโนมัติ 2026-10-17

- `tools/start-local.ps1` ตรวจหา Google Chrome, เปิดหน้าต่างใหม่เมื่อเว็บรันอยู่แล้ว และระหว่าง cold start เรียก `tools/open-local-browser.ps1` ให้รอ `/health/ready` ก่อนเปิด Chrome ที่ `http://localhost:8000/`
- Chrome ถูกเปิดเป็นหน้าต่างแสดงผลตามคำสั่งผู้ใช้; process helper ที่รอ health ทำงานแบบซ่อน ส่วน Django development server ยังคงเปิด autoreloader

| การตรวจ | ผลจริง |
| --- | --- |
| `& ./tools/start-local.ps1` ขณะเว็บยังไม่พร้อม | PostgreSQL พร้อม, migrations ไม่มีค้าง, Django `Watching for file changes with StatReloader` และเริ่มที่ `127.0.0.1:8000` |
| Chrome process หลังเริ่มเว็บ | พบหน้าต่าง `srtcheck_report — เลือกชื่อผู้ใช้งาน - Google Chrome` |
| Log จาก Chrome | GET `/` และ `/static/style.css` ตอบ HTTP 200; health endpoint ตอบ `{"status": "ready"}` |
| เปิดสคริปต์ซ้ำขณะเว็บรันแล้ว | branch existing-server เรียก Chrome ด้วย `--new-window` โดยตรง |
## UI refresh — local design pass 2026-10-18

- ปรับ shell ของทุกหน้าด้วย template กลาง `app/templates/base.html`: sidebar สำหรับ desktop/tablet, mobile header, user chip และ footer ที่ย้ำ local/read-only scope
- ปรับ visual system ใน `app/static/style.css` เป็นพื้นขาว/เทาอ่อน ข้อความดำ/เทาเข้ม และแดง `#DC2626` เป็น accent ตามคำสั่งล่าสุด พร้อม responsive layout, focus state, hover, reduced-motion และตารางเลื่อนเฉพาะส่วน
- ปรับหน้า home, sources, review queue, revision detail, reports, master และ employees ให้ใช้ hierarchy/labels/action เดียวกัน โดยคง endpoint, form action, field name, workflow read-only, snapshot, validation, acceptance และ report behavior เดิม
- อ่าน Google Sheets URL แบบ read-only เพื่อยืนยัน metadata และตัวอย่างช่วง `ต.ค. 69!A1:T24`, `จอ/รหัสสถานี!A1:K20`, `ศูนย์เหตุ!A1:F20`; ไม่มีการเขียนกลับหรือแก้ไขข้อมูลบน Google Sheets
- เพิ่ม `private/inspection/live_sheet_preview.json` จากการอ่าน connector แบบ read-only ของ `ต.ค. 69!A9:T18` และให้หน้า `/sources/` แสดง preview พร้อม range, tab ID และลิงก์กลับไปยังช่วงต้นทาง; ไฟล์อยู่ใต้ `private/` จึงไม่เข้า Git/public storage
- ตรวจซ้ำผ่าน Chrome session ที่ผู้ใช้ sign-in Google อยู่แล้ว: เปิด spreadsheet จริงได้ และหน้า `/sources/` แสดง snapshot 6 แถวจาก `ต.ค. 69!A9:T18` โดยไม่เขียนกลับชีต; credential ของ Django backend ยังไม่ถูกตั้งค่า จึงระบุสถานะนี้แยกจาก preview อย่างชัดเจน

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `30 passed in 2.85s` |
| GET `http://127.0.0.1:8000/health/ready` | HTTP 200, `{"status": "ready"}` |
| Browser responsive check | 1440px/820px แสดง sidebar; 390px ใช้ mobile header; ทุกขนาดที่ตรวจไม่มี horizontal overflow |
| Browser workflow check | หน้าเลือกชื่อ → เลือก `เคณ` → overview แสดง 4 stat cards, 6 navigation links และข้อความเตือน credential ตามสถานะจริง |

### ข้อจำกัด

- เว็บ local ยังไม่มี service-account credential จึงยังไม่สามารถยืนยัน live import ผ่านเว็บได้; การอ่านชีตในรอบนี้เป็น connector read-only สำหรับสำรวจข้อมูลเท่านั้น
- ยังไม่มีการทำ Word visual QA/UAT หรือเพิ่ม test เฉพาะ visual interaction; test suite ที่มีอยู่ทั้งหมดผ่านหลังปรับ template

## Masterdata import — local database 2026-10-18

- นำเข้า `C:\Users\sakna\Downloads\ตค\masterdata.xlsx` แบบ read-only ผ่าน `preview_master`; workbook มี 3 ชีตตามสัญญา: `ศูนย์เหตุ`, `ขบวนรถ`, `จอรหัสสถานี`
- สร้าง master version hash `ac8eef08a2858dfdde86cbb4fba97230d9c7707067c56f05b9316fa82a25b4b4` ใน PostgreSQL local และเก็บ raw XLSX ใน `private/master/`; ไม่แก้ไฟล์ต้นฉบับ
- ผลนำเข้าจริง: `TrainReference=9,924`, `StationReference=670`, `CauseReference=142`, `MasterQualityIssue=109`
- เพิ่ม migration `masterdata.0003` ขยาย `CauseReference.group_code` จาก 2 เป็น 100 ตัวอักษร เพราะค่า group ในไฟล์จริงเป็นข้อความหลายบรรทัด เช่น `(1) ออกต้นทางล่าช้า...` ไม่ใช่รหัสตัวเลขสั้นตาม fixture เดิม
- เวอร์ชันใหม่ยังเป็น `preview` ไม่ใช่ `active` เพราะมี quality issues; ต้องตรวจและรับทราบก่อนเปิดใช้ตาม workflow เดิม

### ผลตรวจจริง 2026-10-18

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe manage.py migrate --noinput` | migration `masterdata.0003` สำเร็จ |
| นำเข้าไฟล์จริงผ่าน `preview_master` | สำเร็จ, `created=True`, hash ตรงกับต้นฉบับ |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `30 passed in 2.58s` |
## 2026-10-18 — today PID snapshot and local acknowledgement

- Added the read-only today view at `/sources/today/`. It filters exact employee name and local date, sorts by column C descending, and places unsaved rows before saved rows.
- The view displays columns A–H, source row locator, master-data train/route result, cause code plus six-group explanation, and a non-mutating bilingual review note.
- Added `SavedSheetRow` and transaction-protected revision saves. Save and Save all write only to the local database; source row changes require confirmation and create a new local revision. The Edit link opens the exact Google Sheets row in a new tab.
- Live evidence used: local snapshot `private/inspection/live_sheet_today.json`, read from the signed-in Google Sheets page. No Google Sheet write was performed.
- Validation: `manage.py check` passed; pytest `32 passed`. `/health/ready` returned `{"status": "ready"}`.
- Known limitation: the current local employee selector contains an exact name that does not match the source spelling `ปอนด์`; it is intentionally not fuzzy-mapped. That user will show no rows until the owner verifies/adds the alias.

## 2026-10-20 — เปลี่ยนผู้ใช้งานและจำกัด Google Sheets เป็น A–H

### สิ่งที่เสร็จ

- เพิ่ม `/user/change/` และลิงก์ **เปลี่ยนผู้ใช้งาน** บนแถบด้านบนทุกหน้าผ่าน context processor ใช้รายชื่อเดิมและ POST/CSRF endpoint เดิม หลังเปลี่ยนกลับหน้าหลัก; report scope ใช้ชื่อใหม่ โดยไม่เปลี่ยน session ของคนอื่นหรือผู้ดำเนินการในประวัติเดิม
- ลบการ์ดสรุป 4 ใบในภาพรวมและแถบ notice/error สองแถบในหน้านำเข้าตามภาพแนบ การนำเข้าไม่สำเร็จจาก POST ยังแจ้งข้อผิดพลาดตามจริง
- Google API อ่าน header `A9:H9` และ chunk A–H ทั้ง FORMULA/FORMATTED_VALUE และรอบตรวจ freshness; stage เก็บ raw/formatted/provenance เพียง 8 คอลัมน์ใน mapping version 2 และบันทึก coverage columns/channels ชัดเจน โดยไม่แก้ schema ฐานข้อมูล
- ขอบเขตใหม่สร้างเฉพาะ PID; reconciliation ไม่ตีความ TTS นอกขอบเขตว่าแถวถูกลบ ไม่แก้ snapshot/mapping เก่า และคง domain/tests สำหรับประวัติ PID/TTS เดิม
- ตาราง preview จับคู่หัวคอลัมน์ตรงตัว เพราะไฟล์ตัวอย่างเดิมเลือก A/B/D/.../M มาแสดง ไม่ใช่คอลัมน์ต่อเนื่อง; แสดง A–H พร้อมลิงก์ช่วงใหม่ โดยไม่เขียนทับไฟล์เดิม ช่องที่ตัวอย่างเก่าไม่มีเก็บเป็น null และแสดงขีด
- ปรับการตัดบรรทัดตารางเพื่อไม่ให้ชื่อ/วันที่แตกกลางคำ และคง multiline ในข้อความ PID
- แก้ tests วันนี้ให้ตรึงวันที่ fixture แทนการขึ้นกับวันรัน และระบุชื่อ index `SavedSheetRow` ให้ตรง migration 0003 เดิม เพื่อไม่เกิด migration rename ที่ไม่จำเป็น
- บันทึกคำสั่งเจ้าของระบบ D-14–D-16 ใน docs/09 และปรับ README; ไม่ commit/deploy ไม่เขียนกลับ Sheets

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `36 passed in 4.56s` หลังแก้ legacy preview mapping; ครอบคลุม A–H request/storage/provenance, reimport, header drift, freshness, ประวัติ TTS, user switching/CSRF/session/report scope |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 ไม่มี migration ค้าง |
| GET `http://127.0.0.1:8000/health/ready` | HTTP 200, `{"status": "ready"}` |
| Chrome local workflow | เปิดหน้าเปลี่ยนชื่อ เลือกเคณ → บังสำเร็จ แล้วคืนเคณ; แถบชื่อแสดงทั่วหน้า, การ์ดเดิมหาย, หน้านำเข้าแสดง A–H 8 คอลัมน์ + locator แถว และไม่มีแถบส้ม/แดงเดิม |
| Development server | ตรวจ process ใช้ `manage.py runserver 127.0.0.1:8000` ไม่มี `--noreload`; โหลดโค้ดใหม่และตอบ HTTP ได้ |

หลักฐานภาพตรวจด้วย Chrome: `private/inspection/ui-2026-10-20/home.jpg` และ `sources.jpg` เก็บใน private local เท่านั้น

### ข้อจำกัดและงานถัดไป

- Django ยังไม่มี credential สำหรับดึง Google Sheets สด จึงตรวจ adapter ด้วย synthetic API responses และตรวจ UI จาก snapshot local เดิม ไม่อ้างว่า live import สำเร็จ
- snapshot preview เดิมไม่มีคอลัมน์ C (จำนวนประกาศ) จึงแสดงว่าง; ไม่เดาค่าหรือดึงจาก M มาแทน ข้อมูลตัวอย่างบางแถวมีเฉพาะ TTS เดิมจึงไม่มีรายละเอียด PID ใน scope A–H
- งานถัดไปเมื่อมี credential ที่เจ้าของระบบจัดให้: ตรวจ live read-only import A–H และ header mapping กับ tab ที่ต้องการจริง
- ไม่มีการแก้รายงาน Word ในรอบนี้ จึงไม่ใช่การรับรอง Word visual QA/UAT ใหม่

## 2026-10-20 — ผลการดึงข้อมูลเฉพาะชื่อผู้ใช้งานและวันนี้ (D-17)

### สิ่งที่เสร็จ

- เพิ่ม domain selector เปรียบเทียบ A กับชื่อผู้ดำเนินการแบบ exact และ parse B ด้วยกฎวันที่ พ.ศ./ค.ศ./เลขไทยเดิม โดยใช้วันที่ Asia/Bangkok จาก server ไม่ใช้ชื่อหรือวันที่ที่ client ส่งมากำหนด scope
- กรองผล `/sources/` ทั้ง legacy preview และ snapshot ของ batch ที่เพิ่งดึงสำเร็จ; หลัง POST ดึงข้อมูล redirect มาดูผลในหน้านี้ และกรองใหม่เมื่อเปลี่ยนชื่อหรือเปิดหน้าหลังข้ามวัน
- หากไม่มีแถวตรงทั้งสองเงื่อนไขแสดง “ยังไม่มีการบันทึก”; fetch failure ยังแจ้ง error และไม่แปลงเป็น empty result ที่แสร้งว่าอ่านสำเร็จ
- จำกัด owner-assumed acceptance ที่เรียกจากปุ่ม import เฉพาะคน/วันนี้ ป้องกันการยอมรับข้อมูลของคนอื่นหรือวันอื่นพร้อมกันโดยไม่เห็นรายการ; คง full A–H raw snapshot และประวัติเพื่อ reconciliation ไม่ลบข้อมูลนอก display scope
- หน้า `/sources/today/` ใช้กฎกรองชื่อ/วันที่เดียวกัน แสดงวันที่ปัจจุบันในหัวหน้าและข้อความ empty แบบเดียวกัน ไม่มี database schema change
- อัปเดต D-17/README ไม่ commit/deploy และไม่เขียนกลับ Google Sheets

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `51 passed in 3.07s` |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| Chrome `/sources/` | เห็นชื่อเคณ/วันนี้ 20 ต.ค. 2026 และ “ยังไม่มีการบันทึก” จาก snapshot local เดิม; ไม่มีแถวต่างชื่อ/ต่างวันแสดง |
| Server | `manage.py runserver 127.0.0.1:8000` เปิดพร้อม autoreload และโหลดโค้ดใหม่ได้ |

Tests ครอบคลุมวันก่อน/หลังวันนี้, ชื่ออื่น/ชื่อคล้าย/ช่องว่างท้ายชื่อ, invalid/ambiguous date, พ.ศ./ค.ศ./เลขไทย, ข้ามวันเวลาไทยแม้ active timezone เป็น UTC, POST ปลอมชื่อ/date, การเปลี่ยนชื่อหลังดึง, reimport ไม่ยอมรับซ้ำ, จำกัด acceptance และ fetch failure

ภาพหลักฐาน local: `private/inspection/ui-2026-10-20/current-user-today.jpg`

### ข้อจำกัดและงานถัดไป

- ยังไม่มี credential สำหรับ Google API ใน Django: ทดสอบเส้นทาง POST import ด้วย synthetic reader และ browser ด้วย snapshot local เดิม ไม่ได้ยืนยันว่าชีตสดไม่มีข้อมูลวันนี้จริง
- งานถัดไปเมื่อมี credential: ทดสอบ read-only import tab จริงกับผู้ใช้งานที่มีรายการวันนี้และผู้ไม่มีรายการ; ไม่แก้ aliases ที่ยังไม่ได้รับรอง
- การแยกชื่อเป็นขอบเขตหน้าผลการนำเข้า ไม่ใช่ authentication และไม่เปลี่ยนขอบเขตรายงานย้อนหลังที่กำหนดไว้เดิม

## 2026-10-20 — แก้ชื่อผู้บันทึกที่เพิ่มแล้วไม่ปรากฏในตัวเลือก (D-18)

### สิ่งที่เสร็จ

- สาเหตุ: `local_users()` และหน้ารายงานกรองชื่อด้วยรายการ 5 ชื่อเริ่มต้น ทำให้ชื่อที่เพิ่มผ่าน `/employees/add` มีอยู่ในฐานข้อมูลแต่เลือกไม่ได้
- เปลี่ยนตัวเลือกหน้าแรก/เปลี่ยนผู้ใช้งาน/ผู้บันทึกรายงาน และการตรวจชื่อฝั่ง POST ให้ใช้รายชื่อ active จากฐานข้อมูลชุดเดียวกัน คง 5 ชื่อเดิมไว้ก่อนแล้วตามด้วยชื่อเพิ่มเติม
- ไม่เปิดใช้ชื่อที่ inactive กลับอัตโนมัติ และไม่นำ employee ที่มีเฉพาะ alias จาก `synthetic_fixture` มาอยู่ใน workflow จริง
- ผู้บันทึกใหม่เลือกตัวเองและส่งคำขอสร้างรายงานของตัวเองได้; เคณเลือกผู้บันทึกใหม่ได้ โดยคงขอบเขตรายงานเดิม ไม่มี schema migration และไม่แก้รูปแบบ DOCX
- ปรับ README และบันทึก D-18 ไม่ commit/deploy และไม่เพิ่มรายชื่อทดสอบลงฐานข้อมูลใช้งานจริง

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `53 passed in 3.83s` รวม regression เพิ่มชื่อผ่านฟอร์ม → เลือกผู้ใช้ → เลือกผู้บันทึกรายงาน และตรวจ scope ของ POST สร้างรายงาน |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 |
| ตรวจฐานข้อมูล local และ render `/user/change/` ผ่าน Django client | มีผู้ใช้งานให้เลือก 7 คน รวมชื่อเพิ่มเติม 2 คน; ทั้งสองชื่อมี option ใน HTML แล้ว โดยไม่บันทึกชื่อจริงลง log |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| Server | `manage.py runserver 127.0.0.1:8000` เปิดพร้อม autoreload |

### ข้อจำกัดและงานถัดไป

- รอบนี้แก้รายชื่อและการเลือกเท่านั้น ไม่เปลี่ยนกฎ A ตรงกับชื่อที่เลือก/วันที่วันนี้ และไม่ได้ตรวจ live Sheets ใหม่
- Regression สำหรับ POST สร้างรายงานใช้ mock ของ `create_report` เพื่อตรวจการส่งผู้บันทึกและ scope; ไม่ใช่ Word visual QA/UAT ใหม่
- ผู้ใช้รีเฟรชหน้าตัวเลือกที่เปิดค้างไว้ได้ทันที ไม่ต้องเพิ่มชื่อเดิมซ้ำ

## 2026-10-20 — CRUD ชื่อผู้บันทึก (D-19)

### สิ่งที่เสร็จ

- เพิ่มหน้า **จัดการผู้บันทึก** `/employees/`: ตารางรายชื่อ/ชื่อใน Sheets/สถานะ พร้อมเพิ่มชื่อ เปิดดูและแก้ไขรายละเอียด ลบจากตัวเลือกแบบปิดใช้งาน และคืนค่า
- หน้าแก้ไขรองรับชื่อแสดง ชื่อใน Sheets หลายชื่อ (หนึ่งชื่อต่อบรรทัด) และสถานะ active; ตรวจความยาว/ค่าว่าง/alias ซ้ำและเก็บค่าที่กรอกเมื่อมี error ไม่มีการเขียนกลับ Google Sheets
- Domain services สร้าง/แก้ไข/ปิดใช้งาน/คืนค่าภายใน transaction พร้อม row lock, optimistic `lock_version`, unique alias constraint และ audit before/after ในฐานข้อมูล ไม่มี partial employee เมื่อ alias ชนกัน
- Soft delete ทุกชื่อรักษา UUID, alias, ประวัติ snapshot/report และ FK เดิม; ปิดชื่อผู้ใช้งานปัจจุบันแล้วล้างชื่อที่เลือกใน session และไม่เปิดใช้งานกลับเอง
- Migration `employees.0002_employee_management` เพิ่ม lock_version และ can_view_all_reports และ seed 5 ชื่อครั้งเดียว โดยตรวจของเดิมก่อน; เลิก seed ใน GET/selector จึงแก้ชื่อเริ่มต้นได้โดยไม่ถูกสร้างกลับ
- ขอบเขตรายงานทุกคนของเคณผูกกับ employee เดิม ไม่ผูกข้อความชื่ออีกต่อไป และไม่เปิด field นี้ใน CRUD เพื่อให้การ rename ไม่เปลี่ยนขอบเขตการดูรายงาน; ชื่อใหม่ที่ใช้คำว่าเคณไม่ได้ขอบเขตนี้อัตโนมัติ ยังเป็น local self-declared workflow ไม่ใช่ authentication
- ปรับเมนู README และบันทึก D-19; เพิ่ม cache version ของ CSS ให้หน้าเดิมโหลดรูปแบบใหม่หลัง refresh ไม่ commit/deploy และไม่แก้ข้อมูลต้นทาง

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `59 passed in 2.77s` |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --noinput` | `employees.0002_employee_management... OK` บน PostgreSQL local |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| Chrome local | ตรวจภาพตาราง/ปุ่มเพิ่ม/แก้ไข/ลบและแบบฟอร์มแก้ไขจริง ไม่ส่งการแก้ชื่อหรือลบข้อมูลใช้งานจริงเพื่อทดสอบ |
| Server | `manage.py runserver 127.0.0.1:8000` เปิดพร้อม autoreload |

Regression ครอบคลุม CRUD cycle, ประวัติ SavedSheetRow และ UUID หลัง archive/restore, audit, duplicate alias rollback, stale edit/archive, CSRF/GET protection, local-only HTTP, XSS escaping, ล้าง session ของชื่อที่ปิด, ไม่ reseed ชื่อที่แก้/ลบ และ report scope หลัง rename

หลักฐานภาพ private local: `private/inspection/ui-2026-10-20/employees-crud.jpg`, `employee-edit.jpg`

### ข้อจำกัดและงานถัดไป

- การลบเป็น soft delete และคืนค่าได้ ไม่ใช่การลบประวัติหรือไฟล์รายงานถาวร
- การทดสอบ mutation ใช้ test database; browser ตรวจหน้าจอแบบอ่านอย่างเดียวเพื่อไม่เปลี่ยนรายชื่อจริงของเจ้าของระบบ
- ยังไม่มีการตรวจ live Sheets หรือ Word UAT เพิ่มในรอบนี้ งานถัดไปคือให้เจ้าของระบบใช้หน้าจัดการรายชื่อจริงตามต้องการ โดยกฎกรองชื่อ/วันที่วันนี้ยังคงเดิม

## 2026-10-20 — อ่านชีตจริงครบ A1:H1146 และแสดงจากฐานข้อมูล (D-20)

### สิ่งที่เสร็จ

- ตรวจ metadata จากชีตจริง: spreadsheet ID ตาม D-20, tab `ต.ค. 69` sheet ID `674540540`, หัวคอลัมน์ A9:H9 ตรง mapping และ row 1146 มีข้อมูลวันที่ `20/10/2026`
- อ่านค่าดิบและค่าที่แสดงของ A1:H1146 ครบ 8 ช่วงต่อชนิดค่า (ช่วงละไม่เกิน 150 แถว) ผ่านตัวเชื่อมต่อ Google Drive แล้วนำเข้า PostgreSQL local โดยเก็บทั้ง 1,146 แถวใน `SourceRowSnapshot` พร้อมพิกัด A–H, tab ID และเวลาอ่าน; row 1–9 ไม่ถูกสร้างเป็นประกาศ และ row 10–1146 ครบต่อเนื่อง 1,137 แถว
- batch ล่าสุดเป็น bounded read ถึง row 1146 (`full_scan=false`) จึงไม่อนุมานว่าแถวหลังจากนั้นหายไปหรือเพิกถอนข้อมูลเดิม; ข้อมูลดิบ/formatted ถูกเทียบกลับกับผลอ่านจากตัวเชื่อมต่อครบทั้ง 1,146 แถวโดยไม่พบค่าต่าง
- `/sources/` และ `/sources/today/` อ่านแถวจาก batch ล่าสุดในฐานข้อมูล ไม่อ่านไฟล์ JSON ตัวอย่างเก่า และกรองชื่อ A ตรงกับชื่อที่เลือกและวันที่ B เป็นวันนี้ตาม Asia/Bangkok ทุก request
- ปรับหน้ารายการวันนี้ให้แสดง A–H จากฐานข้อมูลโดยตรง เพิ่มทางเข้าจากเมนูด้านซ้าย และไม่มีขั้นตอนกดบันทึกซ้ำบนหน้านี้ ไฟล์ชั่วคราวที่ใช้ส่งข้อมูลจากตัวเชื่อมต่อเข้า PostgreSQL ถูกลบหลังเทียบความครบถ้วน ไม่แก้ต้นทาง ไม่ commit/deploy

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| อ่าน connector `A1:H1146` แบบ `FORMULA` และ `FORMATTED_VALUE` | ได้ 1,146 แถวต่อชนิดค่า หัว row 9 ตรง และท้าย row 1146 มีข้อมูล |
| ตรวจฐานข้อมูลกับค่าที่อ่านครบทุกแถว/ทุกคอลัมน์ | 1,146 แถว A–H ตรงทั้งหมด; batch ID `65212219-1de9-4639-bab7-ece8e2b32340` |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `60 passed in 3.67s` |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 |
| Django client กับฐานข้อมูล local | `/sources/` HTTP 200 แสดง 10 แถว และ `/sources/today/` HTTP 200 แสดง 10 แถว เมื่อเลือก `ปอนด์` |
| GET `/health/ready` | HTTP 200 |

### ข้อจำกัดและงานถัดไป

- การอ่านชีตจริงรอบนี้ทำผ่านตัวเชื่อมต่อในแชตและนำเข้า local แล้ว เว็บ local ยังไม่มี Google service-account credential จึงยังกดรีเฟรชชีตเองไม่ได้จนกว่าจะตั้งค่า read-only credential; หน้าจอแสดงข้อมูลฐานข้อมูลจากการอ่านครั้งนี้ ไม่ใช่การอ่านชีตใหม่ทุกครั้งที่เปิดหน้า
- ชื่อผู้ใช้งานเป็นชื่อที่เลือกใน session ตาม D-14 ไม่ใช่การพิสูจน์ตัวตน; ชื่อ A ต้องตรงตัว เช่น `ปอน` กับ `ปอนด์` เป็นคนละค่า จึงไม่รวมกันเอง
- รอบนี้ไม่ได้ยืนยันข้อมูลเป็น accepted revision ทั้งหมดหรือสร้างรายงาน Word ใหม่; ความครบของรายงานและ Word UAT ยังอยู่ภายใต้ข้อจำกัดเดิม

## 2026-10-20 — URL ชีตรายเดือนและหน้าแรกใหม่ (D-21)

### สิ่งที่เสร็จ

- ลบหน้าและ template ภาพรวม; `/` ส่งไปหน้าเลือกชื่อเมื่อยังไม่เลือก และส่งไป `/sources/` หลังเลือกชื่อ หน้า `/sources/` แสดงวันที่ปัจจุบันเป็นภาษาไทย/ปี พ.ศ. และกรอง A/B ตามชื่อที่เลือกและวันนี้
- ถอด sidebar ทุกหน้าของเว็บ local แล้วเพิ่มเมนูขวาสุดบน header มี “จัดการผู้ใช้งาน” และปุ่ม POST/CSRF “ออกจากระบบ” ซึ่งล้าง session ชื่อที่เลือกโดยไม่กระทบ session ของคนอื่น
- เปลี่ยนชื่อหน้า `/user/change/` เป็น “เลือกชื่อผู้บันทึกข้อมูล”; ตัวเลือกหลักเรียง ปอนด์, เจมส์, ตั้ง, บังนัน, เคณ ชื่อเก่า ปอน/บังไม่แสดง แต่ employee และประวัติยังอยู่ ชื่อใหม่ที่เพิ่มในอนาคตยังแสดงได้
- เพิ่ม `ImportSourceSetting` และ migration พร้อม seed URL เดือนเดิมจาก D-20; รับ URL `docs.google.com/spreadsheets/d/...` ที่มี gid เดียว ตรวจ hostname/protocol/path/gid แล้วเก็บ spreadsheet ID/tab ID ในฐานข้อมูลด้วย optimistic version เมื่อเปลี่ยน URL หน้า preview และรายการวันนี้จะอ่านเฉพาะ batch ของ URL ใหม่ ไม่ปนเดือนก่อน
- ปุ่มดึงข้อมูลใช้ URL/gid ที่เก็บฝั่ง server และตรวจ version ของฟอร์ม ไม่ใช้ spreadsheet ID หรือ sheet ID จาก POST ที่แก้เอง; Google API adapter อนุญาต ID ปัจจุบันจากฐานข้อมูล โดยยังต้องมี credential แบบอ่านอย่างเดียว
- อัปเดต README และ decision register; ไม่แก้ Google Sheets ไม่ commit/deploy

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe manage.py migrate --noinput` | `imports.0004_importsourcesetting` และ `employees.0003_current_selector_names` ผ่านบน PostgreSQL local |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `63 passed in 6.27s` |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 |
| Chrome local | หน้าเลือกชื่อแสดง 5 ชื่อตามลำดับ; หลังเลือก ปอนด์ เปิด `/sources/` ได้ เห็นหัวข้อวันที่ `20 ตุลาคม 2569`, URL ปัจจุบัน, 10 รายการจากฐานข้อมูล และเมนูขวาบน 2 รายการ ไม่มี sidebar |
| GET `/health/ready` | HTTP 200, `{"status":"ready"}`; development server ยังตอบหลังแก้ไฟล์ |

### ข้อจำกัดและงานถัดไป

- ยังไม่มี Google service-account credential ในเครื่องสำหรับให้เว็บ local กดดึงชีตจาก URL ใหม่เอง การบันทึก URL เปลี่ยนเป้าหมายและขอบเขตข้อมูลแล้ว แต่ข้อมูลของเดือนใหม่จะปรากฏหลังดึงสำเร็จเท่านั้น
- “ออกจากระบบ” เป็นการล้างชื่อที่เลือกใน session ของ local workflow ไม่ใช่ authentication จริง และไม่มีการเปลี่ยนขอบเขตการเข้าถึง production
- ยังไม่ได้แก้/ตรวจ Word DOCX ใน phase นี้

## 2026-10-20 — ย้ายฟอร์ม URL ไปหน้าตั้งค่าการนำเข้า (D-22)

### สิ่งที่เสร็จ

- ย้ายส่วน “URL สำหรับนำเข้าข้อมูล” ทั้งช่อง URL, ปุ่มบันทึก, ปุ่มดึงข้อมูล, spreadsheet/tab ID และข้อความสถานะ credential จาก `/sources/` ไปหน้า `/sources/settings/`
- เพิ่มรายการ “ตั้งค่าการนำเข้าข้อมูล” ในเมนูขวาบน หน้าแรกยังแสดงเฉพาะรายการของชื่อที่เลือกและวันที่วันนี้จากฐานข้อมูล
- บันทึก URL แล้วกลับหน้าตั้งค่าเพื่อเห็นค่าที่บันทึกและข้อความผลลัพธ์; ดึงสำเร็จกลับหน้ารายการ ส่วนข้อผิดพลาดกลับหน้าตั้งค่า
- อัปเดต README, decision register และ tests ที่เกี่ยวข้อง ไม่เปลี่ยนข้อมูลจริงในฐานข้อมูลหรือ Google Sheets ไม่ commit/deploy

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `63 passed in 4.30s` |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 |
| GET `/health/ready` | HTTP 200, `{"status":"ready"}` |
| Chrome local | `/sources/` ของ เจมส์ แสดง 12 แถวของวันที่ 20 ตุลาคม 2569 โดยไม่มีกล่อง URL; เมนูขวาบนเปิด `/sources/settings/` ได้ และหน้าใหม่แสดง URL/ปุ่มทั้งสองตามภาพแนบ |

### ข้อจำกัดและงานถัดไป

- เว็บ local ยังไม่มี Google credential สำหรับกดดึงชีตใหม่; ข้อมูลที่แสดงในหน้ารายการเป็นข้อมูลที่เคยนำเข้าฐานข้อมูลแล้ว
- การเลือกชื่อใน session ยังเป็น local self-declaration ไม่ใช่ authentication; งานรายงาน Word และ UAT ยังไม่ได้ทำใน phase นี้

## 2026-10-20 — ลดรายละเอียดท้ายหน้าตั้งค่าการนำเข้า (D-23)

### สิ่งที่เสร็จ

- ลบบรรทัด Spreadsheet/Tab ID, ปุ่ม “ดึงข้อมูลจาก URL นี้” และข้อความสถานะ credential ออกจาก `/sources/settings/` ตามคำสั่งล่าสุด หน้าเหลือช่อง URL และปุ่มบันทึก URL
- ตัด context และฟังก์ชันตรวจ credential ที่ไม่มีผู้ใช้งานแล้ว อัปเดต README, decision register และ assertions ของหน้าเว็บ โดยไม่แก้ Google Sheets, ข้อมูลจริงในฐานข้อมูล หรือโครงการอื่น

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `63 passed in 17.07s` |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 |
| GET `/health/ready` | HTTP 200, `{"status":"ready"}` |

ตรวจ Chrome local ที่ `/sources/settings/` แล้ว: เหลือหัวข้อ, คำอธิบาย, ช่อง URL และปุ่มบันทึก URL โดยไม่มีสามบรรทัดท้ายตาม D-23; development server ยังตอบหลังแก้โค้ด

### ข้อจำกัดและงานถัดไป

- การกดบันทึก URL เก็บปลายทางใหม่ แต่ยังไม่ดึงชีตหรือสร้างข้อมูลเดือนใหม่ในฐานข้อมูล ปุ่มดึงถูกเอาออกจาก UI ตามคำสั่ง; การนำเข้าจริงผ่านเว็บยังต้องมี credential แบบอ่านอย่างเดียวและวิธีสั่งนำเข้าที่เจ้าของระบบต้องการ

## 2026-10-20 — รายการล่าสุด ลิงก์รายแถว และค้นหาสาย/ขบวน (D-24)

### สิ่งที่เสร็จ

- หน้า `/sources/` เรียงแถวจากเลขมากไปน้อย ยังคัดชื่อ A และวันที่ B ตาม session/วันนี้ แต่ซ่อน B ในตาราง; ปุ่มใต้เลขแถวเปิด URL ที่มี tab gid และช่วง `Aแถว:Hแถว` ของรายการนั้น
- เพิ่มผล “ตรวจสาย” ให้ทุกแถวจากการเทียบเลขขบวน D กับสาย H ด้วย train references ของ master version ที่ active เท่านั้น รองรับหลายเลขขบวนและแยกผลตรง/ไม่ตรง/หลายสาย/ตรวจไม่ได้ โดยไม่แก้ข้อมูลต้นทางหรือรับรองอัตโนมัติ
- เพิ่มเมนูขวาบน “ดูสายรถไฟและขบวน” ที่ `/master/trains/`: สรุปสายและจำนวนเลขขบวน ค้นหาเลขขบวน กรองสาย แสดงประเภท และแบ่งหน้า 50 รายการ ใช้ master active ที่มีอยู่ในฐานข้อมูล
- เพิ่ม domain service และ tests สำหรับหลายขบวน ความขัดแย้ง master ค่าว่าง ผลเทียบสาย การกรองคน/วัน ลำดับ และ URL รายแถว อัปเดต README และ decision register ไม่สร้าง migration ไม่ commit/deploy

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `66 passed in 15.27s` (รอบสุดท้ายหลังปรับการค้นหาเลขไทย) |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 |
| GET `/health/ready` | HTTP 200, `{"status":"ready"}` |
| Chrome local `/sources/` | ผู้บันทึก เจมส์ แสดง 12 แถวของ 20 ตุลาคม 2569 จาก 1136 ลงไป 1125 ไม่มีหัวคอลัมน์วันที่ แต่ละแถวมี URL ตามเลขแถว; master แสดงผล “ตรง” สำหรับขบวน 21/76/202/38/46 และ “ตรวจไม่ได้” เมื่อ D ว่าง |
| Chrome local `/master/trains/?q=38` | หน้าแสดงสาย 5 กลุ่ม ค้นหา 38 ได้และรายการ 38 อยู่บนสุดพร้อมสายใต้; กรองตามสายได้ |
| เปิดลิงก์ Google Sheets ของแถว 1136 | URL มี `gid=674540540&range=A1136:H1136` แต่ชีตมีตัวกรองที่ซ่อนแถวเจมส์ จึงเลือกแถวที่มองเห็นถัดไป; ทดลองแถว 1138 ที่ไม่ถูกซ่อนแล้วช่องชื่อของชีตแสดง `A1138:H1138` |

### ข้อจำกัดและงานถัดไป

- ผลตรวจสายเป็นการเทียบค่าจาก masterdata ที่เปิดใช้งาน ไม่ยืนยันเส้นทางเดินรถจริง ณ เวลานั้น และ master อาจมีเลขขบวน/สายที่ขัดกันหรือไม่ครบ
- Google Sheets อาจไม่เลื่อนไปแถวที่ลิงก์ระบุเมื่อแถวนั้นถูกซ่อนด้วยตัวกรองของชีต ผู้ใช้ต้องปิดตัวกรองเพื่อเห็นแถวดังกล่าว เว็บไม่แก้ตัวกรองหรือต้นทาง
- เว็บยังไม่มี credential สำหรับกดดึงชีตใหม่ตามข้อจำกัด phase ก่อน; รายการนี้อ่านจากฐานข้อมูลที่นำเข้าไว้แล้ว

## 2026-10-20 — ปรับตารางและตรวจคำแปล PID (D-25)

### สิ่งที่เสร็จ

- ลบบรรทัดใต้หัวหน้า “แสดงเฉพาะ … ผู้บันทึก · ข้อมูลจากคอลัมน์ A–H” ย้ายปุ่ม “ดูในชีต” ไปท้ายแถว ลบคอลัมน์ตรวจสาย และใช้เลขแถวสีแดงพร้อมคำอธิบายเมื่อผล D/H ไม่ตรงกับ masterdata แบบไม่กำกวม
- แยกคำประกาศไทยและคำแปลอังกฤษในเซลล์ PID ตรวจข้อมูลที่เทียบได้ด้วยกฎ deterministic สำหรับรูปแบบประกาศล่าช้าที่รองรับ: เลขขบวน นาทีล่าช้า เวลา ETA และคำสำคัญ/สถานีในรายการเทียบ หากพบความต่างแสดงอังกฤษเดิมสีแดงและคำแปลที่เสนอด้านล่างพร้อมปุ่มคัดลอก
- ข้อความที่กฎยังครอบคลุมไม่พอแสดง “ยังตรวจคำแปลรูปแบบนี้อัตโนมัติไม่ได้” ไม่อ้างว่าถูกต้องทั้งหมด คำแปลที่เสนอเป็นข้อความประกอบให้คนตรวจ ไม่บันทึกทับข้อมูลดิบหรือ Google Sheets
- เพิ่ม tests สำหรับคำแปลที่ตรง คำแปลผิดหลายจุด คำแปลขาด รูปแบบที่ตรวจไม่ได้ และ HTML สีแดง/ปุ่มคัดลอก อัปเดต README และ decision register ไม่สร้าง migration ไม่ commit/deploy

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `69 passed in 12.67s` |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 |
| GET `/health/ready` | HTTP 200, `{"status":"ready"}` |
| Chrome local `/sources/` | ไม่มีบรรทัดคำอธิบายใต้หัวหน้า ไม่มีคอลัมน์ตรวจสาย ปุ่ม “ดูในชีต” อยู่ท้ายแถว PID แยกข้อความไทย/อังกฤษและแสดงสถานะส่วนที่ตรวจได้ |
| ตรวจ batch วันนี้ในฐานข้อมูล | ไม่พบรายการที่กฎตรวจสายหรือกฎคำแปลรูปแบบที่รองรับระบุว่าไม่ตรง จึงไม่มีแถวจริงที่เป็นสีแดงในการตรวจ UI รอบนี้; กรณีผิดทดสอบด้วยข้อมูลสังเคราะห์ |
| GET `/static/translation_copy.js` | HTTP 200; สคริปต์ปุ่มคัดลอกให้บริการจากเว็บ local |

### ข้อจำกัดและงานถัดไป

- กฎคำแปลยังครอบคลุมเฉพาะรูปแบบประกาศที่ parse ได้ชัดเจน และรายการชื่อสถานี/เหตุที่ระบุไว้ ไม่สามารถยืนยันความหมายภาษาอังกฤษทุกประโยคหรือชื่อสถานีทางการทั้งหมด รูปแบบอื่นต้องให้คนตรวจ
- ปุ่มคัดลอกคัดลอกเฉพาะข้อความเสนอไป clipboard ไม่แก้ข้อมูลในฐานข้อมูลหรือ Google Sheets; ยังไม่ได้ทำ live import รอบใหม่เพราะเว็บ local ไม่มี credential
- ยังไม่ได้กดปุ่มคัดลอกบนแถวผิดใน browser ที่ใช้ข้อมูลจริง เพราะ batch วันนี้ไม่พบ mismatch ตามกฎที่รองรับ; tests ตรวจการสร้างปุ่มและข้อความเสนอจากข้อมูลสังเคราะห์

## 2026-10-20 — กรองแถวว่างและแสดงสีผลตรวจคำแปล (D-26)

### สิ่งที่เสร็จ

- หน้า `/sources/` ไม่แสดงแถวที่ C, D และ E ว่างพร้อมกัน หลังกรองชื่อผู้บันทึกและวันที่แล้ว; ข้อมูลดิบใน `ImportBatch` ไม่ถูกลบหรือแก้
- ผลตรวจเลขขบวน นาที เวลา และคำสำคัญที่ตรวจได้ แสดงข้อความสีเขียวเมื่อไม่พบความต่าง และสีแดงเมื่อพบความต่าง; กรณีตรวจไม่ได้ยังแสดงข้อความไม่ทราบผลตามเดิม
- ลบปุ่ม “ดูรายการวันนี้” ใต้ตาราง เพิ่มกรณีทดสอบแถวว่างและข้อความสถานะสี

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q tests/test_train_catalog_and_route_check.py tests/test_translation_check.py --basetemp=.local/pytest-temp` | `6 passed in 6.01s` |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `69 passed in 9.24s` |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| Chrome local `/sources/` หลัง reload | เจมส์ วันที่ 20 ตุลาคม 2569 เหลือ 10 แถว: 1136–1129, 1126, 1125; แถว 1127/1128 หายจากการแสดงผล มีสถานะสีเขียว 9 แถว ไม่มีปุ่ม “ดูรายการวันนี้” |

### ข้อจำกัดและงานถัดไป

- สีเขียวหมายถึงไม่พบความต่างในเลขขบวน นาที เวลา และคำสำคัญที่กฎปัจจุบันรองรับ ไม่ใช่การรับรองคำแปลทุกประโยค; แถว 1134 ที่เป็นรูปแบบอื่นยังระบุว่าตรวจอัตโนมัติไม่ได้
- batch วันนี้ไม่มีคำแปลที่กฎระบุ mismatch จึงยืนยันสีแดงด้วย test สังเคราะห์; หากมีรูปแบบประกาศเพิ่มเติม ให้เพิ่มกฎตรวจจากข้อมูลอ้างอิงที่ยืนยันแล้ว

## 2026-10-20 — หน้าบันทึกของผู้บันทึกที่เลือก แยกรายวัน (D-27)

### สิ่งที่เสร็จ

- เพิ่มเมนู “เรียกดูบันทึกของตัวเอง” และหน้า `/sources/my-records/` แสดง snapshot ล่าสุดของแต่ละ spreadsheet/tab ที่เคยนำเข้า โดยเทียบชื่อคอลัมน์ A ตรงกับชื่อที่เลือกใน session
- แยกข้อมูลตามวันที่จาก B แสดงชื่อเดือนภาษาไทยและปี ค.ศ. เรียงวันเก่าไปใหม่; ภายในวันเรียงจำนวนประกาศ C เป็นตัวเลขจากน้อยไปมาก แถววันที่อ่านไม่ได้อยู่กลุ่ม “ไม่ทราบวันที่” ท้ายหน้าและค่าจำนวนประกาศที่ไม่ใช่ตัวเลขอยู่ท้ายวัน
- ซ่อนแถว C/D/E ว่างพร้อมกันตามหน้ารายการปัจจุบัน แสดงข้อมูล C–H, ชีต/เลขแถว และลิงก์ Google Sheets ของแถวต้นทาง ไม่มีการแก้ snapshot หรือชีต
- เพิ่ม tests สำหรับชื่อผู้บันทึกแต่ละคน ข้ามเดือน ปี พ.ศ./ค.ศ. เรียง 2 ก่อน 10 การนำเข้าชีตเดิมซ้ำ แถวว่าง และวันที่ไม่รู้ค่า

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q tests/test_my_records.py --basetemp=.local/pytest-temp` | `2 passed in 3.98s` |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `71 passed in 9.27s` |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `.venv/Scripts/python.exe manage.py migrate --check` | exit 0 |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| Chrome local `/sources/my-records/` | ชื่อที่เลือก “เจมส์” แสดง 15 วัน ตั้งแต่ 1 ถึง 20 ตุลาคม 2026 เรียงจากน้อยไปมาก; วันที่ 20 มีจำนวนประกาศ 1–10 พร้อมลิงก์ gid/แถวต้นทาง เมนูใหม่ปรากฏ |

### ข้อจำกัดและงานถัดไป

- หน้าแสดงเฉพาะข้อมูลที่นำเข้าไว้แล้ว ไม่อ่าน Google Sheets ใหม่เมื่อเปิดประวัติ; เดือนที่ยังไม่ได้นำเข้าจะยังไม่ปรากฏ
- ชื่อที่เลือกเป็น local self-declaration ไม่ใช่ตัวตนที่ยืนยันแล้ว และข้อมูลที่ชื่อคอลัมน์ A เปลี่ยนไปจะไม่ถูกรวมโดยอัตโนมัติ

## 2026-10-20 — ยอดบันทึกรวมบนหน้าบันทึกของตัวเอง (D-28)

### สิ่งที่เสร็จ

- เพิ่ม “บันทึกรวมทั้งหมด” ที่มุมขวาบนของตารางวันแรก แสดงครั้งเดียวและนับผลรวมรายการที่แสดงทุกวันของชื่อผู้บันทึกที่เลือก โดยคงยอดรายวันไว้
- เพิ่ม assertion ใน test เพื่อยืนยันว่ายอดรวมเปลี่ยนตามชื่อผู้บันทึกและไม่แสดงซ้ำ

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q tests/test_my_records.py --basetemp=.local/pytest-temp` | `2 passed in 4.73s` |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `71 passed in 9.55s` |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| Chrome local `/sources/my-records/` | ชื่อที่เลือก “เจมส์” แสดง “บันทึกรวมทั้งหมด 292 รายการ” ครั้งเดียวที่ตารางแรก และมี 292 แถวที่แสดงจริง |

### ข้อจำกัดและงานถัดไป

- ยอดรวมสะท้อน snapshot ล่าสุดของแต่ละชีตที่นำเข้าและตัวกรองการแสดงผล ไม่ใช่จำนวน accepted revision ของรายงาน

## 2026-10-20 — เพิ่มจำนวนวันในยอดบันทึกรวม (D-29)

### สิ่งที่เสร็จ

- ปรับข้อความมุมขวาบนของตารางวันแรกเป็น “บันทึกรวมทั้งหมด [จำนวนวัน] วัน [จำนวนรายการ] รายการ” โดยจำนวนวันนับกลุ่มวันที่จาก B ที่อ่านได้จริง ส่วนจำนวนรายการยังรวมกลุ่มวันที่อ่านไม่ได้
- เพิ่ม test ยืนยันยอดวันและยอดรายการเมื่อมีข้อมูลวันที่ไม่ถูกต้องและเมื่อเปลี่ยนชื่อผู้บันทึก

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q tests/test_my_records.py --basetemp=.local/pytest-temp` | `2 passed in 5.13s` |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `71 passed in 11.67s` |
| `.venv/Scripts/python.exe manage.py check` | ไม่มีปัญหา |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| คำนวณจากฐานข้อมูล local สำหรับชื่อ “เจมส์” | 15 วัน และ 292 รายการ |

### ข้อจำกัดและงานถัดไป

- แถวที่วันที่ B อ่านไม่ได้ยังรวมในจำนวนรายการ แต่ไม่เพิ่มจำนวนวัน เพราะยังไม่ทราบวันที่จริง

## 2026-10-20 — เลือกเลขหน้าบันทึกและกำหนดฟอนต์ (D-30)

### สิ่งที่เสร็จ

- หน้า `/sources/my-records/` แบ่งบันทึกเป็นหนึ่งวันต่อหน้า ตามลำดับวันที่เก่าไปใหม่เดิม มีช่องกรอกเลขหน้าและปุ่มก่อนหน้า/ถัดไป ยอดรวมวันและรายการยังนับจากข้อมูลทั้งหมดของชื่อที่เลือก
- กำหนด Thai unicode range ให้ใช้ Thonburi (หรือ SOV_ThonBuri ที่มีใน Windows เครื่องนี้) และ Latin range ให้ใช้ SF Pro Text/Display จากฟอนต์ในเครื่อง พร้อมฟอนต์สำรองเมื่อไม่มีฟอนต์นั้น
- เพิ่ม integration assertions สำหรับหน้าถัดไป วันที่ไม่ทราบค่า เลขหน้าที่ไม่ถูกต้อง และเลขหน้าเกินขอบเขต

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q tests/test_my_records.py --basetemp=.local/pytest-temp` | `2 passed in 2.90s` |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `71 passed in 15.58s` |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues` |
| GET `/health/ready` | HTTP 200, `{"status":"ready"}` |
| Chrome local: กรอกเลขหน้า 15 แล้วกด “ไป” | URL เปลี่ยนเป็น `?page=15`; แสดงวันที่ 20 ตุลาคม 2026 จำนวน 10 รายการ และข้อความ “หน้า 15 จาก 15” |
| Chrome local: หน้าเริ่มต้น | แสดงวันที่ 1 ตุลาคม 2026 จำนวน 23 รายการ พร้อมยอดรวม 15 วัน 292 รายการ |

### ข้อจำกัดและงานถัดไป

- เครื่อง Windows นี้มี `SOV_ThonBuri.ttf` แต่ไม่พบ SF Pro แบบตัวปกติ จึงใช้ฟอนต์สำรองสำหรับอักษรอังกฤษบนเครื่องนี้จนกว่าจะติดตั้ง SF Pro อย่างถูกสิทธิ์; ไม่รวมไฟล์ฟอนต์ในโครงการ
- หนึ่งหน้าเท่ากับหนึ่งวัน; วันที่มีรายการมากยังอาจต้องเลื่อนภายในวันนั้น

## 2026-10-20 — เปลี่ยนฟอนต์เว็บเป็น Noto Sans Thai และ Roboto (D-31)

### สิ่งที่เสร็จ

- เปลี่ยนฟอนต์ไทยเป็น Noto Sans Thai และอังกฤษเป็น Roboto โดยโหลดจาก Google Fonts ใน `base.html` เพื่อให้ทุกหน้าใช้ชุดเดียวกัน
- ลบกฎฟอนต์ Thonburi/SF Pro ที่เคยตั้งไว้ และคง Segoe UI, Tahoma, sans-serif เป็นตัวสำรอง

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues` |
| GET `/health/ready` | HTTP 200, `{"status":"ready"}` |
| Chrome local `/sources/my-records/?page=15` หลัง reload | computed font family เป็น `Roboto, "Noto Sans Thai", "Segoe UI", Tahoma, sans-serif`; `document.fonts.check` สำหรับ Roboto/อังกฤษและ Noto Sans Thai/ไทยได้ `true` ทั้งคู่ |

### ข้อจำกัดและงานถัดไป

- การโหลดฟอนต์หลักต้องเชื่อมต่อ Google Fonts; หากเชื่อมต่อไม่ได้ เบราว์เซอร์จะใช้ฟอนต์ระบบสำรอง

## 2026-10-20 — ปุ่มรีเฟรชและตรวจทุก 3 นาที (D-32)

### สิ่งที่ทำแล้ว

- เพิ่มปุ่มรีเฟรชที่หน้า `/sources/` และคำสั่งตรวจซ้ำทุก 3 นาทีขณะเปิดหน้านี้; endpoint ตอบ JSON ให้หน้า reload เมื่อพบ snapshot ใหม่ และแสดงข้อผิดพลาดโดยไม่ลบรายการเดิมเมื่ออ่านไม่สำเร็จ
- การนำเข้าใช้ URL/gid ที่บันทึกไว้และ optimistic version; stage snapshot แบบ A–H, ตรวจชื่อผู้บันทึกและวันที่ตามคอลัมน์ A/B, ยอมรับเฉพาะ revision ใหม่ในเลขแถวที่ไม่อยู่ใน batch ก่อนหน้า ส่วนเลขแถวเดิมที่เปลี่ยนจะรอตรวจ ไม่ยอมรับทับอัตโนมัติ
- อ่าน Google Sheets จริงผ่านตัวเชื่อมต่อแบบ read-only สองรอบตรงกันถึงแถว 1153 ของ tab `674540540`; ตรวจ raw/formatted A–H ทุกเซลล์เทียบฐานข้อมูลหลัง stage 1153 snapshots แล้วบันทึกรายการใหม่ของ ปอนด์ วันที่ 20/10/2026 จำนวน 4 รายการที่แถว 1147–1150 แถว 1151–1153 ไม่มี C/D/E จึงไม่มีรายการประกาศใหม่
- ตรวจหน้า Google Sheets แบบไม่ใช้ credential เพิ่ม: `/edit` ส่ง HTML ที่มีเพียง 104 แถวของตารางและสคริปต์ภายใน; `/htmlview` กับ `/preview` ไม่มีตารางข้อมูล, `/pubhtml` ตอบ 401, `/export` ตอบ 400; ช่องทาง `gviz` อ่านได้แต่ผลไม่ตรงกับ gid/แถวจริง จึงไม่ใช้ข้อมูลนั้นนำเข้า

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผล |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `73 passed in 11.63s` |
| `.venv/Scripts/python.exe -m pytest -q tests/test_source_refresh.py tests/test_google_adapter.py tests/test_foundation.py --basetemp=.local/pytest-temp` หลังแก้ข้อความข้อผิดพลาด | `11 passed in 5.35s` |
| GET `/health/ready` | HTTP 200, `{"status":"ready"}` |
| SQL ตรวจ batch ล่าสุด | 1153 snapshots, max row 1153, full scan; accepted ใหม่แถว 1147, 1148, 1149, 1150 |
| Django client GET `/sources/` เมื่อเลือก ปอนด์ | HTTP 200, แสดง 14 รายการ มีปุ่มรีเฟรช และลิงก์แถว 1147–1150 ครบ |

### ข้อจำกัดและงานถัดไป

- ตัวเชื่อมต่อในแชตอ่านชีตจริงได้ แต่ process ของ Django local เรียกตัวเชื่อมต่อนี้เองทุก 3 นาทีไม่ได้; backend ปัจจุบันใช้ Google Sheets API ซึ่งยังไม่มีสิทธิ์อ่านใน process นี้ ปุ่มและ timer จึงแสดงข้อผิดพลาดเมื่อขอข้อมูลใหม่ ไม่อ้างว่าการดึงสดอัตโนมัติใช้งานได้แล้ว
- ต้องหาช่องทางอ่าน A–H ของ gid ที่เลือกจาก process เว็บได้ครบ พร้อม raw/formatted และตรวจเทียบต้นทางก่อนเปิดใช้การรีเฟรชอัตโนมัติจริง โดยไม่ถามหา credential เดิมซ้ำหรือใช้ผลจากแท็บผิด

## 2026-10-20 — เปิดเว็บให้เห็นหลังแก้ไขทุกครั้ง (D-33)

- เพิ่มข้อกำหนดใน `AGENTS.md` ว่าหลังแก้ไขต้องตรวจ `/health/ready` และเปิดหน้าเว็บ local ใน Chrome ก่อนสรุปงาน
- ตรวจ `/health/ready` ได้ HTTP 200 และเปิด Chrome ที่ `http://localhost:8000/sources/` สำเร็จ หน้าแสดงรายการวันนี้ของ ปอนด์ 14 รายการ

## 2026-10-20 — Refresh จากชีตจริงและอัปเดตแถวที่แก้ (D-34)

### สิ่งที่ทำแล้ว

- เพิ่ม reader แบบ read-only ผ่าน Google Visualization endpoint ของ URL/gid ที่ตั้งค่าไว้ อ่าน A–H และค่า raw/formatted ของแถวที่เกี่ยวกับชื่อผู้บันทึกที่เลือกในวันนี้ พร้อมค้นหาแถวใหม่ต่อจาก snapshot ล่าสุด ช่อง B แบบวันที่แปลงกลับเป็น serial raw และเก็บ formatted ตามต้นทาง
- ผลตอบกลับจากช่วงกว้างอาจละแถวที่ถูกซ่อน/กรอง จึงตรวจเลขแถวด้วยช่วงย่อยก่อนบันทึก ถ้าแถวเดิมของชื่อที่เลือกไม่ถูกส่งกลับให้หยุดพร้อมข้อผิดพลาด ไม่ตีความว่าเป็นการลบ
- เทียบ raw/formatted A–H กับ snapshot ก่อนหน้า; reread เฉพาะแถวใหม่หรือเปลี่ยนก่อนบันทึก หากมีการแก้ระหว่างอ่านใช้ค่าจากการอ่านครั้งล่าสุด Stage batch แบบ partial พร้อมจำนวนแถวอ่านใหม่และจำนวนแถวที่ยกมาจาก snapshot เดิม
- สำหรับชื่อที่เลือกและวันที่ปัจจุบัน สร้าง acceptance ของรายการใหม่และ revision ที่เปลี่ยน โดย supersede revision เดิม เก็บ audit และข้อมูลต้นทางก่อนหน้าไว้; กรณีเลขลำดับประกาศเปลี่ยนยังผูก logical record เดิมได้เมื่อชื่อ/วันที่/พิกัดตรงและไม่มี identity กำกวม
- หน้า `/sources/` ยังคงตรวจทุก 3 นาทีขณะเปิดอยู่และ reload เมื่อ snapshot ใหม่; ข้อความสถานะนับทั้งรายการใหม่และรายการที่อัปเดต

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผล |
| --- | --- |
| POST `/sources/import` โดยเลือก ปอนด์ กับชีตจริง | HTTP 200, batch ใหม่ถึงแถว 1156; accepted 10 รายการเดิมที่ก่อนหน้านี้ยังไม่เคย accepted |
| POST `/sources/import` โดยเลือก ตั้ง กับชีตจริง | HTTP 200, batch ใหม่ถึงแถว 1159; accepted แถว 1151–1159 รวม 9 รายการ |
| GET `/sources/` โดยเลือก ปอนด์ / ตั้ง | HTTP 200; แสดง 14 / 9 รายการตามชื่อ แถวล่าสุดขึ้นก่อน |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` หลังแก้ล่าสุด | `75 passed in 20.43s` |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues` |
| GET `/health/ready` | HTTP 200, `{"status":"ready"}` |

### ข้อจำกัดและงานถัดไป

- reader สาธารณะไม่ส่งบางแถวที่ถูกซ่อนด้วยตัวกรอง จึงรีเฟรชชื่อที่มีแถวซ่อนอยู่ไม่ได้จนกว่าจะเปิดแถวเหล่านั้นในชีต; ไม่ใช้ค่าจากแท็บอื่นหรือเดาเลขแถว
- URL เดือนใหม่ที่ยังไม่มี snapshot ฐานใน local ยังต้องนำเข้าครั้งแรกผ่านช่องทางอ่านครบ เช่นตัวเชื่อมต่อที่ใช้ครั้งแรก reader แบบช่วงแถวนี้ใช้กับ tab ที่เคยนำเข้าแล้ว
- การอ่านผ่านเครือข่ายจริงใช้เวลาประมาณ 1–2 นาทีในรอบที่มีแถวใหม่; interval 3 นาทีเริ่มเมื่อหน้าเปิด และไม่ยิงคำขอซ้อนขณะรอบก่อนยังทำงาน

## 2026-10-20 — จำกัด Refresh เฉพาะวันนี้และผู้บันทึกที่เลือก (D-35)

### สิ่งที่ทำแล้ว

- Reader ของ URL/gid ที่ตั้งค่าไว้เลือกเฉพาะแถวที่ A ตรงกับชื่อใน session และ B ตรงกับวันนี้ตามเวลา Asia/Bangkok แล้วเทียบ raw/formatted ทุกคอลัมน์ A–H กับค่าล่าสุดของเลขแถวนั้นในฐานข้อมูล ถ้าแถวเดิมหลุดจากขอบเขตชื่อ/วันนี้จะหยุดพร้อมข้อผิดพลาดแทนการปล่อยข้อมูลเก่าค้างแบบเงียบ ๆ
- รอบที่เหมือนเดิมไม่สร้าง batch, snapshot, revision หรือ acceptance ใหม่ รอบที่เปลี่ยนสร้าง partial batch เฉพาะแถวใหม่/แก้ และผูก revision ใหม่กับ logical record เดิมตามพิกัดแถว พร้อมคง revision เก่า
- `stage_tab` ตรวจซ้ำกับฐานข้อมูลใน transaction ก่อนเขียนเพื่อกันคำขอซ้อน ส่วน staging และ acceptance อยู่ใน transaction เดียวกัน; backend ปฏิเสธแถวที่ไม่ใช่วันนี้หรือผู้บันทึกที่เลือกและปฏิเสธรอบอ่านที่ข้ามเที่ยงคืน
- หน้ารายการวันนี้, หน้าประวัติ และ workflow อ่านรายการวันนี้ใช้ snapshot ล่าสุดต่อเลขแถวจากทุก batch ของชีตเดียวกัน จึงแสดงค่าล่าสุดได้โดยไม่คัดลอกแถววันอื่นลง batch ใหม่

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | `76 passed in 16.46s` |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| GET `/health/ready` | HTTP 200, `{"status":"ready"}` |
| อ่าน URL จริงแบบ read-only ด้วย `GvizSheetsReader` สำหรับ ปอนด์ วันที่ 20/10/2026 | อ่านแถวของวันนี้ได้ 14 แถว; A–H ไม่เปลี่ยน จึงคืน delta 0 แถวและไม่เขียนฐานข้อมูล |

### ข้อจำกัดและงานถัดไป

- Reader สาธารณะอาจไม่ส่งแถวที่ Google Sheets ซ่อนด้วยตัวกรอง; ถ้าขาดแถวเดิมของผู้บันทึกที่เลือกจะหยุดพร้อมข้อผิดพลาด ไม่บันทึกจากผลอ่านที่ไม่ครบ
- URL เดือนใหม่ยังต้องมี snapshot ฐานจากการนำเข้าครั้งแรกก่อนใช้ incremental reader นี้
- Acceptance 10 รายการของ ปอนด์ ที่สร้างไปก่อน D-35 ยังคงอยู่ตาม audit เดิม; งานนี้ไม่ได้แก้ไขข้อมูลเก่าในฐานข้อมูล

## 2026-10-21 — ตรวจข้อมูลทันทีเมื่อเปิดหน้าและกลับมาที่แท็บ (D-36)

### สิ่งที่เสร็จ

- หน้า `/sources/` เริ่มรีเฟรชจาก URL/gid ที่ตั้งค่าไว้ทันทีหลังโหลดหน้า และเมื่อกลับมาที่แท็บที่ซ่อนไว้ โดยยังตรวจซ้ำทุก 3 นาทีและกันคำขอซ้อนด้วย `inFlight`
- เปลี่ยนข้อความเวลา batch เป็น “ข้อมูลฐานอัปเดตเมื่อ” เพราะรอบตรวจที่ข้อมูลไม่เปลี่ยนจะไม่สร้าง batch ใหม่และเวลา batch อาจเป็นวันก่อน
- เมื่อเซิร์ฟเวอร์ตอบวันที่ใหม่ต่างจากวันที่ในหน้าที่เปิดค้าง หน้า reload เพื่อแสดงวันที่ปัจจุบันตามเวลาไทย; บันทึก D-36 ใน decision register

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `node --test tests/test_source_refresh_client.js` | 2 passed: ตรวจทันที/กลับแท็บ และ reload เมื่อข้ามวัน |
| `.venv/Scripts/python.exe -m pytest -q tests/test_source_refresh.py --basetemp=.local/pytest-temp` | 2 passed |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| Chrome local `/sources/` ชื่อ บังนัน | กดรีเฟรชจริงวันที่ 21 ต.ค. 2569 แล้วแสดง 27 รายการ แถว 1189–1215; หลัง reload หน้าเริ่มตรวจเองและแสดง “ตรวจข้อมูลล่าสุดแล้ว ยังไม่มีรายการใหม่” |
| Development server | process `manage.py runserver 127.0.0.1:8000` ยังรันแบบ autoreload; เปิดหน้า Chrome ค้างที่ `/sources/` |

### ข้อจำกัดและงานถัดไป

- เวลา “ข้อมูลฐานอัปเดตเมื่อ” คือเวลาที่ batch เปลี่ยนล่าสุด ไม่ใช่เวลาตรวจแบบไม่มีการเปลี่ยน; สถานะการตรวจรอบล่าสุดแสดงบนหน้าขณะเปิดอยู่ แต่ไม่ได้เก็บลงฐานข้อมูล
- Reader สาธารณะยังอาจไม่ส่งแถวที่ถูกซ่อนด้วยตัวกรอง; หากข้อมูลที่เคยเห็นของผู้บันทึกที่เลือกขาดไป ระบบแจ้งข้อผิดพลาดและไม่บันทึกรอบนั้น

## 2026-10-21 — ตรวจเฉพาะเลขขบวนกับสายบนหน้ารายการ (D-37)

### สิ่งที่เสร็จ

- หน้า `/sources/` และ `/sources/today/` แสดงข้อความ PID จากคอลัมน์ E ตามต้นฉบับและผลเทียบเลขขบวน D กับสาย H จาก masterdata เวอร์ชัน active พร้อมสถานะตรง/ไม่ตรง/หลายสาย/ตรวจไม่ได้และเหตุผล ไม่แสดงผลตรวจ คำแปลที่เสนอ หรือปุ่มคัดลอกคำแปล
- ผลตรวจสายที่ชัดเจนว่าไม่ตรงยังทำเลขแถวสีแดง; หาก master ไม่มีเลขขบวน สายไม่ครบ หรือระบุหลายสาย จะไม่ตีความว่า “ตรง”
- validation รอบใหม่ใช้ D/H สำหรับ `VAL-ROUTE-01` และไม่สร้าง `VAL-LANG-01` จากการไม่มีภาษาอังกฤษ เปลี่ยน rule version เป็น `local-proposed-2` เพื่อไม่ให้ผลตรวจเดิมถูกใช้ยืนยันภายใต้กฎใหม่
- บันทึก D-37 ใน decision register และปรับ README ให้ตรงกับหน้าจอปัจจุบัน

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | 76 passed |
| `node --test tests/test_source_refresh_client.js` | 2 passed |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| Chrome local `/sources/` ชื่อ ตั้ง วันที่ 21 ต.ค. 2569 | แสดง 10 รายการ; แถว 1224 ขบวน 168/สายใต้ขึ้น “ตรงกับสาย”; แถว 1225 ขบวน 44 แต่ H ว่างขึ้น “ตรวจไม่ได้” พร้อมเหตุผล; ไม่แสดงสถานะคำแปล |

### ข้อจำกัดและงานถัดไป

- ผล “ตรงกับสาย” หมายถึง D/H ตรงกับ masterdata เวอร์ชัน active เท่านั้น ไม่ยืนยันว่าขบวนวิ่งจริงหรือผ่านสถานีที่เขียนใน PID
- กฎตรวจอื่นใน workflow ตรวจฉบับ เช่น วันที่ ข้อความว่าง เวลา และเลขขบวนในข้อความ ยังทำงานตามหน้าที่ของการตรวจข้อมูลฉบับ; การเปลี่ยนนี้จำกัดการแสดงผลหน้ารายการและกฎตรวจสาย/ภาษาอังกฤษตาม D-37

## 2026-10-21 — แนะนำค่าคอลัมน์ H เมื่อสายขาดหรือไม่ตรง (D-38)

### สิ่งที่เสร็จ

- `assess_route` เสนอชื่อสายจาก masterdata ที่เปิดใช้งานเมื่อเลขขบวนใน D ทุกเลขมีสายเดียวที่ระบุครบและเป็นสายเดียวกัน แต่ H ว่างหรือระบุสายไม่ตรง
- แสดงข้อความให้กลับไปกรอก/แก้ H ใน Google Sheets เป็นบรรทัดเด่นใต้แถว พร้อมลิงก์ตรงไปยังแถวต้นทาง ทั้งหน้า `/sources/` และ `/sources/today/`; ไม่เขียนกลับชีตหรือสร้าง acceptance จากข้อเสนอ
- ไม่เสนอค่าสายเดียวเมื่อ masterdata กำกวม ไม่ครบ ไม่พบขบวน หรือหลายขบวนในแถวมีคนละสาย; บันทึก D-38 และอัปเดต README

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | 76 passed รวมกรณี H ว่าง, H ผิด, masterdata กำกวม และหลายขบวน |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| Chrome local `/sources/` ชื่อ ตั้ง วันที่ 21 ต.ค. 2569 | แถว 1225 ขบวน 44/H ว่าง แสดง “กรุณากลับไปกรอกสาย ‘ใต้’ ในคอลัมน์ H ของ Google Sheets (ตาม masterdata)” ใต้แถวในพื้นที่ที่เห็นได้ทันที พร้อมลิงก์เปิดแถวในชีต |

### ข้อจำกัดและงานถัดไป

- “ใต้” เป็นค่าจาก masterdata เวอร์ชันที่เปิดใช้งาน ไม่ยืนยันว่าขบวน 44 วิ่งจริงในวันดังกล่าว; ผู้ใช้ต้องตรวจต้นทางและแก้ Google Sheets เองก่อนรีเฟรช
## 2026-10-21 — เก็บข้อมูลสาเหตุจากชีตเมื่อเคณกดสั่ง (D-39)

- ผลตรวจจริง: `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` = 82 passed; `manage.py check` = 0 issues; `manage.py makemigrations --check --dry-run` = No changes detected; `manage.py migrate --noinput` ใช้ migrations 0001–0003 สำเร็จ; `/health/ready` = HTTP 200 `{"status":"ready"}`; เปิด `/cause-patterns/` ใน Chrome และเห็นปุ่มสั่งเก็บเฉพาะเมื่อเลือกเคณ
- อ่านชีตจริงแบบ read-only โดยไม่บันทึกรอบ: CSV มี 3,901 แถวรวมแถวว่างและแถวสูตรประกอบ, พบแถวรายการใน A:H หรือ M:P จำนวน 1,218 แถวถึงแถว 1,227; master F3:G8 มีรหัส 1–6 (รหัสอยู่ F, ความหมายอยู่ G); ไม่พบแถวที่เคยนำเข้าแต่หายไป; E/G ตรงกับผล Gviz ทุกแถวที่มีข้อมูล
- เพิ่มตารางเวอร์ชันรหัส F3:G8, รอบการสั่งเก็บ และข้อมูลรายแถวที่มีพิกัด gid/แถว, เวลาอ่าน, raw/formatted A:H, hash, ผู้บันทึก, รหัส G, ข้อความหลัง “เนื่องจาก” ใน E และเหตุผลเมื่อแปลไม่ได้
- เพิ่มหน้า `/cause-patterns/` และเมนูเฉพาะเมื่อเลือกชื่อเคณ กดสั่งจึงอ่าน CSV ล่าสุดทั้งแท็บ รวมแถวว่างที่คั่นกลาง ไม่แก้ชีตหรือสร้างผลยืนยัน; ตรวจไฟล์ซ้ำ, version ของ URL, idempotency key และบันทึกใน transaction เดียว
- ข้อจำกัด: CSV เป็นข้อความส่งออก ไม่มีสูตรและชนิดค่าดิบจาก Sheets API; ชื่อเคณเป็นเพียงการเลือกชื่อในเว็บ local ไม่ใช่การยืนยันตัวตน
- งานถัดไป: หากต้องใช้ค่าดิบ/สูตรหรือสิทธิ์เข้าถึงชีตที่ไม่เปิดให้ส่งออก ให้เชื่อม Google Sheets API แบบอ่านอย่างเดียว; การใช้ข้อมูลนี้เพื่อคาดการณ์ยังไม่เริ่ม

## 2026-10-21 — ข้อความก่อน Train และสถิติรายเดือน/รายปี (D-40)

- ปรับ `extract_reason` ให้หยุดก่อนคำ Train แบบคำเดี่ยว ไม่สนตัวพิมพ์เล็กใหญ่ และเก็บ null เมื่อไม่มีข้อความสาเหตุระหว่างคำ
- เพิ่มสถิติจากรอบเก็บล่าสุดของแต่ละแท็บ แยกรหัส/ความหมาย master, จำนวนสาเหตุแต่ละข้อความ, จำนวนแถวที่ไม่ทราบรหัสหรือสาเหตุ, ตัวกรองรายเดือน รายปี และทุกช่วงเวลา ใช้วันที่ B ที่ parse เป็น พ.ศ./ค.ศ. โดยไม่แก้ข้อมูลดิบหรืออ่านชีตใหม่เมื่อเปลี่ยนตัวกรอง
- รอบที่เก็บก่อนกติกาใหม่นำ E ที่บันทึกไว้มาคำนวณสถิติใหม่แบบอ่านอย่างเดียว; รอบใหม่เก็บข้อความที่ตัดก่อน Train ในผล parse
- ตรวจรอบที่มีจริง 1,218 แถว: เดือนตุลาคม 2569 อ่านสาเหตุได้ 1,038 แถว, ไม่ทราบรหัส 39 แถว, ชื่อสาเหตุในสถิติที่ยังมี Train = 0
- ผลทดสอบจริง: `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` = 83 passed; `manage.py check` = 0 issues; `manage.py makemigrations --check --dry-run` = No changes detected; `/health/ready` = HTTP 200 `{"status":"ready"}`; Chrome local `/cause-patterns/` แสดงตัวกรองรายเดือนพร้อมจำนวนและสาเหตุแต่ละรหัส และเมื่อเลือก “รายปี” URL เปลี่ยนเป็น `?period=year&year=2026&month=10` พร้อมหัวข้อ “ปี 2569”
- ข้อจำกัด: สาเหตุสะกดต่างกันยังนับแยกกัน; เดือน/ปีที่ยังไม่เคยสั่งเก็บไม่มีข้อมูล; ชื่อเคณยังเป็นเพียงการเลือกชื่อในเว็บ local
- งานถัดไป: หากต้องการรวมคำที่มีความหมายเหมือนกัน ต้องตกลงกติกา master/การตรวจทานก่อนใช้เพื่อคาดการณ์

