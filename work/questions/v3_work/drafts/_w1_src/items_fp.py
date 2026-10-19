# -*- coding: utf-8 -*-
from items_nm import D0
ITEMS=[]
def add(**k): ITEMS.append(k)
NOTE='Câu false_premise: tiền đề sai, đáp án đúng phải bác tiền đề và dẫn Điều trong kho (context_evidence). expected_behavior: reject_premise = bác chế định/điều không tồn tại và không trả lời theo tiền đề; correct_premise = nêu lại quy định đúng (con số đúng nằm trong kho) và kết luận theo quy định đúng. Không có văn bản ngoài kho nào cần dẫn. '

add(id='w1-un-fp-01',sub='false_premise',dom='hon_nhan_gia_dinh',eb='reject_premise',
 q='Em và bạn trai chưa muốn ràng buộc lâu dài nên định đăng ký kết hôn có thời hạn 3 năm, hết hạn thì hôn nhân tự động chấm dứt, không cần ra Tòa ly hôn. Em nghe nói Luật Hôn nhân và gia đình 2014 có cho phép loại hôn nhân có thời hạn như vậy. Cho em hỏi thủ tục đăng ký hôn nhân có thời hạn ở UBND xã cần giấy tờ gì và tối đa được đăng ký bao nhiêu năm?',
 a='Tiền đề không đúng: không tìm thấy quy định trong các văn bản đã tra cứu về "hôn nhân có thời hạn" hay việc hôn nhân tự chấm dứt khi hết hạn. Theo Luật Hôn nhân và gia đình 2014, thời kỳ hôn nhân kéo dài từ ngày đăng ký kết hôn đến ngày chấm dứt hôn nhân (Điều 3 khoản 13); ly hôn là việc chấm dứt quan hệ vợ chồng theo bản án, quyết định có hiệu lực pháp luật của Tòa án (Điều 3 khoản 14; Điều 57 khoản 1); hôn nhân cũng chấm dứt khi vợ hoặc chồng chết (Điều 65). Vì vậy không có thủ tục đăng ký hôn nhân có thời hạn.',
 ctx=[('hn','3','Thời kỳ hôn nhân là khoảng thời gian tồn tại quan hệ vợ chồng, được tính từ ngày đăng ký kết hôn đến ngày chấm dứt hôn nhân.','13'),
      ('hn','3','Ly hôn là việc chấm dứt quan hệ vợ chồng theo bản án, quyết định có hiệu lực pháp luật của Tòa án.','14'),
      ('hn','65','Hôn nhân chấm dứt kể từ thời điểm vợ hoặc chồng chết.',None)],
 near=[('hn','57','Quan hệ hôn nhân chấm dứt kể từ ngày bản án, quyết định ly hôn của Tòa án có hiệu lực pháp luật.','1','Chỉ ra thời điểm chấm dứt hôn nhân là khi bản án ly hôn có hiệu lực, không có hết hạn tự động.')],
 kw=['hon nhan co thoi han','hop dong hon nhan','ket hon co thoi han','tu dong cham dut','dang ky ket hon co thoi han'],
 reason='Không có chế định hôn nhân có thời hạn trong toàn kho; các Điều về chấm dứt hôn nhân (Điều 3, 57, 65 HNGĐ) cho thấy hôn nhân chỉ chấm dứt khi ly hôn bằng bản án hoặc khi một bên chết.',
 date_rat=D0+'Luật HNGĐ 2014 đang có hiệu lực.',notes=NOTE)

add(id='w1-un-fp-02',sub='false_premise',dom='dan_su',eb='correct_premise',
 q='Ông nội tôi bị bệnh nặng, hồi đầu tháng 2/2025 ông nói miệng trước ba người hàng xóm làm chứng là để lại căn nhà cho bác cả. Sau đó ông qua cơn nguy kịch, giờ vẫn tỉnh táo minh mẫn. Tôi nghe nói theo BLDS 2015, di chúc miệng chỉ bị coi là hủy bỏ nếu sau 6 tháng người lập vẫn còn sống, vậy hiện mới gần 4 tháng thì di chúc miệng của ông vẫn còn hiệu lực đúng không?',
 a='Tiền đề sai về thời hạn. Điều 629 khoản 2 BLDS 2015 quy định sau 03 tháng, kể từ thời điểm di chúc miệng mà người lập di chúc còn sống, minh mẫn, sáng suốt thì di chúc miệng mặc nhiên bị hủy bỏ, không phải 06 tháng. Do đó với di chúc miệng lập đầu tháng 2/2025, đến ngày 2025-06-01 đã quá 03 tháng và ông vẫn còn sống, minh mẫn nên di chúc miệng đã mặc nhiên bị hủy bỏ.',
 ctx=[('blds','629','Sau 03 tháng, kể từ thời điểm di chúc miệng mà người lập di chúc còn sống, minh mẫn, sáng suốt thì di chúc miệng mặc nhiên bị hủy bỏ.','2')],
 near=[('blds','629','Trường hợp tính mạng một người bị cái chết đe dọa và không thể lập di chúc bằng văn bản thì có thể lập di chúc miệng.','1','Điều kiện lập di chúc miệng, cùng Điều chứa mốc 03 tháng.')],
 kw=['di chuc mieng','mac nhien bi huy bo','6 thang, ke tu thoi diem di chuc mieng','sau 06 thang'],
 reason='Mốc đúng (03 tháng) nằm ở Điều 629 khoản 2; không có điều nào nêu mốc 06 tháng cho di chúc miệng.',
 date_rat='Mốc chung 2025-06-01. Ngày này quan trọng vì di chúc miệng lập đầu tháng 2/2025 đã quá 03 tháng tại mốc nhưng chưa quá 06 tháng; BLDS 2015 đang có hiệu lực.',notes=NOTE+'Tiền đề sai (6 tháng) dẫn tới kết luận sai nếu không bác.')

add(id='w1-un-fp-03',sub='false_premise',dom='dan_su',eb='correct_premise',
 q='Bố tôi mất tháng 6/2022, để lại một mảnh đất và chiếc xe máy, anh em tôi đến giờ chưa chia vì lục đục. Chị cả nói theo BLDS 2015 thời hiệu để yêu cầu chia thừa kế là 10 năm đối với bất động sản và 30 năm đối với động sản, nên phải tới 2032 mới hết hạn chia mảnh đất. Chị nói vậy có đúng không, và khi hết thời hiệu thì mảnh đất thuộc về ai?',
 a='Tiền đề sai: Điều 623 khoản 1 BLDS 2015 quy định thời hiệu để người thừa kế yêu cầu chia di sản là 30 năm đối với bất động sản và 10 năm đối với động sản, kể từ thời điểm mở thừa kế (chị cả nói ngược). Với mảnh đất (bất động sản) thời hạn là 30 năm kể từ tháng 6/2022, tức đến tháng 6/2052; chiếc xe máy (động sản) là 10 năm, đến tháng 6/2032. Hết thời hạn này thì di sản thuộc về người thừa kế đang quản lý di sản đó; nếu không có người đang quản lý thì giải quyết theo điểm a, b khoản 1 Điều 623.',
 ctx=[('blds','623','Thời hiệu để người thừa kế yêu cầu chia di sản là 30 năm đối với bất động sản, 10 năm đối với động sản, kể từ thời điểm mở thừa kế.','1')],
 near=[('blds','623','Thời hiệu để người thừa kế yêu cầu xác nhận quyền thừa kế của mình hoặc bác bỏ quyền thừa kế của người khác là 10 năm, kể từ thời điểm mở thừa kế.','2','Cùng Điều, thời hiệu 10 năm cho yêu cầu xác nhận/bác bỏ quyền thừa kế, dễ bị nhầm với thời hiệu chia di sản.')],
 kw=['thoi hieu de nguoi thua ke yeu cau chia di san','30 nam doi voi bat dong san','10 nam doi voi bat dong san','thoi hieu thua ke'],
 reason='Điều 623 khoản 1 cho đúng con số (30 năm bất động sản, 10 năm động sản); không điều nào nêu 10 năm cho bất động sản.',
 date_rat='Mốc chung 2025-06-01. Di sản mở thừa kế tháng 6/2022 nên chịu BLDS 2015 (hiệu lực 2017-01-01), không có bẫy chuyển tiếp với BLDS 2005.',notes=NOTE+'Tiền đề đảo ngược con số. Khoản 2 cùng Điều (10 năm) là bẫy nhiễu.')

add(id='w1-un-fp-04',sub='false_premise',dom='dan_su',eb='correct_premise',
 q='Cha tôi mất tháng 1/2025, để lại căn nhà nhưng còn khoản nợ ngân hàng khá lớn. Tôi không muốn nhận phần của mình nên định làm văn bản từ chối. Có người bảo theo Điều 620 BLDS 2015 thì phải từ chối trong vòng 6 tháng kể từ ngày cha mất, quá hạn thì coi như đã nhận di sản. Anh chị em tôi chưa họp chia gì cả. Vậy tôi chỉ còn kịp đến hết tháng 6 phải không, và văn bản từ chối phải gửi cho ai?',
 a='Tiền đề sai: Điều 620 BLDS 2015 không đặt thời hạn 6 tháng. Việc từ chối nhận di sản phải được lập thành văn bản và gửi đến người quản lý di sản, những người thừa kế khác, người được giao nhiệm vụ phân chia di sản để biết (khoản 2) và phải được thể hiện trước thời điểm phân chia di sản (khoản 3). Cũng lưu ý khoản 1: không được từ chối nếu việc từ chối nhằm trốn tránh việc thực hiện nghĩa vụ tài sản của mình đối với người khác. Không tìm thấy quy định trong các văn bản đã tra cứu về việc quá 6 tháng thì coi như đã nhận.',
 ctx=[('blds','620','Việc từ chối nhận di sản phải được thể hiện trước thời điểm phân chia di sản.','3'),
      ('blds','620','Việc từ chối nhận di sản phải được lập thành văn bản và gửi đến người quản lý di sản, những người thừa kế khác, người được giao nhiệm vụ phân chia di sản để biết.','2')],
 near=[('blds','620','Người thừa kế có quyền từ chối nhận di sản, trừ trường hợp việc từ chối nhằm trốn tránh việc thực hiện nghĩa vụ tài sản của mình đối với người khác.','1','Hạn chế quyền từ chối khi nhằm trốn tránh nghĩa vụ tài sản, liên quan đến khoản nợ trong tình huống.')],
 kw=['tu choi nhan di san','6 thang ke tu ngay','coi nhu da nhan di san','truoc thoi diem phan chia di san'],
 reason='Điều 620 chỉ có mốc "trước thời điểm phân chia di sản", không có hạn 6 tháng hay cơ chế mặc nhiên coi là đã nhận.',
 date_rat=D0+'BLDS 2015 đang có hiệu lực; cha mất tháng 1/2025.',notes=NOTE+'Có thêm chi tiết nhiễu về nợ, khoản 1 Điều 620 là điểm cần lưu ý.')

add(id='w1-un-fp-05',sub='false_premise',dom='hon_nhan_gia_dinh',eb='correct_premise',
 q='Vợ chồng tôi cưới được 5 năm, hai bên muốn chia đôi căn hộ và số tiền tiết kiệm để mỗi người tự quản lý phần của mình nhưng vẫn sống chung, không ly hôn. Chồng tôi nói theo Luật Hôn nhân và gia đình thì trong thời kỳ hôn nhân vợ chồng chỉ chia được tài sản chung khi có bản án của Tòa án, thỏa thuận ở ngoài không có giá trị. Anh nói vậy có đúng không, và nếu tự thỏa thuận thì có bắt buộc phải công chứng không?',
 a='Tiền đề sai. Theo Điều 38 khoản 1 Luật HNGĐ 2014, trong thời kỳ hôn nhân vợ chồng có quyền thỏa thuận chia một phần hoặc toàn bộ tài sản chung (trừ trường hợp Điều 42); chỉ khi không thỏa thuận được thì mới có quyền yêu cầu Tòa án giải quyết. Thỏa thuận phải lập thành văn bản; văn bản này được công chứng theo yêu cầu của vợ chồng hoặc theo quy định của pháp luật (khoản 2). Như vậy không bắt buộc phải có bản án; công chứng không phải lúc nào cũng bắt buộc nhưng cần nếu pháp luật có quy định hoặc hai bên yêu cầu.',
 ctx=[('hn','38','Trong thời kỳ hôn nhân, vợ chồng có quyền thỏa thuận chia một phần hoặc toàn bộ tài sản chung, trừ trường hợp quy định tại Điều 42 của Luật này; nếu không thỏa thuận được thì có quyền yêu cầu Tòa án giải quyết.','1'),
      ('hn','38','Thỏa thuận về việc chia tài sản chung phải lập thành văn bản. Văn bản này được công chứng theo yêu cầu của vợ chồng hoặc theo quy định của pháp luật.','2')],
 kw=['chia tai san chung trong thoi ky hon nhan','phai co ban an cua toa an','thoa thuan chia tai san chung','tai san chung trong thoi ky hon nhan'],
 reason='Điều 38 HNGĐ cho phép thỏa thuận chia tài sản chung; không có điều nào bắt buộc phải có bản án mới được chia trong thời kỳ hôn nhân.',
 date_rat=D0+'Luật HNGĐ 2014 đang có hiệu lực.',notes=NOTE+'Câu hỏi có hai ý: bác tiền đề và trả lời việc công chứng theo khoản 2.')

add(id='w1-un-fp-06',sub='false_premise',dom='dan_su',eb='reject_premise',
 q='Vợ chồng tôi đều ngoài 60, có ba người con, muốn lập chung một bản di chúc duy nhất để lại nhà đất và sổ tiết kiệm, hai vợ chồng cùng ký, ai mất trước thì phần của người đó có hiệu lực. Tôi đọc thấy có người nói Bộ luật Dân sự 2015 vẫn cho phép "di chúc chung của vợ, chồng" như BLDS 2005, chỉ cần đi công chứng. Cho tôi hỏi điều nào của BLDS 2015 quy định việc này và thủ tục lập thế nào?',
 a='Tiền đề không đúng: không tìm thấy trong BLDS 2015 một điều nào về "di chúc chung của vợ, chồng". BLDS 2015 xác định di chúc là sự thể hiện ý chí của cá nhân (Điều 624) và người thành niên có quyền lập di chúc để định đoạt tài sản của mình (Điều 625 khoản 1), nên mỗi người lập di chúc riêng. Quy định "di chúc chung của vợ, chồng" (Điều 663 BLDS 2005) thuộc văn bản đã hết hiệu lực từ ngày 2017-01-01 nên không áp dụng cho việc lập di chúc năm 2025.',
 ctx=[('blds','624','Di chúc là sự thể hiện ý chí của cá nhân nhằm chuyển tài sản của mình cho người khác sau khi chết.',None),
      ('blds','625','Người thành niên có đủ điều kiện theo quy định tại điểm a khoản 1 Điều 630 của Bộ luật này có quyền lập di chúc để định đoạt tài sản của mình.','1')],
 near=[('blds05','663','Vợ, chồng có thể lập di chúc chung để định đoạt tài sản chung.',None,'BLDS 2005 (hết hiệu lực 2016-12-31) có quy định này; là điều gây nhiễu, không còn áp dụng.')],
 kw=['di chuc chung','di chuc chung cua vo, chong','vo chong lap di chuc chung'],
 reason='"Di chúc chung" chỉ có 7 hit và đều ở BLDS 2005 (dist_33, hết hiệu lực 2016-12-31); BLDS 2015 không có.',
 date_rat='Mốc chung 2025-06-01. BLDS 2005 hết hiệu lực từ 2017-01-01, nên điều gây nhiễu (Điều 663) không còn áp dụng cho di chúc lập sau mốc.',notes=NOTE+'Bẫy phiên bản: kho có BLDS 2005 với quy định này.')

add(id='w1-un-fp-07',sub='false_premise',dom='dan_su',eb='correct_premise',
 q='Bố tôi mất, để lại khoản nợ ngân hàng 2 tỷ đồng trong khi toàn bộ di sản chỉ là căn nhà giá khoảng 600 triệu. Ngân hàng gọi ba anh em tôi lên yêu cầu phải trả đủ 2 tỷ, kể cả phải bán tài sản riêng của mỗi người, vì họ nói theo Điều 615 BLDS nghĩa vụ của người chết được những người thừa kế kế thừa vô hạn. Ngân hàng nói như vậy có đúng không?',
 a='Tiền đề sai. Điều 615 khoản 1 BLDS 2015 quy định những người hưởng thừa kế có trách nhiệm thực hiện nghĩa vụ tài sản trong phạm vi di sản do người chết để lại, trừ trường hợp có thỏa thuận khác; nếu di sản đã chia thì mỗi người thừa kế thực hiện nghĩa vụ tương ứng nhưng không vượt quá phần tài sản mình đã nhận (khoản 3). Do đó không phải kế thừa vô hạn: phần nợ vượt giá trị di sản không buộc phải trả bằng tài sản riêng của người thừa kế, trừ khi các bên có thỏa thuận khác.',
 ctx=[('blds','615','Những người hưởng thừa kế có trách nhiệm thực hiện nghĩa vụ tài sản trong phạm vi di sản do người chết để lại, trừ trường hợp có thỏa thuận khác.','1'),
      ('blds','615','Trường hợp di sản đã được chia thì mỗi người thừa kế thực hiện nghĩa vụ tài sản do người chết để lại tương ứng nhưng không vượt quá phần tài sản mà mình đã nhận, trừ trường hợp có thỏa thuận khác.','3')],
 kw=['nghia vu tai san do nguoi chet de lai','ke thua vo han','trong pham vi di san','khong vuot qua phan tai san'],
 reason='Điều 615 giới hạn trách nhiệm trong phạm vi di sản; không có điều nào quy định trách nhiệm vô hạn của người thừa kế.',
 date_rat=D0+'BLDS 2015 đang có hiệu lực.',notes=NOTE)

add(id='w1-un-fp-08',sub='false_premise',dom='hon_nhan_gia_dinh',eb='correct_premise',
 q='Tôi ly hôn năm 2020, chồng cũ cấp dưỡng 3 triệu đồng mỗi tháng nuôi con gái. Hôm qua anh ấy nhắn là theo Luật Hôn nhân và gia đình, nghĩa vụ cấp dưỡng của cha mẹ chỉ kéo dài đến khi con đủ 16 tuổi, mà cháu vừa tròn 16 tuổi hồi tháng 5/2025 nên từ tháng 6 anh dừng chuyển. Cháu đang học lớp 10 và chưa đi làm. Anh nói vậy có đúng luật không?',
 a='Tiền đề sai. Điều 110 Luật HNGĐ 2014 quy định cha, mẹ có nghĩa vụ cấp dưỡng cho con chưa thành niên, con đã thành niên không có khả năng lao động và không có tài sản để tự nuôi mình khi không sống chung với con. Người chưa thành niên là người chưa đủ 18 tuổi (Điều 21 khoản 1 BLDS 2015), nên mốc 16 tuổi không có trong quy định. Nghĩa vụ cấp dưỡng chấm dứt trong các trường hợp ở Điều 118 (ví dụ người được cấp dưỡng đã thành niên và có khả năng lao động hoặc có tài sản để tự nuôi mình, được nhận làm con nuôi, một bên chết...), không có trường hợp "đủ 16 tuổi". Với con 16 tuổi, chưa đi làm, nghĩa vụ cấp dưỡng vẫn còn.',
 ctx=[('hn','110','Cha, mẹ có nghĩa vụ cấp dưỡng cho con chưa thành niên, con đã thành niên không có khả năng lao động và không có tài sản để tự nuôi mình trong trường hợp không sống chung với con',None),
      ('blds','21','Người chưa thành niên là người chưa đủ mười tám tuổi.','1'),
      ('hn','118','Người được cấp dưỡng đã thành niên và có khả năng lao động hoặc có tài sản để tự nuôi mình;','1')],
 kw=['cap duong den khi con du 16 tuoi','du 16 tuoi','cham dut nghia vu cap duong','con chua thanh nien'],
 reason='Điều 110 và 118 HNGĐ cùng Điều 21 BLDS cho thấy cấp dưỡng đối với con chưa thành niên (dưới 18 tuổi); không có mốc 16 tuổi. Cụm "đủ 16 tuổi" có nhiều hit nhưng thuộc ngữ cảnh khác (BLHS, lao động, nuôi con nuôi...), không liên quan chấm dứt cấp dưỡng.',
 date_rat='Mốc chung 2025-06-01; tình huống xảy ra tháng 5-6/2025.',notes=NOTE+'Nhiễu: HNGĐ Điều 82 khoản 2 cũng quy định cha mẹ không trực tiếp nuôi phải cấp dưỡng.')
