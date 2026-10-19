import json, csv
OUT='F:/RAG/work/questions/v3_work/final/manifest_patch.json'
rows={r['law_id']:r for r in csv.DictReader(open('F:/RAG/work/corpus/manifest.csv',encoding='utf-8-sig'))}
R3=json.load(open('F:/RAG/work/questions/v3_work/reviews/R3-legal.json',encoding='utf-8'))['doc_decisions']
P={}
def put(k,**kw):
    assert k in rows,k
    P.setdefault(k,{}).update(kw)

# --- R3 doc_decisions (final) ---
put('100/2015/QH13',effective_date='2018-01-01',expiry_date='2017-12-31',replaced_by='01/VBHN-VPQH',
    note_append='[F3] never_in_force_as_enacted: Luật 12/2017/QH14 Đ2.2.x và NQ 41/2017/QH14 lùi hiệu lực sang 2018-01-01; khoảng hiệu lực rỗng (effective_date > expiry_date) có chủ ý, bộ lọc phải chấp nhận. Bản hiện hành: 01/VBHN-VPQH.',
    source_kind='official')
put('60/2014/QH13',expiry_date='2027-02-28',replaced_by='03/2026/QH16',
    note_append='[F3] Luật Hộ tịch 03/2026/QH16 (ban hành 2026-04-23, hiệu lực 2027-03-01) Điều 29 bãi bỏ Luật 60/2014; còn hiệu lực tại 2026-10-18.',
    source_kind='official')
put('03/VBHN-VPQH',effective_date='2014-01-01',
    note_append='[F3] Quy ước VBHN: effective_date = hiệu lực của luật sửa đổi gần nhất đã hợp nhất (Luật 36/2013/QH13); original_law_effective_date=2007-07-01.',source_kind='official')
put('07/VBHN-VPQH',effective_date='2017-01-01',
    note_append='[F3] Quy ước VBHN: effective_date = hiệu lực của Luật phí và lệ phí 97/2015/QH13; original_law_effective_date=2006-01-01.',source_kind='official')
put('26/VBHN-VPQH',effective_date='2009-10-01',
    note_append='[F3] Quy ước VBHN: effective_date = hiệu lực của Luật 31/2009/QH12; original_law_effective_date=2007-01-01. Text VBHN 2013 không phản ánh Luật 35/2018 và 61/2020.',source_kind='official')
put('45/2019/QH14',amended_by=R3['45/2019/QH14']['final']['amended_by'],
    note_append='[F3] 71/2025/QH15 là Luật Công nghiệp công nghệ số (không phải Luật Việc làm), có sửa BLLĐ: bổ sung khoản 8a Điều 154. Cả ba luật sửa đều có hiệu lực sau 2025-06-01.',source_kind='official')
put('91/2015/QH13',amended_by='none (direct); 142/2025/QH15 Đ86.5 generic phrase substitution "pháp luật về phá sản" -> "pháp luật về phục hồi, phá sản", eff 2026-03-01 (BLDS Điều 95, 96.1.b); không nêu tên BLDS',
    note_append='[F3] confidence medium: chưa có VBHN BLDS sau 2026 để xác nhận BLDS có thuộc "các luật" theo Đ86.5 Luật 142/2025 hay không. Không item nào bị ảnh hưởng.',source_kind='official')
put('58/2010/QH12',amended_by='52/2019/QH14 (hiệu lực 2020-07-01; sửa Điều 9.3, 22.2.b, 25, 28, 29, 41, 42, 44, 45.1, 53, 56.2-3, 58.1, 59, 60); REPLACED by Luật Viên chức 129/2025/QH15 from 2026-07-01 (Art. 43(2))',
    note_append='[F3] text_in_corpus = bản gốc 2010, chỉ đúng đến hết 2020-06-30 (trước khi 52/2019 có hiệu lực); item ALQAC cite văn bản này phải ghim question_date <= 2020-06-30 nếu Điều gold bị sửa.',source_kind='official')
put('57/2022/NĐ-CP',amended_by='90/2024/NĐ-CP (hiệu lực 2024-07-17, bổ sung Danh mục IIC và III); REPLACED by 28/2026/NĐ-CP from 2026-01-19',
    note_append='[F3] NĐ 90/2024: ngày hiệu lực xác nhận bằng metadata chính thống; PDF là bản scan nên chưa trích được điều khoản (confidence medium).',source_kind='official')
put('33/2005/QH11',
    note_append='[F3] Hiệu lực 2006-01-01 theo Nghị quyết 45/2005/QH11 mục 1 (datafiles.chinhphu.vn); hết hiệu lực sau 2016-12-31 theo Điều 689 BLDS 2015.',source_kind='official')

# --- A1/A2 mismatches not covered by R3 ---
put('01/VBHN-VPQH',amended_by='86/2025/QH15 (hiệu lực 2025-07-01); 59/2024/QH15 Luật Tư pháp người chưa thành niên (hiệu lực 2026-01-01); newer consolidation 135/VBHN-VPQH (2025-09-05, Công báo) - NOT the label version',
    note_append='[F3] Sửa A1: 59/2024 hiệu lực 2026-01-01 (không phải 2025-07-01). Cả hai sau mốc 2025-06-01.',source_kind='official')
put('43/2019/QH14',amended_by='123/2025/QH15 (2025-12-10, hiệu lực 2026-01-01) per consolidated 72/VBHN-VPQH',source_kind='official')
put('09/2020/TT-BLĐTBXH',amended_by='08/2023/TT-BLĐTBXH (2023-08-29, hiệu lực 2023-10-12; sửa Điều 6.2)',
    note_append='[F3] TT 08/2023 không chạm Điều 3.6, 5.2 (item v2-cov-010 dùng).',source_kind='unofficial')
# --- A2 text-layer findings ---
for k,u in [('75/2022/TT-BTC','https://congbao.chinhphu.vn/van-ban/thong-tu-so-75-2022-tt-btc-38451.htm'),
            ('53/2022/NĐ-CP','https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2022/8/39253/44588-1-2023691-69253-2022-nd-cp.pdf'),
            ('105/2021/NĐ-CP','https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2021/12/34944/37821-1-20211047-1048105-2021-nd-cp.pdf'),
            ('131/2022/NĐ-CP','https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2022/12/38456/42824-1-202317-18131-2022-nd-cp.pdf'),
            ('74/2024/NĐ-CP','https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2024/6/42170/50687-1-2024787-78874-2024-nd-cp.pdf'),
            ('28/2026/NĐ-CP','https://congbaocdn.chinhphu.vn/180507251028987904/2026/2/4/28signed-1770197502883408446461.pdf')]:
    put(k,note_append='[F3] Có bản Công báo có text layer: '+u,source_kind='official')

# drop no-op fields (only changed fields)
for k,p in P.items():
    if k=='100/2015/QH13': continue  # coordinator wants explicit empty interval
    for f in ('effective_date','expiry_date','replaced_by','amended_by'):
        if f in p and (rows[k].get(f) or '')==p[f]: del p[f]
json.dump(P,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(P),'laws ->',OUT)
for k,p in P.items(): print(k,[f for f in p if f not in('note_append','source_kind')])
