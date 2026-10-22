# ความปลอดภัย การนำขึ้นใช้งาน และการดูแล

## ไม่มีสมาชิกแต่ยังเป็นข้อมูลภายใน

ข้อกำหนดไม่มีระบบสมาชิกหมายถึงไม่มี signup/password/profile/บัญชีแอปของพนักงาน ชื่อที่เลือกใช้เพื่อรายงาน ไม่ใช่ authentication

ข้อเสนอสำหรับใช้งานจากนอกสำนักงานคือ HTTPS ผ่าน VPN ขององค์กรหรือ identity-aware access gateway ขององค์กรที่มีอยู่ โดยไม่สร้างระบบสมาชิกในแอป ต้องตกลงช่องทางกับเจ้าของระบบก่อน production; ระหว่างนั้น development ใช้ localhost และ staging ที่จำกัดการเข้าถึง

ถ้ายังไม่เลือกช่องทางเข้าใช้งาน ห้ามตั้ง public anonymous read/write สำหรับข้อมูลจริงโดยอ้างว่ามี URL ลับ รายงานและไฟล์อ้างอิงต้องอยู่หลังขอบเขตการเข้าถึงเดียวกับเว็บ ไม่มีการเลือกผู้ให้บริการหรือซื้อบริการในรอบเอกสารนี้

### ขอบเขตสิทธิ์ที่เสนอ

- ผู้ใช้ภายในที่ผ่าน gateway: อ่านข้อมูลในฝ่าย นำเข้า ตรวจ รับข้อยกเว้น ยืนยัน และออกรายงานตามนโยบายฝ่าย
- ผู้ดูแล: activate master, mapping, aliases, shift/template configuration, revoke acceptance และดูแลระบบ
- บังคับสิทธิ์ผู้ดูแลด้วย gateway group/operation credential ที่ server ตรวจ หรือ management CLI ผ่านช่องทางผู้ดูแล จนกว่าจะมีมาตรการนี้ให้ปิด admin HTTP mutations ใน production
- ถ้าใช้ proxy identity headers ต้องบล็อก direct backend access และให้ trusted proxy ลบ headers จาก client ก่อนส่งใหม่ ห้ามเชื่อ `X-User` ที่ใครก็ส่งได้
- เก็บ `selected_actor_id` แยกจาก `gateway_subject` (ถ้ามี) และ session identifier ไม่สรุปว่าเป็นคนเดียวกันโดยอัตโนมัติ

## Google Sheets access

ใช้ server-side service account หรือ credential ที่หน่วยงานจัดให้ อ่าน spreadsheet ที่ allowlist เท่านั้น ถ้าใช้ service account ให้เจ้าของไฟล์แชร์ viewer สิทธิ์ขั้นต่ำ การเข้าถึงของ connector ในแชตไม่ถูกส่งต่อให้เว็บเอง

ขอ scope `https://www.googleapis.com/auth/spreadsheets.readonly`; scope ครอบคลุม spreadsheet ไม่จำกัดเฉพาะ tab จึงต้องบังคับ sheet allowlist ในแอป และอย่าขอ write scopes เพื่อใช้ปุ่มแก้ที่ต้นทาง ผู้ใช้เปิด Google Sheets ด้วย session Google ของตนเอง อ้างอิง [Google Sheets scopes](https://developers.google.com/workspace/sheets/api/scopes)

เก็บ secret ใน secret manager/env ฝั่ง server ไม่อยู่ใน HTML, JavaScript, Git, DOCX, error traces หรือ logs; จัดทำ rotation/revocation runbook และไม่บันทึก credentials ลง source_connection ตรง ๆ

## Threat model และ controls

| ความเสี่ยง | มาตรการและการทดสอบ |
| --- | --- |
| คนนอกเปิด/แก้/โหลดรายงานได้ | gateway/VPN, deny direct backend, ตรวจทุก endpoint และ object download |
| ปลอมชื่อผู้บันทึก/ผู้ยืนยัน | แสดงข้อจำกัด self-declared, แยก actor/source recorder, audit, optional gateway evidence |
| ข้อความ Sheets เป็น script/prompt instruction | HTML escape, CSP, ไม่ execute input; LLM optional ไม่มี write tools และ schema validation |
| SQL/command/template injection | ORM parameters, process arguments เป็นรายการ, no shell interpolation, no arbitrary template evaluation |
| SSRF จาก source URL | รับเฉพาะ configured spreadsheet ID; ไม่ fetch arbitrary URLs จากเซลล์ |
| XLSX/DOCX ZIP bomb และไฟล์อันตราย | MIME+magic checks, file/decompressed size and entry limits, timeouts, quarantine, no macros/external relationships execution |
| CSRF/session misuse | CSRF protection, secure HttpOnly SameSite cookies, TLS, short idle/session expiry ตามนโยบาย |
| IDOR report/master/snapshot | object-level scope checks ทุก route รวม download, UUID ไม่ใช่มาตรการอนุญาตสิทธิ์ |
| race/double acceptance/worker retry | transaction, row locks, version/hash checks, unique constraints, idempotency keys |
| ข้อมูลรั่วผ่าน log/storage | redact body/ชื่อเมื่อไม่จำเป็น, private buckets, least privilege, encrypted transport/storage |
| dependency/supply chain | lockfile, dependency/container/secret scans, patch policy, license review |
| Excel formula injection ใน export อนาคต | escape สูตรนำหน้าความหมายอันตรายใน CSV/XLSX; MVP ส่ง DOCX แต่ต้อง escape XML |

ใช้ [OWASP ASVS](https://owasp.org/projects/asvs) เป็นฐานจัดทำ security verification checklist โดยบันทึกเวอร์ชันและข้อที่ใช้จริงในงาน implementation ไม่อ้างว่า certified หรือครบทุกข้อจากเอกสารนี้

## Deployment topology

Development: Docker Compose สำหรับ web, worker, PostgreSQL และ Redis พร้อม mock Sheets adapter; actual credentials เป็น opt-in environment แยกและไม่ใช้ production data ใน public tests

Production ที่เสนอ: reverse proxy/TLS + gateway → web container และ worker container → private PostgreSQL/Redis + private object storage มี persistent DB backups แยกจากเครื่องแอป ใช้ managed DB ได้ถ้างบและนโยบายเอื้อ ไม่เปิด PostgreSQL/Redis ออกอินเทอร์เน็ต

VPS/managed container platform ต้องเลือกหลังยืนยันงบ โดเมน นโยบายที่ตั้งข้อมูลและผู้รับผิดชอบ ไม่มีการตีราคาโดยไม่มีข้อมูลและไม่มีการ provision ในรอบนี้

### Configuration ที่ต้องมีเมื่อพัฒนา

`APP_ENV`, `SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `GOOGLE_CREDENTIALS_REF`, `GOOGLE_SPREADSHEET_ALLOWLIST`, `PRIVATE_STORAGE_BUCKET`, `STORAGE_ENDPOINT`, `ACCESS_MODE`, `TRUSTED_PROXY_CONFIG`, `TIME_ZONE=Asia/Bangkok`, `REPORT_FONT_DIR`, `MAX_UPLOAD_BYTES`, `IMPORT_CHUNK_ROWS`, `RETENTION_POLICY_VERSION`

สร้าง `.env.example` ที่ไม่มีค่าจริง มี settings validation ที่ fail closed ใน production เมื่อ secret/access/storage config ไม่ครบ; `DEBUG=False`; logs ไม่ dump env

## CI/CD และ release

1. PR: format/lint/types ตาม stack, unit + PostgreSQL integration tests, migration checks, security/secret scans, build images
2. Staging: migrations จากฐานเวอร์ชันก่อน, import fixtures, full review-to-DOCX E2E, layout QA และ permission tests
3. Release: immutable image/version, backup ก่อน migration ที่มีความเสี่ยง, expand-contract schema change, deploy web/worker ที่ compatibility ตรงกัน
4. Verify: readiness, smoke test ด้วยข้อมูลจำลอง, report generation/download, queue drain และ latency/error metrics
5. Rollback: deploy previous compatible image; ไม่ down-migrate ทำลายข้อมูลอัตโนมัติ หาก migration ย้อนกลับไม่ได้ใช้ forward fix หรือ restore ตาม recovery plan

## Monitoring และ runbook

- แยก `/health/live` สำหรับ process กับ `/health/ready` สำหรับ DB/critical dependencies; ไม่เผย secret หรือข้อมูล business
- Metrics: import latency/error, Google 403/429/5xx, queue age, failed validation/report jobs, acceptance conflicts, DB connections/storage, backup success, last successful restore test
- retry 429/5xx แบบ exponential backoff+jitter และเคารพ Retry-After; 403/invalid mapping ไม่ retry ไม่จำกัด; ใช้ circuit-breaker/หยุดงานรอผู้ดูแลเมื่อเกิดซ้ำ
- Worker crash: restart และ resume job ตาม durable state/idempotency โดยไม่ทำ acceptance หรือ report items ซ้ำ
- Sheet unavailable: อ่าน accepted/report เดิมได้; ห้ามยืนยันใหม่ด้วย stale source โดยเงียบ; แสดงเวลาที่เชื่อมสำเร็จล่าสุด
- แจ้งเตือนให้ช่องทางภายในที่หน่วยงานอนุมัติ การส่งข้อความจริงอยู่นอกขอบเขตรอบเอกสาร

## Backup, retention และ audit

เป้าหมายเริ่มต้น RPO 24 ชม., RTO 4 ชม.; daily encrypted DB backup และ versioned object backups อย่างน้อย 30 วันเป็นข้อเสนอ ส่วนอายุข้อมูลธุรกิจ/audit/report ต้องให้หน่วยงานกำหนดก่อน production ไม่เปิด auto-delete จนกำหนดนโยบายและผู้รับผิดชอบ

ทดสอบ restore ไป environment แยกแล้วเทียบ acceptance counts, hashes, report manifest และเปิด DOCX จาก restored objects อย่างน้อยทุกไตรมาสตาม proposed policy บันทึกเวลาที่ใช้จริง ไม่ถือว่ามี backup เท่ากับกู้ได้

audit append-only สำหรับ application DB role และมี export/checkpoint ไป storage ที่จำกัดการแก้ไข เก็บ hashes เพื่อช่วยตรวจความเปลี่ยนแปลงแต่ไม่เรียกว่า tamper-proof เพราะ DB/infra admin อาจแก้ได้ ต้องควบคุมสิทธิ์และตรวจ log แยก

data retention ครอบคลุม source snapshots, employee names, issue text, report files, audit และ backups แยกประเภท ไม่ลบ snapshot ที่ยังมีรายงานอ้างอิงก่อนหมด retention ตามนโยบาย
