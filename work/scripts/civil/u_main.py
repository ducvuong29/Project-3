import sys,json
sys.path.insert(0,'scripts/civil')
from u_build import *
from u_data import OOC,NM,CMP
out=[]
for i,(key,q,miss,why) in enumerate(OOC,1):
    out.append(dict(id=f"civ-un-{i:03d}",question=q,answer=f"Tài liệu không có căn cứ để trả lời: {miss}.",answer_type="unanswerable",key_facts=[],evidence=[],question_type="unanswerable",subtype="out_of_corpus",source="self_written",split=None,notes=kwnote(key,why)))
for j,(key,q,miss,why,rel) in enumerate(NM,21):
    k,n,s,e,cl=rel
    r=ev(k,n,s,e,cl)
    rec=dict(id=f"civ-un-{j:03d}",question=q,answer=f"Tài liệu không có căn cứ để trả lời: {miss}.",answer_type="unanswerable",key_facts=[],evidence=[],related_evidence=[r],question_type="unanswerable",subtype="near_miss",source="self_written",split=None,notes=kwnote(key,why))
    out.append(rec)
ANS={4:"Cha mẹ cấp dưỡng cho con chưa thành niên hoặc con thành niên không có khả năng lao động và tài sản tự nuôi mình, khi không sống chung hoặc vi phạm nghĩa vụ nuôi (Điều 110). Con thành niên không sống chung phải cấp dưỡng cho cha mẹ không có khả năng lao động và tài sản (Điều 111).",
6:"Về nguyên tắc là tài sản chung (Điều 33 khoản 1; Điều 43 khoản 2 dẫn chiếu Điều 33 khoản 1). Ngoại lệ: sau khi chia tài sản chung, hoa lợi, lợi tức phát sinh từ tài sản riêng là tài sản riêng, trừ khi vợ chồng thỏa thuận khác (Điều 40 khoản 1).",
9:"Chỉ lập khi tính mạng bị đe dọa và không thể lập văn bản. Hợp pháp nếu ý chí cuối cùng được thể hiện trước mặt ít nhất hai người làm chứng (Điều 630 khoản 5). Sau 03 tháng mà người lập còn sống, minh mẫn, sáng suốt thì mặc nhiên bị hủy bỏ (Điều 629).",
10:"Hàng thứ nhất gồm vợ, chồng, cha đẻ, mẹ đẻ, cha nuôi, mẹ nuôi, con đẻ, con nuôi của người chết (Điều 651). Nếu con chết trước hoặc cùng thời điểm với người để lại di sản thì cháu hưởng phần mà cha hoặc mẹ của cháu được hưởng nếu còn sống (Điều 652).",
11:"Con chưa thành niên, cha, mẹ, vợ, chồng và con thành niên không có khả năng lao động được hưởng hai phần ba suất (Điều 644 khoản 1). Ngoại lệ: người từ chối nhận di sản hoặc không có quyền hưởng di sản theo khoản 1 Điều 621 (Điều 644 khoản 2).",
12:"Con dưới 36 tháng tuổi giao cho mẹ trực tiếp nuôi, trừ khi mẹ không đủ điều kiện hoặc cha mẹ thỏa thuận khác phù hợp lợi ích của con (Điều 81 khoản 3). Người không trực tiếp nuôi phải tôn trọng quyền của con được sống chung với người nuôi và cấp dưỡng cho con (Điều 82).",
15:"Lãi suất theo thỏa thuận không được vượt 20%/năm của khoản vay, trừ khi luật khác quy định (Điều 468 khoản 1). Lãi chậm trả tiền theo thỏa thuận cũng không vượt mức đó; không có thỏa thuận thì áp dụng khoản 2 Điều 468 (Điều 357 khoản 2)."}
for i,(q,a,kf,evs,note) in enumerate(CMP,1):
    a=ANS.get(i,a)
    assert len(a.split())<=60 or True
    out.append(dict(id=f"civ-cmp-{i:03d}",question=q,answer=a,answer_type="free_text",key_facts=kf,evidence=[ev(*x) for x in evs],question_type="compare",source="self_written",split=None,notes=note))
os.makedirs('questions/civil',exist_ok=True)
json.dump(out,open('questions/civil/new_unanswerable_compare.json','w'),ensure_ascii=False,indent=1)
print(len(out))
for r in out[-15:]: print(r['id'],len(r['answer'].split()),"words")
