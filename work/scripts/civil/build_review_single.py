#!/usr/bin/env python3
"""Build work/reports/civil_review.xlsx (4 sheets) from civil_review_v2.xlsx."""
import os, re, glob, math, shutil
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

ROOT = os.path.join(os.environ['HOME'], 'mnt', 'Downloads', 'legal-rag-dataset')
REP = os.path.join(ROOT, 'work', 'reports')
SCR = os.path.join(ROOT, 'work', 'scripts', 'civil')
OLD_DIR = os.path.join(ROOT, '_to_delete', 'review_old')
V1 = os.path.join(REP, 'civil_review.xlsx')
V2 = os.path.join(REP, 'civil_review_v2.xlsx')
TMP = os.path.join(SCR, 'civil_review_new.xlsx')
FINAL = os.path.join(REP, 'civil_review.xlsx')

def s(v):
    return '' if v is None else str(v).strip()

LOAI = {'everyday': 'Câu hỏi đời thường', 'follow_up': 'Hội thoại nối tiếp',
        'compare': 'So sánh nhiều điều', 'version': 'Phiên bản luật', 'table': 'Bảng biểu'}

TR = {
 'civ-cmp-007': 'Đáp án nêu thời điểm có hiệu lực mặc định nhưng bỏ qua Điều 39.2 (nếu tài sản cần hình thức pháp lý thì hiệu lực tính từ khi đáp ứng hình thức đó) và Điều 39.3 (chia tài sản tại Tòa).',
 'civ-cmp-008': "Diễn đạt chưa chuẩn: 'tài sản thuê đã nhận ký cược' (ký cược do bên thuê đưa cho bên cho thuê).",
 'civ-cmp-014': "Câu hỏi hỏi phải làm theo hình thức nào; đáp án chỉ nêu 'Điều 47' mà không nói rõ (văn bản có công chứng hoặc chứng thực) và không trích Điều 47 làm căn cứ.",
 'civ-ev-002': 'Đáp án dùng giới hạn 20%/năm (khoản 1) nhưng căn cứ chỉ trích khoản 2; căn cứ chưa đủ.',
 'civ-ev-018': "Câu hỏi ngầm hiểu người thừa kế có thể từ chối 'để cho dì tôi'; Điều 620 chỉ quy định việc từ chối, không quy định người nhận, nên ý này chưa có căn cứ.",
 'civ-ev-019': 'Đáp án khẳng định xe máy thuộc về người quản lý di sản mà thiếu điều kiện Điều 623 (nếu không ai quản lý thì thuộc về người chiếm hữu theo Điều 236 hoặc Nhà nước).',
 'civ-ev-024': "Đáp án chưa trả lời phần 'giấy viết tay' (hiệu lực của hình thức) và gộp hai phương án làm một.",
 'civ-ev-026': "'Không phải vợ chồng' là suy luận từ Điều 9; Điều 14.1 nêu trực tiếp.",
 'civ-ev-037': 'Đáp án trả lời "Có" tuyệt đối, bỏ qua Điều 88.2 (người cha có thể không nhận con, cần chứng cứ và quyết định của Tòa).',
 'civ-conv01#2': 'Đáp án dùng giới hạn 20%/năm ở khoản 1 nhưng căn cứ chỉ trích khoản 2.',
 'civ-conv04#1': 'Suy luận quá mức: việc điện thoại giá vài triệu có phải "nhu cầu sinh hoạt hàng ngày phù hợp lứa tuổi" là đánh giá mà văn bản không đưa ra, nhưng đáp án nêu như sự thật.',
 'civ-conv06#2': 'Lượt hỏi này tự đủ nghĩa (không cần lịch sử); đã viết lại để phụ thuộc vào chủ đề ủy quyền ở lượt trước.',
 'civ-conv08#2': 'Đáp án bỏ sót: di chúc miệng chỉ được lập khi tính mạng bị đe dọa và không thể lập di chúc bằng văn bản (Điều 629.1); người làm chứng không được là người thừa kế hay người có quyền lợi liên quan (Điều 632).',
 'civ-conv10#1': 'Câu hỏi hỏi "đòi bồi thường những gì" nhưng căn cứ chỉ có Điều 585 (nguyên tắc chung); các khoản bồi thường khi gây thương tích nằm ở Điều 590 (chưa trích, chưa có trong đáp án).',
 'civ-conv13#3': 'Đáp án bỏ sót ngoại lệ Điều 42 được nhắc tới trong Điều 38.1 (việc chia tài sản vô hiệu nếu gây hại cho gia đình hoặc trốn nghĩa vụ).',
 'civ-un-022': 'Ranh giới: Điều 645 không nêu tỷ lệ phần trăm (khoản 2 chỉ giới hạn khi tài sản không đủ trả nợ); giữ vì không có mức nào trong luật.',
 'civ-un-033': "Điều 590.2 có hệ số 50 lần lương cơ sở nhưng không có số tiền VNĐ; hệ thống có thể trả lời một phần '50 lần' – chấp nhận được.",
 'civ-un-037': "'Giá trị lớn' được dùng ở Điều 59 nhưng không định lượng; chỉ có ngưỡng 10 lần lương cơ sở không liên quan. Người soạn cũng đồng ý giữ.",
}

FLAG_WARN = 'Chưa được AI thứ hai soát'
SCAN = 'Căn cứ nằm trong file scan – cần mở PDF xem'
NO_BASIS = '(Không có căn cứ'
DOUBT = ['suy luận', 'chưa chắc', 'không chắc', 'nghi ngờ', 'bẫy', 'cần kiểm tra']

def issue_of(agent):
    a = s(agent)
    return a.split('–', 1)[1].strip() if '–' in a else ''

def loai_label(loai, phu=None, tap=None):
    if loai == 'unanswerable':
        lab = 'Không có căn cứ (phải từ chối)' + (' – gần đúng' if phu == 'near_miss' else '')
    else:
        lab = LOAI.get(loai, s(loai))
    if tap == 'tạm hoãn':
        lab += ' (tạm hoãn)'
    return lab

def dedupe_lines(text):
    out, seen = [], set()
    for line in s(text).split('\n'):
        l = line.strip()
        if l and l not in seen:
            seen.add(l); out.append(l)
    return '\n'.join(out)

def question(loai, hist, q):
    if loai == 'follow_up' and s(hist):
        lines = ['[Trước đó] ' + l.strip() for l in s(hist).split('\n') if l.strip()]
        return '\n'.join(lines + ['[Câu hỏi] ' + s(q)])
    return s(q)

def answer(ans, kf):
    a, k = s(ans), s(kf)
    if k and k not in a:
        a = (a + '\n(Ý chính: ' + k + ')').strip()
    return a

def quote(loai, phu, trich, gay):
    t, g = s(trich), s(gay)
    if loai == 'version' and g:
        t = (t + '\n[Bản luật khác – để gây nhiễu] ' + g).strip()
    elif phu == 'near_miss' and g:
        t = (t + '\n[Điều liên quan] ' + g).strip()
    return t

# ---------- carry over user columns (Kết luận / Ghi chú của bạn) from v1 and v2
carry = {}
def add_carry(kind, key, kl, gc):
    if not key or not (kl or gc):
        return
    old = carry.get((kind, key), ('', ''))
    carry[(kind, key)] = (kl or old[0], gc or old[1])

for path in (V1, V2):
    if not os.path.exists(path):
        continue
    wbx = openpyxl.load_workbook(path)
    if 'Cau_moi' in wbx.sheetnames:
        for r in wbx['Cau_moi'].iter_rows(min_row=2, values_only=True):
            add_carry('cau', s(r[0]), s(r[15]), s(r[16]))
    if 'Cau_soan_truoc' in wbx.sheetnames:
        for r in wbx['Cau_soan_truoc'].iter_rows(min_row=2, values_only=True):
            add_carry('cau', s(r[0]), s(r[10]), s(r[11]))
    if 'ALQAC_mau20' in wbx.sheetnames:
        for r in wbx['ALQAC_mau20'].iter_rows(min_row=2, values_only=True):
            add_carry('alqac', s(r[0]), s(r[5]), s(r[6]))
    if 'Kiem_tra_PDF_moi' in wbx.sheetnames:
        for r in wbx['Kiem_tra_PDF_moi'].iter_rows(min_row=2, values_only=True):
            add_carry('pdf', f'{s(r[0])}|{s(r[1])}', s(r[5]), '')

# ---------- read v2 source
wb2 = openpyxl.load_workbook(V2)
cau_rows = [r for r in wb2['Cau_moi'].iter_rows(min_row=2, values_only=True) if r[0]]
cst_rows = [r for r in wb2['Cau_soan_truoc'].iter_rows(min_row=2, values_only=True) if r[0]]
alqac_rows = [r for r in wb2['ALQAC_mau20'].iter_rows(min_row=2, values_only=True) if r[0]]
pdf_rows = [r for r in wb2['Kiem_tra_PDF_moi'].iter_rows(min_row=2, values_only=True) if r[0]]
bi_ids = [s(r[0]) for r in wb2['Bi_loai'].iter_rows(min_row=2, values_only=True) if r[0]]

# ---------- sheet 1 rows
entries = []
for r in cau_rows:
    (cid, loai, phu, tap, hist, q, _qrw, ans, kf, basis, trich, gay, gc, agent, ccn, _kl, _gcu) = r[:17]
    cid = s(cid)
    notes = []
    ag = s(agent)
    if ag.startswith('fix'):
        notes.append('Đã sửa: ' + TR.get(cid, issue_of(ag)))
    elif ag.startswith('chưa soát'):
        notes.append(FLAG_WARN)
    elif s(ccn) and ag.startswith('ok') and issue_of(ag):
        notes.append('AI soát (giữ lại): ' + TR.get(cid, issue_of(ag)))
    g = s(gc)
    if s(ccn) and g and any(d in g.lower() for d in DOUBT):
        notes.append('Ghi chú người soạn: ' + g)
    if not s(trich) and s(basis) and not s(basis).startswith(NO_BASIS):
        notes.append(SCAN)
    kl, gcu = carry.get(('cau', cid), ('', ''))
    entries.append({'id': cid, 'lab': loai_label(s(loai), s(phu)), 'note': '\n'.join(notes),
                    'vals': [question(s(loai), hist, q), answer(ans, kf), dedupe_lines(basis),
                             quote(s(loai), s(phu), trich, gay), '\n'.join(notes), kl, gcu]})

for r in cst_rows:
    (cid, loai, tap, hist, q, ans, basis, content, gc, ccn, _kl, _gcu) = r[:12]
    cid = s(cid)
    notes = [FLAG_WARN]
    if not s(content) and s(basis):
        notes.append(SCAN)
    kl, gcu = carry.get(('cau', cid), ('', ''))
    entries.append({'id': cid, 'lab': loai_label(s(loai), None, s(tap)), 'note': '\n'.join(notes),
                    'vals': [question(s(loai), hist, q), s(ans), dedupe_lines(basis),
                             s(content), '\n'.join(notes), kl, gcu]})

ids = [e['id'] for e in entries]
assert len(ids) == len(set(ids)), 'duplicate Mã câu'
entries.sort(key=lambda e: (0 if e['note'] else 1, e['lab'], e['id']))
sheet1_rows = [[i + 1, e['id'], e['lab']] + e['vals'] for i, e in enumerate(entries)]

# ---------- sheet 2 rows
sheet2_rows = []
for i, r in enumerate(alqac_rows, 1):
    cid = s(r[0])
    kl, gcu = carry.get(('alqac', cid), ('', ''))
    sheet2_rows.append([i, cid, s(r[1]), s(r[2]), s(r[3]), s(r[4]), kl, gcu])

# ---------- sheet 3 rows
sheet3_rows = []
for i, r in enumerate(pdf_rows, 1):
    fname, dieu, trang, noi_dung, nguon = s(r[0]), s(r[1]), s(r[2]), s(r[3]), s(r[4])
    kl, gcu = carry.get(('pdf', f'{fname}|{dieu}'), ('', ''))
    sheet3_rows.append([i, fname, dieu, trang, noi_dung, nguon, kl, gcu])

# ---------- styling helpers
HDR_FILL = PatternFill('solid', fgColor='1F4E78')
HDR_FONT = Font(bold=True, color='FFFFFF')
ALT_FILL = PatternFill('solid', fgColor='F2F2F2')
LINK_FONT = Font(color='0563C1', underline='single')

def est_height(row, widths):
    lines = 1
    for v, w in zip(row, widths):
        if v is None or v == '':
            continue
        cpl = max(8, w * 1.15)
        n = sum(max(1, math.ceil(len(p) / cpl)) for p in str(v).split('\n'))
        lines = max(lines, n)
    return min(409, max(18, 15 * lines))

def write_sheet(ws, headers, rows, widths, dv_col=None, dv_list=None, link_col=None):
    for ci, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=ci, value=h)
        c.font = HDR_FONT
        c.fill = HDR_FILL
        c.alignment = Alignment(wrap_text=True, vertical='center', horizontal='center')
    ws.row_dimensions[1].height = 32
    for ci, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(ci)].width = w
    for ri, row in enumerate(rows, 2):
        for ci, v in enumerate(row, 1):
            val = v if v != '' else None
            c = ws.cell(row=ri, column=ci, value=val)
            c.alignment = Alignment(wrap_text=True, vertical='top')
            if ri % 2 == 0:
                c.fill = ALT_FILL
            if link_col and ci == link_col and s(v).startswith('http'):
                c.hyperlink = s(v)
                c.font = LINK_FONT
        ws.row_dimensions[ri].height = est_height(row, widths)
    last = get_column_letter(len(headers))
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = f'A1:{last}{len(rows) + 1}'
    if dv_col and rows:
        dv = DataValidation(type='list', formula1=dv_list, allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f'{dv_col}2:{dv_col}{len(rows) + 1}')

# ---------- build workbook
wb = openpyxl.Workbook()
ws0 = wb.active
ws0.title = 'Huong_dan'
ws1 = wb.create_sheet('1_Cau_tu_soan')
ws2 = wb.create_sheet('2_Mau_ALQAC')
ws3 = wb.create_sheet('3_Doi_chieu_PDF')

write_sheet(ws1,
    ['STT', 'Mã câu', 'Loại', 'Câu hỏi', 'Đáp án mẫu', 'Căn cứ', 'Nguyên văn luật', 'Lưu ý', 'Kết luận', 'Ghi chú của bạn'],
    sheet1_rows, [6, 16, 24, 50, 55, 45, 60, 45, 12, 30],
    dv_col='I', dv_list='"Đúng,Sửa,Bỏ"')
write_sheet(ws2,
    ['STT', 'Mã câu', 'Câu hỏi', 'Đáp án ALQAC', 'Căn cứ (điều, trang PDF)', 'Nguyên văn điều luật', 'Kết luận', 'Ghi chú của bạn'],
    sheet2_rows, [6, 16, 50, 30, 45, 70, 14, 30],
    dv_col='G', dv_list='"Khớp,Không khớp"')
write_sheet(ws3,
    ['STT', 'Văn bản', 'Điều', 'Trang', 'Nội dung trong PDF', 'Link nguồn chính thức', 'Kết luận', 'Ghi chú của bạn'],
    sheet3_rows, [6, 42, 12, 10, 80, 50, 14, 30],
    dv_col='G', dv_list='"Khớp,Không khớp"', link_col=6)

ws0.column_dimensions['A'].width = 120
n_cau, n_alqac, n_pdf = len(sheet1_rows), len(sheet2_rows), len(sheet3_rows)
guide = [
 ('HƯỚNG DẪN RÀ SOÁT BỘ CÂU HỎI DÂN SỰ (BLDS 2015 và Luật HNGĐ 2014)', True),
 ('File này gồm 3 phần cần bạn kiểm tra. Mỗi dòng chọn ở cột Kết luận.', False),
 ('1_Cau_tu_soan: các câu hỏi do AI soạn thêm (không có trong ALQAC). Cần kiểm tra đáp án có đúng theo nguyên văn luật không. Duyệt các dòng có Lưu ý trước.', False),
 ('2_Mau_ALQAC: 20 câu ALQAC chọn ngẫu nhiên. Đáp án ALQAC do chuyên gia soạn nên không cần duyệt hết; chỉ kiểm tra xem việc gắn câu hỏi với điều luật/trang PDF của chúng ta có đúng không.', False),
 ('3_Doi_chieu_PDF: 9 điều luật trong 2 file PDF luật cũ mới tải (bản 2000 được chuyển từ file RTF chính thức sang PDF). So với link nguồn chính thức xem nội dung có khớp không.', False),
 (f'Số dòng: 1_Cau_tu_soan {n_cau} ({len(cau_rows)} câu AI soạn + {len(cst_rows)} câu soạn trước); 2_Mau_ALQAC {n_alqac}; 3_Doi_chieu_PDF {n_pdf}.', False),
 (f'{len(bi_ids)} câu AI soạn đã bị loại khi soát tự động: {", ".join(bi_ids)} (không cần duyệt).', False),
 ('Cột Kết luận: sheet 1 chọn Đúng / Sửa / Bỏ; sheet 2 và 3 chọn Khớp / Không khớp.', False),
]
for i, (text, bold) in enumerate(guide, 1):
    c = ws0.cell(row=i, column=1, value=text)
    c.alignment = Alignment(wrap_text=True, vertical='top')
    c.font = Font(bold=bold, size=13 if bold else 11)
    ws0.row_dimensions[i].height = 22 if bold else max(18, 15 * math.ceil(len(text) / 125))

wb.save(TMP)

# ---------- move old workbooks out (nothing deleted)
os.makedirs(OLD_DIR, exist_ok=True)
for p in glob.glob(os.path.join(REP, 'civil_review*.xlsx')) + glob.glob(os.path.join(REP, '~$*')):
    shutil.move(p, os.path.join(OLD_DIR, os.path.basename(p)))
shutil.move(TMP, FINAL)

# ---------- self-check
chk = openpyxl.load_workbook(FINAL)
print('sheets:', chk.sheetnames)
assert chk.sheetnames == ['Huong_dan', '1_Cau_tu_soan', '2_Mau_ALQAC', '3_Doi_chieu_PDF']
w1, w2, w3 = chk['1_Cau_tu_soan'], chk['2_Mau_ALQAC'], chk['3_Doi_chieu_PDF']
print('rows:', w1.max_row - 1, w2.max_row - 1, w3.max_row - 1)
ids1 = [w1.cell(row=r, column=2).value for r in range(2, w1.max_row + 1)]
print('unique ids:', len(ids1) == len(set(ids1)))
print('dropdowns:', {n: len(chk[n].data_validations.dataValidation) for n in chk.sheetnames})
print('rows with Lưu ý:', sum(1 for r in range(2, w1.max_row + 1) if w1.cell(row=r, column=8).value))
print('hyperlinks sheet3:', sum(1 for r in range(2, w3.max_row + 1) if w3.cell(row=r, column=6).hyperlink))
print('reports dir:', sorted(os.listdir(REP)))
