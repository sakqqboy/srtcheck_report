"""Read-only local reference inspection; never executes workbook/document content."""
import json
import hashlib
from pathlib import Path
from collections import Counter
import openpyxl
from docx import Document

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(r'C:\Users\sakna\Downloads\ตค')
OUT = ROOT / 'private' / 'inspection'
OUT.mkdir(parents=True, exist_ok=True)
summary = {}
for filename in ['masterdata.xlsx', 'ผลตรวจจาก gpt.xlsx']:
    path = SRC / filename
    wb = openpyxl.load_workbook(path, data_only=False)
    info = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'sheets': []}
    for ws in wb.worksheets:
        rows = []
        for row in ws:
            cells = {c.coordinate: str(c.value) for c in row if c.value is not None}
            if cells:
                rows.append(cells)
        item = {'title': ws.title, 'max_row': ws.max_row, 'max_column': ws.max_column,
                'nonempty_rows': len(rows), 'merges': [str(x) for x in ws.merged_cells.ranges],
                'rows': rows}
        info['sheets'].append(item)
    (OUT / (path.stem + '.json')).write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    summary[filename] = {'sha256': info['sha256'], 'sheets': [{k:v for k,v in s.items() if k not in ['rows','merges']} | {'merge_count':len(s['merges']), 'sample':s['rows'][:12]} for s in info['sheets']]}
path = SRC / 'รายวัน.docx'
doc = Document(path)
info = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'paragraphs': [p.text for p in doc.paragraphs],
        'tables': [[[c.text for c in r.cells] for r in t.rows] for t in doc.tables],
        'sections': [{'width_cm':s.page_width.cm,'height_cm':s.page_height.cm,
                      'top_cm':s.top_margin.cm,'bottom_cm':s.bottom_margin.cm,
                      'left_cm':s.left_margin.cm,'right_cm':s.right_margin.cm} for s in doc.sections],
        'fonts':dict(Counter(str(r.font.name) for p in doc.paragraphs for r in p.runs)),
        'font_sizes':dict(Counter(str(r.font.size.pt if r.font.size else None) for p in doc.paragraphs for r in p.runs))}
(OUT / 'รายวัน.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
summary['รายวัน.docx'] = info
(OUT / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=False, indent=2))
