"""Deterministic, offline RTL images from the same server management payload."""
from html import escape
from base64 import b64encode
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import tempfile


@lru_cache(maxsize=1)
def report_font_css():
    """Embed the bundled font: no network or local-file access during rendering."""
    data = Path(__file__).with_name('IRANSans.ttf').read_bytes()
    if not data.startswith(b'\x00\x01\x00\x00'):
        raise RuntimeError('The bundled report font is invalid; nothing sent.')
    encoded = b64encode(data).decode('ascii')
    return ('@font-face{font-family:FarolinIRANSans;src:url(data:font/ttf;base64,' + encoded +
            ') format("truetype");font-weight:normal;font-style:normal;}')


def report_image_pages(payload, actions='', company='Farolin'):
    def esc(value):
        return escape(str(value), quote=True)

    def number(value):
        return '—' if value is None else f'{value:,.2f}'

    def percent(value, signed=False):
        return '—' if value is None else (f'{value:+,.2f}%' if signed else f'{value:,.2f}%')

    def cell(value, numeric=False):
        return '<td' + (' class="num" dir="ltr"' if numeric else '') + '>' + esc(value) + '</td>'

    def table(headers, rows):
        return '<table class="data"><thead><tr>' + ''.join('<th>' + esc(h) + '</th>' for h in headers) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(cell(v, i > 0) for i, v in enumerate(row)) + '</tr>' for row in rows) + '</tbody></table>'

    def comparison_table(rows):
        return table(['نام ثبت‌شده', 'جاری · AED', 'قبلی · AED', 'تغییر · AED', 'تغییر ٪'], [
            [r['label'], number(r['current_net_aed']), number(r['previous_net_aed']), number(r['change_aed']),
             percent(r['change_pct'], signed=True) if r['change_pct'] is not None else ('مبنای صفر' if r['comparison_status'] == 'previous_zero' else 'مبنای منفی')]
            for r in rows])

    def chunks(rows, size=10):
        return [rows[i:i + size] for i in range(0, len(rows), size)] or [[]]

    current, previous = payload['current_period'], payload['previous_period']
    total = payload['total_comparison']
    backlog = payload['undelivered_orders']
    content = []
    for index, groups in enumerate(chunks(payload['monthly_targets']['groups'])):
        kpis = '<table class="kpis"><tr>' + ''.join(
            '<td><small>' + esc(label) + '</small><strong dir="ltr">' + esc(value) + '</strong></td>'
            for label, value in [('فروش خالص · AED', number(total['current_net_aed'])),
                                 ('تغییر نسبت به دوره مشابه', percent(total['change_pct'], signed=True)),
                                 ('تحویل‌نشده · AED', number(backlog.get('net_aed')) if backlog['status'] == 'available' else 'در دسترس نیست')]) + '</tr></table>'
        quantities = table(['گروه محصول', 'واحد مبنا', 'مقدار فروش', 'تارگت ماهانه', 'تحقق ٪'], [
            [r['product_group'], r.get('quantity_label', 'کارتن'), number(r['actual_cartons']), number(r['target_cartons']), percent(r['carton_attainment_pct'])]
            for r in groups])
        amounts = table(['گروه محصول', 'فروش · AED', 'هدف مبلغ · AED', 'نوع هدف', 'تحقق ٪'], [
            [r['product_group'], number(r['actual_net_aed']), number(r['target_net_aed']),
             'برآوردی' if r.get('amount_target_status') == 'estimated' else ('مصوب' if r['target_net_aed'] is not None else 'ناموجود'), percent(r['amount_attainment_pct'])]
            for r in groups])
        estimates = sorted({(r['amount_estimation']['from'], r['amount_estimation']['to']) for r in groups
                            if r.get('amount_target_status') == 'estimated'})
        notes = 'مقدار: ضریب کارتنِ ثبت‌شده؛ فیلد خالی: واحد پایه کالا. مقدار ترکیبی، کارتن فیزیکی نیست. '
        notes += 'هدف مبلغ برآوردی، هدف مصوب نیست؛ میانگین وزنی فروش خالص هر واحد مبنا در ' + '، '.join('\u202a' + a + '\u202c تا \u202a' + b + '\u202c' for a, b in estimates) + '.' if estimates else ''
        if any(r.get('amount_estimation', {}).get('reason') == 'no_positive_history' for r in groups):
            notes += ' خط تیره در هدف مبلغ: سابقه خالص مثبت کافی برای برآورد وجود ندارد.'
        content.append(('فروش و تحقق تارگت' + (f' · {index + 1}' if index else ''), kpis + '<h2>عملکرد تعدادی</h2>' + quantities + '<h2>عملکرد مبلغ</h2>' + amounts + '<p class="note">' + esc(notes) + '</p>'))
    for index, rows in enumerate(chunks(payload['comparisons']['city'], 20)):
        content.append(('عملکرد شهرها · ' + str(index + 1), '<h2>مقایسه ماه تا تاریخ مرجع</h2>' + comparison_table(rows) + '<p class="note">نام‌های متفاوت یک شهر جداگانه نمایش داده می‌شوند. شهر نامشخص از جمع حذف نشده است. مبنای صفر یا منفی درصد رشد معتبر ندارد.</p>'))
    for index, rows in enumerate(chunks(payload['comparisons']['salesperson'])):
        content.append(('عملکرد کارشناسان · ' + str(index + 1), comparison_table(rows) + '<h2>سفارش‌های تحویل‌نشده</h2><div class="callout"><b dir="ltr">' + esc(number(backlog.get('net_aed')) if backlog['status'] == 'available' else 'در دسترس نیست') + ' AED</b><p>ارزش خالص بخش تحویل‌نشده سفارش‌های قطعی؛ وضعیت زمان تهیه گزارش.</p></div>'))
    # Actions are bounded by the existing AI validator; wrap rather than shrink text.
    if actions:
        title, body = content[-1]
        content[-1] = (title, body + '<h2>اقدامات پیشنهادی</h2>' + ''.join('<p class="action">' + esc(line) + '</p>' for line in actions.splitlines() if line.strip()) + '<p class="note">پیشنهادها خودکار اجرا نمی‌شوند.</p>')
    style = report_font_css() + '''body{margin:0;background:#edf1f5;color:#17283b;font-family:FarolinIRANSans,"DejaVu Sans",Tahoma,sans-serif;font-size:21px;direction:rtl}*{box-sizing:border-box}.page{width:1100px;padding:38px;background:#f8fafc}.header{background:#192c41;color:white;padding:28px 30px;border-top:8px solid #80334b;border-radius:16px}.brand{font:italic bold 38px Georgia;float:left;color:#ead7c0}.header h1{font-size:29px;margin:0 0 15px}.header p{font-size:17px;margin:8px 0;color:#d6e1ed}.period{direction:ltr;text-align:right}h2{font-size:24px;margin:28px 0 16px;color:#79324b}.data{width:100%;table-layout:fixed;border-collapse:collapse;background:white;margin-bottom:22px}.data th{background:#263e57;color:white;font-size:17px;padding:17px 9px;line-height:1.8}.data td{font-size:18px;padding:18px 9px;border-bottom:1px solid #d9e1e8;line-height:1.9;word-wrap:break-word;text-align:center}.data td:first-child{font-weight:bold;width:26%;direction:ltr}.data th:first-child{width:26%}.data tr:nth-child(even){background:#edf2f7}.num{font-variant-numeric:tabular-nums}.kpis{width:100%;table-layout:fixed;margin:24px 0;border-spacing:10px}.kpis td{background:#e7edf3;padding:20px 12px;text-align:center;border-radius:12px}.kpis small{display:block;font-size:17px;margin-bottom:12px}.kpis strong{display:block;font-size:28px;color:#79324b}.note{background:#eee7dc;color:#514635;padding:20px;font-size:17px;line-height:2.1;border-radius:10px}.callout{background:#e7edf3;padding:24px;border-radius:12px}.callout b{font-size:32px;display:block}.callout p{font-size:18px;line-height:2}.action{background:white;border-right:5px solid #80334b;padding:22px;line-height:2.3;font-size:23px;margin:20px 0}.footer{font-size:16px;color:#5e7186;line-height:2;border-top:1px solid #d4dde6;margin-top:28px;padding-top:18px}'''
    pages = []
    for index, (title, body) in enumerate(content, 1):
        pages.append('<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><style>' + style + '</style><body><div class="page"><div class="header"><span class="brand">Farolin</span><h1>گزارش مدیریتی فروش</h1><p>' + esc(company) + '</p><p>' + esc(title) + '</p><p class="period">' + esc(current['from'] + ' → ' + current['to']) + '</p><p>دوره مشابه ماه قبل</p><p class="period">' + esc(previous['from'] + ' → ' + previous['to']) + '</p></div>' + body + '<div class="footer">فاکتور قطعی منهای برگشتی · خالص پس از تخفیف و پیش از مالیات · AED<br>منبع: داشبورد فروش فارولین · صفحه ' + str(index) + ' از ' + str(len(content)) + '</div></div></body></html>')
    if len(pages) > 30:
        raise RuntimeError('Report exceeds the image delivery page limit; nothing sent.')
    return pages


def render_report_images(pages):
    """Render local HTML only; never enable scripting, local files or remote assets."""
    from PIL import Image
    executable = shutil.which('wkhtmltoimage')
    if not executable or not 1 <= len(pages) <= 30:
        raise RuntimeError('Server report image renderer is unavailable; nothing sent.')
    images = []
    with tempfile.TemporaryDirectory(prefix='farolin-report-') as directory:
        for index, html in enumerate(pages):
            source, target = Path(directory) / f'{index}.html', Path(directory) / f'{index}.png'
            source.write_text(html, encoding='utf-8')
            result = subprocess.run([executable, '--quiet', '--disable-javascript', '--disable-local-file-access',
                                     '--width', '1100', '--format', 'png', str(source), str(target)],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45, check=False)
            if result.returncode or not target.exists():
                raise RuntimeError('Server report image rendering failed; nothing sent.')
            with Image.open(target) as image:
                if image.width != 1100 or not 200 <= image.height <= 8000 or image.width + image.height > 10000:
                    raise RuntimeError('Report image dimensions exceed the delivery limit; nothing sent.')
                output = BytesIO()
                image.convert('RGB').save(output, format='PNG', optimize=True)
            data = output.getvalue()
            if len(data) > 9_500_000:
                raise RuntimeError('Report image exceeds delivery size limit; nothing sent.')
            images.append(data)
    return images
