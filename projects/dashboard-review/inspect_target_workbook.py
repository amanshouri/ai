"""Read the supplied XLSX without changing it; retain cached values/formulas."""
import hashlib
import json
import posixpath
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

source = Path(r'C:/Users/manshouri.a/Downloads/Telegram Desktop/Target sales 112026.xlsx')
ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
rows_by_sheet = []
with ZipFile(source) as archive:
    strings = []
    if 'xl/sharedStrings.xml' in archive.namelist():
        strings = [''.join(node.itertext()) for node in ET.fromstring(
            archive.read('xl/sharedStrings.xml')).findall('m:si', ns)]
    workbook = ET.fromstring(archive.read('xl/workbook.xml'))
    rels = {r.attrib['Id']: r.attrib['Target'] for r in ET.fromstring(
        archive.read('xl/_rels/workbook.xml.rels'))}
    for sheet in workbook.findall('m:sheets/m:sheet', ns):
        rel = sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']
        target = rels[rel]
        path = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('xl', target))
        root = ET.fromstring(archive.read(path))
        rows = []
        for row in root.findall('m:sheetData/m:row', ns):
            cells = []
            for cell in row.findall('m:c', ns):
                value = cell.find('m:v', ns)
                raw = value.text if value is not None else None
                kind = cell.attrib.get('t', 'n')
                if kind == 's' and raw is not None:
                    raw = strings[int(raw)]
                elif kind == 'inlineStr':
                    raw = ''.join(t.text or '' for t in cell.findall('.//m:t', ns))
                elif kind == 'n' and raw is not None:
                    raw = float(raw) if any(c in raw.lower() for c in '.e') else int(raw)
                formula = cell.find('m:f', ns)
                if raw is not None or formula is not None:
                    cells.append({'cell': cell.attrib['r'], 'value': raw,
                                  **({'formula': formula.text} if formula is not None else {})})
            if cells:
                rows.append(cells)
        dimension = root.find('m:dimension', ns)
        rows_by_sheet.append({'name': sheet.attrib['name'],
                              'range': dimension.attrib.get('ref') if dimension is not None else None,
                              'merges': [m.attrib['ref'] for m in root.findall('m:mergeCells/m:mergeCell', ns)],
                              'rows': rows})
result = {'source': str(source), 'sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
          'sheets': rows_by_sheet}
output = Path(__file__).with_name('target-import-20261125')
output.mkdir(exist_ok=True)
(output / 'source-workbook.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
