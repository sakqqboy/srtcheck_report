"""Check deliverable links, referenced plan files and source fingerprints."""
import hashlib
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
errors = []
files = sorted(root.glob('*.md')) + sorted((root / 'docs').glob('*.md'))
for path in files:
    text = path.read_text(encoding='utf-8')
    if '\ufffd' in text:
        errors.append(f'Invalid replacement character: {path.name}')
    if text.count('```') % 2:
        errors.append(f'Unbalanced fenced code: {path.name}')
    for target in re.findall(r'\]\(([^)]+)\)', text):
        if '://' in target or target.startswith('#'):
            continue
        local = target.split('#', 1)[0]
        if not (path.parent / local).exists():
            errors.append(f'Broken link: {path.name}: {target}')
src = Path(r'C:\Users\sakna\Downloads\ตค')
expected = {
    'masterdata.xlsx': 'ac8eef08a2858dfdde86cbb4fba97230d9c7707067c56f05b9316fa82a25b4b4',
    'ผลตรวจจาก gpt.xlsx': '5179211cb4c1345552da568f2491e34c5f1de49bb743731d092bc29b76ba41d9',
    'รายวัน.docx': 'd80c4330168b50376ae6acf8b0504215844f5a1122f624a1ffc8597b62c598e4',
}
source_unchanged = {}
for name, digest in expected.items():
    path = src / name
    source_unchanged[name] = path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest
    if not source_unchanged[name]:
        errors.append(f'Source missing or fingerprint changed: {name}')
result = {'markdown_files': len(files), 'source_unchanged': source_unchanged, 'errors': errors,
          'scope': 'Documentation links/structure and local source fingerprints only; no application tests.'}
out = root / 'private' / 'inspection' / 'docs-verification.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(1 if errors else 0)
