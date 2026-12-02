# สถานะการพัฒนา

## 17 พฤศจิกายน 2569 — ลบบรรทัดว่างในคอลัมน์ PID ตาม D-62

- รุ่น `monthly-owner-template-7` / `thai-report-2`: ลบบรรทัดว่างคั่นข้อความ 1 บรรทัดในคอลัมน์ระบบประกาศ PID ผ่าน presentation ร่วมของเว็บและ Word โดยคงการขึ้นบรรทัดใหม่ตามปกติ ข้อความต้นทาง คอลัมน์อื่น และรายงานเก่า
- ปรับเคสเดิมและทดสอบเฉพาะ `tests/test_monthly_word_typography.py` กับ `tests/test_monthly_word_preview.py`: **5 passed (3.10s)** ยืนยัน PID ไม่มีบรรทัดว่างและ TTS ยังคงรูปบรรทัดเดิม ไม่รันชุดใหญ่หรือรันซ้ำหลังผ่าน
- สร้างฉบับจริงผ่าน Chrome ของเคณ ตุลาคม 2569: `0f12a1bd-4c27-4cbc-8902-1c06c92ca6d9`, PID 196 / TTS 30, 7 กลุ่ม / 205 แถว เทียบฉบับเดิมพบ PID เปลี่ยน 196 ช่อง ลบบรรทัดว่างรวม 266 บรรทัด ข้อมูลดิบและทุกช่องอื่นเหมือนเดิม ทุกหัว/แถว/ช่องของ DOM จริงตรงกับ DOCX
- Render ด้วย Word เป็น **44 หน้า** (เดิม 53 หน้า) ตรวจภาพครบทุกหน้า ไม่มีข้อความขาดหรือหน้าว่างท้าย ตรวจ pagination ทั้ง 205 แถว: **ไม่มีแถวข้ามหน้า** เปิด DOCX ใน Microsoft Word ผ่าน UI ตรวจตารางจริงและเก็บภาพยืนยัน โดยไม่บันทึกแก้ไฟล์ระหว่าง UAT
- `manage.py check` ไม่มีปัญหา และ `/health/ready` ready หลักฐานอยู่ `output/pid-spacing-20261117/` รวม `VERIFICATION.json`, `pagination.json`, ภาพเว็บ/Word และไฟล์ส่งมอบ `รายงาน_เคณ_ตุลาคม2569_ปรับบรรทัดPID.docx` เปิดหน้าเว็บไว้ใน Chrome ไม่มี migration, commit, deploy, การเขียน Sheets หรือการแก้ 1.docx ต้นฉบับ

## 17 พฤศจิกายน 2569 — แก้รูปแบบเว็บส่งออกและ Word ตาม D-61

- รุ่น `monthly-owner-template-6`: จำนวนประกาศเริ่ม 1 ทุกวัน ต่อเนื่องข้ามผลัดภายในวันเดียว; หัวชมพูก่อนแถบผลัดเหลือง; จำนวน/ประกาศสองบรรทัด หัวอื่นบรรทัดเดียว; ยกแถวรายละเอียดทั้งแถวเมื่อหน้าปัจจุบันไม่พอ
- เพิ่ม `monthly_word_text.py` ใช้ PyThaiNLP 5.3.7 และ emoji 2.15.0 ที่ล็อกไว้ ตัดคำไทยร่วมกับคลังสถานี ป้องกันการแตกคำด้วย invisible layout controls ใน Word (แยกรัน Arial เฉพาะตัวควบคุมเพื่อไม่ให้ Sarabun แสดงกล่อง) และ span/wbr บนเว็บ ใช้ข้อความจัดรูปแบบเดียวกันทุกช่อง ตรึง presentation ใน manifest โดยเก็บข้อความต้นทางครบ
- จัดช่องว่าง/ย่อหน้า/รูปเวลา แก้เฉพาะคำสะกดที่แน่ชัดจากรายการตายตัว และลบไอคอน/อีโมจิจากข้อมูลตารางส่งออก ไม่อ้างว่าแก้ไวยากรณ์หรือคำแปลอังกฤษทั้งหมด และไม่เดาคำย่อ/ชื่อเฉพาะ
- ทดสอบเฉพาะที่กระทบ: `pytest -q tests/test_monthly_word_typography.py tests/test_monthly_word_preview.py` ร่วมกับ 4 เคสใน `tests/test_monthly_word.py` ได้แก่ `test_docx_two_sections_full_text_counts_pairing_and_preserved_package`, `test_reports_idempotent_frozen_versions_and_stale_preview`, `test_export_web_flow_session_invalid_input_download_and_integrity`, `test_word_inherits_template_font_and_blocks_faulty_development_layout`: **9 passed (5.32s)** หลังแก้ขอบเขตคำ/ช่องว่างเพิ่มเติมรันเฉพาะสองไฟล์แรก **5 passed (5.17s)** รวม 9 เคสไม่ซ้ำ ไม่มี full suite หรือรัน JS ซ้ำเพราะไม่ได้แก้ JS
- กดสร้างฉบับจริงผ่าน Chrome: เคณ ตุลาคม 2569 รายงาน `8eba9c9e-3918-4ba8-b4c8-5892c4ec54b5`, PID 196 / TTS 30, 7 วัน, 205 แถว เทียบ DOM จริงกับ XML ของ DOCX: หัว/แถว/ทุกช่องตรงกัน และ PID ของทุกวันเริ่ม 1
- เปิด DOCX แบบ read-only ด้วย Word เพื่อ render PDF 53 หน้า แล้วตรวจภาพครบ **หน้า 1–53** พบหัวซ้ำ/แถวผลัดถูกต้อง ไม่มีข้อความถูกตัดหรือหน้าว่างท้าย ตรวจตำแหน่งต้นและท้ายแถวด้วย Word pagination: **205 แถว ไม่มีแถวข้ามหน้า** ขอบเขตหลักฐานคือไฟล์เดือนตุลาคมนี้; Word อาจแยกแถวที่ยาวเกินพื้นที่ทั้งหน้า ซึ่งไม่พบในไฟล์ที่ตรวจ
- เปิดฉบับใหม่ในหน้าต่าง Microsoft Word ผ่าน UI และตรวจตารางส่วนที่ 2 เห็นหัวจำนวน/ประกาศสองบรรทัด หัวอื่นบรรทัดเดียวและแถบผลัดใต้หัวตาราง ไฟล์บนดิสก์ไม่ถูกบันทึกแก้ไขระหว่าง UAT เปิดหน้าเว็บ Chrome ให้พร้อมใช้งานและเก็บภาพยืนยัน `output/word-layout-20261117/web-preview.jpg` หลักฐานรวม `VERIFICATION.json`, `pagination.json`, DOCX, PDF และภาพทุกหน้าในโฟลเดอร์เดียวกัน
- `manage.py check`: ไม่มีปัญหา; `/health/ready`: ready ไม่มี migration, commit, deploy, การเขียน Sheets หรือการแก้ 1.docx ต้นฉบับ งานถัดไป: ใช้ปุ่มสร้างรายงาน Word เมื่อต้องการฉบับรูปแบบใหม่ของเดือน/ผู้บันทึกอื่น

## 17 พฤศจิกายน 2569 — ตารางส่วนที่ 2 ตรงกันบนเว็บและ Word

- ตาม D-60 เพิ่มแถบผลัด/วันที่/เวลาประจำผลัดก่อนหัวตาราง 7 คอลัมน์ตามต้นแบบ ใช้ข้อมูลจัดกลุ่มและแสดงผลร่วมกันใน `monthly_word_detail.py` หน้าเว็บแสดงข้อความครบทุกช่อง ส่วนปรับผลัดและตรวจต้นทางแยกเป็นแผงพับได้
- เพิ่ม read-only preview POST พร้อมตรวจ selected user, capture และ roster revision; เปลี่ยนผลัดแล้วแสดง preview ใหม่ก่อน export ปิดปุ่มระหว่างอัปเดต/เกิดข้อผิดพลาดและป้องกัน response เก่าทับค่าล่าสุด ไม่มีการเปลี่ยนตารางเวรจาก preview
- รุ่นแบบฟอร์มใหม่ `monthly-owner-template-5` ทำแถบผลัดและหัวคอลัมน์เป็น repeat header ทั้งสองแถว เก็บส่วนอื่นใน DOCX package ตามต้นแบบทุก byte ยกเว้น document.xml และไม่แก้ประวัติรายงานเดิม
- ทดสอบ Python เฉพาะ `tests/test_monthly_word_preview.py` และ 5 เคสที่ได้รับผลกระทบใน `tests/test_monthly_word.py`: **7 passed (2.83s)**; `node --test tests/test_monthly_word_client.js`: **2 passed** ครอบคลุมทุกช่อง/ทุกแถวตรงกัน, PID/TTS คนละผลัด, unknown/วันหยุด, multiline/สัญลักษณ์/HTML, ข้อมูลซ้ำยังอยู่ครบ, auth/stale input และ async response race ไม่รัน full suite หรือรันเคสผ่านแล้วซ้ำ
- ตรวจ Chrome จริงของเคณ พฤศจิกายน 2569: PID 51/TTS 6, วันที่ 3–4 ใช้ผลัด 2 จากตารางพฤศจิกายนที่เผยแพร่แล้ว ทดลองเปลี่ยนเฉพาะ preview วันที่ 3 เป็นผลัด 4 แล้วคืนผลัด 2 สำเร็จ จากนั้นกดสร้างรายงานจริง `eff25eb9-77f8-4908-b726-0a6eb517985f` เทียบ HTML กับ XML ใน DOCX ที่สร้างได้: **2 กลุ่ม / 51 แถว / ทุกหัวและทุกช่องตรงกัน** ไม่มีการบันทึกค่าทดลองลงตารางเวร
- ใช้ Microsoft Word เปิด DOCX แบบ read-only และ export PDF สำเร็จ จากนั้น render ผ่าน pypdfium2 และตรวจภาพ **ครบ 12 หน้า**: หัวผลัด/วันที่บนหน้าต่อถูกต้อง ข้อความยาวต่อได้ครบ ไม่มีหน้าว่างท้าย หลักฐานอยู่ `output/word-parity-20261117/` รวม `VERIFICATION.json`, DOM snapshot, DOCX ตัวอย่าง, PDF และภาพทุกหน้า
- `manage.py check` ไม่มีปัญหาและ `/health/ready` ready เปิดหน้าเว็บรายงานไว้ใน Chrome ไม่มี migration, commit, deploy, การเขียน Sheets หรือการแก้ 1.docx ต้นฉบับ
- **ข้อจำกัด UAT:** Word เปิดและเรนเดอร์ไฟล์สำเร็จผ่าน COM แต่เครื่องมือควบคุมหน้าต่าง Word รายงาน window minimized / foreground process ไม่พร้อม จึงยังไม่ยืนยันการเปิด DOCX รุ่น 5 แบบมองเห็นหน้าต่าง Word จริง; ไม่ทดสอบ Chrome download ซ้ำจากข้อจำกัด ERR_BLOCKED_BY_CLIENT เดิม ใช้ไฟล์ที่สร้างจริงและตรวจ HTTP download ในชุดทดสอบ

## 17 พฤศจิกายน 2569 — ปุ่มลบและเลื่อนซ้ายในตารางผลัด

- แก้เฉพาะ JavaScript ตารางผลัดและข้อความช่วยใต้ตาราง พร้อมเพิ่ม asset version: Backspace/Delete เมื่อช่องมีค่าให้ลบแล้วอยู่ช่องเดิม ถ้าช่องว่างให้เลื่อนซ้ายโดยไม่ลบค่าใหม่ รวมเลข 0; ต้นแถวไม่ข้ามคน และ key repeat ไม่ไล่ลบหลายช่อง
- `node --check app/static/shift_schedule.js` ผ่าน และ `/health/ready` ready ไม่รัน Python/ฐานข้อมูล/รายงานที่ไม่ได้เปลี่ยนและไม่เพิ่ม tests ที่จำลอง implementation
- ตรวจ Chrome จริง: Backspace บนช่องมีค่าอยู่ช่องเดิมหลังลบ; กดบนช่องว่างย้ายซ้ายแต่คงค่า 0 ของช่องซ้าย; Delete ลบ 0 ได้และอยู่ช่องเดิม; Delete บนช่องว่างย้ายซ้ายแต่คงค่า 3; ต้นแถวของตั้งไม่ข้ามไปช่องท้ายของเจม ทุกเคสผ่าน
- ก่อน reload รักษาตารางตุลาคมที่ผู้ใช้กรอกแล้ว 95 ช่องไว้ ตรวจพบค่าตรงกับฉบับร่างที่บันทึกอยู่แล้ว หลังทดสอบ reload และเทียบทั้ง 155 ช่องตรงกับข้อมูลก่อนเริ่มทุกช่อง ไม่มีการบันทึกค่าที่ใช้ทดสอบ เปิดหน้าเดิมพร้อมให้กรอกต่อ หลักฐาน `output/shift-delete-20261117/delete-navigation-ready.jpg` ไม่มี migration, commit หรือ deploy

## 17 พฤศจิกายน 2569 — เลื่อนช่องอัตโนมัติและบันทึกฉบับร่างตารางผลัด

- กรอกเลข 0–4 แล้วเลื่อนไปช่องขวาทันที จบแถวไปวันแรกของคนถัดไป ช่องสุดท้ายยังอยู่ช่องเดิม ไม่ส่งฟอร์มอัตโนมัติ ลบค่าหรือพิมพ์ค่าที่ปฏิเสธไม่เลื่อนช่อง รองรับการวางเลขหนึ่งตัวและคง Tab/ลูกศรไว้
- เพิ่มปุ่ม **บันทึกฉบับร่าง (Save draft)** และ ShiftScheduleDraft/migration employees 0005 เก็บช่องว่างและ 0 แยกกัน บันทึกได้แม้ยังไม่ครบโดยยังตรวจค่าที่กรอก ผู้ตรวจกลับมาเปิดเดือนเดิมเพื่อทำต่อได้ มีเวลา/ผู้บันทึกและแถบสถานะร่าง ผู้บันทึกทั่วไปยังเห็นเฉพาะฉบับจริง
- ฉบับร่างไม่เข้า `latest_revision`/`report_schedule` หรือรายงาน Word ตำแหน่งเก็บร่างแยกจาก revision ใช้งาน มีรุ่นร่าง/รุ่นตารางตั้งต้นและล็อกเดือนร่วมกัน ป้องกัน stale overwrite ทั้งตอน save draft และตอนยืนยันจริง คำขอซ้ำไม่เพิ่มรุ่น บันทึกจริงยังบังคับกรอกครบและเตือนผลัดขาด พร้อมเปลี่ยนร่างเป็น inactive ใน transaction เดียวกัน ร่างเดิมไม่กลับมาทับตารางจริงหลังบันทึก
- ทดสอบ `tests/test_shift_drafts.py` 3 เคส และ 4 เคสของ `tests/test_shift_schedule.py` ที่ได้รับผลกระทบ: **7 passed in 3.68s** ครอบคลุมร่างไม่ครบ/0/blank/ค่าผิด สิทธิ์ เปิดกลับมา แยกจากรายงาน concurrency/idempotency การยืนยันจริงและการปิดร่าง ไม่รันเคสที่ผ่านแล้วซ้ำหรือ full suite
- `node --check app/static/shift_schedule.js`, `manage.py check`, `makemigrations --check --dry-run` ผ่าน; migration 0005 ใช้กับ local แล้ว; `/health/ready` ready
- Chrome จริงพบข้อมูลของผู้ใช้กรอกค้าง 6 ช่อง เคณวันที่ 1–6 พฤศจิกายน = 4,0,2,2,4,4 เก็บสำเนาก่อน reload แล้วคืนครบ ทดลองพิมพ์ค่าจริงทั้ง 6 ช่องและตรวจ focus เลื่อนไปวันถัดไปทุกครั้ง ค่า 5 ปฏิเสธ ทดสอบท้ายแถวไปตั้งวันที่ 1 และช่องสุดท้ายไม่เลื่อนออก/ไม่ submit จากนั้นคืนค่าทดลองทั้งหมดและเทียบทั้ง 150 ช่องกับค่าผู้ใช้เดิมก่อนบันทึก
- กด Save draft จริงด้วยข้อมูลเดิมที่ยังกรอกเพียง 6/150 ช่อง สำเร็จ แล้ว reload ได้ค่าทุกช่องตรงเดิม ฉบับจริงยังไม่ถูกสร้าง เปิดหน้าไว้ให้ทำต่อ หลักฐาน `output/shift-draft-20261117/draft-saved.jpg`; สำเนาค่าก่อนปรับอยู่ private/shift-work-in-progress ไม่เปลี่ยนข้อมูล Sheets หรือไฟล์ Word เดิม ไม่มี commit/deploy

## 17 พฤศจิกายน 2569 — จัดตารางผลัดผู้บันทึกประจำเดือน

- เพิ่มเมนู **ตารางผลัดผู้บันทึก** `/shifts/` ค่าเริ่มต้นเดือนปัจจุบัน เลือกย้อนหลัง/ล่วงหน้าได้ ตารางเรียง เจม ตั้ง ปอน บัง เคณ พร้อมชื่อจริง วันและอักษรย่อไทยตามปฏิทิน 28/29/30/31 วัน รับเลข 0–4 เท่านั้น ช่องว่างไม่ถูกนับเป็นวันหยุด เริ่มเดือนใหม่โดยไม่คัดลอกข้อมูลเอง
- ใช้สิทธิ์ผู้ตรวจเดิม `can_view_all_reports` ของเคณในการบันทึกทั้งฝั่งเว็บและ domain ผู้บันทึกอื่นดูได้อย่างเดียว ตามการเลือกชื่อในระบบ local เดิม ไม่มี authentication ใหม่
- ตรวจครบทุกช่องและตรวจผลัด 1–3 รายวันฝั่ง server ก่อนบันทึก หากขาดให้แสดงวันที่/ผลัด พร้อมปุ่มยืนยันแยก token ผูกข้อมูลทั้งตาราง ผู้ตรวจ เดือนและ version การเปลี่ยนค่าต้องตรวจใหม่ ไม่ถือว่าผลัด 4 แทนผลัด 1–3
- เพิ่ม MonthlyShiftSchedule และ ShiftScheduleRevision ใน employees migration 0004 เก็บแต่ละเดือน ประวัติ ผู้บันทึก เวลา ตารางครบและวันที่เตือน มี unique month/revision, transaction, optimistic concurrency, idempotency และ PostgreSQL trigger ป้องกันแก้/ลบ revision
- รายงาน Word เติมผลัดจากตารางเดือนล่าสุดแบบ exact ตามชื่อที่เจ้าของยืนยัน เก็บ revision และแผนผลัดใน manifest ตรวจตารางเปลี่ยนระหว่าง preview/save และไม่ใช้ override เก่าทับตารางฉบับใหม่ ถ้ามีข้อมูลในวันหยุดยังคงทุกรายการและแจ้งให้เลือกผลัดจริง รายงาน/ไฟล์ที่ออกแล้วไม่เปลี่ยน ไม่ปรับ renderer หรือรูปแบบ Word
- ทดสอบ `pytest -q tests/test_shift_schedule.py` พร้อม 3 เคส Word เดิมที่ได้รับผลกระทบ (manifest shifts, immutable/idempotency, web export/download): **8 passed in 3.06s** รันแต่ละเคสครั้งเดียว ครอบคลุมเดือนอธิกสุรทิน ค่าผิด สิทธิ์ การยืนยันที่ผูกข้อมูล การเปลี่ยนพร้อมกัน ประวัติห้ามแก้/ลบ การแยกเดือนและการเชื่อมรายงาน
- Migration 0004 ใช้กับ local สำเร็จ; `manage.py check` ไม่มีปัญหา; `makemigrations --check --dry-run` ไม่มีงานค้าง; `node --check app/static/shift_schedule.js` ผ่าน; `/health/ready` ready ไม่มี full-suite, commit หรือ deploy
- Chrome จริง: เจมส์เห็นตารางแบบอ่านอย่างเดียว เปลี่ยนเป็นเคณแล้วกรอกได้ ทดสอบพิมพ์ 5 ถูกปฏิเสธ/4 รับได้ เติมตารางทดสอบครบ 150 ช่องด้วย 0 แล้วกดตรวจ พบคำเตือน 30 วันขาดผลัด 1,2,3 และปุ่มยืนยันแยก โดยยังไม่มีการบันทึก ไม่กดยืนยันข้อมูลสมมติ จากนั้นเปิดตารางใหม่ได้ 0/150 ช่องและยังไม่มีฉบับบันทึก
- ตรวจธันวาคม 31 วันและหัววันท้ายเดือนถูกต้อง ย้อนกลับพฤศจิกายน 30 วันและเข้าถึงช่องเคณวันที่ 30 ได้ ปรับตารางให้แสดงครบ 30 วันบนหน้าจอ Chrome ที่ใช้อยู่; CSS รองรับเลื่อนแนวนอนบนหน้าจอแคบ แต่ไม่ได้ทดสอบอุปกรณ์มือถือจริง
- เปิดตารางพฤศจิกายนใน Chrome ในนามเคณพร้อมกรอกจริง หลักฐาน `output/shift-schedule-20261117/shift-schedule-ready.jpg` และ `coverage-warning.jpg` ข้อมูลตารางจริงยังว่างเพราะเจ้าของยังไม่ได้ส่งเวรประจำเดือน ไม่มีการแต่งตารางขึ้นมาบันทึกแทน

## 17 พฤศจิกายน 2569 — รายงาน Word รายบุคคลตาม 1.docx

- เพิ่มลิงก์จากรายงานประจำเดือนไป `/reports/monthly/word/` เลือกเดือน/ผู้บันทึกที่มีข้อมูลในเดือนนั้น ใส่ชื่อจริงตามที่เจ้าของกำหนด สรุป PID ตาม 6 สาเหตุ × 6 สาย และรายละเอียด PID/TTS ตามวัน/ผลัด ใช้ทุกแถวของ MonthlyCapture ไม่จำกัดเฉพาะ accepted และไม่ตัดรายการเพราะเวลาเหลื่อมหรือข้อความซ้ำ ตาม D-56
- ผลัดเป็น metadata แยกจากชีต: เลือกรายวันและแก้รายรายการได้ ผู้คุม/ตรวจผลัด 4 เปลี่ยนไปผลัดอื่นได้ ไม่มีการเดาผลัดจากชั่วโมงที่ทับกัน รายการที่ยังไม่เลือกคงอยู่ครบในกลุ่ม “ยังไม่ระบุผลัด” ใช้วันที่ตามต้นทาง
- เพิ่ม MonthlyWordReport และ migration 0006 พร้อม DB trigger ห้ามแก้/ลบประวัติ เก็บ manifest, source coordinates, รุ่นแบบฟอร์ม, ชื่อจริง/ผลัด, SHA และไฟล์ private แบบ immutable ตรวจ stale capture ก่อนสร้างและคืนฉบับเดิมเมื่อ input เดิม ดาวน์โหลดตรวจ checksum และไม่คำนวณใหม่
- รักษา package ต้นแบบทุกส่วนแบบ byte-for-byte ยกเว้น document.xml ใช้ A4 แนวนอน Sarabun และสีตารางเดิม แยกตารางต่อวัน/ผลัดเพื่อให้วันที่บนหน้าต่อถูกต้อง แยก run ของสัญลักษณ์เตือนเพื่อไม่ให้ Word เปลี่ยนภาษาไทยเป็นฟอนต์สัญลักษณ์ และตัดหน้าว่างท้ายเอกสารโดยไม่ตัดข้อความ
- ทดสอบเฉพาะ `tests/test_monthly_word.py`: 6 เคสแรกผ่านใน 2.73 วินาที; หลังแก้หัววันที่รัน renderer ที่ได้รับผลกระทบ 1 เคสผ่านใน 1.80 วินาที; เพิ่มเคสฟอนต์/ปิดฉบับพัฒนาที่ผิดผ่านใน 2.31 วินาที; หลังแก้ symbol run/ย่อหน้าท้ายรันเคสที่เปลี่ยนผ่านใน 2.72 วินาที รวม **7 เคสที่ไม่ซ้ำผ่าน** ครอบคลุมทุกแถว/รายการซ้ำ ผลัด ชื่อ ยอด ข้อความ XML ประวัติ immutable stale capture และเส้นทางเว็บ/ดาวน์โหลด ไม่รัน full suite
- `manage.py check` ไม่มีปัญหา, `makemigrations --check --dry-run` ไม่มีการเปลี่ยนค้าง, `node --check app/static/monthly_word.js` ผ่าน และ `/health/ready` เป็น ready; migration 0006 ใช้กับฐาน local แล้ว
- สร้างตัวอย่างจริงของเคณ พฤศจิกายน 2569: **PID 51 / TTS 6 / 2 วัน** ฉบับ `e2aa7ff5-5ad0-47f2-9288-6df8b0512a76` รุ่น monthly-owner-template-4 ทุก 57 รายการยังไม่ระบุผลัดเพราะไม่มีตารางเวร Render ผ่าน Microsoft Word เป็น 12 หน้า ตรวจภาพทุกหน้าแล้ว ไม่มีหน้าว่างท้าย/ข้อความหลุด และเปิด DOCX ใน Microsoft Word ได้โดยไม่มีหน้าซ่อมไฟล์
- หลักฐานอยู่ `output/monthly-word-20261117/`: ไฟล์ตัวอย่าง `ตัวอย่างรายงาน_เคณ_พฤศจิกายน2569.docx`, manifest, ภาพหน้ารายงาน `monthly-word-ui.jpg` และภาพ render ทั้ง 12 หน้า เปิดหน้ารายงานใน Chrome และไฟล์ตัวอย่างใน Word ไว้ให้ลองแล้ว
- **ข้อจำกัด:** browser automation กดดาวน์โหลดแล้ว Chrome แสดง ERR_BLOCKED_BY_CLIENT จึงยังไม่อ้างว่าดาวน์โหลดจาก Chrome ผ่าน แม้การทดสอบ HTTP download/ZIP/checksum ผ่านและไฟล์ในเครื่องเปิดได้ ต้องเลือกผลัดจริงก่อนใช้รายงานที่ต้องการจัดกลุ่มผลัดครบ ไม่มีการเปลี่ยนการป้องกันของ Chrome, เขียน Sheets, แก้ 1.docx ต้นฉบับ, commit หรือ deploy งานถัดไปคือใช้งานด้วยผลัดจริงและตรวจนโยบายดาวน์โหลดของ Chrome หากยังพบปัญหา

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

## 2026-10-24 — เพิ่มกติกาการทำงานของ Codex และ mode dev/deploy (D-41)

- เพิ่มใน `AGENTS.md` ให้ตรวจหลักฐานก่อนแก้ ลดการเดา แก้และทดสอบซ้ำจนผลตรงข้อกำหนด และเปิดหรือแสดงผลจริงตามชนิดโปรแกรมทุกครั้งหลังงานเสร็จ
- กำหนด `mode dev` เป็นการทำงาน local โดยไม่ build/deploy และกำหนด `deploy` จากคำสั่งตรงของเจ้าของระบบให้ตรวจ production gates ก่อนนำขึ้น production; บันทึกข้อตกลงใน `docs/09-DECISIONS.md`
- ผลตรวจจริง: `git diff --check` ผ่าน; `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` = 83 passed; `node --test tests/test_source_refresh_client.js` = 2 passed; `.venv/Scripts/python.exe manage.py check` = 0 issues; GET `/health/ready` = HTTP 200 `{"status":"ready"}`; GET `/` = HTTP 200 หลัง redirect; สคริปต์ `tools/start-local.ps1` เปิด development server แบบ autoreload และ Chrome อ่านหน้า `/sources/` ได้ HTTP 200
- ข้อจำกัด: รอบนี้แก้เอกสารคำสั่งเท่านั้น ไม่แก้โค้ดแอปและไม่ deploy; production ยังต้องมีข้อมูลปลายทาง สิทธิ์ และผ่าน gates ตาม docs/08 ก่อนดำเนินการ คำสั่งคืน/ลบไฟล์ชั่วคราวที่ pytest สร้างใน `.local/pytest-temp` ถูกระบบปฏิเสธด้วย `blocked by policy` จึงยังมีไฟล์ runtime จากการทดสอบ; ฐานข้อมูล local ใน `.local/pgdata` เปลี่ยนระหว่างเปิดเว็บและรันทดสอบ
- งานถัดไป: ใช้กติกาใหม่นี้กับคำสั่งพัฒนาหรือ deploy ครั้งต่อไป

## 2026-10-24 — ผู้ช่วยตรวจศัพท์บนหน้านำเข้า (D-42)

### สิ่งที่เสร็จ

- เพิ่มตัวตรวจศัพท์แบบ local/read-only ใน `app/validation/srt_terminology_agent.py` และแสดงบนหน้า `/sources/` ใต้ข้อความ PID คอลัมน์ E โดยใช้ snapshot ที่แสดงอยู่ ไม่อ่านหรือเขียน Google Sheets เพิ่มเพราะการตรวจศัพท์
- แสดงคำย่อ → คำเต็มไทย → อังกฤษตามคำกำหนดเจ้าของระบบ เช่น `ข.` → `ขบวนรถไฟ` → `Train`; แยกที่มาของคำเต็มไทยออกจากลิงก์ตัวอย่างรูปอังกฤษบนเว็บ รฟท. ตรวจคู่คำสถานี/ประเภทขบวนที่มีแหล่งอ้างอิง และเทียบเลขขบวน นาทีล่าช้า เวลา ETA เมื่อแยกข้อความได้ชัด
- แสดงคำศัพท์ที่พบแม้ไม่มีคำแปลอังกฤษ และแจ้งเมื่อสถานีในรูปแบบประกาศล่าช้ายังไม่มีคู่ศัพท์อ้างอิง สถานะเป็นคำแนะนำ ไม่เสนอประโยคแปลอัตโนมัติ; ทุกผลมี E/เลขแถว, gid, snapshot ID, เวลาอ่าน และรุ่นกฎ ตรวจหลายประกาศเป็น unknown และแสดงผลตรงกันเพียง “ตรวจได้บางส่วน”
- บันทึกขอบเขตศัพท์และที่มาใน `docs/SRT-TERMINOLOGY.md`, decision D-42 และ README; เพิ่ม tests สำหรับคำย่อ เลขขบวนผิด ขาดอังกฤษ หลายประกาศ และ HTML จาก snapshot

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | 90 passed |
| `node --test tests/test_source_refresh_client.js` | 2 passed |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| `git diff --check` | ผ่าน; Git แจ้งเพียง LF/CRLF warning ของไฟล์ local และเอกสาร |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| Chrome local `/sources/` | หน้าแสดง `ข. → ขบวนรถไฟ → Train` ในแถวปัจจุบัน พร้อมข้อความว่าเป็นคำเต็มตามเจ้าของระบบ, สถานะ “ตรวจได้บางส่วน”, พิกัด E1403, gid และเวลาอ่าน; เปิดแท็บไว้ให้ตรวจ |

### ข้อจำกัดและงานถัดไป

- รายการศัพท์ตั้งต้นยังเล็ก ไม่ยืนยันคำแปลทั้งประโยคหรือชื่อสถานีที่ไม่มีคู่คำอ้างอิง ผล “ตรวจได้บางส่วน” หมายถึงตรวจเฉพาะคำ/ตัวเลขที่ระบุ; ต้องให้เจ้าของระบบเพิ่มคำย่อพร้อมคำเต็มและตรวจแหล่งรูปอังกฤษก่อนขยายพจนานุกรม
- คำเต็ม `ขบวนรถไฟ` เป็นข้อกำหนดตรงจากเจ้าของระบบ ส่วนลิงก์ รฟท. อ้างเฉพาะการใช้ `Train` ไม่ใช่หลักฐานว่าทุกบริบทของ `ข.` ต้องแปลเช่นนั้น
- รอบทดสอบใช้ฐานข้อมูล local; ไฟล์ runtime ใน `.local/pgdata` และ `.local/pytest-temp` เปลี่ยนตามการรันเว็บ/pytest และไม่ได้ commit หรือ deploy

## 2026-10-24 — ขยายคลังสถานีและข้อเสนอคำแปลตามเกณฑ์ D-43

### สิ่งที่เสร็จ

- สร้าง snapshot ชื่อสถานีไทย–อังกฤษจากตารางเดินรถ รฟท. 6 สายโดยจับคู่รหัสสถานีเดียวกัน 247 คู่ และเพิ่มชื่อสถานีรองที่อ่าน/ตรวจภาพจากเอกสาร รฟท. 29 คู่ พร้อมหน้า PDF/รหัสที่มา; เพิ่มรูปย่อ `บางซื่อ → Bang Sue` ตามคำสั่งเจ้าของระบบ รวม 277 รายการ ข้อมูลเป็นไฟล์เวอร์ชันใน `app/validation/data` และเว็บใช้แบบ local ไม่เรียกแหล่งภายนอกขณะตรวจ
- รองรับ `ข.`/`ขบวน`/`ขบวนรถไฟ` และ `สวี`/`สถานีสวี`/`สถานีรถไฟสวี` ในรูปประกาศล่าช้า; ยอมรับสำนวนอังกฤษที่ต่างแต่เลขขบวน นาที เวลาและสถานีตรงกัน เช่น `delayed 20 min` กับ `around 05:01`
- เสนอประโยคภาษาอังกฤษทั้งประโยคเป็นข้อความสีเขียวเมื่อหลักฐานความต่างถึงเกณฑ์ ≥70 และไทยมีสถานี/เหตุที่รู้จักครบ; หากบางส่วนยังไม่ทราบ เสนอเฉพาะคำ/ค่าที่ตรวจได้แน่ ไม่แต่งส่วนที่เหลือ ไม่แก้ Google Sheets/ข้อมูลยืนยัน และไม่ใช้ fuzzy replacement
- บันทึก D-43, วิธีสร้างคลัง, แหล่งอ้างอิงและความหมายของคะแนนไว้ใน `docs/SRT-TERMINOLOGY.md`; คะแนน 90/95 เป็น heuristic proposed ไม่ใช่ความน่าจะเป็นที่ผ่าน calibration

### ผลตรวจจริง

| คำสั่ง/การตรวจ | ผลจริง |
| --- | --- |
| `.venv/Scripts/python.exe tools/build_station_glossary.py` | สร้าง 247 คู่จากรหัสสถานีไทย–อังกฤษที่ตรงกัน; ตรวจภาพ PDF ของคู่เพิ่มเติมก่อนบันทึก 29 คู่ |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` | 97 passed รวมรูปไทย 3 แบบ, ตัวอย่างสวีที่ถูกไม่เสนอแก้, สถานี/เวลา/เลขขบวนผิด, สถานีไม่รู้จัก, หลายประกาศ และหน้า HTML สีเขียวเฉพาะแถวผิด |
| `node --test tests/test_source_refresh_client.js` | 2 passed |
| `.venv/Scripts/python.exe manage.py check` | `System check identified no issues (0 silenced)` |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | `No changes detected` |
| GET `/health/ready` | HTTP 200, `{"status": "ready"}` |
| ตรวจชื่อสถานีใน snapshot local แบบอ่านอย่างเดียว | พบคู่ศัพท์ 4,834/5,332 ครั้ง (90.7%) ของชื่อสถานีที่ดึงได้จากรูป `คาดการณ์ถึงสถานี... เวลา`; ยังไม่ครอบคลุม 70 ชื่อจาก 222 ชื่อไม่ซ้ำ |
| ตรวจผลข้อเสนอใน snapshot local แบบอ่านอย่างเดียว | พบข้อเสนอเฉพาะค่า 12 snapshot จาก 2 พิกัดแถว; หน้า “วันนี้” ของชื่อที่เลือกไม่มีข้อเสนอเพราะตัวอย่าง `ข.173 ... สวี ... Train 173 ... Sawi` ตรวจส่วนที่รองรับแล้วตรงกัน |
| Chrome local `/sources/` | แถว 1403 แสดง `สวี → Sawi`, `ข. → ขบวนรถไฟ → Train`, สถานะ “ตรวจได้บางส่วน” และไม่มีข้อเสนอสีเขียว; แถว 1402 แสดงคู่ `นครชุมน์ → Nakhon Chum` พร้อมลิงก์เอกสาร รฟท. |

### ข้อจำกัดและงานถัดไป

- คลังยังไม่ครอบคลุมทุกชื่อสถานีและไม่มีการถอดเสียงชื่อใหม่อัตโนมัติ สถานีที่ยังไม่มีคู่คำต้องให้คนตรวจเพิ่มจากแหล่งที่เชื่อถือได้
- คะแนน 70/90/95 ยังไม่มีชุดคำแปลที่ผู้เชี่ยวชาญตรวจแล้วสำหรับวัดความแม่นยำจริง; ก่อนใช้เป็นเกณฑ์ตัดสินที่มีผลต่อ workflow ต้องทำ calibration และ UAT
- รูปประกาศที่มีหลายขบวน/หลายข้อความอังกฤษในเซลล์เดียวไม่สร้างข้อเสนอ อาจแสดงศัพท์ที่พบแต่สถานะยังตรวจไม่ได้; งานนี้ไม่ commit และไม่ deploy

# Phase D-44 — คลังสาเหตุความล่าช้า 10 เดือน (2026-10-24)

- อ่าน Google Sheets แบบ read-only จาก CSV export ของ gid ที่ตรวจพบใน HTML ของแท็บ ม.ค.69–ต.ค.69 จำนวน 10 แท็บ ตรวจ hash ซ้ำก่อนบันทึก และตรวจ F3:G8 ทุกแท็บว่าความหมายรหัสตรงกัน เชื่อมต่อ Google Drive plugin ต้อง reauthenticate จึงใช้ช่องทาง CSV สาธารณะของชีตเดียวกันที่โครงการใช้สำหรับสถิติเดิม ไม่เขียนกลับชีต
- บันทึก `CauseBaselineTab` และ `CauseBaselineObservation` แยกหลักฐานจาก `CauseLexiconEntry`/การยืนยัน รักษา source hash, gid, แถว, ค่า B/E/G, เวลาอ่าน, วันที่ parse, สาเหตุไทย และวลีอังกฤษ `due to` เมื่อพบ รายการที่ parse ไม่ได้เก็บ `unknown_reason` แทนการสมมติค่า
- ข้อมูลจริงรอบนี้: 17,042 แถวในฐาน, 173 สาเหตุไทย, 37 สาเหตุพบหลายกลุ่ม, 10,983 แถวที่แยกสาเหตุได้และอยู่ตั้งแต่ 24/01/69 และ 8,894 แถวรอทบทวนกลุ่มที่ขัดกันหรือไม่ตรงตามฐาน (ตัวเลขนี้เป็นผลก่อนการยืนยันของผู้ใช้) มี 43 แถวที่มีสาเหตุต่างกันหลายวลีใน E จึงเก็บเป็น unknown ไม่เลือกวลีแรก; 10 สาเหตุในกลุ่มที่ไม่ขัดกันยังไม่มีวลีอังกฤษ `due to` ให้แสดงเป็นยังไม่มีคำแปลที่แยกได้
- หน้า `/cause-patterns/` แสดงกลุ่มพร้อมชื่อจาก F3:G8, คำแปลที่พบและจำนวน, ตัวอย่างพิกัดต้นทาง, รายการ conflict และแถวที่ต้องตรวจแบบแบ่งหน้า 50 แถว ผู้ใช้เลือกและยืนยันกลุ่มเดียวสำหรับ conflict ได้; หน้า `/sources/` แจ้งแถวใหม่/กลุ่มต่างและให้ยืนยันกลุ่ม G เฉพาะโดยคน บันทึก decision และตรวจ lock version ก่อนแก้สถานะ
- ข้อจำกัด: วันที่เริ่มตรวจ 24/01/69 ทับช่วงสร้างฐานตามคำยืนยันเจ้าของระบบ ดังนั้นการตรวจย้อนหลังมีข้อมูลจากวันหลังรวมอยู่และไม่ใช่การวัดความแม่นยำเชิงทำนาย คำอังกฤษในชีตเป็นเพียงคำแปลที่พบ ไม่ได้พิสูจน์ความถูกต้อง รายการ conflict ยังรอคนเลือกกลุ่ม ชื่อผู้กดเป็นเพียงชื่อที่เลือกใน session ไม่ใช่บัญชีที่ยืนยันแล้ว
- งานถัดไป: ผู้ใช้ตรวจ 37 สาเหตุที่อยู่หลายกลุ่มกับต้นทางและยืนยันรหัสที่ถูก; ตรวจคุณภาพวลีอังกฤษที่พบ ก่อนนำไปใช้ตรวจคำแปลเชิงความหมาย

### คำสั่งทดสอบและผลจริง

| คำสั่ง/การตรวจ | ผล |
| --- | --- |
| `.venv/Scripts/python.exe manage.py migrate --noinput` | migration cause_patterns 0004 และ 0005 ผ่าน |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` โดยตั้ง `MOCK_SHEETS=1` เฉพาะ process ทดสอบ | 100 passed; รอบแรกที่ใช้ `.env` ซึ่งตั้ง `MOCK_SHEETS=0` ทำให้ test mock เก่าล้ม 1 รายการจาก config ไม่ใช่โค้ดใหม่ |
| `.venv/Scripts/python.exe manage.py check` | ไม่มี issue |
| `.venv/Scripts/python.exe manage.py makemigrations --check --dry-run` | ไม่มี migration ค้าง |
| GET `/health/ready` | `ready` |
| Chrome local `/cause-patterns/` และ `/sources/` | หน้า master แสดง 10 แท็บ 17,042 แถว 173 สาเหตุ 37 conflict, กลุ่ม F3:G8, ลิงก์ต้นทาง และหน้าแถวรอทบทวน; หน้านำเข้า 24/10/69 แสดงคำเตือนของสาเหตุใหม่พร้อมพิกัดและปุ่มยืนยัน |

# Phase D-45 — ซ่อนกล่องผู้ช่วยตรวจศัพท์เมื่อไม่มีประเด็น (2026-10-24)

- หน้า `/sources/` แสดง “ผู้ช่วยตรวจศัพท์ รฟท.” ใต้ E เฉพาะ `pid_review` ที่มี issue หรือ suggestion; สถานะ partial/unknown ที่ไม่มีประเด็นจะเหลือเพียงข้อความ E ต้นฉบับ กฎตรวจและข้อมูล snapshot ภายในไม่เปลี่ยน
- ทดสอบเฉพาะส่วน `tests/test_srt_terminology_agent.py` และ `tests/test_train_catalog_and_route_check.py`: 17 passed ครอบคลุมแถวผิดที่ต้องแสดง, แถวถูกและแถวที่ยังตรวจไม่ได้ที่ต้องซ่อน
- ทดสอบทั้งชุด `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-temp` โดยตั้ง `MOCK_SHEETS=1` เฉพาะ process ทดสอบ: 100 passed; `manage.py check`: ไม่มี issue; `manage.py makemigrations --check --dry-run`: ไม่มี migration ค้าง
- GET `/health/ready`: HTTP 200, `{"status": "ready"}`; เปิด `/sources/` ใน Chrome หลัง reload พบรายการวันนี้ 17 แถว ข้อความ E ยังแสดงและไม่มีส่วนผู้ช่วยตรวจศัพท์ในแถวที่ไม่พบประเด็น (เช่น E1406, E1405) บันทึกภาพ `srt-terminology-clean-hidden.png`
- ข้อจำกัด: ผลตรวจภายในยังตรวจได้เพียงศัพท์และรูปแบบที่มีกฎรองรับ การซ่อนกล่องไม่ใช่การรับรองความถูกต้องของคำแปลทั้งประโยค

# Phase D-46 — ส่งออกสรุป Word ตามคำขอเฉพาะครั้ง (2026-10-24)

- ใช้ข้อมูลนำเข้า local ตามชุดที่เจ้าของระบบเลือกชัดเจนในแชต ช่วง 1–24 ตุลาคม 2569 สรุปตามสายและรหัสสาเหตุพร้อมยอดรายวัน แยก 5 DOCX ตั้งชื่อตามผู้บันทึก ไฟล์ละ 2 หน้า รวม 10 หน้า ใช้รูปแบบตารางและขนาดหน้าจากไฟล์แนบ โดยไม่มีตัวอย่างประกาศ/ผลัด/ชื่อเต็มของต้นแบบหลงเหลือ
- อ่านฐานข้อมูลใน transaction `REPEATABLE READ READ ONLY` และตรึง manifest พร้อม snapshot, tab, cell coordinates, read_at และ hash ไว้ใน `private/report-export-20261001-24/`; มี cell provenance map สำหรับตรวจยอดสรุปกลับถึงแถวต้นทาง ไม่เปลี่ยน acceptance และไม่บันทึกรายงาน raw นี้เป็น accepted-only ReportJob ของแอป
- ใช้ G/H ต้นทางในการจัดกลุ่ม มี 2 รายการที่ G/H ไม่ระบุและยังนับอยู่ในยอดรวม ไม่ใช้คำแนะนำจาก master หรือกฎตรวจเติมช่องที่ขาด วันที่ไม่มีแถวในชุดข้อมูลแสดงเครื่องหมายขีดและสถานะไม่พบในข้อมูลนำเข้า ไม่แปลงเป็นศูนย์ TTS ระบุว่าไม่มีข้อมูลนำเข้า
- ผลตรวจข้อมูล: bundled Python รัน `private/report-export-20261001-24/verify_reports.py` ผ่าน ตรวจ 5 ไฟล์เทียบ raw source 1,172 แถว โดยแยกทดสอบยอดรายคน/สาย/สาเหตุ/รายวัน/unknown ช่วงวัน ชื่อไฟล์ ขนาดหน้า ชื่อผู้บันทึก การไม่ปนคนอื่น ความสมบูรณ์ ZIP และไม่มี macro หรือ external linked data; package parts อื่นนอกจาก document.xml/core.xml เหมือนต้นแบบ byte-for-byte และ SHA-256 ไฟล์แนบต้นฉบับยังคงเดิม
- ผลตรวจภาพ: `render_docx.py` เรียกไม่ได้เพราะไม่มี soffice.exe; ใช้ Microsoft Word เปิดแต่ละไฟล์แบบ read-only และ `ExportAsFixedFormat` แทน จากนั้น `pdftoppm -r 110 -png` และตรวจภาพสุดท้ายครบ 10 หน้า หลังแก้การตัดคำไทย/สีเน้นที่คัดลอกจากต้นแบบและตรวจซ้ำ ไม่มีข้อความถูกตัด ตารางล้น หรือหน้าว่าง เปิดไฟล์ผลลัพธ์ในหน้าต่าง Word จริงให้ผู้ใช้ตรวจได้ โดยไม่มี repair dialog; ยังไม่อ้างว่าผู้ใช้ลงนามรับรอง UAT
- `.venv/Scripts/python.exe manage.py check`: ไม่มี issue; GET `/health/ready`: HTTP 200 `ready`; เปิด `/reports/` ใน Chrome ให้เห็น หน้าเว็บ local ยังรันตามเดิม ไม่มีการแก้โค้ดแอป, commit, build สำหรับ deploy หรือ deploy
- ข้อจำกัด: เป็นสรุปข้อมูลนำเข้าที่มีในฐานตาม cutoff ไม่ได้พิสูจน์ว่าครบทุกแถว/ทุกวันของชีต และไม่รับรองความถูกต้องของ G/H ที่ผู้กรอกระบุ การอ่านผ่าน Google Drive plugin ทดลองแล้วติด reauthentication จึงไม่มีการอ้างว่า refresh ชีตสดสำเร็จ งานนี้ยึดชุด local ที่เจ้าของระบบเลือกเท่านั้น รายงานปกติของแอปยังคง accepted-only ตามเดิม
- งานถัดไป: เจ้าของระบบตรวจรับไฟล์ Word; หากต้องการช่วงข้อมูลครบจากต้นทางให้ดึง/นำเข้าข้อมูลที่ขาดแล้วสร้างสรุปใหม่โดยตรึง manifest ใหม่ ไม่แก้ไฟล์ส่งออกชุดนี้ทับหลังส่งมอบ

# Phase D-47 — ตัวอย่างเคณแบบสรุปพร้อมรายละเอียดรายวัน (2026-10-24)

- เปลี่ยนรูปแบบตาม D-47 เป็นตารางสรุปหน้าแรกและรายละเอียดประกาศแยกตามวันที่ในรูปแบบตารางของไฟล์แนบ จากนั้นเจ้าของระบบลดขอบเขตให้เรนเดอร์เป็นตัวอย่างเฉพาะเคณ จึงส่งมอบเฉพาะ `private/report-export-20261001-24/details-v2/outputs/เคณ.docx` และ `เคณ.pdf` รวม 23 หน้า 72 รายการ จากวันที่ 3, 8 และ 24 ตุลาคม 2569 ที่พบในชุด local เดิม ไม่อ้างว่ามีข้อมูลครบทุกวันของช่วงที่เลือก
- คงสรุปตาม G/H เดิมและ unknown 2 รายการ รายละเอียดใช้ E/F/H ต้นทางครบโดยจัดบรรทัดว่างเฉพาะการพิมพ์ ไม่แก้คำหรือเติม TTS แถบวันที่แสดงยอด PID และระบุไม่ได้แยกผลัด ทุกแถวมี snapshot/tab/พิกัด/เวลาอ่านใน detailed manifest และ report ID ใหม่เชื่อมกับชุดสรุปเดิม ไม่แก้ acceptance หรือไฟล์แนบต้นฉบับ
- ผลตรวจข้อมูล: bundled Python รัน `details-v2/verify_details.py` ผ่าน 1,172 แถวในไฟล์ระหว่างทำทั้ง 5 คน โดยเคณผ่านครบ 72 แถว เปรียบเทียบ E/F/H ตามกติกา whitespace การไม่ปนผู้บันทึก provenance ยอดสรุปเดิม package parts ที่รักษาไว้ และ SHA-256 ต้นแบบ ตรวจ SHA-256 ของ DOCX เคณเทียบ manifest ซ้ำก่อนส่งมอบตรงกัน
- ผลเรนเดอร์และภาพเฉพาะตัวอย่างที่ส่งมอบ: ใช้ Word เปิดแบบ read-only และ ExportAsFixedFormat ตามวิธีสำรองที่ D-46 เพราะไม่มี soffice จากนั้น `pdftoppm -r 96 -png` ตรวจภาพเคณครบหน้า 1–23 ที่ความละเอียดเดิม ไม่มีหน้าว่าง ข้อความล้นกระดาษ ข้อความถูกตัด หรืออักขระขาด แก้ระยะขอบในเซลล์และย่อหน้าว่างท้ายตารางก่อนเรนเดอร์รอบสุดท้าย หลักฐานอยู่ใน `qa-final-v3/word-render-results.json`, `visual-qa-index.json` และ `ken-sample-review.json`
- เปิด DOCX เคณฉบับรายละเอียดในหน้าต่าง Microsoft Word จริง ไม่มี repair dialog; PDF ที่ส่งมอบตรงกับ PDF จากการตรวจภาพ byte-for-byte ยังไม่อ้างว่าผู้ใช้ตรวจรับ UAT แล้ว ไม่มีการแก้โค้ดแอป, commit หรือ deploy
- รายงานรายละเอียดของอีกสี่คนเป็นไฟล์ระหว่างทำและยังไม่ส่งมอบ ไม่อ้างว่าตรวจภาพทั้งชุดครบ 287 หน้า ชุดสรุปเดิมยังเก็บไว้ งานถัดไปคือเจ้าของระบบตรวจรูปแบบตัวอย่างเคณก่อนกำหนดงานเพิ่มเติม

# Phase D-48 — เมนูแปลประกาศ PID (2026-10-24)

- เพิ่มเมนู **แปลประกาศ PID** `/translate/` สำหรับชื่อผู้บันทึกที่เลือกอยู่ รับข้อความไทยไม่เกิน 3,000 ตัวอักษร แสดงร่างอังกฤษแยกจากต้นฉบับ ปุ่มคัดลอก ตัวอย่างจอ PID และตารางศัพท์/แหล่งอ้างอิง รองรับจอแคบด้วยการเรียงช่องรับ/ผลลัพธ์ในแนวตั้ง เมื่อแก้ต้นฉบับหรือเลือกตัวอย่างใหม่จะเตือนร่างเก่า ปิดคัดลอก และซ่อนตัวอย่างจอจนแปลใหม่
- Domain service `app/translation/services.py` ใช้คลังสถานี รฟท. 277 คู่ ศัพท์ขบวน วลีประกาศเสนอเดิม และเฉพาะวลีที่ตรงจาก active master พร้อม version/sheet/cells/read time ไม่ใช้คำแปลที่พบใน Sheets เป็นคำยืนยัน ไม่มีการนำเข้าหรือยืนยันข้อมูลจากหน้าแปล จึงไม่มี model/migration ใหม่
- ตามคำตอบเจ้าของระบบ ใช้ OpenAI Responses API ฝั่งเซิร์ฟเวอร์สำหรับประโยคอิสระ `store=false`, strict JSON Schema, timeout จำกัด, ไม่ follow redirects/ไม่ retry อัตโนมัติ/ไม่มี write tools/ไม่รับ endpoint หรือ key จาก browser ข้อมูล input และ glossary อยู่ใน user payload ที่ระบุเป็นข้อมูลไม่เชื่อถือ ไม่มี input/output เก็บในฐาน/session หรือ query string และไม่ echo upstream body/error ที่อาจมีคีย์
- ตรวจตัวเลขรวม multiplicity (เลขไทย/เวลาแบบจุดและ colon/หลายขบวน/วันที่เดิม) และชื่อสถานีอ้างอิงในร่าง ข้อมูลไม่ครบ/ปฏิเสธ/response ผิดรูปแบบไม่แสดงเป็นร่างสำเร็จ ความต่างที่ตรวจได้หรือชื่อเฉพาะที่ยังเป็นไทยจะมีข้อสังเกตและปิดคัดลอก ไม่กล่าวว่าการตรวจบางส่วนยืนยันความหมายทั้งประโยคหรือข้อเท็จจริงการเดินรถ
- มีปุ่มแปลด้วยคลังในเครื่องสำหรับแบบประกาศล่าช้าเดิมที่อ่านครบและมีชื่อสถานี/เหตุในคลังเท่านั้น ไม่ fallback จาก AI ล้มเหลวโดยเงียบ ประโยคอิสระ หลายประกาศจับคู่ไม่ได้ ชื่อสถานี/เหตุไม่ทราบ และเวลาผิดจะแจ้งข้อจำกัดพร้อมคงข้อความ ไม่แปลเพียงส่วนแรกแล้วทิ้งส่วนที่เหลือ
- ทดสอบสุดท้าย: ตั้ง `MOCK_SHEETS=1`, `PYTHONIOENCODING=utf-8` เฉพาะ process ทดสอบ แล้วรัน `.venv/Scripts/python.exe -m pytest -q`: **138 passed in 17.73s** (ฟีเจอร์ใหม่ 38 cases รวมสัญญา API จำลอง สิทธิ์ local/เลือกชื่อ CSRF XSS การคง source/acceptance เดิม missing key/timeouts/401/403/429/5xx/incomplete/refusal/malformed และการไม่ส่งคีย์ใน payload/browser)
- `manage.py check`: **0 issues**; `manage.py makemigrations --check --dry-run`: **No changes detected**; `git diff --check` ของไฟล์งานนี้: exit 0 ไม่มี whitespace errors (Git มีข้อความเตือน LF/CRLF ของ workspace ตามเดิม)
- รัน `tools/start-local.ps1` แล้ว Django แสดง **Watching for file changes with StatReloader**; GET `/health/ready`: HTTP 200 `{"status":"ready"}` เปิด `/translate/` ใน Chrome จริงผ่าน browser session “🚆 แปลประกาศ PID” และทดสอบเมนู/ตัวอย่างล่าช้า/หลายขบวน/คัดลอก (ขึ้น “คัดลอกแล้ว”)/แก้ต้นฉบับ (ปุ่ม copy disabled และซ่อน PID preview)/ประโยคอิสระที่ local ไม่รองรับ (HTTP 422 พร้อมข้อความเดิม) เห็นผลลัพธ์ภาษาอังกฤษและแหล่งศัพท์บนหน้า ไม่ได้เชื่อมต่อจอจริง
- **Blocker บริการ AI จริง:** ตรวจเฉพาะชื่อ config ใน `.env` และ boolean ของ environment ไม่พบ `OPENAI_API_KEY` จึงยังไม่มีการเรียก OpenAI ด้วย credentials จริง หน้าแสดง **AI รอตั้งค่า** และปิดปุ่ม AI ตามจริง การทดสอบ API ทั้งหมดเป็น mock ไม่ใช่ผลประเมินคุณภาพคำแปลของโมเดลจริง ไม่มีการสมัคร/ซื้อโควตา คีย์ต้องตั้งฝั่งเซิร์ฟเวอร์ตาม README แล้วเริ่ม process เว็บใหม่และทดสอบประโยคจริงก่อนรับงานส่วน AI สำนวนและคุณภาพทั้งประโยคยังต้องให้ผู้เชี่ยวชาญตรวจรับ ไม่มี commit หรือ deploy


## การดึงข้อมูลครั้งแรกของแท็บรายเดือน · 9 พฤศจิกายน 2569

เมื่อเปลี่ยน URL เป็นแท็บ พ.ย. 69 เว็บอ่านหัวตารางได้ แต่หยุดก่อนค้นหารายการเพราะยังไม่มีชุดนำเข้าก่อนหน้าของแท็บนี้ การรีเฟรชตอนนี้ค้นพิกัดจากคอลัมน์ A และ B ของแท็บที่ตั้งค่า แล้วอ่าน A–H ของแถวที่ตรงกับชื่อผู้บันทึกและวันที่กรุงเทพฯ การนำเข้าครั้งแรกบันทึกเฉพาะขอบเขตนั้นและเก็บประวัติเมื่อมีการแก้รายการ การสลับคนยังค้นหาแถวก่อนหน้าและแถวหลังช่วงว่างได้

- ทดสอบผ่านเว็บ local ด้วยชื่อเจมส์และแท็บ พ.ย. 69 วันที่ 9 พฤศจิกายน พบชื่อและวันที่ตรงกัน 27 แถวตั้งแต่ 488 ถึง 514 หน้า `/sources/` ตอบ HTTP 200 และแสดง 26 รายการ แถว 490 มี C–E ว่างจึงไม่ปรากฏตาม D-26 เมื่อรีเฟรชอีกครั้งได้ `updated=false` และไม่มีรายการยอมรับเพิ่ม `/health/ready` ตอบ `ready`
- `python -m pytest -q` ผ่าน 140 กรณี และ `node --test tests/test_source_refresh_client.js` ผ่าน 3 กรณี ครอบคลุมแท็บใหม่ทั้งแบบมีและไม่มีรายการ การสลับผู้บันทึก และการกดซ้ำ
- Chrome เปิดหน้ารายการบนเครื่องแล้ว เครื่องมือควบคุมหน้าต่างหยุดเพราะยืนยัน URL ไม่ได้ จึงตรวจจำนวนรายการจาก HTML ที่เว็บ local ส่งกลับ

## 16 พฤศจิกายน 2569 — แท็บ PID/TTS และคำแปลแนะนำจากต้นทาง

- แยกหน้า `/sources/` เป็น PID และ TTS โดยเปิด PID เป็นค่าเริ่มต้น แท็บที่เลือกพื้นแดง ตัวอักษรขาว TTS ใช้ชื่อ/วันที่ A/B ร่วมกับ PID และอ่านจำนวนเหตุ/ข้อความ/เวลา/นาทีจาก L/M/N/O ตามหัวตาราง พ.ย. 69 ที่ตรวจจริง อ่านช่วง A–O แต่บันทึกเฉพาะ A–H และ L–O; ไม่รวม I–K ในข้อมูลนำเข้าใหม่ ยังคงอ่าน snapshot เก่าตาม mapping เดิมได้
- เพิ่มลิงก์ **ดูคำแปลแนะนำ** ใต้ข้อความ PID E และ TTS M แยกข้อความไทยกับอังกฤษเดิม รองรับหลายบรรทัดและข้อความที่มีเฉพาะไทย เปิดหน้าต้นฉบับและร่างคำแปลทันที แล้วแปลในเครื่องผ่าน POST พร้อมสถานะกำลังทำงาน มีปุ่มสร้างใหม่และคัดลอก ไม่มีการแก้ต้นฉบับ ยืนยันรายการ หรือเขียนกลับ Google Sheets
- การตรวจอังกฤษถือวงเล็บ `()`, `[]`, `{}` และรูป full-width เทียบเท่ากัน ยังคงตรวจเลขขบวน เวลา นาที และชื่อสถานี ส่วนตัวแปลใช้แบบประกาศที่กำหนดได้ครบก่อน แล้วใช้ Qwen3-4B Q4_K_M สำหรับข้อความอิสระ พร้อมขั้นเรียบเรียงไวยากรณ์ คลังศัพท์รถไฟ/สถานีและ active master เดิมเป็นข้อมูลประกอบ ไม่ถือคำอังกฤษเดิมในชีตว่าเป็นคำรับรอง
- ติดตั้ง llama-cpp-python และโมเดล local ขนาด 2.50 GB ด้วย revision และ SHA-256 ที่ตรึงใน `tools/install-local-translator.py` ไม่ต้องใช้ API key และไม่ส่งข้อความออกบริการแปลภายนอก ป้องกันการเปลี่ยนชื่อสถานีด้วย placeholder ตรวจเลขและตัวย่อระหว่างขั้นแปลกับเรียบเรียง หากพบข้อเท็จจริงต่างหรือชื่อเฉพาะยังเป็นไทย จะปิดคัดลอกและแสดงประเด็นให้ตรวจ

### ผลตรวจ

| การตรวจ | ผล |
| --- | --- |
| `.venv/Scripts/python.exe -m pytest -q --basetemp=.local/pytest-pid-tts-verified` | **153 passed** รวมขอบเขตผู้บันทึก/วัน, แถวที่มีเฉพาะ TTS, ตำแหน่งคอลัมน์จริง, ค่า 0, mapping เก่า, วงเล็บ, การแยกภาษา, คำแปลผ่าน POST และการไม่เปลี่ยน source |
| `node --test tests/test_source_refresh_client.js` | **3 passed** |
| `node --check app/static/source_translation.js` | ผ่าน |
| `manage.py check` / `makemigrations --check --dry-run` | **0 issues / No changes detected** |
| GET `/health/ready` | HTTP 200, `ready` |
| Chrome `/sources/` ผู้บันทึกเจมส์ วันที่ 16/11/69 | PID **24 รายการ**, TTS **5 รายการ** รวมแถว TTS-only; PID เป็นค่าเริ่มต้น แท็บที่เลือกสีพื้น `rgb(220, 38, 38)` ตัวอักษรขาว |
| Chrome คำแปล TTS M877 | แสดงต้นฉบับ/ร่างอังกฤษจากโมเดลจริง ปุ่มคัดลอกทำงาน ทดสอบกดแล้ววางในช่องข้อความบนเว็บ local ได้ตรงกับร่าง **167 ตัวอักษร** |
| โหลด/ปิดโมเดลใน process แยกหลังเพิ่ม cleanup | exit 0; ไม่มีข้อผิดพลาดตอนปิดโมเดล |

หลักฐานภาพอยู่ใน `output/pid-tts-20261116/pid-tabs.jpg` และ `tts-translation.jpg` เปิดหน้า PID และตัวอย่างคำแปลใน Chrome ไว้แล้ว เว็บ local ใช้ autoreload ไม่มี commit หรือ deploy

### ข้อจำกัด

คำแปลเป็นร่างให้คนตรวจ โดยเฉพาะคำย่อทางเทคนิคและชื่อสถานีที่ยังไม่มีคู่ศัพท์ การทดสอบข้อมูลจริงเป็นตัวอย่าง ไม่ใช่การรับรองคุณภาพทุกแถวหรือ UAT โดยผู้เชี่ยวชาญ การสร้างคำแปลอิสระครั้งแรกบน CPU ใช้ประมาณ 30–40 วินาที; หน้าจอแสดงสถานะระหว่างรอและไม่ส่งคำขอซ้ำอัตโนมัติ

## 17 พฤศจิกายน 2569 — แก้ No. สำหรับขบวนรถพิเศษโดยสาร

- `ขบวนรถพิเศษโดยสาร ที่ 744` แปลเป็น `The special passenger train No. 744` รองรับหมายเลขอื่นและเลขไทย วลีเดี่ยวแปลได้โดยไม่โหลดโมเดล ประโยคยาวป้องกันชื่อขบวนทั้งวลีระหว่างแปลและเรียบเรียง จากนั้นคืนรูปที่เจ้าของระบบกำหนด พร้อมแสดงในคลังศัพท์ของร่าง
- เพิ่มกฎหมายเลขใน prompt ของตัวแปลภายนอกเดิมและตรวจผลก่อนคัดลอกด้วย หากยังใช้ `at 744` แทน `No. 744` จะแจ้งประเด็น ไม่แทนที่ `at` ที่ใช้กับสถานที่หรือเวลา ไม่แก้ข้อความต้นทาง
- ทดสอบเฉพาะ `tests/test_special_passenger_translation.py` และ 3 test functions เดิมที่ได้รับผลกระทบ ได้แก่แบบประกาศล่าช้า การรักษาชื่อสถานี และ guard ของขั้นเรียบเรียง: **8 passed in 2.20s** รันครั้งเดียว ไม่มี full-suite/JavaScript tests เพราะไม่มีการเปลี่ยน UI หรือส่วนอื่น
- Chrome ทดลองโมเดลจริง 1 ประโยค: `ขบวนรถพิเศษโดยสาร ที่ 744 จะถึงสถานีสวี เวลา 10:30 น.` ได้ `The special passenger train No. 744 will arrive at Sawi at 10:30.` พร้อมปุ่มคัดลอก เว็บ `/translate/` เปิดไว้พร้อมให้ลอง; ภาพ `output/special-passenger-20261117/translation.jpg` ขณะโมเดลทำงานได้ทำเอกสารส่วนที่ไม่ต้องรอ ไม่มีการกดแปลซ้ำ
- ไม่มี migration, commit หรือ deploy คำแปลยังเป็นคำแนะนำ; ไม่ได้เรียกบริการ AI ภายนอกจริงเพราะไม่มี API key งานในขอบเขตนี้เสร็จแล้ว

## 17 พฤศจิกายน 2569 — หน้าบันทึกของตัวเองรูปแบบเดียวกับหน้านำเข้า

- เพิ่มแท็บ PID/TTS เริ่มต้น PID และใช้สี/ตารางเดียวกับหน้านำเข้า โดยแชร์ `app/imports/presentation.py` และ `app/templates/source_rows.html` รวมคอลัมน์ชื่อ ผลตรวจ PID และลิงก์คำแปลแนะนำ ใช้ mapping ของ snapshot สำหรับ TTS เก่าและใหม่ ค่า 0 ยังคงแสดง
- ประวัติยังกรองเฉพาะผู้บันทึกที่เลือก แบ่งวันละหน้า เรียงวัน/ลำดับเดิม คงช่องทางเมื่อเปลี่ยนหน้าหรือกรอกเลขหน้า แสดงชีต/แถวและวันที่ไม่ถูกต้องได้ตามเดิม นับยอดตามช่องทาง ประมวลผลผลตรวจเฉพาะหน้าที่เปิด ไม่สร้างงานแปลหรือดึงชีตระหว่างดูประวัติ
- รันทดสอบที่เกี่ยวข้องครั้งเดียว: integration ประวัติเดิม, ประวัติ PID/TTS สอง mapping, แท็บหน้านำเข้า, ผลตรวจสายและศัพท์ในตารางที่แชร์ รวม **6 passed in 2.37s** ไม่รันชุดแปลภาษา รายงาน หรือ JavaScript ที่ไม่ได้แก้
- ตรวจ Chrome จริง: ผู้บันทึกเจมส์ แท็บ PID มีประวัติ 18 วัน 356 รายการ (หน้าแรก 1 ตุลาคม 2026, 23 รายการ); แท็บ TTS มี 16 พฤศจิกายน 2026 จำนวน 5 รายการ รวมแถว TTS-only ลิงก์ต้นทาง L–O และลิงก์คำแปลแสดงครบ เปิดหน้าประวัติ PID ไว้ให้ลอง ภาพอยู่ `output/history-layout-20261117/pid.jpg` และ `tts.jpg`
- ไม่มี migration, commit, deploy หรือการแก้ข้อมูลต้นทาง ขอบเขตนี้เสร็จแล้ว; ข้อมูลประวัติแสดงตามที่เคยนำเข้า ไม่อ้างว่ามีข้อมูล TTS ย้อนหลังครบทุกเดือน

## 17 พฤศจิกายน 2569 — คำแปลแนะนำเป็น modal

- เปลี่ยนตัวเปิดคำแปลในตารางร่วมเป็นปุ่มเปิด modal ในหน้าเดิม ลบ template ของหน้าแนะนำแยก แสดงเฉพาะหัวข้อ คำแปล ปุ่มคัดลอกและปุ่มปิด พร้อมสถานะระหว่างรอ/เมื่อมีปัญหา GET URL เดิม redirect ไปประวัติ POST เป็น JSON ภายใต้การตรวจผู้บันทึกและ CSRF เดิม
- ป้องกันผลล่าช้าจากแถวเดิมทับคำแปลแถวใหม่ ใช้คำขอ/ผลเดิมเมื่อเปิดแถวเดิมในหน้านั้น ไม่ลองใหม่อัตโนมัติเมื่อแปลล้มเหลว คัดลอกเฉพาะข้อความอังกฤษและเคารพ copy_allowed ปิดด้วย Esc/ปุ่ม/พื้นที่ภายนอก พร้อมคืน focus ให้ต้นทาง หยุด auto-refresh/reload รบกวนขณะ modal เปิด
- ทดสอบเฉพาะส่วนที่เปลี่ยนครั้งเดียว: Python endpoint/modal ในทั้งสองหน้ากับ mapping เก่า/ใหม่ **4 passed in 3.37s**; JavaScript modal และ refresh ที่ได้รับผลกระทบ **7 passed** รวมคัดลอกข้อความ ปิด/คืน focus ผลข้ามแถว cache/error และ defer reload ไม่รันชุดแปลโมเดลหรือรายงาน
- Chrome จริงยืนยันเปิดคำแปล PID แถว 22 ใน modal แล้ว URL ยังเป็น `/sources/my-records/` และแท็บใน session ยัง 1 แท็บ แสดงคำอังกฤษและปุ่มคัดลอกเท่านั้น กดคัดลอกขึ้น “คัดลอกแล้ว” และ Esc ปิด modal สำเร็จ
- **ข้อจำกัดการตรวจ UI:** การเปรียบเทียบข้อความหลังวางจริงผ่าน browser automation ได้ผลไม่ตรงและยังระบุสาเหตุไม่ได้ ระหว่างตรวจเครื่องมือเบราว์เซอร์ถูกถอดออก จากนั้นเครื่องมือ Windows ไม่พบ Chrome เดิม เมื่อเปิด Chrome ใหม่ เครื่องมือหยุดการควบคุมเพราะยืนยัน URL ไม่ได้ จึงหยุด UI ตามข้อกำหนด ไม่อ้างว่าตรวจ clipboard จริงผ่านหรือเปิดหน้าแอปค้างไว้สำเร็จ ต้องตรวจการวางจริงและเปิดหน้าตัวอย่างเมื่อเครื่องมือกลับมาใช้ได้; ไม่มีการหลบข้อจำกัดด้วยเครื่องมืออื่น
- โค้ด local พร้อมใช้งาน ไม่มี migration, commit, deploy หรือแก้ชีตต้นทาง
- ตอนตรวจสุดท้ายพบ process เว็บและฐาน local เดิมหยุดแล้ว จึงเริ่มเฉพาะ PostgreSQL/Django เบื้องหลังด้วย environment เดิม (ไม่ใช้คำสั่งเปิดเบราว์เซอร์) `/health/ready` กลับเป็น HTTP 200 `ready` และ StatReloader ทำงานแล้ว ข้อจำกัดการตรวจ UI/clipboard ข้างต้นยังคงอยู่
- ตรวจต่อหลังเจ้าของระบบแจ้งว่าเครื่องเคยปิด: PostgreSQL 55432 และ Django 8000 ทำงาน, `/health/ready` เป็น `ready`, ไฟล์โมเดลยังอยู่ เปิด Chrome ขึ้นแสดงเว็บจริงและเปิด modal จากประวัติ PID แถว 22 ได้คำแปลครบในหน้าเดิมแล้ว โดยไม่รันชุดทดสอบที่ผ่านซ้ำ การตรวจวาง clipboard ยังไม่สำเร็จ: เครื่องมือ Windows หยุดอีกครั้งเมื่อเปิดช่องค้นหาในหน้า เพราะยืนยัน browser URL ไม่ได้ จึงหยุด input ตามข้อกำหนด เว็บและ modal ยังคงเปิดอยู่ ไม่อ้างว่า clipboard ผ่าน
- **ปิดรายการค้างตามการยืนยันของเจ้าของระบบ:** เจ้าของระบบแจ้งว่าทดสอบคัดลอก–วางจริงด้วยตนเองได้แล้ว และให้ดำเนินงานอื่นต่อ ถือว่าการตรวจ clipboard ผ่านโดยผู้ใช้ ไม่ใช่ผลตรวจอัตโนมัติของ Codex ไม่รันทดสอบซ้ำ งาน modal รอบนี้ครบตามขอบเขตแล้ว

## 17 พฤศจิกายน 2569 — รายงานประจำเดือน / ประมาณการและติดตามผล

- เพิ่มเมนู **รายงานประจำเดือน** `/reports/monthly/` เดือนปัจจุบันเป็น default เลือกเดือนย้อนหลังและภาพรวม/รายบุคคลได้ มี PID/TTS, นาทีเฉลี่ย/มัธยฐาน/ต่ำสุด/สูงสุด, นาทีไม่ทราบ, ระดับความล่าช้า, สาเหตุ, สาย, เลขขบวน, สถานีคาดการณ์, เวลาแจ้ง, กราฟรายวัน และตารางต้นทางแบ่งหน้า มีลิงก์กลับเซลล์จริง
- ทำตามคำตอบเจ้าของระบบใน D-54: ใช้ทุกแถวจากแท็บ ม.ค.–พ.ย.69 เป็น MonthlyCapture แยกจาก accepted revisions เดิม อ่าน CSV แบบ read-only ครบ 11 แท็บ ตามหัวคอลัมน์แต่ละเดือน เก็บข้อมูลดิบ/เวลา/gid/hash ไม่เปลี่ยน source URL ของหน้ารายวันและไม่แก้ Sheets พบเดือน พ.ค. มีวันที่ไม่ตรงแท็บ 2 แถว แยกออกจากยอดและแสดงจำนวนข้อจำกัด
- เปรียบเทียบเดือนที่เลือกกับสองเดือนก่อน มีทั้งยอดเดือนและยอดช่วงวันที่เท่ากัน เดือน/ค่าที่ไม่มีข้อมูลไม่แปลงเป็น 0 เฉพาะข้อมูลนาทีเดี่ยวที่อ่านได้จึงเข้าค่าเฉลี่ย ไม่รวม PID/TTS เป็นเหตุจริง และไม่บวกลำดับประกาศ
- ประมาณการสามเดือนแบบ recency-weighted daily rate รุ่น `weighted-daily-rate-v1` เก็บ inputs/prediction/hash/เวลาออกจริง เมื่อเปิดภาพรวมเก็บรายบุคคลปัจจุบันด้วย ป้องกันบันทึกย้อนหลังและ stale preview; unique constraints กันซ้ำ; PostgreSQL triggers กันแก้/ลบ capture, forecast และ evaluation เดิม ประเมินรุ่นแรกต่อ scope/เดือนเป้าหมายด้วย MAE/WAPE และเทียบ baseline หลังสิ้นเดือน + มี capture หลังสิ้นเดือนเท่านั้น
- Migration `reports.0003_monthly_analytics` และ `0004_frozen_monthly_history` ใช้กับ local สำเร็จ ตรวจ Django `check` ไม่มีปัญหา, `makemigrations --check --dry-run` ไม่มี migration ค้าง, `/health/ready` คืน `ready`, `node --check app/static/monthly_report.js` ผ่าน ไม่มี dependency ใหม่ ไม่มี commit/build/deploy
- ทดสอบ PostgreSQL/Django **11 เคสที่ไม่ซ้ำผ่าน** ใน `tests/test_monthly_analytics.py`: รอบแรก 7 passed (3.67s); หลังแก้ station/stale preview รันเฉพาะ 3 เคสที่ได้รับผลกระทบผ่าน (5.07s); เพิ่มเคส save-all-scopes/POST/history/wrong-month ผ่าน (4.56s); เพิ่มเคส numeric overflow ผ่าน (3.00s); เพิ่มเคสหลายสถานีไม่เลือกค่าแรกเงียบ ๆ ผ่าน (3.10s) ครอบคลุม mapping เก่า/ใหม่, ไม่บวกลำดับ/ไม่ลบแถวเหมือนกัน, unknown/วันที่ผิด/วันอนาคต, เดือนข้ามปี, ขอบเขตรายคน, input freeze/idempotency, ไม่มี hindsight, รอ actual capture หลังสิ้นเดือน, CSRF, HTML escaping และ DB immutability ไม่รัน suite ที่ไม่เกี่ยวข้อง
- ตรวจยอดแยกอีกวิธีจาก JSON ของ CSV ทั้ง 11 เดือนเทียบกับ report aggregation ตรงกัน เก็บผล `output/monthly-report-20261117/counts.json` การสร้าง dashboard บนข้อมูลจริงใช้ประมาณ 0.85 วินาทีในการวัดหนึ่งครั้ง (ไม่ใช่ load-test/SLA)
- Chrome จริง: default พ.ย.69 รวมทุกคน, เลือก ต.ค.69 + เจมส์ได้ PID 416/TTS 63 และไม่สร้าง forecast ย้อนหลัง ปุ่มอัปเดตข้อมูล พ.ย.อ่านจริงสำเร็จ เป็น PID 888/TTS 122 รวม 1,010 รายการ ณ 14:09 น. จากนั้นเก็บ forecast รุ่นใหม่โดยรุ่นแรกยังอยู่ มีรวม + รายบุคคล 5 คน รวม 12 รุ่นสำหรับ 2 ชุดข้อมูล ตรวจหน้าจอและแก้ตารางล้นจาก base CSS แล้ว; DOM viewport 390px ไม่มีองค์ประกอบล้นนอกจากบริเวณตาราง/กราฟที่ให้เลื่อนเอง คืน viewport ปกติแล้ว หลักฐาน `overview.jpg`, `forecast.jpg`, `final-state.json` ในโฟลเดอร์เดียวกัน
- **ข้อจำกัดที่แสดงในหน้า:** ตัวเลขเป็นรายการในชีต ไม่ใช่เที่ยวรถ/เหตุที่ deduplicate แล้ว; ชื่อสะกดต่างกันแยกตามต้นทาง; ช่วง forecast ไม่ใช่ confidence interval; ยังไม่มีผลความแม่นยำจริง ต้องรอเดือนเป้าหมายสิ้นสุดและอัปเดตข้อมูล ปัจจุบันเก็บประมาณการ ธ.ค.69 แล้ว ไม่ใส่คะแนนความน่าเชื่อถือสมมติ ไม่มีการส่งออก Word ใหม่ในขอบเขตนี้


## 17 พฤศจิกายน 2569 — ขยายข้อมูลประมาณการและเปิดคำนวณย้อนหลัง (D-55)

- เปลี่ยนจาก 3 เดือนล่าสุดเป็นทุกเดือนที่มี capture จนถึงเดือนเลือก ไม่ตัดวันของเดือนเก่าตามวันที่ปัจจุบัน และไม่ใช้ข้อมูลเดือนเป้าหมายในประมาณการ เปิดคำนวณจาก 1 เดือนสำหรับจำนวนรายการได้ พร้อมคงข้อจำกัดเมื่อไม่มีนาทีที่อ่านได้
- เพิ่มชนิด forward/retrospective ผ่าน migration 0005 โดยรักษาฉบับเดิมและ immutable DB triggers แยกผลประเมินย้อนหลังออกจากผล forecast ล่วงหน้า บันทึกวันที่คำนวณจริง ไม่ทำ backdating พร้อมคง idempotency และตรวจ stale preview
- หน้าเว็บแสดงช่วงข้อมูลและจำนวนเดือน สูตรน้ำหนัก 1..N และรายละเอียดจำนวนวัน/รายการในแต่ละเดือน ปุ่มบันทึกอัตโนมัติทำงานในเดือนย้อนหลังด้วย เมื่อมี actual เดือนเป้าหมายครบตามเงื่อนไขจะแสดงผลทดสอบย้อนหลังทันที
- ทดสอบเฉพาะส่วนที่ได้รับผลกระทบ: `pytest tests/test_retrospective_forecasts.py` ร่วมกับ 5 เคสเดิมด้าน forecast/evaluation/stale/idempotency/immutability รวม **10 passed in 6.38s** รันครั้งเดียว ตรวจ March/May expanding history, ทุกวันสิ้นเดือน, เปลี่ยนข้อมูลอนาคตแล้ว prediction/hash ไม่เปลี่ยน, แยกคะแนนย้อนหลัง/ล่วงหน้า, ข้อบังคับ DB, historical GET/POST, หนึ่งเดือน/เดือนขาด/partial capture และ future selection
- เพิ่มการแสดงประมาณการแม้เดือนที่เลือกยังไม่มี capture แต่มีข้อมูลเดือนก่อนหน้า ทดสอบเคสนี้หลังปรับ template **1 passed in 2.01s** รวมรอบนี้ 11 เคสที่ไม่ซ้ำผ่าน ไม่รันเคสผ่านแล้วซ้ำ
- Local migration 0005 สำเร็จ, Django check ไม่มีปัญหา, makemigrations --check ไม่มีงานค้าง, JS syntax ผ่าน และ `/health/ready` เป็น ready
- Chrome จริงเปิดมีนาคม → เมษายน แสดง inputs มกราคม 31 วัน PID 1,325/TTS 303; กุมภาพันธ์ 28 วัน PID 1,146/TTS 223; มีนาคม 31 วัน PID 1,420/TTS 260 เก็บ retrospective รวมและรายบุคคลสำเร็จ และแสดงประเมินย้อนหลังแล้ว 1 เดือน ผลคำนวณรวม PID 1,310.1 / TTS 254.3 รายการ และ TTS เฉลี่ย 68.9 นาที ตรวจพฤษภาคมใช้ครบ 5 เดือนจาก domain ข้อมูลจริงแล้ว
- ข้อมูล PID ต้นปีที่ตรวจไม่มีค่านาที จึงยังแสดงสถิติ/ประมาณการนาที PID เป็นไม่ทราบ ไม่อนุมานนาทีจาก TTS เก็บภาพ `output/monthly-report-20261117/retrospective-march.jpg` เปิดตัวอย่างมีนาคมไว้ให้ลอง ไม่มีการอ่านชีตใหม่/แก้ต้นทาง/commit/deploy ในรอบนี้

## 2026-12-02 — ซ่อนข้อความเมื่อรีเฟรชแล้วไม่มีรายการใหม่ (D-63)

- ล้างข้อความสถานะเมื่อรีเฟรชสำเร็จโดยไม่มีรายการใหม่ และอัปเดตเวอร์ชันไฟล์ JavaScript ที่หน้าเว็บเรียกใช้
- `node --test tests/test_source_refresh_client.js` ผ่าน 4 รายการ และ `python -m pytest -q tests/test_source_refresh.py` ผ่าน 2 รายการบน PostgreSQL ชั่วคราว
- `python manage.py check` พบ 0 ปัญหา และ `/health/ready` ตอบ HTTP 200 พร้อมสถานะ ready เปิดหน้าแรก local ใน Chrome และตรวจว่าเซิร์ฟเวอร์ส่ง JavaScript เวอร์ชันใหม่
- รอบนี้ใช้ฐานข้อมูลชั่วคราวและโหมด mock สำหรับตรวจ local การตรวจข้อมูลจริงจาก Google Sheets อยู่นอกขอบเขตของการเปลี่ยนข้อความ
