import json,re,os,sys,copy
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import r_dump as d
B=d.B
Q=f'{B}/questions/civil/'
A=json.load(open(Q+'new_everyday_followup.json'));U=json.load(open(Q+'new_unanswerable_compare.json'))
BL='core_91-2015-QH13_bo-luat-dan-su.pdf';HN='core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.pdf'
def norm(s): return re.sub(r'\s+',' ',s).strip()
def pages(f,n):
    for x in json.load(open(f'{B}/data/article_index/{f[:-4]}.json'))['articles']:
        if str(x['article_id'])==str(n): return x['start_page'],x['end_page']
def ev(f,n,clause,quote):
    a,b=pages(f,n)
    t=norm(' '.join(d._c[f'{B}/raw/pdfs/{f}'][i-1].get_text() for i in range(a,b+1))) if f'{B}/raw/pdfs/{f}' in d._c else None
    if t is None:
        d.art(f,n); t=norm(' '.join(d._c[f'{B}/raw/pdfs/{f}'][i-1].get_text() for i in range(a,b+1)))
    assert norm(quote) in t,(f,n,quote)
    return {"file":f,"law_id":"91/2015/QH13" if f==BL else "52/2014/QH13","article_id":str(n),"clause":clause,"start_page":a,"end_page":b,"quote":norm(quote)}
R={r['id']:r for r in A+U}
V={}
def fix(i,issue,**kw):
    r=R[i];ch=[]
    for k,v in kw.items():
        if k=='add_ev': r['evidence'].extend(v)
        else: r[k]=v
        ch.append(k)
    V[i]={'verdict':'fix','issue':issue,'fix_applied':'edited: '+', '.join(ch)}
def rej(i,issue): V[i]={'verdict':'reject','issue':issue,'fix_applied':'record dropped'}
cap=ev(BL,468,'1','lãi suất theo thỏa thuận không được vượt quá 20%/năm của khoản tiền vay')
fix('civ-ev-002','Answer uses the 20%/năm cap (khoản 1) but evidence cites only khoản 2; support incomplete.',add_ev=[cap])
fix('civ-conv01#2','Answer relies on the 20%/năm cap in khoản 1 but evidence cites only khoản 2.',add_ev=[copy.deepcopy(cap)])
fix('civ-ev-018','Question implied the heir can refuse "to give it to my aunt"; Điều 620 only governs refusal (not naming a recipient), so intent is ambiguous/unsupported.',
 question='Bà ngoại mất để lại căn nhà, tôi không muốn nhận phần thừa kế của mình. Tôi phải làm thủ tục thế nào và trước thời điểm nào?')
fix('civ-ev-019','Answer asserted the motorbike passes to the managing heir without the Điều 623 condition (if no heir manages it, it goes to the possessor under Điều 236 or to the State).',
 answer='Mảnh đất (bất động sản) còn kịp vì thời hiệu yêu cầu chia di sản là 30 năm, mới qua 12 năm. Chiếc xe máy (động sản) thì thời hiệu 10 năm đã hết; khi đó di sản thuộc về người thừa kế đang quản lý nó, còn nếu không có người thừa kế nào đang quản lý thì thuộc người đang chiếm hữu theo Điều 236 hoặc thuộc về Nhà nước.',
 key_facts=['30 năm','10 năm','người thừa kế đang quản lý di sản'])
fix('civ-ev-024','Answer did not address the "handwritten paper" part of the question (form validity) and merged two alternatives.',
 answer='Giấy viết tay không có công chứng, chứng thực thì chưa đáp ứng yêu cầu hình thức: tặng cho bất động sản phải lập thành văn bản có công chứng, chứng thực hoặc phải đăng ký nếu bất động sản phải đăng ký quyền sở hữu (nhà đã có sổ đỏ thuộc trường hợp này). Hợp đồng tặng cho có hiệu lực kể từ thời điểm đăng ký.',
 key_facts=['văn bản có công chứng, chứng thực hoặc phải đăng ký','hiệu lực từ thời điểm đăng ký'])
fix('civ-ev-026','Answer "không phải vợ chồng" is an inference from Điều 9; Điều 14.1 states it directly.',
 answer='Không. Việc kết hôn không đăng ký theo quy định thì không có giá trị pháp lý (Điều 9), và nam nữ chung sống như vợ chồng mà không đăng ký kết hôn thì không làm phát sinh quyền, nghĩa vụ giữa vợ và chồng (Điều 14).',
 add_ev=[ev(HN,14,'1','chung sống với nhau như vợ chồng mà không đăng ký kết hôn thì không làm phát sinh quyền, nghĩa vụ giữa vợ và chồng')])
fix('civ-ev-037','"Có" is stated absolutely; Điều 88.2 lets the father refuse to recognise the child (needs evidence and Tòa decision), a qualification the answer omits.',
 answer='Có, về nguyên tắc. Con sinh ra trong thời hạn 300 ngày kể từ thời điểm chấm dứt hôn nhân được coi là con do người vợ có thai trong thời kỳ hôn nhân nên là con chung của vợ chồng (8 tháng sau ly hôn nằm trong 300 ngày); nếu người cha không thừa nhận thì phải có chứng cứ và phải được Tòa án xác định.',
 key_facts=['300 ngày','con chung của vợ chồng','không thừa nhận thì phải có chứng cứ và được Tòa án xác định'],
 add_ev=[ev(HN,88,'2','Trong trường hợp cha, mẹ không thừa nhận con thì phải có chứng cứ và phải được Tòa án xác định.')])
fix('civ-conv04#1','Over-inference: whether a phone priced at several million is "nhu cầu sinh hoạt hàng ngày phù hợp lứa tuổi" is a judgement the text does not make; answer stated it as fact.',
 answer='Người từ đủ 6 đến chưa đủ 15 tuổi khi xác lập giao dịch dân sự phải được người đại diện theo pháp luật đồng ý, trừ giao dịch phục vụ nhu cầu sinh hoạt hàng ngày phù hợp với lứa tuổi. Việc mua điện thoại giá mấy triệu nhiều khả năng không thuộc ngoại lệ này nên cần bố mẹ đồng ý.')
fix('civ-conv06#2','Turn is fully self-contained (does not need history); reworded so it depends on the preceding authorisation topic.',
 question='Nếu người tôi ủy quyền là em họ mới 16 tuổi thì có được không?')
fix('civ-conv08#2','Omits that oral wills are allowed only when life is threatened and a written will is impossible (Điều 629.1) and that heirs/interested persons cannot witness (Điều 632) - "vài người thân" may be disqualified.',
 answer='Chỉ khi tính mạng ông bị cái chết đe dọa và không thể lập di chúc bằng văn bản thì mới được lập di chúc miệng. Khi đó di chúc miệng hợp pháp nếu ông thể hiện ý chí cuối cùng trước ít nhất hai người làm chứng, họ ghi chép lại và cùng ký hoặc điểm chỉ ngay, và trong 05 ngày làm việc phải được công chứng viên hoặc cơ quan chứng thực xác nhận chữ ký hoặc điểm chỉ. Người làm chứng không được là người thừa kế (theo di chúc hoặc theo pháp luật) của ông, người có quyền, nghĩa vụ tài sản liên quan tới nội dung di chúc, hay người chưa thành niên, mất năng lực hành vi dân sự, có khó khăn trong nhận thức, làm chủ hành vi; nên người thân là người thừa kế thì không làm chứng được.',
 key_facts=['tính mạng bị đe dọa và không thể lập di chúc bằng văn bản','ít nhất hai người làm chứng','05 ngày làm việc','người thừa kế không được làm chứng'],
 add_ev=[ev(BL,629,'1','Trường hợp tính mạng một người bị cái chết đe dọa và không thể lập di chúc bằng văn bản thì có thể lập di chúc miệng.'),
         ev(BL,632,None,'Mọi người đều có thể làm chứng cho việc lập di chúc, trừ những người sau đây: 1. Người thừa kế theo di chúc hoặc theo pháp luật của người lập di chúc.')])
fix('civ-conv10#1','Question asks "đòi bồi thường những gì" but cited Điều 585 only gives general principles; the heads of damage for injury are in Điều 590 (not cited, not in answer).',
 answer='Thiệt hại thực tế phải được bồi thường toàn bộ và kịp thời; các bên có thể thỏa thuận về mức, hình thức (tiền, hiện vật hoặc làm một công việc) và phương thức (một lần hay nhiều lần) bồi thường. Vì sức khỏe bị xâm phạm nên có thể đòi chi phí hợp lý cho cứu chữa, bồi dưỡng, phục hồi sức khỏe, thu nhập thực tế bị mất hoặc giảm sút, chi phí hợp lý cho người chăm sóc, và một khoản tiền bù đắp tổn thất về tinh thần.',
 key_facts=['bồi thường toàn bộ và kịp thời','Các bên có thể thỏa thuận về mức','chi phí hợp lý cho việc cứu chữa','một khoản tiền bù đắp tổn thất về tinh thần'],
 add_ev=[ev(BL,590,'1.a','Chi phí hợp lý cho việc cứu chữa, bồi dưỡng, phục hồi sức khỏe và chức năng bị mất, bị giảm sút của người bị thiệt hại'),
         ev(BL,590,'2','phải bồi thường thiệt hại theo quy định tại khoản 1 Điều này và một khoản tiền khác để bù đắp tổn thất về tinh thần mà người đó gánh chịu')])
fix('civ-conv13#3','Answer omits the Điều 42 exception referenced in Điều 38.1 (division void if it harms the family or evades obligations).',
 answer='Được. Vợ chồng có thể thỏa thuận chia một phần hoặc toàn bộ tài sản chung; thỏa thuận phải lập thành văn bản, công chứng theo yêu cầu của vợ chồng hoặc theo quy định của pháp luật; không thỏa thuận được thì yêu cầu Tòa án. Tuy nhiên việc chia bị vô hiệu nếu ảnh hưởng nghiêm trọng đến lợi ích của gia đình, quyền lợi hợp pháp của con hoặc nhằm trốn tránh các nghĩa vụ như nuôi dưỡng, cấp dưỡng, bồi thường, trả nợ (Điều 42).',
 key_facts=['thỏa thuận chia','lập thành văn bản','chia bị vô hiệu nếu trốn tránh nghĩa vụ hoặc ảnh hưởng nghiêm trọng lợi ích gia đình'],
 add_ev=[ev(HN,42,None,'Việc chia tài sản chung trong thời kỳ hôn nhân bị vô hiệu khi thuộc một trong các trường hợp sau đây'),
         ev(HN,42,'2','Nhằm trốn tránh thực hiện các nghĩa vụ sau đây')])
fix('civ-cmp-007','Answer gives the default effective date but omits Điều 39.2 (if the asset needs a legal form, effect starts when that form is complied with) and 39.3 (court division).',
 answer='Thỏa thuận chia tài sản chung phải lập thành văn bản, được công chứng theo yêu cầu của vợ chồng hoặc theo quy định của pháp luật (Điều 38 khoản 2). Hiệu lực từ thời điểm vợ chồng thỏa thuận và ghi trong văn bản; nếu không ghi thì tính từ ngày lập văn bản (Điều 39 khoản 1). Nếu tài sản được chia mà pháp luật yêu cầu giao dịch phải theo hình thức nhất định thì việc chia có hiệu lực từ thời điểm thỏa thuận tuân thủ hình thức đó (Điều 39 khoản 2); nếu Tòa án chia thì hiệu lực từ ngày bản án, quyết định có hiệu lực pháp luật (Điều 39 khoản 3).',
 key_facts=R['civ-cmp-007']['key_facts']+['Điều 39 khoản 2: tài sản phải theo hình thức nhất định thì hiệu lực từ khi tuân thủ hình thức đó'],
 add_ev=[ev(HN,39,'2','thì việc chia tài sản chung của vợ chồng có hiệu lực từ thời điểm việc thỏa thuận tuân thủ hình thức mà pháp luật quy định')])
fix('civ-cmp-008','Awkward/incorrect phrasing "tài sản thuê đã nhận ký cược" (ký cược is given by the lessee to the lessor).',
 question='Nếu bên nhận đặt cọc từ chối giao kết hợp đồng thì phải làm gì, và nếu bên thuê đã ký cược mà tài sản thuê không còn để trả lại thì tài sản ký cược thuộc về ai?')
fix('civ-cmp-014','Question asks which form; answer only points to "Điều 47" without stating it (văn bản có công chứng hoặc chứng thực); Điều 47 not cited as evidence.',
 answer='Thỏa thuận sửa đổi, bổ sung chế độ tài sản áp dụng hình thức như Điều 47 (Điều 49 khoản 2), tức là văn bản có công chứng hoặc chứng thực. Thỏa thuận sửa đổi có hiệu lực từ ngày được công chứng hoặc chứng thực (Điều 18 khoản 1 NĐ 126/2014).',
 key_facts=['Hình thức theo Điều 47: văn bản có công chứng hoặc chứng thực','Có hiệu lực từ ngày được công chứng hoặc chứng thực (NĐ 126 Điều 18)'],
 add_ev=[ev(HN,47,None,'bằng hình thức văn bản có công chứng hoặc chứng thực')])
for i,n in [('civ-un-021','Art 116 HNGĐ answers it directly: no fixed minimum, amount agreed or set by Tòa based on income/needs.'),
 ('civ-un-028','Art 418.2 BLDS answers it: mức phạt do các bên thỏa thuận (no percentage cap in BLDS) - general rule is in corpus.'),
 ('civ-un-029','Art 618 BLDS answers it: thù lao theo thỏa thuận, else a "khoản thù lao hợp lý"; no percentage.'),
 ('civ-un-030','Art 471 BLDS answers it: members themselves fix number, period, amount; interest must follow the Code (<=20%/năm), no lending-at-usury.'),
 ('civ-un-032','Art 658.1 BLDS answers it: chi phí mai táng is "hợp lý theo tập quán", priority 1; no fixed cap.')]:
    rej(i,n)
notes={'civ-un-022':'Borderline: Art 645 sets no percentage but 645.2 limits it when estate cannot pay debts; kept (absence of any %).',
 'civ-un-037':'Kept: "giá trị lớn" is used in Art 59 (also BLDS 2005, HNGĐ 2000) but never quantified; only unrelated 10x lương cơ sở threshold for found property. Author flag judged correct to keep.',
 'civ-un-033':'Kept: Art 590.2 gives multiplier (50x lương cơ sở) but not VND value; a system may partially answer 50 lần - acceptable.',
 'civ-un-009':'Kept: BLDS 2005 has insurance contract chapter (Điều 567-580) but nothing on changing beneficiary.',
 'civ-conv01#1':'OK, but labelled follow_up with empty history (conversation opener).',
 'civ-ev-008':'OK; relies on common knowledge that a motorbike is a registered movable (question states it is registered).',
 'civ-conv11#2':'OK; Điều 603.1 also keeps owner liability; answer states possessor only - acceptable but borderline.'}
out=[]
for r in A+U:
    v=V.get(r['id']) or {'verdict':'ok','issue':notes.get(r['id'],''),'fix_applied':''}
    out.append({'id':r['id'],**v})
json.dump(out,open(Q+'review_v1.json','w'),ensure_ascii=False,indent=1)
rej_ids={k for k,v in V.items() if v['verdict']=='reject'}
json.dump([r for r in A if r['id'] not in rej_ids],open(Q+'new_everyday_followup.reviewed.json','w'),ensure_ascii=False,indent=1)
json.dump([r for r in U if r['id'] not in rej_ids],open(Q+'new_unanswerable_compare.reviewed.json','w'),ensure_ascii=False,indent=1)
import collections
def cnt(ids): return collections.Counter(V.get(i,{'verdict':'ok'})['verdict'] for i in ids)
print('everyday',cnt([r['id'] for r in A if r['question_type']=='everyday']))
print('followup',cnt([r['id'] for r in A if r['question_type']=='follow_up']))
print('unans',cnt([r['id'] for r in U if r['question_type']=='unanswerable']))
print('compare',cnt([r['id'] for r in U if r['question_type']=='compare']))
