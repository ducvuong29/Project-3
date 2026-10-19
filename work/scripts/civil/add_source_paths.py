import os, re, json, math, unicodedata
from copy import copy as ccopy
import openpyxl
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.cell_range import MultiCellRange
from openpyxl.utils import get_column_letter, column_index_from_string

ROOT = os.getcwd()
XLSX = os.path.join(ROOT, 'work/reports/civil_review.xlsx')
BACKUP = os.path.join(ROOT, '_to_delete/review_old/civil_review_before_paths.xlsx')
PDF_DIR = os.path.join(ROOT, 'work/raw/pdfs')
ALQAC_DIR = os.path.join(ROOT, 'work/raw/alqac')
CIVIL_DIR = os.path.join(ROOT, 'work/questions/civil')
WIN_ROOT = 'legal-rag-dataset\\work\\raw\\'
REL_PDF = '..\\raw\\pdfs\\'
CITE_RE = re.compile(r'^(.+?) – (\S+\.pdf) (trang .+)$')

missing_pdf, unparsed, prov_missing, prov_notfound, spot = [], [], [], [], []
Q_CACHE = {}

def nfc(s):
    return unicodedata.normalize('NFC', s or '')

def wrap_align(al):
    return Alignment(horizontal=al.horizontal, vertical=al.vertical or 'top', wrap_text=True, indent=al.indent)

def est_lines(text, width=60):
    return sum(max(1, math.ceil(len(l) / (width * 1.1))) for l in str(text).split('\n'))

def bump_height(ws, r, texts):
    n = max(est_lines(t) for t in texts)
    if n > 1:
        cur = ws.row_dimensions[r].height or 15
        ws.row_dimensions[r].height = max(15 * n, cur)

def fmt_cites(text):
    lines = [l.strip() for l in str(text).split('\n') if l.strip()]
    if not any(CITE_RE.match(l) for l in lines):
        return None
    out, first = [], None
    for l in lines:
        m = CITE_RE.match(l)
        if not m:
            unparsed.append(l)
            out.append(l)
            continue
        label, fname, trang = m.groups()
        if not os.path.isfile(os.path.join(PDF_DIR, fname)):
            missing_pdf.append(fname)
        if first is None:
            first = fname
        out.append(f'{label} – {trang}')
        out.append(f'   File: {WIN_ROOT}pdfs\\{fname}')
    return '\n'.join(out), first

def set_cite(cell):
    res = fmt_cites(cell.value) if cell.value else None
    if not res:
        return None
    text, first = res
    cell.value = text
    cell.hyperlink = REL_PDF + first
    f = cell.font
    cell.font = Font(name=f.name, size=f.size, bold=f.bold, italic=f.italic, color='FF0563C1', underline='single')
    cell.alignment = wrap_align(cell.alignment)
    return text

def load_idx(path):
    if path not in Q_CACHE:
        with open(path, encoding='utf-8') as fh:
            d = json.load(fh)
        items = d if isinstance(d, list) else list(d.values())
        idx = {}
        for it in items:
            if isinstance(it, dict):
                k = it.get('question_id', it.get('id'))
                if k is not None:
                    idx[str(k).strip()] = it
        Q_CACHE[path] = idx
    return Q_CACHE[path]

def prov_text(row, notes, civil_q):
    body = notes.split(':', 1)[1] if notes.lower().startswith('provenance:') else notes
    out = []
    for item in [s.strip() for s in body.split(';') if s.strip()]:
        left, _, qid = item.partition('#')
        qid = qid.strip()
        rel = left.strip() + '.json'
        fpath = os.path.join(ALQAC_DIR, rel)
        if not qid or not os.path.isfile(fpath):
            prov_missing.append((row, item))
            out.append(f'{item} (không tìm thấy file)')
            continue
        wp = rel.replace('/', '\\')
        it = load_idx(fpath).get(qid)
        if it is None:
            prov_notfound.append((row, item))
            out.append(f'{WIN_ROOT}alqac\\{wp} – mã câu: {qid} (không tìm thấy mã câu)')
            continue
        out.append(f'{WIN_ROOT}alqac\\{wp} – mã câu: {qid}')
        raw = it.get('text') or it.get('question') or ''
        spot.append((row, item, nfc(civil_q)[:40] == nfc(raw)[:40], nfc(raw)[:40]))
    return '\n'.join(out)

def shift_ref(ref, idx):
    def sh(col):
        c = column_index_from_string(col)
        return get_column_letter(c + 1 if c >= idx else c)
    return re.sub(r'([A-Z]+)(\d+)', lambda m: sh(m.group(1)) + m.group(2), ref)

def insert_col(ws, idx):
    widths = {}
    for k, d in list(ws.column_dimensions.items()):
        if d.width is not None:
            widths[column_index_from_string(k)] = d.width
    ws.insert_cols(idx)
    for k in list(ws.column_dimensions.keys()):
        del ws.column_dimensions[k]
    for n, w in widths.items():
        ws.column_dimensions[get_column_letter(n + 1 if n >= idx else n)].width = w
    if ws.auto_filter.ref:
        ws.auto_filter.ref = shift_ref(ws.auto_filter.ref, idx)
    for dv in ws.data_validations.dataValidation:
        dv.sqref = MultiCellRange(shift_ref(str(dv.sqref), idx))
    for row in ws.iter_rows():
        for c in row:
            if c.hyperlink is not None:
                c.hyperlink = ccopy(c.hyperlink)

def find_col(ws, name):
    for c in ws[1]:
        if c.value == name:
            return c.column
    raise SystemExit(f'header not found: {name}')

# ---- backup (only if missing)
if not os.path.exists(BACKUP):
    import shutil
    os.makedirs(os.path.dirname(BACKUP), exist_ok=True)
    shutil.copy2(XLSX, BACKUP)

wb = openpyxl.load_workbook(XLSX)

# ---- civil question lookup for provenance
civil = {}
for f in ['civil_dev.json', 'civil_test.json', 'civil_smoke.json']:
    for x in json.load(open(os.path.join(CIVIL_DIR, f), encoding='utf-8')):
        civil.setdefault(x['id'], x)

# ---- Sheet 1: Căn cứ
ws1 = wb['1_Cau_tu_soan']
c1 = find_col(ws1, 'Căn cứ')
n1 = 0
for r in range(2, ws1.max_row + 1):
    t = set_cite(ws1.cell(r, c1))
    if t:
        n1 += 1
        bump_height(ws1, r, [t])
ws1.column_dimensions[get_column_letter(c1)].width = 60

# ---- Sheet 2: Căn cứ, then insert Nguồn column after Mã câu
ws2 = wb['2_Mau_ALQAC']
c2 = find_col(ws2, 'Căn cứ (điều, trang PDF)')
cm = find_col(ws2, 'Mã câu')
for r in range(2, ws2.max_row + 1):
    set_cite(ws2.cell(r, c2))
insert_col(ws2, cm + 1)
hdr_src = ws2.cell(1, cm)
h = ws2.cell(1, cm + 1)
h.value = 'Nguồn ALQAC gốc'
h._style = ccopy(hdr_src._style)
for r in range(2, ws2.max_row + 1):
    qid = ws2.cell(r, cm).value
    cq = civil.get(qid)
    cell = ws2.cell(r, cm + 1)
    cell._style = ccopy(ws2.cell(r, cm)._style)
    if cq is None:
        cell.value = '(không tìm thấy câu trong civil_*.json)'
        prov_notfound.append((r, qid))
        continue
    cell.value = prov_text(r, cq.get('notes') or '', cq.get('question') or '')
    cell.alignment = wrap_align(cell.alignment)
    src_cite = ws2.cell(r, c2 + 1)
    bump_height(ws2, r, [cell.value, src_cite.value or ''])
ws2.column_dimensions[get_column_letter(cm + 1)].width = 60
ws2.column_dimensions[get_column_letter(c2 + 1)].width = 60

# ---- Sheet 3: insert File PDF after Văn bản
ws3 = wb['3_Doi_chieu_PDF']
cv = find_col(ws3, 'Văn bản')
insert_col(ws3, cv + 1)
h = ws3.cell(1, cv + 1)
h.value = 'File PDF'
h._style = ccopy(ws3.cell(1, cv)._style)
for r in range(2, ws3.max_row + 1):
    fname = ws3.cell(r, cv).value
    cell = ws3.cell(r, cv + 1)
    cell._style = ccopy(ws3.cell(r, cv)._style)
    if not fname:
        continue
    if not os.path.isfile(os.path.join(PDF_DIR, fname)):
        missing_pdf.append(fname)
    cell.value = WIN_ROOT + 'pdfs\\' + fname
    cell.hyperlink = REL_PDF + fname
    f = cell.font
    cell.font = Font(name=f.name, size=f.size, bold=f.bold, italic=f.italic, color='FF0563C1', underline='single')
    cell.alignment = wrap_align(cell.alignment)
ws3.column_dimensions[get_column_letter(cv + 1)].width = 60

# ---- Huong_dan: append one line
ws0 = wb['Huong_dan']
r0 = ws0.max_row + 1
ws0.cell(r0, 1).value = 'Cột Căn cứ ghi đường dẫn đầy đủ trong thư mục legal-rag-dataset; bấm vào ô để mở file PDF (cần giữ nguyên cấu trúc thư mục).'
ws0.cell(r0, 1)._style = ccopy(ws0.cell(r0 - 1, 1)._style)

wb.save(XLSX)
print('saved; sheet1 cite cells rewritten:', n1)

# ================= SELF-CHECK =================
base = openpyxl.load_workbook(BACKUP)
new = openpyxl.load_workbook(XLSX)
print('ROWS', {ws.title: ws.max_row - 1 for ws in new})
for ws in new:
    print('DV', ws.title, [(str(d.sqref), d.formula1) for d in ws.data_validations.dataValidation], 'AF', ws.auto_filter.ref)
# user entries preserved
for name in ['1_Cau_tu_soan', '2_Mau_ALQAC', '3_Doi_chieu_PDF']:
    b, n = base[name], new[name]
    for col in ['Kết luận', 'Ghi chú của bạn']:
        cb, cn = find_col(b, col), find_col(n, col)
        vb = [b.cell(r, cb).value for r in range(2, b.max_row + 1)]
        vn = [n.cell(r, cn).value for r in range(2, n.max_row + 1)]
        print('KEEP', name, col, 'same' if vb == vn else 'DIFF', sum(1 for v in vn if v))
# hyperlinks resolve
bad = []
tot = 0
for ws in new:
    for row in ws.iter_rows():
        for c in row:
            if c.hyperlink is not None and c.hyperlink.target:
                tot += 1
                tgt = os.path.normpath(os.path.join(ROOT, 'work/reports', c.hyperlink.target.replace('\\', '/')))
                if not os.path.isfile(tgt):
                    bad.append((ws.title, c.coordinate, c.hyperlink.target))
print('HYPERLINKS total', tot, 'unresolved', len(bad), bad[:5])

for row, item, ok, pre in spot:
    if row in (2, 12, 21):
        print('SPOT row', row, item, 'MATCH' if ok else 'MISMATCH', pre)
print('PROV items checked', len(spot), 'matched', sum(1 for s in spot if s[2]), 'mismatch', [s[:2] for s in spot if not s[2]][:10])
print('MISSING PDF', sorted(set(missing_pdf)))
print('UNPARSED', unparsed[:5])
print('PROV MISSING FILE', prov_missing)
print('PROV NOT FOUND ID', prov_notfound)
