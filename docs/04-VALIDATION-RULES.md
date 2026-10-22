# กติกาตรวจสอบและหลักฐาน

## หลักการ

ผลตรวจต้องแยก “ผิดตามเงื่อนไขที่ตรวจได้” จาก “ควรตรวจเพิ่มเติม” และ “ยังตรวจไม่ได้” ความเหมือนของประโยคหรือผลจาก AI ไม่ใช่หลักฐานข้อเท็จจริงการเดินรถ การตรวจผ่านหมายถึงไม่พบประเด็นตาม rule set ที่ใช้ ไม่ได้ยืนยันว่าเหตุการณ์จริงถูกต้อง

เริ่มจาก deterministic rules และ curated aliases; semantic review เป็น optional phase ภายหลังและต้อง opt-in การส่งข้อมูลออกนอกระบบ ไม่ต้องใช้ LLM ใน MVP เพื่อทำงานหลักให้ครบ

## รูปแบบ issue

```json
{
  "rule_code": "VAL-TRAIN-02",
  "severity": "error",
  "certainty": "deterministic",
  "source": {"sheet_id": 674540540, "cells": ["D904", "E904"]},
  "observed": {"column_train": ["31"], "thai_subject": ["37"], "english_subject": ["37"]},
  "expected": {"relation": "subject train references should agree"},
  "message_th": "เลขขบวนในคอลัมน์ D ไม่ตรงกับขบวนหลักในข้อความประกาศ",
  "suggestion_th": "ตรวจเลขขบวนกับเหตุการณ์จริง แล้วแก้ช่องที่ผิดใน Google Sheets",
  "can_accept_exception": true
}
```

ตัวอย่างแถวนี้ยึดการอ่านเมื่อ 2026-10-17 หากต้นทางเปลี่ยนต้องตรวจใหม่ ไม่ใช้เลขแถวเป็น expected fixture ถาวร ทุก issue ต้องมี run/version/hash ที่ผูกกับข้อมูลชุดเดียวกัน

## ระดับผลตรวจ

| ระดับ | ความหมาย | การยืนยัน |
| --- | --- | --- |
| blocker | ไม่สามารถบันทึกเป็นข้อมูลรายงานที่มีตัวตน/ขอบเขตชัดเจน หรือ snapshot ไม่ปลอดจากความขัดแย้ง | ต้องแก้หรือ reconcile ก่อน |
| error | ข้อมูลขัดกันตามกฎที่ตรวจได้ | แก้ต้นทาง หรือ explicit exception ตาม policy |
| warning | มีโอกาสผิด/กำกวม ต้องใช้ดุลยพินิจ | ต้อง acknowledge หรือระบุเหตุผลตาม policy |
| info | ข้อสังเกต/การแสดงผล/ตรวจไม่ได้ในขอบเขตนี้ | ไม่ขัดขวางแต่ยังแสดง |

เก็บ certainty แยกจาก severity (`deterministic`, `heuristic`, `unverifiable`) ไม่แสดงเปอร์เซ็นต์ความมั่นใจที่ไม่มีวิธีสอบเทียบ

## ตารางกฎ MVP

| Rule ID | Trigger/เงื่อนไข | ผลและข้อเสนอ |
| --- | --- | --- |
| VAL-SRC-01 | mapping/header เปลี่ยนหรือ batch อ่านไม่ครบ | blocker ระดับ batch; ให้ตรวจ mapping/retry |
| VAL-SRC-02 | source hash ต่างจากผลตรวจล่าสุด/หา logical identity ไม่แน่นอน | blocker; refresh/reconcile |
| VAL-REQ-01 | มี PID/TTS แต่ไม่สามารถระบุผู้บันทึกหรือ record date | blocker; แก้ A/B หรือรับรอง alias ที่ตรวจได้ |
| VAL-REQ-02 | มี sequence/train/time ของ channel แต่ข้อความ E/N ว่าง | error; ต้องแก้หรือ explicit exclude record พร้อมเหตุผล ห้ามสร้างรายงานข้อความว่าง |
| VAL-EMP-01 | ชื่อไม่ตรง employee alias ที่รับรอง | blocker สำหรับการจัดกลุ่ม; ให้ผู้ดูแลรับรอง alias/เพิ่มชื่อ ไม่เดาจาก fuzzy match |
| VAL-DATE-01 | วันที่ผิดรูปแบบ/ไม่มีจริง/ปีสองหลักกำกวม | blocker; แสดงค่าดิบและ accepted formats |
| VAL-DATE-02 | วันออกต้นทางในข้อความต่างจากวันที่ B | info/warning ตามบริบท; อาจเป็นขบวนข้ามคืน ห้ามบังคับเท่ากัน |
| VAL-SEQ-01 | C หรือ M ไม่ใช่ลำดับบวกเมื่อมี channel | warning/error ตาม policy; ไม่ตีความเป็นยอดรวม |
| VAL-SEQ-02 | ลำดับซ้ำ/ขาดภายในคน+วัน+channel | warning เมื่อ scope วันครบเท่านั้น; ถ้านำเข้าบางช่วงแสดงตรวจไม่ได้ |
| VAL-TRAIN-01 | subject train ไม่พบในทุก block ของ master | warning master อาจไม่ครบ; ให้ตรวจขบวนพิเศษ ไม่บอกว่าไม่มีขบวนจริง |
| VAL-TRAIN-02 | D กับ subject train ไทย/อังกฤษต่างกันแบบ parse ได้แน่นอน | error พร้อมตัวเลขและ source spans; ไม่แนะนำค่าฝั่งใดเป็นความจริงโดยอัตโนมัติ |
| VAL-TRAIN-03 | เลขขบวนเดียวกันมีประเภท/สายขัดกันใน master | warning/ambiguous_reference; ห้ามเลือก match แรก |
| VAL-ROUTE-01 | สาย H ไม่อยู่ในชุดที่ master รองรับอย่างชัดเจนสำหรับ subject train | error เมื่อ master relation ไม่กำกวม; warning เมื่อข้อมูลสายว่าง/มีหลายสาย |
| VAL-TYPE-01 | ประเภทขบวนในข้อความไม่ตรง master ที่ไม่กำกวม | error; เก็บประกาศเดิมและ expected candidates |
| VAL-STN-01 | ชื่อ/อักษรย่อ/รหัสสถานีไทยไม่พบ exact/approved alias | warning; เสนอ candidates เท่านั้น ห้ามเปลี่ยนคำเอง |
| VAL-STN-02 | อักษรย่อ ชื่อ และรหัสที่กล่าวถึงขัดกันเมื่อ match ได้แน่นอน | error; แสดงคู่ master และพิกัด |
| VAL-STN-03 | สถานีอยู่คนละสายกับ H | warning; ไม่มี route topology จึงไม่ block โดยลำพัง |
| VAL-STN-EN | ไม่มี alias อังกฤษที่รับรองสำหรับชื่อสถานี | info ตรวจชื่ออังกฤษไม่ได้; ห้ามกล่าวว่าแปลผิดด้วยการถอดเสียงล้วน |
| VAL-CAUSE-01 | G ไม่ใช่รหัส 1–6 ในรายการ PID ที่ต้องระบุ | error; TTS-only ไม่บังคับ G เพราะไม่ได้พิสูจน์ว่าคอลัมน์นี้ใช้ร่วมกัน |
| VAL-CAUSE-02 | phrase ที่จับคู่ได้แน่ชี้คนละ group กับ G | error เมื่อ mapping รับรองและไม่มีหลายเหตุ; มิฉะนั้น warning |
| VAL-LANG-01 | PID มีภาษาไทยแต่ไม่มีอังกฤษ หรือกลับกัน | error ตาม proposed bilingual policy; TTS ไม่บังคับสองภาษา |
| VAL-LANG-02 | ไทย/อังกฤษมี subject train, delay minutes, ETA, origin date ต่างกันใน segment คู่เดียวกัน | error ถ้า parse role/segment ได้ชัด; warning หากมีหลายคู่กำกวม |
| VAL-LANG-03 | template ที่รู้จักแปลสาระสำคัญไม่ครบ เช่น เปลี่ยนตู้/เลขตู้/ค่าโดยสาร | warning template rule พร้อม missing slots; semantic error ต้องมีหลักฐาน reviewer |
| VAL-TIME-01 | F/O/เวลาในข้อความผิดรูปแบบ เช่น 25:71 | error; ถ้าเวลาจำเป็นต่อการแบ่งผลัดไม่ได้ให้ blocker การสร้างรายงานผลัดนั้น |
| VAL-TIME-02 | ETA ก่อนเวลาเผยแพร่ | warning เฉพาะเมื่อเทียบวันได้; เมื่อไม่ทราบวันแสดง ambiguity ไม่ตัดสินผิด/ไม่เพิ่ม 1 วันเงียบ ๆ |
| VAL-TIME-03 | `แจ้งเหตุ` ใน E ต่างจาก F หรือ O | info/warning เพราะเป็นเวลาคนละบทบาทได้; F กับ O ต่างกันไม่ใช่ error โดยตัวมันเอง |
| VAL-MULTI-01 | หลายเวลา/หลายขบวน/หลายข้อความจับคู่ไม่ได้แน่ | warning ให้ดู raw; ไม่ตัดเหลือค่าแรก |
| VAL-DELAY-01 | นาทีลบ/ไม่ใช่จำนวนตาม schema หรือ P มีข้อความ `เพิ่ม` | error สำหรับค่าผิดรูปแบบ; warning สำหรับข้อความเพิ่มที่ยังตีความไม่ได้ |
| VAL-DUP-01 | ข้อความและ context เหมือนรายการอื่น | warning candidate duplicate; อย่าลบหรือ merge เอง |
| VAL-TEXT-01 | ข้อความขาดตอน/หมายเหตุภายใน/วงเล็บไม่ครบ | warning พร้อม span; grammar ที่ไม่ตรงตัวไม่ใช่ความผิดเชิงธุรกิจอัตโนมัติ |
| VAL-STATUS-01 | ค่า J/K สื่อว่าเช็คแล้ว/ลบแล้ว | info ว่าเป็นสถานะต้นทาง ไม่ใช้แทน acceptance/revocation |

ทุก rule ต้องมีเงื่อนไข channel และ applicability ชัดเจน จึงไม่บังคับ D–H ของ PID กับ TTS-only ที่ไม่ได้กรอกช่องเหล่านั้น

## กฎ parse และ normalization

- เก็บ raw text แบบเดิม รวม whitespace/newline และภาษา ค่าที่ normalize ใช้เปรียบเทียบเท่านั้น
- ใช้ Unicode normalization และ Thai digits→ASCII ใน comparison key โดยเก็บ transformation trace; ไม่ลบจุดในอักษรย่อสถานีแบบเหมารวม
- เก็บ train_no เป็น string; parse `37/45`, บรรทัดใหม่ และคำเชื่อม โดยแยก subject train ออกจากรถที่รอหลีก รถจักร หรือขบวนเกี่ยวข้อง หากกำกวมใช้ warning
- ไม่สกัดตัวเลข 4519 ในข้อความดีเซลเป็นเลขขบวนโดยไม่มีบริบท `ข.`/`ขบวน` ที่เหมาะสม
- เวลา `00.48 น.`, `1.00 น.`, `08:12` เป็น local time เมื่อ parse สำเร็จ; หลายเวลาจัดเป็น array พร้อม span
- ETA แยก arrival/departure ไม่เปรียบ “ถึง” กับ “ออก” เป็นเหตุเดียวกัน
- พ.ศ. 2569 → ค.ศ. 2026 จาก explicit calendar policy; `69` ใน tab ไม่ใช้ตัดสินปีในข้อมูลโดยลำพัง
- เมื่ออ่าน Excel date ให้ตรวจ epoch ของ workbook 1900/1904 และชนิดเซลล์; Google serial dates ใช้ adapter ที่ทดสอบกับ Sheets serial convention แยกจาก Excel
- parser ไม่ evaluate formulas หรือ external workbook links; formula ที่มี cached result ไม่มี/เก่าให้แจ้ง ไม่รัน Excel เพื่อคำนวณสูตรที่ไม่เชื่อถือ
- แยก segment ไทย/อังกฤษตามรูปแบบที่รู้จัก เก็บ unmatched segments เสมอ ไม่จับทุกเลขในเซลล์ไปเทียบแบบ set เดียว
- สาเหตุหลายข้อในประโยคเดียวเก็บหลาย candidate และใช้คนตรวจความสัมพันธ์กับ G

## Master quality checks

ตรวจ header/blocks, code formats, blank required reference fields, duplicate exact rows, conflicting train mapping, station code/alias collisions, cause translation missing, merged anchors และ source provenance การ deduplicate ที่ representation อาจทำได้แต่ต้องรักษาหลักฐานทุกเซลล์และแสดง count เดิม/ใหม่

ข้อขัดแย้งไม่แก้ Excel อัตโนมัติ activate ได้เมื่อผู้ดูแลรับรองแถวที่ใช้ได้และ quarantine แถวที่ยังไม่แน่นอน; validation ต้องแสดงข้อจำกัดของ master version นั้น ไม่อ้าง completeness

## การใช้ตัวอย่างผลตรวจเก่า

คัดเป็น regression candidates เช่น แถว 904 เลขขบวนต่าง, ETA ไทย–อังกฤษต่าง, ข้อความอังกฤษขาดตอน และการเปลี่ยนตู้แปลไม่ครบ โดยแยก `legacy_label`, `reviewed_expected_label`, `reviewer_reason` ห้าม train/test ด้วย label เดิมแล้วอ้างความแม่นยำ 100%

กรณีไม่มีต้นฉบับ snapshot เดิมให้สร้าง synthetic fixtures ที่สะท้อน pattern และแสดงว่าเป็นข้อมูลจำลอง การทดสอบ candidate ไม่ได้ยืนยันตัวเลข 37/101 ของไฟล์เก่าใหม่ทั้งหมด
