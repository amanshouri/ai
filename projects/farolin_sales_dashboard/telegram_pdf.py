"""Offline PDF rendering of the existing IRANSans management report layout."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def render_report_pdf(pages):
    """Keep tables and RTL fonts; paginate on A4 without remote resources."""
    executable = shutil.which('wkhtmltopdf')
    if not executable or not isinstance(pages, list) or not 1 <= len(pages) <= 30:
        raise RuntimeError('Server PDF renderer is unavailable; nothing sent.')
    sections = []
    for page in pages:
        if not isinstance(page, str) or '<body>' not in page or '</body>' not in page:
            raise RuntimeError('Invalid management PDF page; nothing sent.')
        body = page.split('<body>', 1)[1].split('</body>', 1)[0]
        sections.append(re.sub(r' · صفحه \d+ از \d+', '', body))
    head = pages[0].split('<body>', 1)[0]
    print_style = '''<style>
      body{background:white}.page{width:100%;padding:0;background:white}
      .header{padding:18px 20px}.header h1{font-size:23px;margin-bottom:10px}
      .header p{font-size:13px;margin:5px 0}.brand{font-size:29px}
      h2{font-size:17px;margin:16px 0 10px}.data{margin-bottom:14px}
      .data th{font-size:12px;padding:9px 6px;line-height:1.6}
      .data td{font-size:13px;padding:9px 6px;line-height:1.6}
      .kpis{margin:14px 0;border-spacing:6px}.kpis td{padding:12px 7px}
      .kpis small{font-size:12px;margin-bottom:8px}.kpis strong{font-size:22px}
      .note{padding:12px;font-size:12px;line-height:1.8}
      .action{padding:12px;font-size:14px;line-height:1.9;margin:12px 0}
      .callout{padding:14px}.callout b{font-size:23px}.callout p{font-size:13px}
      .footer{font-size:11px;margin-top:18px;padding-top:12px}
      .page+.page{page-break-before:always}.header{page-break-inside:avoid}
      thead{display:table-header-group}tr,.action,.note,.callout{page-break-inside:avoid}
      h2{page-break-after:avoid}.footer{page-break-inside:avoid}
    </style>'''
    document = head + print_style + '<body>' + ''.join(sections) + '</body></html>'
    with tempfile.TemporaryDirectory(prefix='farolin-pdf-') as directory:
        source, target = Path(directory) / 'report.html', Path(directory) / 'report.pdf'
        source.write_text(document, encoding='utf-8')
        result = subprocess.run([
            executable, '--quiet', '--disable-javascript', '--disable-local-file-access',
            '--encoding', 'UTF-8', '--page-size', 'A4', '--orientation', 'Portrait',
            '--margin-top', '10', '--margin-bottom', '12', '--margin-left', '10',
            '--margin-right', '10', '--footer-center', '[page] / [topage]',
            '--footer-font-size', '8', str(source), str(target),
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90, check=False)
        if result.returncode or not target.exists():
            raise RuntimeError('Server PDF rendering failed; nothing sent.')
        data = target.read_bytes()
    if not data.startswith(b'%PDF-') or not 1000 < len(data) < 9_500_000:
        raise RuntimeError('Invalid management PDF output; nothing sent.')
    return data
