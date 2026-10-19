import os, re, json, shutil, math, unicodedata
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
try:
    import pymupdf as fitz
except ImportError:
    import fitz

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
QDIR = os.path.join(BASE, 'questions')
PDFDIR = os.path.join(BASE, 'raw', 'pdfs')
IDXDIR = os.path.join(BASE, 'data', 'article_index')
REP = os.path.join(BASE, 'reports')
TARGET = os.path.join(REP, 'civil_review.xlsx')
BACKUP = os.path.join(REP, 'civil_review.backup_v1.xlsx')
V2 = os.path.join(REP, 'civil_review_v2.xlsx')

SCANNED = ('guid_53-2022', 'guid_105-2021', 'guid_75-2022', 'guid_326-2016', 'dist_74-2024', 'dist_28-2026')
HN_URL = 'https://vanban.chinhphu.vn/default.aspx?pageid=27160&docid=9621'
BLDS_URL = 'https://vbpl.vn/van-ban/chi-tiet/bo-luat-dan-su-so-33-2005-qh11--18128'
HDR_FILL = PatternFill('solid', fgColor='D9E1F2')
ALT_FILL = PatternFill('solid', fgColor='F3F6FA')
MAXC = 1500

def nfc(s):
    return unicodedata.normalize('NFC', s or '')

_docs = {}
def get_doc(fname):
    path = os.path.join(PDFDIR, fname)
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    if fname not in _docs:
        _docs[fname] = fitz.open(path)
    return _docs[fname]

_idx = {}
def get_idx(fname):
    key = fname[:-4] if fname.endswith('.pdf') else fname
    if key not in _idx:
        p = os.path.join(IDXDIR, key + '.json')
        _idx[key] = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None
    return _idx[key]

def idx_article(fname, aid):
    ix = get_idx(fname)
    if not ix:
        return None
    for a in ix.get('articles', []):
        if str(a.get('article_id')) == str(aid):
            return a
    return None

def page_text(fname, s, e):
    doc = get_doc(fname)
    parts = []
    for p in range(int(s), int(e) + 1):
        if 1 <= p <= len(doc):
            parts.append(doc[p - 1].get_text())
    return nfc('\n'.join(parts))

def clean(t):
    lines = []
    for ln in t.split('\n'):
        if re.fullmatch(r'\s*\d+\s*', ln) or 'CÔNG BÁO' in ln:
            continue
        lines.append(ln.rstrip())
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip()

HEAD_RE = re.compile(r'\n\s*Điều\s+\d+[a-z]?\s*\.')

def cut_article(text, aid):
    pat = r'Điều\s+%s\s*\.' % re.escape(str(aid))
    m = re.search(r'(?m)^\s*' + pat, text) or re.search(pat, text)
    if not m:
        return None
    n = HEAD_RE.search(text, m.end())
    end = n.start() if n else len(text)
    return text[m.start():end].strip()

def evidence_text(fname, aid, s, e):
    """Return (text<=1500 chars, method)."""
    numeric = str(aid).isdigit()
    if s is None or e is None:
        a = idx_article(fname, aid) if numeric else None
        if not a:
            return '', 'no-pages'
        s, e = a['start_page'], a['end_page']
    raw = clean(page_text(fname, s, e))
    if not raw:
        return '', 'empty'
    if numeric:
        c = cut_article(raw, aid)
        if c is None:
            a = idx_article(fname, aid)
            if a and (a['start_page'], a['end_page']) != (s, e):
                c = cut_article(clean(page_text(fname, a['start_page'], a['end_page'])), aid)
        if c:
            return c[:MAXC], 'article'
        return raw[:MAXC], 'pages-fallback'
    return raw[:MAXC], 'pages'

def label_of(aid):
    return 'Điều %s' % aid if str(aid).isdigit() else str(aid)

def basis_line(ev):
    s, e = ev.get('start_page'), ev.get('end_page')
    pg = 'trang %s–%s' % (s, e) if s and e else 'trang chưa xác định'
    return '%s %s – %s %s' % (ev.get('law_id', ''), label_of(ev.get('article_id')), ev['file'], pg)

def load_records():
    pdf = json.load(open(os.path.join(QDIR, 'pdf_set.json'), encoding='utf-8'))
    sw = [r for r in pdf if r.get('source') == 'self_written']
    probe_ids = {r['id'] for r in json.load(open(os.path.join(QDIR, 'civil', 'probe_table.json'), encoding='utf-8'))}
    oh = json.load(open(os.path.join(QDIR, 'on_hold.json'), encoding='utf-8'))
    rows = []
    for r in sw:
        tap = 'probe' if r['id'] in probe_ids else (r.get('split') or '')
        rows.append((r, tap))
    for r in oh:
        if r.get('source') == 'self_written':
            rows.append((r, 'tạm hoãn'))
    ids = [r['id'] for r, _ in rows]
    assert len(ids) == len(set(ids)), 'duplicate ids'
    return rows

def fit_heights(ws, widths):
    for r in range(2, ws.max_row + 1):
        lines = 1
        for i, w in enumerate(widths, start=1):
            v = ws.cell(r, i).value
            if v is None or v == '':
                continue
            n = sum(max(1, math.ceil(len(p) / max(1.0, w * 1.15))) for p in str(v).split('\n'))
            lines = max(lines, n)
        ws.row_dimensions[r].height = min(409, 15 * lines + 4)

def style_sheet(ws, widths, dv_col=None, dv_formula=None):
    last_col = get_column_letter(len(widths))
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = HDR_FILL
        c.alignment = Alignment(wrap_text=True, vertical='center')
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical='top')
            if c.row % 2 == 0:
                c.fill = ALT_FILL
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = 'A1:%s%d' % (last_col, ws.max_row)
    fit_heights(ws, widths)
    if dv_col:
        dv = DataValidation(type='list', formula1=dv_formula, allow_blank=True)
        ws.add_data_validation(dv)
        dv.add('%s2:%s%d' % (dv_col, dv_col, ws.max_row))

COLS1 = ['ID', 'Loại', 'Tập', 'Lịch sử hội thoại', 'Câu hỏi', 'Đáp án mẫu', 'Căn cứ',
         'Nội dung trang PDF liên quan', 'Ghi chú người soạn', 'Cần chú ý', 'Kết luận', 'Ghi chú của bạn']
WID1 = [14, 13, 11, 42, 40, 40, 46, 80, 36, 11, 12, 30]

def build_cau_soan(wb):
    ws = wb.create_sheet('Cau_soan_truoc')
    ws.append(COLS1)
    n = 0
    for r, tap in load_records():
        hist = '\n'.join('Hỏi: %s / Đáp: %s' % (h.get('question', ''), h.get('answer', ''))
                         for h in (r.get('history') or []))
        q = r['question']
        if r.get('choices'):
            q += '\nLựa chọn: ' + '; '.join('%s. %s' % (k, v) for k, v in r['choices'].items())
        attn = r.get('question_type') == 'table'
        basis, contents = [], []
        for ev in r.get('evidence', []):
            basis.append(basis_line(ev))
            if ev['file'].startswith(SCANNED):
                attn = True
            txt, how = evidence_text(ev['file'], ev.get('article_id'), ev.get('start_page'), ev.get('end_page'))
            if not txt:
                attn = True
            if txt:
                contents.append('[%s %s]\n%s' % (ev.get('law_id', ''), label_of(ev.get('article_id')), txt))
        ws.append([r['id'], r.get('question_type'), tap, hist, q, r.get('answer'),
                   '\n'.join(basis), '\n\n'.join(contents), r.get('notes') or '',
                   'Có' if attn else None, None, None])
        n += 1
    style_sheet(ws, WID1, dv_col='K', dv_formula='"OK,Sửa,Bỏ"')
    return n

KT_SPECS = [
    ('dist_22-2000-QH10_luat-hon-nhan-gia-dinh-2000.pdf', ['9', '10', '85', '92', '95'], HN_URL),
    ('dist_33-2005-QH11_bo-luat-dan-su-2005.pdf', ['476', '609', '610', '645'], BLDS_URL),
]

def build_kiem_tra(wb):
    ws = wb.create_sheet('Kiem_tra_PDF_moi')
    ws.append(['File', 'Điều', 'Trang', 'Nội dung trích từ PDF', 'Nguồn chính thức để đối chiếu',
               'Kết luận', 'Ghi chú'])
    n = 0
    for fname, ids, url in KT_SPECS:
        for aid in ids:
            a = idx_article(fname, aid)
            if not a:
                ws.append([fname, 'Điều %s' % aid, '', '', url, None,
                           'Không có trong mục lục article_index; không trích được.'])
                n += 1
                continue
            s, e = a['start_page'], a['end_page']
            txt, how = evidence_text(fname, aid, s, e)
            note = 'Tiêu đề theo mục lục: %s (chương %s). Cần đối chiếu với nguồn chính thức.' % (
                a.get('title', ''), a.get('chapter', ''))
            if how != 'article':
                note += ' Không cắt được theo tiêu đề điều; dùng nguyên trang (%s).' % how
            ws.append([fname, 'Điều %s' % aid, '%s–%s' % (s, e), txt, url, None, note])
            n += 1
    style_sheet(ws, [34, 12, 10, 90, 50, 14, 50], dv_col='F', dv_formula='"Khớp,Không khớp"')
    return n

def append_huong_dan(wb, n1, n2):
    hg = wb['Huong_dan']
    start = hg.max_row + 2
    lines = [
        'Cau_soan_truoc: câu tự soạn ở phiên trước (gồm 7 câu bảng biểu), cần duyệt như Cau_moi. '
        'Tập = probe cho 7 câu bảng (sup-001 đến sup-007); tạm hoãn cho 3 câu trong on_hold.json. '
        'Cần chú ý = Có cho câu bảng biểu, câu dẫn tới PDF scan, hoặc câu không trích được văn bản.',
        'Kiem_tra_PDF_moi: so vài điều trong 2 PDF luật cũ với nguồn chính thức (bản 2000 được chuyển từ RTF '
        'chính thức sang PDF; bản BLDS 2005). Cột Kết luận: Khớp hoặc Không khớp; ghi chi tiết ở Ghi chú.',
        'Số dòng Cau_soan_truoc: %d' % n1,
        'Số dòng Kiem_tra_PDF_moi: %d' % n2,
    ]
    for i, text in enumerate(lines):
        hg.cell(start + i, 1, text)
    hg.cell(start - 1, 1, None)
    return start

def selfcheck(out, n1, n2):
    wb = openpyxl.load_workbook(out)
    print('sheets:', wb.sheetnames)
    recs = {}
    for r, _ in load_records():
        recs[r['id']] = r
    ws = wb['Cau_soan_truoc']
    mism, empty = [], 0
    rows = 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0] is None:
            continue
        rows += 1
        r = recs[row[0]]
        q_ok = (row[4] or '').startswith(r['question'])
        a_ok = (row[5] or '') == (r.get('answer') or '')
        if not (q_ok and a_ok):
            mism.append(row[0])
        if not row[7]:
            empty += 1
    print('Cau_soan_truoc rows', rows, 'expected', n1, 'mismatch', mism, 'empty Noi dung', empty)
    ws2 = wb['Kiem_tra_PDF_moi']
    rows2 = sum(1 for row in ws2.iter_rows(min_row=2, values_only=True) if row[0])
    empty2 = sum(1 for row in ws2.iter_rows(min_row=2, values_only=True) if row[0] and not row[3])
    print('Kiem_tra rows', rows2, 'expected', n2, 'empty Noi dung', empty2)
    bk = openpyxl.load_workbook(BACKUP)
    for name in ['Cau_moi', 'ALQAC_mau20', 'Bi_loai', 'Huong_dan']:
        a, b = bk[name], wb[name]
        diff = 0
        for ra, rb in zip(a.iter_rows(values_only=True), b.iter_rows(values_only=True)):
            if tuple(ra) != tuple(rb[:len(ra)]):
                diff += 1
        dv_a = [(str(d.sqref), d.formula1) for d in a.data_validations.dataValidation]
        dv_b = [(str(d.sqref), d.formula1) for d in b.data_validations.dataValidation]
        print(name, 'changed rows', diff, 'dv same', dv_a == dv_b, 'max_row', a.max_row, '->', b.max_row)

if __name__ == '__main__':
    shutil.copy2(TARGET, BACKUP)
    wb = openpyxl.load_workbook(TARGET)
    n1 = build_cau_soan(wb)
    n2 = build_kiem_tra(wb)
    append_huong_dan(wb, n1, n2)
    try:
        wb.save(TARGET)
        out = TARGET
    except PermissionError as e:
        print('save failed, locked:', e)
        wb.save(V2)
        out = V2
    print('saved to', out)
    selfcheck(out, n1, n2)
