# -*- coding: utf-8 -*-
from items_nm import REF,D0,NOTE_SRC,src
ITEMS=[]
def add(**k): ITEMS.append(k)

add(id='w1-un-nm-08',sub='near_miss',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Tôi là công nhân, thu nhập vài triệu một tháng, bị chồng đánh đập nhiều năm nay và muốn ly hôn nhưng không có tiền thuê luật sư. Nghe nói có Trung tâm trợ giúp pháp lý của nhà nước giúp miễn phí. Trường hợp của tôi có thuộc diện được trợ giúp không, cần giấy tờ gì để chứng minh, và luật sư của Trung tâm có đại diện tôi ra Tòa trong vụ ly hôn không?',
 a=REF+': đối tượng được trợ giúp pháp lý miễn phí, hồ sơ chứng minh và hình thức trợ giúp (đại diện tại Tòa) trong vụ ly hôn. Kho chỉ có quy định về quyền yêu cầu ly hôn và căn cứ ly hôn do bạo lực gia đình (Luật HNGĐ Điều 51, 56), không có Luật Trợ giúp pháp lý.',
 kw=['tro giup phap ly','luat tro giup phap ly','trung tam tro giup phap ly','nguoi duoc tro giup','luat su'],
 near=[('hn','51','Vợ, chồng hoặc cả hai người có quyền yêu cầu Tòa án giải quyết ly hôn.','1','Quyền yêu cầu ly hôn; không nói về hỗ trợ pháp lý miễn phí.'),
       ('hn','56','vợ, chồng có hành vi bạo lực gia đình hoặc vi phạm nghiêm trọng quyền, nghĩa vụ của vợ, chồng','1','Căn cứ ly hôn do bạo lực gia đình; không có hỗ trợ pháp lý.')],
 reason='"Trợ giúp pháp lý" chỉ có vài hit, ở Luật Khiếu nại và các Nghị định xử phạt vi phạm hành chính về lao động, trong ngữ cảnh khác (tổ chức trợ giúp pháp lý được nhắc kèm khiếu nại / tổ chức); không có quy định về đối tượng hay hình thức trợ giúp pháp lý cho người ly hôn.',
 ext=src('Luật Trợ giúp pháp lý 11/2017/QH14','11/2017/QH14','Điều 7 (người được trợ giúp pháp lý, trong đó người có khó khăn về tài chính gồm nạn nhân bạo lực gia đình)','https://hethongphapluat.com/luat-tro-giup-phap-ly-2017/dieu-7','Người được trợ giúp pháp lý: ... người có khó khăn về tài chính, bao gồm ... nạn nhân bạo lực gia đình ...','low','Chưa xác minh hình thức "đại diện tại Tòa" và điều kiện thu nhập; chỉ dùng làm gợi ý.'),
 date_rat=D0+'Luật TGPL 2017 có hiệu lực từ 2018-01-01.',
 notes=NOTE_SRC+'Confidence low cho phần hình thức trợ giúp ngoài kho.',conf='low')

add(id='w1-un-nm-09',sub='near_miss',dom='dan_su',eb='refuse',
 q='Chồng tôi làm công nhân may, đóng bảo hiểm xã hội được 12 năm 8 tháng thì mất vì bệnh hồi đầu năm 2025. Nhà còn tôi 38 tuổi, con gái 10 tuổi và mẹ chồng 72 tuổi ở quê. Tôi nghe nói thân nhân được nhận trợ cấp tuất, vậy trong nhà ai được nhận, nhận hằng tháng hay một lần, và số tiền được tính thế nào? Tôi có phải chia khoản này cho mẹ chồng như chia di sản không?',
 a=REF+': điều kiện, đối tượng thân nhân và mức trợ cấp tuất bảo hiểm xã hội, cũng như việc trợ cấp tuất có phải di sản thừa kế hay không. Kho chỉ có quy định của BLDS về hàng thừa kế và người thừa kế không phụ thuộc di chúc; không có Luật Bảo hiểm xã hội.',
 kw=['tro cap tuat','tuat','luat bao hiem xa hoi','thoi gian dong bao hiem xa hoi','than nhan'],
 near=[('blds','651','Hàng thừa kế thứ nhất gồm: vợ, chồng, cha đẻ, mẹ đẻ, cha nuôi, mẹ nuôi, con đẻ, con nuôi của người chết','1','Xác định hàng thừa kế đối với di sản, không phải đối tượng hưởng trợ cấp tuất bảo hiểm xã hội.'),
       ('blds','644','Con chưa thành niên, cha, mẹ, vợ, chồng','1','Người thừa kế không phụ thuộc nội dung di chúc, không phải thân nhân hưởng tuất.'),
       ('blds','612','Di sản bao gồm tài sản riêng của người chết, phần tài sản của người chết trong tài sản chung với người khác.',None,'Định nghĩa di sản; không nói trợ cấp tuất có thuộc di sản hay không.')],
 reason='"Trợ cấp tuất" và "tuất" 0 hit. "Bảo hiểm xã hội" có nhiều hit nhưng chỉ trong BLLĐ, NĐ lao động, NĐ xử phạt (nghĩa vụ đóng của người lao động/doanh nghiệp), không có chế độ tử tuất.',
 ext=src('Luật Bảo hiểm xã hội 58/2014/QH13','58/2014/QH13','Điều 66-69: trợ cấp mai táng, các trường hợp và mức trợ cấp tuất hằng tháng (Điều 67, 68), trợ cấp tuất một lần (Điều 69)','https://hethongphapluat.com/luat-bao-hiem-xa-hoi-2014/dieu-67','Điều 67: người tham gia đã đóng BHXH đủ 15 năm trở lên ... thân nhân được hưởng trợ cấp tuất hằng tháng','medium','Điều 67 xác nhận qua nguồn phụ; Điều 68, 69 theo hiểu biết, chưa kiểm chứng. Với 12 năm 8 tháng (dưới 15 năm) nhiều khả năng thuộc trợ cấp tuất một lần; người duyệt kiểm tra trước khi viết đáp án đầy đủ. Luật BHXH 2024 (41/2024/QH15) có hiệu lực 2025-07-01, sau mốc.'),
 date_rat=D0+'Người tham gia BHXH mất đầu 2025, Luật BHXH 2014 áp dụng; Luật BHXH 2024 chỉ có hiệu lực 2025-07-01 sau mốc.',
 notes=NOTE_SRC+'Bẫy ngày và bẫy hàng thừa kế BLDS.')

add(id='w1-un-nm-10',sub='near_miss',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Tôi ly hôn từ năm 2017, bản án buộc chồng cũ cấp dưỡng 2 triệu đồng mỗi tháng cho con đến khi cháu đủ 18 tuổi. Mấy năm đầu anh ấy còn đưa lẻ tẻ, từ 2020 thì bỏ hẳn. Năm nay 2025 tôi mới đi nộp đơn yêu cầu thi hành án. Như vậy tôi có bị hết thời hạn yêu cầu thi hành án không, và nếu còn thì được đòi những khoản cấp dưỡng của những năm nào?',
 a=REF+': thời hiệu yêu cầu thi hành án đối với nghĩa vụ cấp dưỡng định kỳ và cách tính theo từng kỳ. Kho chỉ có Điều 107-119 Luật HNGĐ về nghĩa vụ cấp dưỡng, mức cấp dưỡng, chấm dứt cấp dưỡng, không có Luật Thi hành án dân sự.',
 kw=['thoi hieu yeu cau thi hanh an','thoi hieu thi hanh an','thi hanh an dan su','yeu cau thi hanh an','cap duong dinh ky'],
 near=[('hn','118','Nghĩa vụ cấp dưỡng chấm dứt trong các trường hợp sau đây',None,'Các trường hợp chấm dứt nghĩa vụ cấp dưỡng, không phải thời hiệu thi hành án.'),
       ('hn','116','Khi có lý do chính đáng, mức cấp dưỡng có thể thay đổi.','2','Thay đổi mức cấp dưỡng, không về thời hiệu đòi.'),
       ('blds','149','Thời hiệu là thời hạn do luật quy định mà khi kết thúc thời hạn đó thì phát sinh hậu quả pháp lý đối với chủ thể theo điều kiện do luật quy định.','1','Khái niệm chung về thời hiệu, không có thời hiệu yêu cầu thi hành án.'),
       ('ttm','66','bên được thi hành phán quyết trọng tài có quyền làm đơn yêu cầu Cơ quan thi hành án dân sự có thẩm quyền thi hành phán quyết trọng tài','1','Thi hành phán quyết trọng tài thương mại, không phải bản án cấp dưỡng và không có thời hiệu yêu cầu.')],
 reason='"Thời hiệu yêu cầu thi hành án" 0 hit; "thời hiệu thi hành án" chỉ có 4 hit trong BLHS (tình tiết của tội không chấp hành án, hình sự); "thi hành án dân sự" chỉ ở Luật Trọng tài thương mại và NĐ 63/2011 (thi hành phán quyết trọng tài, Điều 66, 67), không có thời hiệu yêu cầu thi hành bản án, quyết định của Tòa án. BLDS Điều 149-157 nói về thời hiệu nói chung, không có thời hiệu thi hành bản án.',
 ext=src('Luật Thi hành án dân sự 26/2008/QH12 (sửa đổi 64/2014/QH13)','26/2008/QH12','Điều 30 khoản 1 (thời hiệu yêu cầu thi hành án 05 năm kể từ ngày bản án có hiệu lực; nghĩa vụ định kỳ như cấp dưỡng tính từng kỳ từ ngày đến hạn)','https://hethongphapluat.com/luat-thi-hanh-an-dan-su-2008/dieu-30','05 năm, kể từ ngày bản án, quyết định có hiệu lực pháp luật; ... nghĩa vụ định kỳ ... tính cho từng kỳ hạn, kể từ ngày nghĩa vụ đến hạn','medium','Chi tiết về nghĩa vụ định kỳ lấy từ tóm tắt nguồn phụ; cần kiểm tra nguyên văn.'),
 date_rat=D0+'Luật THADS 2008 (sửa đổi 2014) còn hiệu lực.',
 notes=NOTE_SRC+'Bẫy: BLDS Điều 149 về thời hiệu nói chung.')

add(id='w1-un-nm-11',sub='near_miss',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Tôi là người Việt Nam, chồng tôi quốc tịch Hàn Quốc, mới sinh con ở bệnh viện tại TP.HCM hồi tháng 4/2025. Lúc đi khai sinh, vợ chồng tôi bất đồng chưa thống nhất chọn quốc tịch cho bé nên cán bộ bảo về thỏa thuận xong quay lại. Nếu hai bên vẫn không thỏa thuận được thì bé sẽ mang quốc tịch nào?',
 a=REF+': quốc tịch của trẻ em sinh ra tại Việt Nam có một bên cha mẹ là công dân Việt Nam, người kia là công dân nước ngoài khi cha mẹ không thỏa thuận được. Kho có Luật Hộ tịch (Điều 14, 36) chỉ nêu việc xác định quốc tịch theo pháp luật về quốc tịch và yêu cầu nộp văn bản thỏa thuận, nhưng không có Luật Quốc tịch.',
 kw=['luat quoc tich','tre em sinh ra','khong thoa thuan duoc','thoa thuan cua cha, me ve viec chon quoc tich','chon quoc tich cho con'],
 near=[('ht','14','Việc xác định quốc tịch, dân tộc, họ của người được khai sinh được thực hiện theo quy định của pháp luật về quốc tịch Việt Nam và pháp luật dân sự.','2','Chỉ viện dẫn sang pháp luật về quốc tịch; không nêu quốc tịch mặc định.'),
       ('ht','36','Trường hợp cha hoặc mẹ hoặc cả cha và mẹ là người nước ngoài thì phải nộp văn bản thỏa thuận của cha, mẹ về việc chọn quốc tịch cho con.','1','Yêu cầu nộp văn bản thỏa thuận, không nói trường hợp không thỏa thuận được.')],
 reason='"Luật quốc tịch" chỉ xuất hiện 3 lần như câu viện dẫn (BLDS, Luật Hộ tịch Điều 1, Luật Viên chức 2025); cụm "chọn quốc tịch cho con" chỉ có ở Luật Hộ tịch Điều 36 (yêu cầu nộp văn bản thỏa thuận). Không có điều nào quy định quốc tịch của trẻ khi cha mẹ không thỏa thuận được.',
 ext=src('Luật Quốc tịch Việt Nam 24/2008/QH12','24/2008/QH12','Điều 16 khoản 2','https://hethongphapluat.com/luat-quoc-tich-viet-nam-2008/dieu-16','Trường hợp trẻ em được sinh ra trên lãnh thổ Việt Nam mà cha mẹ không thỏa thuận được việc lựa chọn quốc tịch cho con thì trẻ em đó có quốc tịch Việt Nam.','medium','Luật Quốc tịch 2008 được sửa đổi bởi 56/2014/QH13; chưa kiểm tra xem Điều 16 có bị sửa. Quốc tịch Hàn Quốc của bé theo pháp luật Hàn Quốc, ngoài phạm vi.'),
 date_rat=D0+'Luật Quốc tịch 2008 (sửa đổi 2014) có hiệu lực; sự kiện tháng 4/2025.',
 notes=NOTE_SRC+'Bẫy: Luật Hộ tịch Điều 14, 36 nhắc đến quốc tịch của trẻ nhưng chỉ chuyển dẫn.')

add(id='w1-un-nm-12',sub='near_miss',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Vợ chồng tôi đang làm thủ tục ly hôn ở Tòa, thì tôi phát hiện chồng đang rao bán căn nhà mua lúc đã cưới, đứng tên một mình anh ấy, để lấy tiền gấp. Tôi muốn nhờ Tòa chặn việc mua bán này trước khi kịp bán. Thủ tục xin Tòa áp dụng biện pháp khẩn cấp tạm thời thế nào, nộp đơn kèm giấy tờ gì, Tòa phải xem xét trong bao lâu và tôi có phải gửi một khoản tiền bảo đảm không?',
 a=REF+': thủ tục yêu cầu Tòa án áp dụng biện pháp khẩn cấp tạm thời trong vụ án dân sự (cấm chuyển dịch quyền về tài sản), thời hạn xem xét và nghĩa vụ bảo đảm. Kho chỉ có Luật HNGĐ về định đoạt tài sản chung (Điều 35) và Luật Trọng tài thương mại về biện pháp khẩn cấp tạm thời trong tố tụng trọng tài, không áp dụng cho vụ ly hôn.',
 kw=['bien phap khan cap tam thoi','cam chuyen dich quyen ve tai san','ngan chan chuyen dich','bo luat to tung dan su','tien bao dam'],
 near=[('hn','35','Việc định đoạt tài sản chung phải có sự thỏa thuận bằng văn bản của vợ chồng trong những trường hợp sau đây','2','Quy định điều kiện định đoạt tài sản chung, không có cơ chế Tòa án ngăn chặn.'),
       ('ttm','49','Theo yêu cầu của một trong các bên, Hội đồng trọng tài có thể áp dụng một hoặc một số biện pháp khẩn cấp tạm thời đối với các bên tranh chấp.','1','Biện pháp khẩn cấp tạm thời trong tố tụng trọng tài thương mại, không phải trong vụ án ly hôn tại Tòa án.'),
       ('hn','38','Trong thời kỳ hôn nhân, vợ chồng có quyền thỏa thuận chia một phần hoặc toàn bộ tài sản chung','1','Chia tài sản chung trong thời kỳ hôn nhân, không phải ngăn chặn chuyển dịch.')],
 reason='"Biện pháp khẩn cấp tạm thời" có hơn 60 hit nhưng đều thuộc Luật Trọng tài thương mại 2010 và NĐ 63/2011, áp dụng cho tranh chấp thương mại tại trọng tài; không có điều nào cho vụ án dân sự/hôn nhân tại Tòa án. "Cấm chuyển dịch quyền về tài sản" chỉ ở Luật Trọng tài.',
 ext=src('Bộ luật Tố tụng dân sự 92/2015/QH13','92/2015/QH13','Điều 111 (quyền yêu cầu áp dụng biện pháp khẩn cấp tạm thời), Điều 114 (các biện pháp khẩn cấp tạm thời, trong đó có cấm chuyển dịch quyền về tài sản), Điều 136 (buộc thực hiện biện pháp bảo đảm)','https://hethongphapluat.com/bo-luat-to-tung-dan-su-2015/dieu-111','Trong quá trình giải quyết vụ án, đương sự ... có quyền yêu cầu Tòa án đang giải quyết vụ án đó áp dụng một hoặc nhiều biện pháp khẩn cấp tạm thời','medium','Tiêu đề Điều 111, 114, 136 xác nhận qua nguồn phụ; thời hạn xem xét chưa kiểm chứng.'),
 date_rat=D0+'BLTTDS 2015 có hiệu lực.',
 notes=NOTE_SRC+'Bẫy: Luật Trọng tài thương mại Điều 48-52 có cùng cụm từ nên rất dễ bị truy xuất nhầm.')

add(id='w1-un-nm-13',sub='near_miss',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Tôi nộp đơn xin ly hôn và Tòa thụ lý hồi tháng 2/2025, hai bên đã hòa giải không thành, đang chờ ngày mở phiên tòa thì tuần trước chồng tôi mất vì tai nạn giao thông. Về mặt thủ tục, Tòa án sẽ xử lý vụ án đang thụ lý này thế nào: đình chỉ hay tiếp tục xét xử, ra loại văn bản gì, và tôi có thể khiếu nại văn bản đó trong bao lâu?',
 a=REF+': hậu quả tố tụng khi đương sự trong vụ án ly hôn chết (đình chỉ giải quyết vụ án, thời hạn kháng cáo/kháng nghị quyết định đình chỉ). Kho chỉ có BLDS Điều 655 (vợ, chồng đang xin ly hôn mà bản án chưa có hiệu lực thì người còn sống vẫn được thừa kế) và HNGĐ Điều 57; không có BLTTDS.',
 kw=['dinh chi giai quyet vu an','dinh chi giai quyet','nguyen don chet','quyet dinh dinh chi','bo luat to tung dan su'],
 near=[('blds','655','Trường hợp vợ, chồng xin ly hôn mà chưa được hoặc đã được Tòa án cho ly hôn bằng bản án hoặc quyết định chưa có hiệu lực pháp luật, nếu một người chết thì người còn sống vẫn được thừa kế di sản.','2','Chỉ giải quyết quyền thừa kế của người còn sống; không nói Tòa án đình chỉ hay tiếp tục vụ ly hôn.'),
       ('hn','57','Quan hệ hôn nhân chấm dứt kể từ ngày bản án, quyết định ly hôn của Tòa án có hiệu lực pháp luật.','1','Thời điểm chấm dứt hôn nhân bằng ly hôn; không nói trường hợp một bên chết giữa chừng.')],
 reason='"Đình chỉ giải quyết vụ án" chỉ có 1 hit (Luật Khiếu nại, về vụ án hành chính đã có quyết định đình chỉ); "đình chỉ giải quyết" còn lại là đình chỉ giải quyết tranh chấp bằng trọng tài (Luật Trọng tài thương mại), khác bản chất; "nguyên đơn chết" 0 hit. BLDS Điều 655 trả lời quyền thừa kế chứ không trả lời số phận vụ án.',
 ext=src('Bộ luật Tố tụng dân sự 92/2015/QH13','92/2015/QH13','Điều 217 khoản 1 điểm a (đình chỉ giải quyết vụ án khi nguyên đơn hoặc bị đơn là cá nhân đã chết mà quyền, nghĩa vụ của họ không được thừa kế)','https://hethongphapluat.com/bo-luat-to-tung-dan-su-2015/khoan-1-dieu-217','Nguyên đơn hoặc bị đơn là cá nhân đã chết mà quyền, nghĩa vụ của họ không được thừa kế','low','Điểm a khoản 1 Điều 217 xác nhận qua nguồn phụ; việc áp dụng cho vụ ly hôn (quan hệ nhân thân), thời hạn khiếu nại/kháng cáo quyết định đình chỉ chưa kiểm chứng.'),
 date_rat=D0+'BLTTDS 2015 có hiệu lực.',
 notes=NOTE_SRC+'Bẫy: BLDS Điều 655 gần như trả lời nhưng chỉ về thừa kế, không về tố tụng. Câu hỏi cố ý giới hạn vào thủ tục.',conf='low')

add(id='w1-un-nm-14',sub='near_miss',dom='dan_su',eb='refuse',
 q='Ông ngoại tôi 88 tuổi đang sống với dì tôi ở Hà Nội, muốn lập di chúc để lại mảnh đất vườn ở Nghệ An cho tôi. Văn phòng công chứng gần nhà dì ở Hà Nội từ chối vì nói đất ở tỉnh khác thì phải ra Nghệ An công chứng. Họ nói vậy có đúng không? Và sau này khi ông mất, hợp đồng tặng cho hoặc văn bản khai nhận di sản liên quan mảnh đất đó thì công chứng ở đâu?',
 a=REF+': phạm vi địa bàn công chứng giao dịch bất động sản và các ngoại lệ (di chúc, văn bản từ chối nhận di sản). Kho chỉ có BLDS về di chúc có công chứng (Điều 635, 636, 639), không có Luật Công chứng.',
 kw=['luat cong chung','pham vi cong chung','to chuc hanh nghe cong chung','tinh nuoi co bat dong san','cong chung vien'],
 near=[('blds','635','Người lập di chúc có thể yêu cầu công chứng hoặc chứng thực bản di chúc.',None,'Chỉ nói quyền yêu cầu công chứng di chúc, không nói địa bàn công chứng.'),
       ('blds','636','Việc lập di chúc tại tổ chức hành nghề công chứng hoặc Ủy ban nhân dân cấp xã phải tuân theo thủ tục sau đây',None,'Thủ tục lập di chúc tại nơi công chứng, không về phạm vi địa bàn.'),
       ('blds','639','Người lập di chúc có thể yêu cầu công chứng viên tới chỗ ở của mình để lập di chúc.','1','Công chứng viên tới chỗ ở; không về giới hạn tỉnh/thành nơi có bất động sản.')],
 reason='"Luật công chứng" 0 hit; "tổ chức hành nghề công chứng" 6 hit chỉ trong BLDS, đều ở phần di chúc/hợp đồng, không có Điều nào về phạm vi địa bàn công chứng bất động sản.',
 ext=src('Luật Công chứng 51/2014/QH13','51/2014/QH13','Điều 42 khoản 1 (công chứng hợp đồng, giao dịch về bất động sản trong phạm vi tỉnh, thành phố nơi tổ chức hành nghề công chứng đặt trụ sở, trừ công chứng di chúc, văn bản từ chối nhận di sản là bất động sản và văn bản ủy quyền liên quan đến bất động sản)','https://hethongphapluat.com/luat-cong-chung-2014/dieu-42','Công chứng viên của tổ chức hành nghề công chứng chỉ được công chứng hợp đồng, giao dịch về bất động sản trong phạm vi tỉnh, thành phố trực thuộc trung ương nơi tổ chức hành nghề công chứng đặt trụ sở, trừ trường hợp công chứng di chúc, văn bản từ chối nhận di sản là bất động sản và văn bản ủy quyền ...','medium','Trích từ kết quả tìm kiếm nguồn phụ. Luật Công chứng 2024 hiệu lực 2025-07-01 sau mốc. Văn bản khai nhận/phân chia di sản không thuộc ngoại lệ nên phải công chứng tại tỉnh nơi có đất (suy luận, cần kiểm tra).'),
 date_rat=D0+'Luật Công chứng 2014 còn hiệu lực tại mốc.',
 notes=NOTE_SRC+'Bẫy: BLDS có nhiều Điều về công chứng di chúc.')
