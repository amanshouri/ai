import ast, unittest
from pathlib import Path
from datetime import date
from dateutil.relativedelta import relativedelta
from xml.etree import ElementTree as ET
root=Path('farolin_sales_dashboard')
for p in root.rglob('*.py'): ast.parse(p.read_text(encoding='utf-8'))
for p in root.rglob('*.xml'): ET.parse(p)
tree=ast.parse((root/'expiry.py').read_text(encoding='utf-8')); fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='expiry_status')
ns={'date':date,'relativedelta':relativedelta};exec(compile(ast.Module(body=[fn],type_ignores=[]),'<expiry>','exec'),ns)
f=ns['expiry_status'];today=date(2026,10,28)
for value,status in [(None,'unknown'),(date(1900,12,31),'unknown'),(date(2026,9,27),'expired_old'),(date(2026,9,28),'expired_recent'),(date(2026,10,27),'expired_recent'),(today,'urgent'),(date(2026,11,27),'urgent'),(date(2026,11,28),'medium'),(date(2027,1,27),'medium'),(date(2027,1,28),'long')]:
 assert f(value,today)[0]==status,(value,f(value,today),status)
assert f(date(2026,3,28),date(2026,2,28))[0]=='medium'
print('Python/XML parse and 11 calendar-boundary/invalid-date checks passed')

# Payload must never export database keys, lot numbers or unrelated fields.
cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='FarolinExpiryDashboard')
method=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='_ai_payload')
ns={};exec(compile(ast.Module(body=[method],type_ignores=[]),'<payload>','exec'),ns)
class Source:
 def _get_report(self,filters,limit=None):
  assert filters=={'selected':{'status':['urgent']}}
  row=dict(code='SKU',name='Product',location_label='Stock',available=3,on_hand=4,reserved=1,unit='Units',expiry='2026-11-01',days=4,status='urgent',scrap=False,lot='PRIVATE_LOT',key='INTERNAL',product='INTERNAL_PRODUCT')
  return dict(as_of='2026-10-28',timezone='UTC',total=201,products=2,buckets=[],quantities=[],notes=[],rows=[row]*200)
payload=ns['_ai_payload'](Source(),{'selected':{'status':['urgent']}})
import json
encoded=json.dumps(payload)
assert 'PRIVATE_LOT' not in encoded and 'INTERNAL' not in encoded
assert len(payload['priority_rows'])==100 and payload['sampled'] is True and payload['matched_rows']==201
print('AI payload: approved fields only, full totals and bounded sample verified')
