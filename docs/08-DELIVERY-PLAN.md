# แผนพัฒนาและเกณฑ์ทดสอบ

คำสั่งเจ้าของระบบล่าสุดตาม D-11 ให้พัฒนาและทดสอบบน local เท่านั้น งาน deploy/production ในแผนนี้เป็นงานอนาคต รอคำสั่งก่อนลงมือ

## แนวทางดำเนินงาน

ใช้รอบงานสั้นที่ตรวจผลได้: ข้อกำหนด → ออกแบบ → implementation → tests → review/UAT → deploy → monitoring ทุก phase ต้องมีหลักฐานการทดสอบ ไม่ใช้สถานะ “เสร็จ” จากการมีไฟล์หรือหน้า mock เท่านั้น

ไม่กำหนดเวลาเสร็จหรือค่าใช้จ่ายโดยไม่มีทีม เครื่อง และ credentials เริ่มพัฒนาส่วนที่ไม่รอข้อสรุปได้ แต่ production gates ที่เกี่ยวกับ access, report policy และข้อมูลต้องผ่านก่อนเปิดจริง

## Phases และ deliverables

| Phase | งาน | เกณฑ์ออกจาก phase |
| --- | --- | --- |
| 0 — Discovery | เอกสาร 01–09, source evidence, decisions | เอกสารและขอบเขตพร้อม; ข้อสงสัยไม่ถูกซ่อนเป็นข้อเท็จจริง — รอบนี้ทำถึงขั้นนี้ |
| 1 — Foundation | Django project, settings, PostgreSQL migrations, CI, synthetic fixtures, mock adapter, health, skeleton UI | clean checkout เริ่มได้จาก README; migration และ smoke tests ผ่าน; ยังไม่เรียกว่าเว็บใช้งานจริง |
| 2 — Master data | XLSX import preview, merged/block parsing, quality issues, version activate | รองรับทั้ง 3 sheets รวม P:R, provenance, conflicts, rollback active version; ไม่มี source edits |
| 3 — Source import | Sheets read-only adapter, mapping, bounded scan, raw snapshots, PID/TTS, reconcile | fixture และ authorized staging source import ได้; TTS-only/partial failures/reimport ไม่ตกหล่นหรือซ้ำ |
| 4 — Validation/review | rule registry, issue UI, source links, refresh diff, decisions, concurrency | deterministic rules มี positive/negative tests; ทุก issue มีหลักฐาน; ไม่มี local editing/auto-fix |
| 5 — Acceptance | freshness check, manifest, transaction, supersede/revoke, audit | concurrent/retry/stale tests ผ่าน; pending ไม่เข้ารายงาน; เลือกชื่อไม่ถูกอ้างเป็น auth |
| 6 — Reports | daily template, monthly/yearly proposals, aggregates, worker, private download | counts reconcile, DOCX เปิด Word ได้, render ทุกหน้า, edge cases ผ่าน, UAT รูปแบบรายงาน |
| 7 — Production readiness | gateway/VPN, deploy/IaC, monitoring, backup/restore, performance/security UAT | production gates ครบและมี evidence ไม่ใช่เพียง config ตัวอย่าง |
| 8 — Maintenance | patching, support runbook, master/rules/template changes, regression | ผู้ดูแลรัน import/restore/rollback ได้และรู้ข้อจำกัด |

หลังแต่ละ phase อัปเดต IMPLEMENTATION-STATUS.md และ requirement traceability ห้ามทำเพียง dashboard แล้วข้าม import/review/report workflow

## Acceptance tests

| Test ID | สถานการณ์ | ผลที่คาดหวัง | Requirement |
| --- | --- | --- | --- |
| AT-01 | master 3 sheets มี block ข้างกันและ merged cells | อ่านตาม block, source coordinates ครบ, ไม่สร้าง station/cause ซ้ำเพราะ merged rows | FR-01 |
| AT-02 | ขบวน 486/912 อยู่ P:R มีสาย Q | พบ match; ไม่กล่าวว่าไม่มีใน master เพราะไม่อยู่ J:K | FR-01, FR-04 |
| AT-03 | P:R ไม่มี Q หรือประเภท | เก็บ null และ uncertainty ไม่เติมจากแถวก่อน | FR-01 |
| AT-04 | master รหัสเดียวขัดกัน | issue แสดงทั้ง candidates; active master เดิมยังใช้ได้จน activate ใหม่ | FR-01, FR-14 |
| AT-05 | มี N/O แต่ E ว่างแบบแถว 12 | ได้หนึ่ง TTS candidate ไม่สร้าง PID เปล่าและไม่ทิ้งแถว | FR-02, FR-03 |
| AT-06 | row มีทั้ง E และ N | สอง channel records แชร์ provenance; ไม่สรุปว่าเป็นเหตุเดียวกัน | FR-03, FR-11 |
| AT-07 | row มี default FALSE/status เท่านั้น | ไม่สร้าง record และนับใน ignored row reason | FR-03 |
| AT-08 | source schema เปลี่ยน header/ตำแหน่ง | batch mapping review; ไม่มี import ไป field ผิดเงียบ ๆ | FR-02, FR-14 |
| AT-09 | D=31 แต่ subject E=37 | issue VAL-TRAIN-02 ระบุ D/E ไม่เปลี่ยนค่าต้นทาง | FR-04, FR-05 |
| AT-10 | ข.37/45 และ related train 86 ในประโยค | แยก subject set กับ related; ไม่แจ้งว่าเลข 86 หายจาก D โดยผิดบริบท | FR-04 |
| AT-11 | TTS กล่าวถึงดีเซล 4519 กับขบวน 630 | ไม่แทนเลขขบวนด้วยเลขรถจักร | FR-04 |
| AT-12 | ไทย–อังกฤษ ETA/นาทีไม่ตรงใน segment เดียว | error พร้อม source spans; หลาย segment กำกวมเป็น warning | FR-04 |
| AT-13 | ETA 00:20 / published 23:50 ไม่ระบุวัน | ambiguity; ไม่ error แน่ชัดและไม่เพิ่มวันเงียบ | FR-04 |
| AT-14 | วันที่ 29 ก.พ. ปีอธิกสุรทิน/ไม่ใช่, พ.ศ./ค.ศ., serial 1900/1904 | parse ถูกหรือ reject ตาม calendar policy พร้อม raw | NFR-01 |
| AT-15 | P=`28 (เพิ่ม5)` | ไม่สรุป 33 อัตโนมัติ; unknown metric จน rule รับรอง | FR-04, FR-11 |
| AT-16 | ไม่มีชื่ออังกฤษใน station master | info ตรวจไม่ได้; ไม่ใช้คำว่า “แปลผิด” จาก transliteration เดา | FR-04 |
| AT-17 | ชื่อคล้ายกัน/alias ใหม่ | ไม่รวมคนเอง; รอ mapping โดยผู้ดูแล | FR-06 |
| AT-18 | user แก้ Google Sheets แล้ว refresh | diff/revision ใหม่; issue decisions ที่เกี่ยวข้องต้องทบทวน; source เดิมยังอยู่ | FR-05, FR-10 |
| AT-19 | source เปลี่ยนระหว่าง review กับ accept | 409; ไม่มี accepted บางส่วน; UI ขอ refresh | FR-07 |
| AT-20 | Google 403/429/network failure ตอน freshness | ไม่ accept ด้วยข้อมูลเก่า; error/retry ตาม policy | FR-07, FR-13 |
| AT-21 | กดยืนยันซ้ำด้วย idempotency key เดิม | acceptance เดียว receipt เดิม ไม่มี report count เพิ่ม | FR-07, FR-09 |
| AT-22 | คนสองคนยืนยัน revision ต่างพร้อมกัน | lock/version conflict ที่ชัดเจน; current accepted pointer เดียว | FR-07, FR-10 |
| AT-23 | import snapshot เดิม/สลับลำดับ/แทรกแถว | ไม่ duplicate; locator อัปเดตแบบ one-to-one หรือเข้าคิว ambiguity | FR-09 |
| AT-24 | สองแถวข้อมูลเหมือนทุก field | ไม่ยุบเหลือหนึ่งโดย hash; เก็บ multiplicity และ candidate duplicate | FR-09 |
| AT-25 | accepted source ถูกลบ/ค่า K เป็นลบแล้ว | ไม่ revoke อัตโนมัติ; pending reconciliation; รายงานเดิมยังดาวน์โหลดได้ | FR-10 |
| AT-26 | unresolved blocker หรือ business exception ไม่ใส่เหตุผล | server reject แม้เรียก API ตรง | FR-07, FR-08 |
| AT-27 | master/rules เปลี่ยนก่อน accept | revalidation required; ไม่ใช้ผล run เก่าปลอมเป็นล่าสุด | FR-14 |
| AT-28 | มี accepted/pending/superseded/revoked ปนกัน | report ใหม่ใช้ accepted ณ cutoff เท่านั้น; history report คงเดิม | FR-11 |
| AT-29 | C=1,2,3 และ M=1,2 | PID count=3, TTS count=2 ไม่เป็น 6/3 | FR-11 |
| AT-30 | ประกาศอัปเดตขบวนเดียวหลายครั้ง | ไม่บวกเป็นยอดล่าช้าจริงของขบวน; display metric unit/denominator | FR-11 |
| AT-31 | เดือนที่มี 2 ค่าเฉลี่ย 10 และเดือนที่มี 1 ค่า 40 | ค่าเฉลี่ยปี=(20+40)/3=20 ไม่เป็น 25 | FR-11 |
| AT-32 | รายวัน/เดือน/ปีของคน A มีผู้ยืนยัน B | รายงานจัดกลุ่ม A และแสดง reviewer เฉพาะ metadata ที่เหมาะสม | FR-06, FR-11 |
| AT-33 | ไม่มีข้อมูลทั้งช่วง/นำเข้าบางช่วง | แยก no records กับ incomplete; partial report ต้อง opt-in และมี label | FR-12 |
| AT-34 | รายงานยาวหลายหน้า/ไทยอังกฤษ/หลายเวลา | header ซ้ำ อ่านได้ ไม่มี clipping; counts เท่า manifest | FR-11 |
| AT-35 | เปลี่ยนข้อมูลหลังเริ่ม report worker | report ใช้ frozen manifest; retry ไม่ดึง latest มาปน | FR-11, FR-13 |
| AT-36 | worker หยุดหลัง DB commit ก่อน enqueue/upload | outbox/retry กลับมาทำสำเร็จครั้งเดียว; ไม่ขึ้น succeeded ก่อนมีไฟล์ | FR-13 |
| AT-37 | ผู้ไม่ได้รับสิทธิ์เรียก list/mutate/download โดยตรง | denied ทุก route; ไม่รั่ว metadata หรือ file URL | security |
| AT-38 | XSS/script/คำสั่งในเซลล์/URL ภายนอก | แสดงเป็นข้อความ; ไม่รัน ไม่ fetch หรือทำตาม instruction | security |
| AT-39 | ZIP bomb/macros/path traversal filename | reject/quarantine ตามข้อจำกัด ไม่มี overwrite/execute | security |
| AT-40 | keyboard/mobile/screen reader/contrast | ใช้งานเส้นทางหลักได้ครบ; แก้ accessibility issues ก่อน UAT | NFR-07 |
| AT-41 | restore DB+objects ไปเครื่องใหม่ | counts/hashes/report files ตรง; วัด RPO/RTO จริง | NFR-06 |
| AT-42 | โหลด 20 concurrent users และ dataset target | วัด p95 และ throughput ตาม environment ที่บันทึก | NFR-02–04 |

### ตัวอย่าง Given When Then ที่ต้องทำ E2E

```gherkin
Scenario: แก้เลขขบวนในต้นทางแล้วจึงยืนยัน
  Given PID revision หนึ่งมี D=31 และข้อความไทยอังกฤษระบุ 37
  When ผู้ใช้เปิด Google Sheets และแก้ด้วยตนเอง
  And ผู้ใช้กลับมากดดึงข้อมูลและตรวจใหม่
  Then เว็บแสดงฉบับใหม่และความต่างโดยไม่แก้ Google Sheets
  And ไม่ยืนยันฉบับใหม่อัตโนมัติ
  When ผู้ใช้จัดการประเด็นและกดบันทึกยืนยัน
  Then server ตรวจ freshness แล้วบันทึก snapshot นั้นครั้งเดียว
  And รายงานของผู้บันทึกรวมเฉพาะ accepted revision
```

## Test strategy

- Unit: date/time/Thai digits parsers, train roles, cause/station matching, aggregation, eligibility, rule applicability
- Integration กับ PostgreSQL จริง: constraints, migrations, transactions, row locks, idempotency, outbox, report manifest
- Adapter contract: Google metadata/header drift, chunks, partial reads, 403/429/timeouts และ re-read; ใช้ recorded synthetic responses ไม่ใส่ข้อมูลจริงใน public repo
- E2E: Playwright หรือเครื่องมือเทียบเท่า ครบ import → review → external-source edit จำลอง → refresh → accept → DOCX download
- Report QA: OOXML structural assertions + render page inspection + Word UAT; snapshot image baseline ต้องรับรองก่อนใช้
- Security/load/recovery: staging ที่จำกัดสิทธิ์และไม่กระทบ production

## Traceability และ Definition of Done

แต่ละ requirement ต้องมี implementation reference, test IDs, actual test result/evidence path และผู้รับรอง UAT เมื่อเป็นข้อกำหนดทางธุรกิจ ความครอบคลุม test จำนวนมากไม่ทดแทนการตรวจผลจริง

งาน feature เสร็จเมื่อโค้ดทำงานจริง มี migration/validation/error UX ครบ ผ่าน tests ที่เกี่ยวข้อง ไม่มีข้อมูล/secret รั่ว และเอกสารใช้งานตรงกับพฤติกรรม หากมีข้อจำกัดต้องแจ้งตรง ๆ

## Production gates

- [ ] เจ้าของระบบรับรอง access mode และผู้ดูแลโดยไม่มี app membership
- [ ] credentials read-only ใช้งานได้กับ spreadsheet ที่ถูกต้องและไม่ฝังใน browser
- [ ] master quality/conflicts และ employee aliases ได้รับการทบทวน
- [ ] หน่วยนับ, ผลัด, รายเดือน/ปี, delay metrics และ exception policy ได้รับการรับรอง
- [ ] security/concurrency/stale/duplicate tests ผ่านจริง
- [ ] DOCX ผ่าน render ทุกหน้าและ Microsoft Word UAT
- [ ] backup/restore และ rollback มีผลทดสอบ
- [ ] monitoring/retention/contact/runbook พร้อม
- [ ] เลือก hosting/domain งบ และข้อมูลที่จะเปิดใช้แล้ว

Checklist นี้เป็นเงื่อนไขรับมอบระบบในอนาคต ไม่ใช่สิ่งที่อ้างว่าผ่านในรอบจัดทำเอกสาร
