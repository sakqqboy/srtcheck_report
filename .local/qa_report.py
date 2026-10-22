import uuid
from pathlib import Path
from django.utils import timezone
from app.reports.services import render_docx
root=Path('.local/report-qa');root.mkdir(parents=True,exist_ok=True)
now=timezone.now()
base={'employee_name':'พนักงานตัวอย่าง ก','period_type':'daily','period_start':'2026-10-17','period_end_exclusive':'2026-10-18','cutoff':now.isoformat(),'template_version':'local-proposed-1','counts':{'PID':0,'TTS':0,'exceptions':0,'issues':0},'coverage':{'imported_batches':1,'pending_count':0,'source_changed_count':0,'revoked_count':0,'unknown_delay_count':0},'buckets':{},'items':[]}
(root/'empty.docx').write_bytes(render_docx(base, uuid.uuid4(), now))
items=[]
for number in range(1,13):
    items.append({'date':'2026-10-17','snapshot_id':str(number),'channel':'PID','text':('ประกาศ ขบวน 37 ล่าช้า โปรดรอ Please wait at the platform. ' * 7),'time':'07:00, 07:30','route':'สายเหนือ'})
    items.append({'date':'2026-10-17','snapshot_id':str(number),'channel':'TTS','text':('แจ้งเหตุขบวน 37 ทางรถไฟโปรดระวัง Attention train announcement. ' * 6),'time':'07:10'})
base['items']=items;base['counts']['PID']=12;base['counts']['TTS']=12
(root/'long.docx').write_bytes(render_docx(base, uuid.uuid4(), now))
print(root.resolve())
