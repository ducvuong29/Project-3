import json, re, copy, collections
W='F:/RAG/work/questions/v3_work/'
OUT=W+'final/master_patch.json'
M=json.load(open('F:/RAG/work/questions/eval_v2/master.json',encoding='utf-8'))
m={i['id']:i for i in M}
A1={i['id']:i for i in json.load(open(W+'legal_verify/A1_version_items.json',encoding='utf-8'))}
R3={i['id']:i for i in json.load(open(W+'reviews/R3-legal.json',encoding='utf-8'))['item_decisions']}
REF='2025-06-01'
P={}
def ent(i):
    return P.setdefault(i,{'set':{},'drop':False,'reason':[],'source':[]})
def S(i,src,reason,**kw):
    assert i in m,i
    e=ent(i); e['set'].update(kw)
    if reason: e['reason'].append(f'[{src}] {reason}')
    for s in src.split('+'):
        if s not in e['source']: e['source'].append(s)

EXC={'alqac_0430':'2020-06-01','alqac_0172':'2020-06-01','alqac_0263':'2020-06-01','alqac_0362':'2020-06-01'}
for i in ['tbl-001','tbl-002','v2-cmp-010','v2-cov-023','v2-cov-024','v2-para-053']: EXC[i]='2026-10-16'
for i in ['tbl-003','tbl-004','tbl-005','v2-cov-030','v2-cov-031','v2-para-056']: EXC[i]='2025-10-01'

# ---------- A1 items (83) ----------
OLD_LAW={'civ-ver-013','civ-ver-014','civ-ver-015'}
for k,a in A1.items():
    if a['verdict']=='drop':
        e=ent(k); e['drop']=True
        e['reason'].append('[A1+R3] '+a['drop_reason']+' R3: '+R3[k]['reason'][:200]); e['source']=['A1','R3']; continue
    d=a['proposed_question_date']
    if k in R3 and R3[k].get('final_question_date'): d=R3[k]['final_question_date']
    if k in OLD_LAW: d=REF   # coordinator decision overrides R3
    kw={'depends_on_text_signal':a['depends_on_text_signal'],'retrieval_expectation':a['retrieval_expectation']}
    if m[k].get('question_date')!=d: kw['question_date']=d
    if d!=REF or k in OLD_LAW: kw['date_rationale']=a['date_rationale']
    if a['question_type']=='version' and a.get('expected_behavior'): kw['expected_behavior']=a['expected_behavior']
    S(k,'A1',f"verdict={a['verdict']}; ngày {m[k].get('question_date')} -> {d}; thêm retrieval_expectation/depends_on_text_signal",**kw)
    if k in R3:
        S(k,'R3','đối chiếu: '+R3[k]['decision']+'. '+R3[k]['reason'][:300],)
    if k in OLD_LAW:
        S(k,'coordinator','giữ 2025-06-01 + depends_on_text_signal (hỏi luật đã hết hiệu lực); ưu tiên hơn đề xuất R3 (2016-06-01/2014-06-01).')

# ---------- content fixes ----------
S('civ-ver-013','A1',"thêm ý luật cũ hết hiệu lực vào answer/key_facts",
  answer="Tối đa không quá ba mươi tháng lương tối thiểu do Nhà nước quy định (Điều 609 khoản 2 BLDS 2005). Lưu ý: Bộ luật Dân sự 2005 (số 33/2005/QH11) đã hết hiệu lực sau ngày 31/12/2016 và được thay thế bởi Bộ luật Dân sự 2015 (số 91/2015/QH13), có hiệu lực từ ngày 01/01/2017.",
  key_facts=["ba mươi tháng lương tối thiểu","Bộ luật Dân sự 2005 hết hiệu lực sau ngày 31/12/2016","thay bởi Bộ luật Dân sự 2015 (91/2015/QH13), hiệu lực từ ngày 01/01/2017"],
  version_diff=A1['civ-ver-013']['version_note'])
S('civ-ver-014','A1',"thêm ý luật cũ hết hiệu lực vào answer/key_facts",
  answer="Khi hôn nhân tồn tại, vợ chồng đầu tư kinh doanh riêng, thực hiện nghĩa vụ dân sự riêng hoặc có lý do chính đáng khác thì có thể thỏa thuận chia tài sản chung; việc chia phải lập thành văn bản (Điều 29 khoản 1 Luật HNGĐ 2000). Lưu ý: Luật Hôn nhân và gia đình 2000 (số 22/2000/QH10) đã hết hiệu lực sau ngày 31/12/2014 và được thay thế bởi Luật Hôn nhân và gia đình 2014 (số 52/2014/QH13), có hiệu lực từ ngày 01/01/2015.",
  key_facts=["đầu tư kinh doanh riêng, nghĩa vụ dân sự riêng hoặc lý do chính đáng khác","Luật Hôn nhân và gia đình 2000 hết hiệu lực sau ngày 31/12/2014","thay bởi Luật Hôn nhân và gia đình 2014 (52/2014/QH13), hiệu lực từ ngày 01/01/2015"],
  version_diff=A1['civ-ver-014']['version_note'])
S('civ-ver-015','A1',"thêm ý luật cũ hết hiệu lực vào answer/key_facts",
  answer="Áp dụng lãi suất cơ bản do Ngân hàng Nhà nước công bố tương ứng với thời hạn vay tại thời điểm trả nợ (Điều 476 khoản 2 BLDS 2005). Lưu ý: Bộ luật Dân sự 2005 (số 33/2005/QH11) đã hết hiệu lực sau ngày 31/12/2016 và được thay thế bởi Bộ luật Dân sự 2015 (số 91/2015/QH13), có hiệu lực từ ngày 01/01/2017.",
  key_facts=["lãi suất cơ bản do Ngân hàng Nhà nước công bố","Bộ luật Dân sự 2005 hết hiệu lực sau ngày 31/12/2016","thay bởi Bộ luật Dân sự 2015 (91/2015/QH13), hiệu lực từ ngày 01/01/2017"],
  version_diff=A1['civ-ver-015']['version_note'])

d91={"file":"dist_22-2000-QH10_luat-hon-nhan-gia-dinh-2000.pdf","law_id":"22/2000/QH10","article_id":"91","start_page":25,"end_page":25,
     "quote":"Khi một bên vợ hoặc chồng yêu cầu ly hôn mà hòa giải tại Tòa án không thành thì Tòa án xem xét, giải quyết việc ly hôn."}
S('civ-ver-011','A1+R3',"thêm distractor HNGĐ 2000 Đ91 (điều tương ứng với Đ56.1); giữ Đ89.1 làm distractor phụ",
  distractor_evidence=[d91]+copy.deepcopy(m['civ-ver-011']['distractor_evidence']))

for k,a in A1.items():
    if a['verdict']=='fix' and k not in OLD_LAW and k!='civ-ver-011' and a['key_facts_proposed'] and m[k].get('key_facts')!=a['key_facts_proposed']:
        S(k,'A1','cập nhật key_facts theo A1',key_facts=a['key_facts_proposed'])

d31={"file":"core_73-2021-QH14_luat-phong-chong-ma-tuy.pdf","law_id":"73/2021/QH14","article_id":"31","clause":"1","start_page":17,"end_page":17,
     "quote":"Thời hạn cai nghiện ma túy tự nguyện tại cơ sở cai nghiện ma túy là từ đủ 06 tháng đến 12 tháng."}
S('v2-ver-004','A1+R3',"làm rõ distractor: 73/2021 phân biệt hình thức cai (Đ30.2 tại gia đình/cộng đồng, Đ31.1 tại cơ sở); thêm Đ31 làm distractor sát nghĩa (đã đọc, quote khớp kho)",
  answer="Người cai nghiện ma túy lần đầu: 24 tháng; từ lần thứ hai trở lên: 36 tháng (Điều 29 khoản 1 Luật Phòng, chống ma túy 2025, số 120/2025/QH15, hiệu lực 01/07/2026). Version Note: Luật Phòng, chống ma túy 2021 (số 73/2021/QH14) đã hết hiệu lực từ 01/07/2026; luật này quy định thời hạn theo từng hình thức cai nghiện, chẳng hạn cai nghiện tự nguyện tại gia đình, cộng đồng (Điều 30 khoản 2) và tại cơ sở cai nghiện (Điều 31 khoản 1) đều từ đủ 06 tháng đến 12 tháng, không phải mức 24 tháng/36 tháng.",
  distractor_evidence=copy.deepcopy(m['v2-ver-004']['distractor_evidence'])+[d31])
S('v2-ver-005','A1+R3',"viết lại câu vi phạm quy tắc từ chối ('không nêu thời hạn này'); Đ26.2.a Luật ANM 2018 chỉ ghi yêu cầu bằng văn bản",
  answer="Chậm nhất 24 giờ kể từ thời điểm có yêu cầu; trường hợp khẩn cấp đe dọa xâm hại an ninh quốc gia, đe dọa tính mạng con người thì chậm nhất 03 giờ (Điều 25 khoản 2 điểm a Luật An ninh mạng 2025, số 116/2025/QH15, hiệu lực 01/07/2026). Version Note: Điều 26 khoản 2 điểm a Luật An ninh mạng 2018 (hết hiệu lực từ 01/07/2026) chỉ nêu việc cung cấp thông tin người dùng khi có yêu cầu bằng văn bản của lực lượng chuyên trách; thời hạn 24 giờ và 03 giờ là quy định mới của Luật 2025.")
S('v2-ver-006','A1+R3',"bỏ khẳng định '24 tháng là luật cũ'; Version Note ghi 02 năm/05 năm theo Luật 52/2019 (2020-07-01 đến 2026-06-30); '24 tháng' là chữ gốc 2010 chỉ đúng đến 2020-06-30",
  answer="05 năm đối với hành vi vi phạm đến mức phải kỷ luật bằng hình thức khiển trách; 10 năm đối với hành vi vi phạm khác; một số hành vi (ví dụ viên chức là đảng viên vi phạm đến mức khai trừ, sử dụng văn bằng giả) không áp dụng thời hiệu (Điều 36 Luật Viên chức 2025, số 129/2025/QH15, hiệu lực 01/07/2026). Version Note: Luật Viên chức 2010 (số 58/2010/QH12) hết hiệu lực từ 01/07/2026; từ 01/07/2020 đến 30/06/2026 Điều 53 do Luật 52/2019/QH14 thay thế quy định thời hiệu 02 năm hoặc 05 năm tùy mức độ vi phạm, thay cho quy định 24 tháng của văn bản gốc 2010.",
  notes="Vai trò manifest bị đảo: core_58 hết hiệu lực từ 2026-07-01 (Điều 43.2 Luật 129/2025). distractor_evidence (Đ53.1 '24 tháng') là chữ gốc 2010 trong kho, chỉ đúng đến hết 2020-06-30 vì Luật 52/2019/QH14 (hiệu lực 2020-07-01) đã thay Điều 53 bằng thời hiệu 02 năm/05 năm; do đó '24 tháng' không phải quy định liền trước 2026-07-01 mà chỉ là mồi truy hồi (tag distractor_is_pre_amendment_lure).")

# ---------- A2 affected ALQAC ----------
for k in ['alqac_0430','alqac_0172','alqac_0263','alqac_0362']:
    S(k,'A2+R3','ghim question_date 2020-06-01 (trước 2020-07-01, ngày Luật 52/2019 sửa Luật Viên chức có hiệu lực)',
      question_date='2020-06-01',
      date_rationale='Gold là bản gốc Luật Viên chức 58/2010 trong kho (chỉ đúng đến hết 2020-06-30); Luật 52/2019/QH14 hiệu lực 2020-07-01 đã sửa Điều được trích. '+R3[k]['reason'][:300])

# ---------- ND 293 / 238 ----------
for k,d in EXC.items():
    if k.startswith('alqac'): continue
    if d=='2026-10-16':
        S(k,'A2+R3','NĐ 293/2025 hiệu lực 2026-01-01 nên gán ngày sau 2026-01-01',question_date=d,
          date_rationale='Gold là NĐ 293/2025/NĐ-CP (hiệu lực 2026-01-01, thay NĐ 74/2024); văn bản chưa có hiệu lực tại 2025-06-01 nên ghim ngày sau 2026-01-01. Chưa thấy văn bản sửa/thay NĐ 293 đến nay.')
    else:
        S(k,'A2+R3','NĐ 238/2025 hiệu lực 2025-09-03; R3 chọn 2025-10-01 (trước Luật 123/2025 hiệu lực 2026-01-01)',question_date=d,
          date_rationale='Gold là NĐ 238/2025/NĐ-CP (hiệu lực 2025-09-03), chưa có hiệu lực tại 2025-06-01; chọn 2025-10-01, sau NĐ 238 và trước Luật 123/2025/QH15 (sửa Luật Giáo dục, hiệu lực 2026-01-01) để tránh khác biệt do sửa đổi Điều 15 cho năm học 2026-2027 (chưa kiểm được nội dung).')
S('tbl-004','R3','thêm ý THPT công lập được miễn học phí (Đ15.1) để không gây hiểu là phải đóng',
  answer=m['tbl-004']['answer']+" Lưu ý: khung học phí này là căn cứ xác định mức hỗ trợ và mức ngân sách cấp bù (Điều 8 khoản 1); theo Điều 15 khoản 1 Nghị định 238/2025, học sinh phổ thông trong cơ sở giáo dục công lập thuộc hệ thống giáo dục quốc dân được miễn học phí.")

# ---------- seven extra items ----------
def clean_notes(n):
    n=re.sub(r' ?Lưu ý: guid_105 \(ND 105/2021\) không có lớp văn bản.*?không phải nghị định xử phạt vi phạm hành chính\.','',n,flags=re.S)
    n=re.sub(r' ?Lưu ý: 6/47 PDF không có lớp văn bản.*?chủ đề của câu hỏi nằm ngoài phạm vi các văn bản này\.','',n,flags=re.S)
    return n.strip()
EX={
 'v2-par-008':"[R3 2026-10-18] Đã tìm lại trong 6 file có chữ (NĐ 53/2022, NĐ 105/2021, TT 75/2022, NQ 326/2016, NĐ 28/2026, NĐ 74/2024): NĐ 53/2022 có 0 lần 'phạt', không có mức tiền; kho không có nghị định xử phạt vi phạm hành chính lĩnh vực an ninh mạng (guid_12/283 chỉ xử phạt lao động). Điều 19 NĐ 53/2022 (yêu cầu xóa bỏ thông tin sai sự thật) có thể làm evidence bổ sung nhưng không nêu thời hạn giờ. Phần p2 vẫn là gap.",
 'v2-par-009':"[R3 2026-10-18] Đã tìm lại trong 6 file có chữ: NĐ 53/2022 có 0 hit 'tuổi' và 0 hit 'trẻ em'. Luật ANM 2025 Điều 16 khoản 2 chỉ yêu cầu cha mẹ/người giám hộ đăng ký tài khoản bằng thông tin của mình cho trẻ em dùng dịch vụ giá trị gia tăng, không nêu ngưỡng tuổi, và hiệu lực 2026-07-01 (sau 2025-06-01). Phần p2 vẫn là gap.",
 'v2-par-010':"[R3 2026-10-18] Đã tìm lại NĐ 105/2021 (có chữ): không có mức phạt tiền; 2 hit 'xử phạt' chỉ nằm trong biểu mẫu hồ sơ. Nghị định xử phạt hành chính về ma túy không có trong kho. Phần p1 (06-12 tháng; UBND cấp xã tiếp nhận) vẫn đúng theo Điều 30 khoản 2 và khoản 5 Luật 73/2021. Phần p2 vẫn là gap.",
 'v2-par-011':"[R3 2026-10-18] Đã tìm lại NĐ 105/2021 (có chữ): NĐ chỉ giao Viện Khoa học hình sự tổ chức giám định (Điều 14) và Điều 39 nói kinh phí XÉT NGHIỆM chất ma túy trong cơ thể (không phải giám định chất ma túy); không đoạn nào quy định ai chi trả chi phí giám định. Gap vẫn đúng nhưng là near-miss với Điều 39: đáp án không được nhầm xét nghiệm với giám định.",
 'v2-un-006':"[R3 2026-10-18] Đã tìm 'ng/ml', 'xét nghiệm nhanh', 'ngưỡng', 'nồng độ', 'test' trong NĐ 105/2021 và NĐ 28/2026 (có chữ): 0 hit liên quan; Điều 38 (căn cứ xét nghiệm) và Điều 39 (kinh phí xét nghiệm) không nêu ngưỡng. Nhãn unanswerable đúng.",
 'v2-un-036':"[R3 2026-10-18] 'VPN' và 'mạng riêng ảo' có 0 hit trong NĐ 53/2022, NĐ 28/2026, NĐ 105/2021, TT 75/2022 và các file khác; tiền đề sai (Điều 8 không cấm VPN) vẫn đúng.",
}
for k,add in EX.items():
    kw={'notes':clean_notes(m[k]['notes'])+' '+add}
    if m[k].get('tags') and 'image_only_pdf_unsearched' in m[k]['tags']:
        kw['tags']=[t for t in m[k]['tags'] if t!='image_only_pdf_unsearched']
    S(k,'R3','bỏ tag image_only_pdf_unsearched / ghi chú "6/47 PDF không có text"; giữ nguyên câu hỏi và đáp án',**kw)
S('civ-un-024','R3','đổi answer sang câu từ chối chuẩn; bổ sung notes',
  answer="Không tìm thấy quy định trong các văn bản đã tra cứu: mức lệ phí đăng ký khai sinh quá hạn.",
  notes=m['civ-un-024']['notes']+" [R3 2026-10-18] Đã tìm lại TT 75/2022/TT-BTC (chỉ về lệ phí đăng ký cư trú; 0 hit 'khai sinh'/'hộ tịch') và NQ 326/2016 (án phí, lệ phí Tòa án; 0 hit): không có mức lệ phí hộ tịch (TT 85/2019/TT-BTC không có trong kho). Luật Hộ tịch 60/2014 còn hiệu lực tại 2025-06-01.")

# ---------- default reference date for the rest ----------
for k,i in m.items():
    if P.get(k,{}).get('drop'): continue
    if i.get('question_date') is None and 'question_date' not in P.get(k,{}).get('set',{}):
        S(k,'coordinator','mốc chung của bộ đánh giá',question_date=REF)
def final(k,f):
    return P.get(k,{}).get('set',{}).get(f, m[k].get(f))
for k in m:
    d=final(k,'question_date')
    if d and d!=REF and not final(k,'date_rationale'):
        print('NO RATIONALE',k,d)
for k,e in P.items():
    e['source']='+'.join(e['source'])
    e['reason']=' | '.join(e['reason'])
    for f in list(e['set']):
        if f!='question_date' and e['set'][f]==m[k].get(f): del e['set'][f]
json.dump(P,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(P),'items')
print(collections.Counter(e['source'] for e in P.values()))
