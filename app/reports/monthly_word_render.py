"""Populate a copy of 1.docx, preserving every unrelated OOXML package part."""
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import re

from django.conf import settings
from django.utils import timezone
from lxml import etree as ET

from .monthly import BANGKOK
from .monthly_word import TEMPLATE_SHA256
from .monthly_word_detail import DETAIL_HEADERS, detail_groups, display_text
from .monthly_word_text import word_layout_text

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
W = "{" + NS["w"] + "}"
DETAIL_WIDTHS = (1100, 6100, 1450, 1150, 1300, 3752, 1450)


def set_property(parent, name, value="1"):
    element = parent.find("w:" + name, NS)
    if element is None:
        element = ET.SubElement(parent, W + name)
    element.set(W + "val", str(value))
    return element


def set_text(paragraph, value, *, bold=None, align=None, size=None, keep=False, layout=False):
    ppr = paragraph.find("w:pPr", NS)
    if ppr is None:
        ppr = ET.Element(W + "pPr"); paragraph.insert(0, ppr)
    rpr = paragraph.find("w:r/w:rPr", NS)
    if rpr is None:
        rpr = ppr.find("w:rPr", NS)
    rpr = deepcopy(rpr) if rpr is not None else ET.Element(W + "rPr")
    if rpr.find("w:rFonts", NS) is None:
        inherited_fonts = ppr.find("w:rPr/w:rFonts", NS)
        if inherited_fonts is not None:
            rpr.insert(0, deepcopy(inherited_fonts))
    if bold is not None:
        set_property(rpr, "b", int(bold)); set_property(rpr, "bCs", int(bold))
    if size:
        set_property(rpr, "sz", int(size * 2)); set_property(rpr, "szCs", int(size * 2))
    if align:
        set_property(ppr, "jc", align)
    set_property(ppr, "keepNext", int(keep))
    set_property(ppr, "wordWrap", 1)
    lang = set_property(rpr, "lang", "th-TH")
    lang.set(W + "eastAsia", "th-TH")
    for child in list(paragraph):
        if child is not ppr:
            paragraph.remove(child)
    value = display_text(value)
    for index, line in enumerate(value.splitlines() or [""]):
        if index:
            ET.SubElement(ET.SubElement(paragraph, W + "r"), W + "br")
        for fragment in re.split(r"([\u2060\u200b])", word_layout_text(line) if layout else line):
            if not fragment:
                continue
            run = ET.SubElement(paragraph, W + "r")
            properties = deepcopy(rpr)
            if fragment in {"\u2060", "\u200b"}:
                fonts = properties.find("w:rFonts", NS)
                for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
                    fonts.set(W + attr, "Arial")
            run.append(properties)
            text = ET.SubElement(run, W + "t")
            text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            text.text = fragment


def small_paragraph():
    p = ET.Element(W + "p")
    ppr = ET.SubElement(p, W + "pPr")
    rpr = ET.SubElement(ppr, W + "rPr")
    set_property(rpr, "sz", 2); set_property(rpr, "szCs", 2)
    spacing = ET.SubElement(ppr, W + "spacing")
    for key, value in {"before": "0", "after": "0", "line": "20", "lineRule": "exact"}.items():
        spacing.set(W + key, value)
    return p


def fill_cell(cell, value, **kwargs):
    paragraph = cell.find("w:p", NS)
    if paragraph is None:
        paragraph = ET.SubElement(cell, W + "p")
    for child in list(cell):
        if child.tag == W + "p" and child is not paragraph:
            cell.remove(child)
    set_text(paragraph, value, **kwargs)


def detail_cell_geometry(row, *, header=False):
    for cell, width in zip(row.findall("w:tc", NS), DETAIL_WIDTHS):
        props = cell.find("w:tcPr", NS)
        width_el = props.find("w:tcW", NS)
        if width_el is None:
            width_el = ET.SubElement(props, W + "tcW")
        width_el.set(W + "w", str(width)); width_el.set(W + "type", "dxa")
        margins = props.find("w:tcMar", NS)
        if margins is None:
            margins = ET.SubElement(props, W + "tcMar")
        for side in ("left", "right", "top", "bottom"):
            el = margins.find("w:" + side, NS)
            if el is None:
                el = ET.SubElement(margins, W + side)
            el.set(W + "w", "80" if side in ("left", "right") else "55")
            el.set(W + "type", "dxa")
        if header:
            set_property(props, "noWrap")


def render_word(manifest, report_id, generated_at):
    template = Path(getattr(settings, "MONTHLY_WORD_TEMPLATE", Path(settings.BASE_DIR) / "private/report-templates/monthly-1.docx"))
    raw = template.read_bytes()
    if sha256(raw).hexdigest() != TEMPLATE_SHA256:
        raise ValueError("ไฟล์แบบฟอร์มรายงานเปลี่ยน ต้องตรวจรูปแบบก่อนสร้างรายงาน")
    with ZipFile(BytesIO(raw)) as source:
        root = ET.fromstring(source.read("word/document.xml"))
        body = root.find("w:body", NS)
        elements = list(body)
        title, name, summary, break_p = elements[0], elements[1], elements[3], elements[4]
        detail_title, detail_name, details = elements[5], elements[6], elements[9]
        set_text(title, f"สรุปภาพรวมการทำงานสื่อสารข้อมูลด้านการเดินรถ PID (เดือน{manifest['label']})", keep=True)
        set_text(name, manifest["full_name"], keep=True)
        set_text(detail_title, f"สรุปภาพรวมการทำงานสื่อสารข้อมูลด้านการเดินรถ PID และการแจ้งเหตุระบบ TTS Master (เดือน{manifest['label']})", keep=True)
        set_text(detail_name, manifest["full_name"], keep=True)
        rows = summary.findall("w:tr", NS)
        floating = summary.find("w:tblPr/w:tblpPr", NS)
        if floating is not None:
            floating.getparent().remove(floating)
        for row, stats in zip(rows[2:8], manifest["summary_rows"]):
            cells = row.findall("w:tc", NS)
            for cell, value in zip(cells[2:], [*stats["values"], stats["total"]]):
                fill_cell(cell, value)
        for cell, value in zip(rows[8].findall("w:tc", NS)[1:], [*manifest["totals"], manifest["classified_pid"]]):
            fill_cell(cell, value)

        # Repeat source header, clone its date/shift band and source seven-column row.
        source_detail_rows = details.findall("w:tr", NS)
        header = deepcopy(source_detail_rows[0]); band = source_detail_rows[1]; prototype = source_detail_rows[2]
        header_pr = header.find("w:trPr", NS)
        if header_pr is None:
            header_pr = ET.Element(W + "trPr"); header.insert(0, header_pr)
        set_property(header_pr, "tblHeader")
        for cell, value in zip(header.findall("w:tc", NS), DETAIL_HEADERS):
            fill_cell(cell, value, size=10, keep=True)
        detail_cell_geometry(header, header=True)
        for row in source_detail_rows:
            details.remove(row)
        detail_tables = []
        for group in manifest.get("detail_groups") or detail_groups(manifest["records"], manifest["label"], manifest["shift_times"]):
            group_table = deepcopy(details)
            for col, width in zip(group_table.findall("w:tblGrid/w:gridCol", NS), DETAIL_WIDTHS):
                col.set(W + "w", str(width))
            tblpr = group_table.find("w:tblPr", NS)
            tbl_layout = tblpr.find("w:tblLayout", NS)
            if tbl_layout is None:
                tbl_layout = ET.SubElement(tblpr, W + "tblLayout")
            tbl_layout.set(W + "type", "fixed")
            group_row = deepcopy(band)
            group_pr = group_row.find("w:trPr", NS)
            if group_pr is None:
                group_pr = ET.Element(W + "trPr"); group_row.insert(0, group_pr)
            set_property(group_pr, "tblHeader")
            fill_cell(group_row.find("w:tc", NS), group["heading"], size=10, bold=True, keep=True)
            group_table.append(deepcopy(header))
            group_table.append(group_row)
            for detail_row in group["rows"]:
                row = deepcopy(prototype)
                rowpr = row.find("w:trPr", NS)
                if rowpr is None:
                    rowpr = ET.Element(W + "trPr"); row.insert(0, rowpr)
                set_property(rowpr, "cantSplit")
                detail_cell_geometry(row)
                for i, (cell, value) in enumerate(zip(row.findall("w:tc", NS), detail_row["values"])):
                    fill_cell(cell, value, align="left" if i in (1, 5) else "center", size=10, layout=True)
                group_table.append(row)
            detail_tables.append(group_table)
        note = deepcopy(elements[2])
        issued = timezone.localtime(generated_at, BANGKOK).strftime("%d/%m/%Y %H:%M")
        read_at = timezone.localtime(datetime.fromisoformat(manifest["read_at"]), BANGKOK).strftime("%d/%m/%Y %H:%M")
        note_text = (f"จำนวนรายการ PID {manifest['pid']} รายการ · TTS {manifest['tts']} รายการ | "
                     f"ตารางสรุป PID จัดกลุ่มได้ {manifest['classified_pid']} รายการ")
        if manifest["unclassified_pid"]:
            note_text += f"\nPID ไม่ระบุ/ไม่รู้จักกลุ่มสาเหตุหรือสาย {manifest['unclassified_pid']} รายการ แสดงครบในรายละเอียด"
        note_text += "\nนับหนึ่งแถวต่อช่องทาง ข้อความไทยและอังกฤษนับเป็นรายการเดียว ไม่รวม PID กับ TTS เป็นเหตุเดียวกัน"
        if manifest["unassigned_days"]:
            note_text += f"\nยังไม่ระบุผลัด {manifest['unassigned_records']} รายการ ใน {manifest['unassigned_days']} วัน สามารถระบุผลัดก่อนออกฉบับใหม่"
        if manifest["excluded"]:
            labels = {"unknown_date": "อ่านวันที่ไม่ได้", "outside_month": "วันที่อยู่นอกเดือน", "future_date": "วันที่ยังไม่ถึง"}
            note_text += "\nแถวที่ไม่รวม: " + " · ".join(f"{labels[k]} {v} แถว" for k, v in manifest["excluded"].items())
        note_text += (f"\nใช้ทุกแถวที่มีข้อมูลของผู้บันทึกจากแท็บ {manifest['source']['title']} ตามวันที่ต้นทาง"
                      + (" · ข้อมูลระหว่างเดือน" if manifest["current"] else "")
                      + f"\nข้อมูลอ่านเมื่อ {read_at} | ออกรายงาน {issued} น. | รหัส {str(report_id)[:8]}")
        set_text(note, note_text, bold=False, align="left", size=9)
        # Replace blank tail section with the final real detail section; no phantom third page.
        section = deepcopy(elements[-1])
        for br in break_p.findall(".//w:br", NS):
            br.getparent().remove(br)
        for child in list(body):
            body.remove(child)
        for child in [title, name, elements[2], summary, note, break_p, detail_title, detail_name, elements[7]]:
            body.append(child)
        for index, table in enumerate(detail_tables):
            if index:
                separator = small_paragraph()
                set_property(separator.find("w:pPr", NS), "keepNext")
                body.append(separator)
            body.append(table)
        body.append(small_paragraph())  # Word requires a paragraph after the final table.
        body.append(section)
        out = BytesIO()
        with ZipFile(out, "w") as target:
            for info in source.infolist():
                data = ET.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True) if info.filename == "word/document.xml" else source.read(info.filename)
                target.writestr(info, data)
    return out.getvalue()
