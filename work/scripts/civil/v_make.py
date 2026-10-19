import json,os
from v_build import *
Q=[]
def add(id,q,a,kf,ev_,dist,notes,tp="version"):
    Q.append({"id":id,"question":q,"answer":a,"answer_type":"free_text","key_facts":kf,"evidence":ev_,"distractor_evidence":dist,"question_type":"version","source":"self_written","split":None,"notes":notes})
# ---- current-law (12)
add("civ-ver-001","Hiện nay, khi cho vay tiền có lãi thì lãi suất do các bên thỏa thuận tối đa là bao nhiêu?",
 "Không được vượt quá 20%/năm của khoản tiền vay (trừ khi luật khác có quy định); phần lãi vượt quá mức này không có hiệu lực (Điều 468 BLDS 2015).",
 ["20%/năm"],[ev(N,'468','Lãi suất vay do các bên thỏa thuận. Trường hợp','quy định khác.',clause=1)],
 [ev(O,'476','Lãi suất vay do các bên thoả thuận nhưng không được vượt quá 150%','đối với loại cho vay tương ứng.',clause=1)],
 "Current: 20%/năm (BLDS 2015 Đ468). Superseded: 150% lãi suất cơ bản NHNN (BLDS 2005 Đ476).")
add("civ-ver-002","Người thừa kế muốn yêu cầu chia di sản là nhà đất thì có thời hiệu bao lâu, tính từ thời điểm nào?",
 "30 năm đối với bất động sản (10 năm đối với động sản), kể từ thời điểm mở thừa kế; hết thời hạn này di sản thuộc về người thừa kế đang quản lý (Điều 623 BLDS 2015).",
 ["30 năm đối với bất động sản","kể từ thời điểm mở thừa kế"],[ev(N,'623','Thời hiệu để người thừa kế yêu cầu chia di sản là 30 năm','đang quản lý di sản đó.',clause=1)],
 [ev(O,'645','Thời hiệu khởi kiện để người thừa kế yêu cầu chia di sản','kể từ thời điểm mở thừa kế.')],
 "Current: 30 năm BĐS / 10 năm động sản (Đ623). Superseded: 10 năm cho mọi di sản (BLDS 2005 Đ645).")
add("civ-ver-003","Thời hiệu khởi kiện để yêu cầu Tòa án giải quyết tranh chấp hợp đồng là bao lâu và tính từ khi nào?",
 "03 năm, kể từ ngày người có quyền yêu cầu biết hoặc phải biết quyền và lợi ích hợp pháp của mình bị xâm phạm (Điều 429 BLDS 2015).",
 ["03 năm","biết hoặc phải biết"],[ev(N,'429','Thời hiệu khởi kiện để yêu cầu Tòa án giải quyết tranh chấp hợp đồng là 03 năm','bị xâm phạm.')],
 [ev(O,'427','Thời hiệu khởi kiện để yêu cầu Toà án giải quyết tranh chấp hợp đồng dân sự là hai năm','bị xâm phạm.')],
 "Current: 03 năm từ khi biết/phải biết (Đ429). Superseded: 2 năm từ ngày quyền bị xâm phạm (BLDS 2005 Đ427).")
add("civ-ver-004","Nếu muốn khởi kiện đòi bồi thường thiệt hại ngoài hợp đồng thì phải khởi kiện trong thời hạn bao lâu?",
 "03 năm, kể từ ngày người có quyền yêu cầu biết hoặc phải biết quyền, lợi ích hợp pháp của mình bị xâm phạm (Điều 588 BLDS 2015).",
 ["03 năm"],[ev(N,'588','Thời hiệu khởi kiện yêu cầu bồi thường thiệt hại là 03 năm','bị xâm phạm.')],
 [ev(O,'607','Thời hiệu khởi kiện yêu cầu bồi thường thiệt hại là hai năm','xâm phạm.')],
 "Current: 03 năm (Đ588). Superseded: 2 năm (BLDS 2005 Đ607).")
add("civ-ver-005","Khi tính mạng của một người bị xâm phạm mà các bên không thỏa thuận được, khoản tiền bù đắp tổn thất tinh thần cho người thân thích tối đa là bao nhiêu?",
 "Tối đa không quá 100 lần mức lương cơ sở do Nhà nước quy định, tính cho một người có tính mạng bị xâm phạm (Điều 591 BLDS 2015).",
 ["100 lần mức lương cơ sở"],[ev(N,'591','Mức bồi thường bù đắp tổn thất về tinh thần do các bên thỏa thuận; nếu không thỏa thuận được thì mức tối đa cho một người có tính mạng bị xâm phạm','do Nhà nước quy định.',clause=2)],
 [ev(O,'610','Mức bồi thường bù đắp tổn thất về tinh thần do các bên thoả thuận; nếu không thoả thuận được thì mức tối đa không quá sáu mươi tháng','do Nhà nước quy định.',clause=2)],
 "Current: 100 lần mức lương cơ sở (Đ591). Superseded: 60 tháng lương tối thiểu (BLDS 2005 Đ610).")
add("civ-ver-006","Một người bị tai nạn, thiên tai; sau bao lâu kể từ ngày tai nạn hoặc thiên tai chấm dứt mà vẫn không có tin tức xác thực là còn sống thì có thể bị Tòa án tuyên bố là đã chết?",
 "Sau 02 năm kể từ ngày tai nạn, thảm họa hoặc thiên tai đó chấm dứt (Điều 71 khoản 1 điểm c BLDS 2015).",
 ["sau 02 năm"],[ev(N,'71','c) Bị tai nạn hoặc thảm họa, thiên tai mà sau 02 năm','vẫn không có tin tức xác thực là còn sống',clause='1')],
 [ev(O,'81','c) Bị tai nạn hoặc thảm họa, thiên tai mà sau một năm','vẫn không có tin tức xác thực là còn sống',clause='1')],
 "Current: 02 năm (Đ71.1.c). Superseded: một năm (BLDS 2005 Đ81.1.c).")
add("civ-ver-007","Một bạn 17 tuổi có thể tự mình ký hợp đồng mua bán nhà đất mà không cần người đại diện theo pháp luật đồng ý không?",
 "Không. Người từ đủ 15 đến chưa đủ 18 tuổi tự mình xác lập giao dịch dân sự, trừ giao dịch liên quan đến bất động sản, động sản phải đăng ký và giao dịch khác theo luật phải có người đại diện đồng ý (Điều 21 khoản 4 BLDS 2015).",
 ["trừ giao dịch liên quan đến bất động sản","phải được người đại diện đồng ý"],
 [ev(N,'21','4. Người từ đủ mười lăm tuổi đến chưa đủ mười tám tuổi tự mình xác lập, thực hiện giao dịch dân sự','phải được người đại diện theo pháp luật đồng ý.',clause=4)],
 [ev(O,'20','2. Trong trường hợp người từ đủ mười lăm tuổi đến chưa đủ mười tám tuổi có tài sản riêng','trừ trường hợp pháp luật có quy định khác.',clause=2)],
 "Current: 15-<18 tuổi tự giao dịch, trừ BĐS/động sản đăng ký ... cần đại diện đồng ý (Đ21.4). Superseded: có tài sản riêng bảo đảm nghĩa vụ thì tự giao dịch, không cần đại diện (BLDS 2005 Đ20.2).")
add("civ-ver-008","Hiện nay, khi vợ chồng ly hôn mà không thỏa thuận được người trực tiếp nuôi con, Tòa án phải xem xét nguyện vọng của con từ bao nhiêu tuổi?",
 "Từ đủ 07 tuổi trở lên thì Tòa án phải xem xét nguyện vọng của con (Điều 81 khoản 2 Luật HNGĐ 2014).",
 ["từ đủ 07 tuổi"],[ev(M,'81','trường hợp không thỏa thuận được thì Tòa án quyết định giao con cho một bên trực tiếp nuôi','xem xét nguyện vọng của con.',clause=2)],
 [ev(H,'92','nếu không thỏa thuận được thì Tòa án quyết định giao con cho một bên trực tiếp nuôi','xem xét nguyện vọng của con.',clause=2)],
 "Current: từ đủ 07 tuổi (HNGĐ 2014 Đ81.2). Superseded: từ đủ chín tuổi (HNGĐ 2000 Đ92.2).")
add("civ-ver-009","Pháp luật hôn nhân và gia đình hiện nay quy định thế nào về hôn nhân giữa những người cùng giới tính?",
 "Nhà nước không thừa nhận hôn nhân giữa những người cùng giới tính (Điều 8 khoản 2 Luật HNGĐ 2014); Luật 2014 không còn liệt kê đây là một trường hợp cấm kết hôn như Luật HNGĐ 2000.",
 ["Nhà nước không thừa nhận"],[ev(M,'8','d) Việc kết hôn không thuộc một trong các trường hợp cấm kết hôn theo quy định tại các Điểm a, b, c và d khoản 2 Điều 5 của Luật này.','giữa những người cùng giới tính.',clause=2)],
 [ev(H,'10','Việc kết hôn bị cấm trong những trường hợp sau đây:','2. Người mất năng lực hành vi dân sự;',minw=10),ev(H,'10','bố dượng với con riêng của vợ, mẹ kế với con riêng của chồng; 5. Giữa những người cùng giới tính.','cùng giới tính.',clause=5)],
 "Current: 'Nhà nước không thừa nhận' (HNGĐ 2014 Đ8.2). Superseded: 'cấm kết hôn giữa những người cùng giới tính' (HNGĐ 2000 Đ10.5). Doubt: sự khác biệt chủ yếu ở cách diễn đạt/pháp lý.")
add("civ-ver-010","Ngoài vợ hoặc chồng, những ai có quyền yêu cầu Tòa án giải quyết ly hôn hiện nay, và trong trường hợp nào?",
 "Cha, mẹ, người thân thích khác có quyền yêu cầu khi một bên vợ/chồng bị bệnh tâm thần hoặc bệnh khác mà không thể nhận thức, làm chủ hành vi, đồng thời là nạn nhân bạo lực gia đình do bên kia gây ra làm ảnh hưởng nghiêm trọng đến tính mạng, sức khỏe, tinh thần (Điều 51 khoản 2 Luật HNGĐ 2014).",
 ["cha, mẹ, người thân thích khác","nạn nhân của bạo lực gia đình"],
 [ev(M,'51','2. Cha, mẹ, người thân thích khác có quyền yêu cầu Tòa án giải quyết ly hôn','không thể',clause=2,minw=15),
  ev(M,'51','nhận thức, làm chủ được hành vi của mình, đồng thời là nạn nhân của bạo lực gia đình','sức khỏe, tinh thần của họ.',clause=2)],
 [ev(H,'85','1. Vợ, chồng hoặc cả hai người có quyền yêu cầu Tòa án giải quyết việc ly hôn.','giải quyết việc ly hôn.',clause=1)],
 "Current: thêm cha mẹ/người thân thích (HNGĐ 2014 Đ51.2). Superseded: chỉ vợ, chồng hoặc cả hai (HNGĐ 2000 Đ85.1). Distractor là quy định 'chỉ vợ chồng' (không có khoản tương đương).")
add("civ-ver-011","Hiện nay, khi một bên yêu cầu ly hôn và hòa giải tại Tòa án không thành, Tòa án cho ly hôn nếu có căn cứ nào?",
 "Nếu có căn cứ vợ/chồng có hành vi bạo lực gia đình hoặc vi phạm nghiêm trọng quyền, nghĩa vụ của vợ chồng làm hôn nhân lâm vào tình trạng trầm trọng, đời sống chung không thể kéo dài, mục đích hôn nhân không đạt được (Điều 56 khoản 1 Luật HNGĐ 2014).",
 ["bạo lực gia đình hoặc vi phạm nghiêm trọng quyền, nghĩa vụ"],
 [ev(M,'56','1. Khi vợ hoặc chồng yêu cầu ly hôn mà hòa giải tại Tòa án không thành','mục đích của hôn nhân không đạt được.',clause=1)],
 [ev(H,'89','1. Tòa án xem xét yêu cầu ly hôn, nếu xét thấy tình trạng trầm trọng','Tòa án quyết định cho ly hôn.',clause=1)],
 "Current: căn cứ cụ thể bạo lực gia đình/vi phạm nghiêm trọng quyền nghĩa vụ (HNGĐ 2014 Đ56.1). Superseded: chỉ cần tình trạng trầm trọng, đời sống chung không thể kéo dài (HNGĐ 2000 Đ89.1).")
add("civ-ver-012","Khi Tòa án chia tài sản chung của vợ chồng lúc ly hôn, lỗi của mỗi bên trong việc vi phạm quyền, nghĩa vụ vợ chồng có được tính đến không?",
 "Có. Tài sản chung được chia đôi nhưng có tính đến các yếu tố, trong đó có lỗi của mỗi bên trong vi phạm quyền, nghĩa vụ của vợ chồng (Điều 59 khoản 2 điểm d Luật HNGĐ 2014).",
 ["Lỗi của mỗi bên trong vi phạm quyền, nghĩa vụ của vợ chồng"],
 [ev(M,'59','c) Bảo vệ lợi ích chính đáng của mỗi bên trong sản xuất, kinh doanh và nghề nghiệp','Lỗi của mỗi bên trong vi phạm quyền, nghĩa vụ của vợ chồng.',clause=2)],
 [ev(H,'95','a) Tài sản chung của vợ chồng về nguyên tắc được chia đôi, nhưng có xem xét hoàn cảnh của mỗi bên','được coi như lao động có thu nhập;',clause=2)],
 "Current: có yếu tố 'lỗi' (HNGĐ 2014 Đ59.2.d). Superseded: danh sách yếu tố của HNGĐ 2000 Đ95.2.a không có yếu tố lỗi (distractor là quy định cũ liệt kê yếu tố không gồm lỗi).")
# ---- old-law (3)
add("civ-ver-013","Theo Bộ luật Dân sự 2005, khi sức khỏe bị xâm phạm mà các bên không thỏa thuận được thì mức bồi thường tổn thất tinh thần tối đa là bao nhiêu?",
 "Tối đa không quá ba mươi tháng lương tối thiểu do Nhà nước quy định (Điều 609 khoản 2 BLDS 2005).",
 ["ba mươi tháng lương tối thiểu"],
 [ev(O,'609','Mức bồi thường bù đắp tổn thất về tinh thần do các bên thoả thuận; nếu không thoả thuận được thì mức tối đa không quá ba mươi tháng','do Nhà nước quy định.',clause=2)],
 [ev(N,'590','Mức bồi thường bù đắp tổn thất về tinh thần do các bên thỏa thuận; nếu không thỏa thuận được thì mức tối đa cho một người có sức khỏe bị xâm phạm','do Nhà nước quy định.',clause=2)],
 "Old-law question. Answer from BLDS 2005 Đ609.2 (30 tháng lương tối thiểu); current BLDS 2015 Đ590.2 = 50 lần mức lương cơ sở.")
add("civ-ver-014","Theo Luật Hôn nhân và gia đình năm 2000, trong thời kỳ hôn nhân, vợ chồng có thể thỏa thuận chia tài sản chung trong những trường hợp nào?",
 "Khi hôn nhân tồn tại, vợ chồng đầu tư kinh doanh riêng, thực hiện nghĩa vụ dân sự riêng hoặc có lý do chính đáng khác thì có thể thỏa thuận chia tài sản chung; việc chia phải lập thành văn bản (Điều 29 khoản 1 Luật HNGĐ 2000).",
 ["đầu tư kinh doanh riêng, nghĩa vụ dân sự riêng hoặc lý do chính đáng khác"],
 [ev(H,'29','1. Khi hôn nhân tồn tại, trong trường hợp vợ chồng đầu tư kinh doanh riêng','yêu cầu Tòa án giải quyết.',clause=1)],
 [ev(M,'38','1. Trong thời kỳ hôn nhân, vợ chồng có quyền thỏa thuận chia một phần hoặc toàn bộ tài sản chung','yêu cầu Tòa án giải quyết.',clause=1)],
 "Old-law question. Answer from HNGĐ 2000 Đ29.1; current HNGĐ 2014 Đ38.1 cho phép thỏa thuận chia một phần hoặc toàn bộ tài sản chung (trừ Điều 42) mà không nêu điều kiện lý do.")
add("civ-ver-015","Theo Bộ luật Dân sự 2005, nếu các bên có thỏa thuận trả lãi nhưng không xác định rõ lãi suất hoặc có tranh chấp về lãi suất thì áp dụng lãi suất nào?",
 "Áp dụng lãi suất cơ bản do Ngân hàng Nhà nước công bố tương ứng với thời hạn vay tại thời điểm trả nợ (Điều 476 khoản 2 BLDS 2005).",
 ["lãi suất cơ bản do Ngân hàng Nhà nước công bố"],
 [ev(O,'476','nhưng không xác định rõ lãi suất hoặc có tranh chấp về lãi suất','tại thời điểm trả nợ.',clause=2)],
 [ev(N,'468','2. Trường hợp các bên có thỏa thuận về việc trả lãi, nhưng không xác định rõ lãi suất','tại thời điểm trả nợ.',clause=2)],
 "Old-law question. Answer from BLDS 2005 Đ476.2; current BLDS 2015 Đ468.2 = 50% mức lãi suất giới hạn (20%/năm) tức 10%/năm.")
json.dump(Q,open('/tmp/_v.json','w'),ensure_ascii=False)
print(len(Q))
for x in Q:
    for k in ('evidence','distractor_evidence'):
        for e in x[k]: print(x['id'],k[:3],e['file'][:8],e['article_id'],e['start_page'],e['end_page'],len(e['quote'].split()))
