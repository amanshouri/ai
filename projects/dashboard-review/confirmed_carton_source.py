from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from decimal import Decimal
import hashlib
import json

source = Path('outputs/01a17bf4-8102-7790-be22-3c221d50eb41/Farolin_Carton_Quantities_To_Confirm.xlsx')
ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with ZipFile(source) as archive:
    shared = [''.join(node.itertext()) for node in ET.fromstring(archive.read('xl/sharedStrings.xml')).findall('m:si', ns)] if 'xl/sharedStrings.xml' in archive.namelist() else []
    sheet = ET.fromstring(archive.read('xl/worksheets/sheet1.xml'))
    records = []
    for row in sheet.findall('m:sheetData/m:row', ns):
        values = {}
        for cell in row.findall('m:c', ns):
            value = cell.find('m:v', ns)
            value = value.text if value is not None else None
            if cell.get('t') == 's':
                value = shared[int(value)]
            elif cell.get('t') == 'inlineStr':
                value = ''.join(cell.find('m:is', ns).itertext())
            values[''.join(filter(str.isalpha, cell.get('r')))] = value
        if int(row.get('r')) < 7 or not values.get('A'):
            continue
        qty = Decimal(values['E'])
        assert qty > 0 and qty == qty.to_integral_value()
        assert values['C'] in ('Box', 'Units', 'Pack')
        records.append({'code': str(values['A']), 'base_unit': values['C'], 'quantity': int(qty)})
assert len(records) == len({r['code'] for r in records}) == 8
assert {r['code'] for r in records} == {'999987','999988','999989','999990','999991','999992','999993','999979'}
result = {'source': str(source.resolve()), 'sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'records': records}
output = Path('dashboard-review/carton-confirmed-import-20261126')
output.mkdir(exist_ok=True)
(output / 'confirmed-input.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False))
