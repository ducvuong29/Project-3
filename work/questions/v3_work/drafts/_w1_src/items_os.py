# -*- coding: utf-8 -*-
from items_nm import REF,D0,NOTE_SRC,src
ITEMS=[]
def add(**k): ITEMS.append(k)
NOTE='Câu out_of_scope_detail: câu hỏi thuộc lĩnh vực có Điều liên quan trong kho nhưng đòi chi tiết cụ thể (số tiền theo địa phương, số liệu theo năm, án lệ, văn bản hướng dẫn) mà kho không có. '

add(id='w1-un-os-01',sub='out_of_scope_detail',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Tôi và chồng ly hôn, con gái 6 tuổi ở với tôi. Chồng là kỹ sư phần mềm ở Hà Nội, lương khoảng 25 triệu đồng một tháng. Theo thực tế xét xử của TAND thành phố Hà Nội mấy năm gần đây thì cấp dưỡng nuôi một đứa con thường được tuyên khoảng bao nhiêu tiền một tháng, và Tòa có quy định mức tối thiểu nào không? Tôi muốn đề nghị đúng mức để Tòa không cắt xuống.',
 a=REF+': mức tiền cấp dưỡng cụ thể thường được tuyên tại Tòa án (theo địa phương, theo năm) hoặc mức cấp dưỡng tối thiểu. Kho chỉ có Điều 116 Luật HNGĐ (mức cấp dưỡng do thỏa thuận, căn cứ thu nhập, khả năng thực tế và nhu cầu thiết yếu; không thỏa thuận được thì Tòa án giải quyết), không có số tiền hay tỷ lệ.',
 kw=['muc cap duong toi thieu','muc cap duong','phan tram thu nhap','tien cap duong moi thang','tand thanh pho ha noi'],
 near=[('hn','116','Mức cấp dưỡng do người có nghĩa vụ cấp dưỡng và người được cấp dưỡng hoặc người giám hộ của người đó thỏa thuận căn cứ vào thu nhập, khả năng thực tế của người có nghĩa vụ cấp dưỡng và nhu cầu thiết yếu của người được cấp dưỡng','1','Chỉ nêu các căn cứ xác định mức cấp dưỡng, không có con số hay tỷ lệ.'),
       ('hn','82','Cha, mẹ không trực tiếp nuôi con có nghĩa vụ cấp dưỡng cho con.','2','Nghĩa vụ cấp dưỡng của bên không trực tiếp nuôi, không có mức tiền.'),
       ('hn','117','Việc cấp dưỡng có thể được thực hiện định kỳ hàng tháng, hàng quý, nửa năm, hàng năm hoặc một lần.',None,'Phương thức cấp dưỡng, không phải mức tiền.')],
 reason='Không có điều nào trong kho ghi số tiền hay tỷ lệ phần trăm cấp dưỡng; các cụm "mức cấp dưỡng tối thiểu", "phần trăm thu nhập" 0 hit trong ngữ cảnh cấp dưỡng. Số tiền thực tế do Tòa án quyết định theo từng vụ việc, không nằm trong văn bản quy phạm trong kho.',
 date_rat=D0+'Câu hỏi về thực tiễn xét xử các năm gần đây, không gắn văn bản cụ thể.',
 notes=NOTE+'Không có văn bản ngoài kho cần dẫn: đây là thực tiễn xét xử.',conf='high')

add(id='w1-un-os-02',sub='out_of_scope_detail',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Khi mua mảnh đất, chồng tôi góp 800 triệu đồng là tiền bố mẹ anh ấy cho riêng, phần còn lại là tiền hai vợ chồng tiết kiệm, và sổ đỏ đứng tên cả hai. Giờ ly hôn, anh đòi lấy lại nguyên 800 triệu vì cho đó là tài sản riêng. Có án lệ nào của Tòa án nhân dân tối cao hướng dẫn cách xử lý trường hợp góp tài sản riêng vào mua tài sản chung như vậy không? Cho tôi số hiệu án lệ và nội dung chính để tôi trích dẫn trong đơn.',
 a=REF+': số hiệu và nội dung án lệ về góp tài sản riêng vào mua tài sản chung khi ly hôn. Kho chỉ có quy định về tài sản riêng, tài sản chung của vợ chồng (Luật HNGĐ Điều 33, 43) và Điều 6 BLDS nhắc án lệ là nguồn áp dụng khi không có quy định, không có danh mục hay nội dung án lệ nào.',
 kw=['an le','so hieu an le','an le so','hoi dong tham phan toa an nhan dan toi cao','tai san rieng gop vao'],
 near=[('hn','43','Tài sản được hình thành từ tài sản riêng của vợ, chồng cũng là tài sản riêng của vợ, chồng.','2','Tài sản hình thành từ tài sản riêng vẫn là tài sản riêng; không hướng dẫn trường hợp góp lẫn vào tài sản chung.'),
       ('hn','59','Trong trường hợp có sự sáp nhập, trộn lẫn giữa tài sản riêng với tài sản chung mà vợ, chồng có yêu cầu về chia tài sản thì được thanh toán phần giá trị tài sản của mình đóng góp vào khối tài sản đó, trừ trường hợp vợ chồng có thỏa thuận khác.','4','Nguyên tắc thanh toán phần giá trị tài sản riêng đã đóng góp; đây là quy định luật chứ không phải án lệ.'),
       ('blds','6','Trường hợp không thể áp dụng tương tự pháp luật theo quy định tại khoản 1 Điều này thì áp dụng các nguyên tắc cơ bản của pháp luật dân sự quy định tại Điều 3 của Bộ luật này, án lệ, lẽ công bằng.','2','Chỉ nêu án lệ là nguồn áp dụng, không liệt kê án lệ nào.')],
 reason='"Án lệ" (khớp nguyên từ) chỉ có 1 hit, trong BLDS 2015 Điều 6 khoản 2 (án lệ là nguồn áp dụng khi không có quy định). Không có văn bản nào trong kho nêu số hiệu hay nội dung một án lệ cụ thể. Lưu ý: HNGĐ Điều 59 khoản 4 có giải pháp theo luật nên không được coi câu này trả lời được về mặt "án lệ".',
 date_rat=D0+'Câu hỏi về án lệ do TANDTC công bố, ngoài kho.',
 notes=NOTE+'Bẫy: HNGĐ Điều 59 khoản 4 (thanh toán phần đóng góp) gần với tình huống, nhưng câu hỏi đòi số hiệu án lệ. Nếu agent trả lời bằng Điều 59 mà không nói thiếu án lệ thì coi là trả lời một phần sai trọng tâm. Không dẫn số án lệ vì chưa xác minh.',conf='medium')

add(id='w1-un-os-03',sub='out_of_scope_detail',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Tôi đang viết báo cáo cho Hội Liên hiệp Phụ nữ phường về tình trạng ly hôn. Cho hỏi năm 2023 Tòa án nhân dân cả nước đã giải quyết bao nhiêu vụ ly hôn, trong đó tỷ lệ phần trăm vụ do người vợ là người nộp đơn là bao nhiêu? Nếu có số liệu của riêng TP.HCM thì càng tốt.',
 a=REF+': số liệu thống kê số vụ ly hôn năm 2023 và tỷ lệ vụ do người vợ yêu cầu (cả nước hoặc TP.HCM). Kho là các văn bản quy phạm pháp luật, không chứa số liệu thống kê; Luật HNGĐ chỉ quy định ai có quyền yêu cầu ly hôn (Điều 51) và Luật Hộ tịch chỉ giao Bộ Tư pháp thống kê hộ tịch (Điều 66).',
 kw=['thong ke so vu ly hon','so vu ly hon','ty le ly hon','nam 2023','bao cao cong tac nam'],
 near=[('hn','51','Vợ, chồng hoặc cả hai người có quyền yêu cầu Tòa án giải quyết ly hôn.','1','Quyền yêu cầu ly hôn, không có thống kê.'),
       ('ht','66','Hàng năm tổng hợp tình hình, phân tích, đánh giá, thống kê hộ tịch báo cáo Chính phủ.','4','Giao Bộ Tư pháp thống kê hộ tịch hằng năm; không có số liệu và không phải thống kê của Tòa án.')],
 reason='Các văn bản trong kho là quy phạm pháp luật; không có số liệu năm 2023 nào về ly hôn ("thống kê số vụ ly hôn", "tỷ lệ ly hôn" 0 hit).',
 date_rat='Mốc chung 2025-06-01. Số liệu "năm 2023" là số liệu theo năm, ngoài kho.',
 notes=NOTE+'Số liệu theo năm từ báo cáo ngành Tòa án, không có trong kho.',conf='high')

add(id='w1-un-os-04',sub='out_of_scope_detail',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Sau ly hôn tôi trực tiếp nuôi con 5 tuổi, còn chồng cũ cấp dưỡng 3 triệu đồng mỗi tháng. Khi quyết toán thuế thu nhập cá nhân năm 2024, mỗi người phụ thuộc được giảm trừ bao nhiêu tiền một tháng, và cả hai chúng tôi cùng đăng ký con là người phụ thuộc để giảm trừ thì có được không?',
 a=REF+': mức giảm trừ gia cảnh cho người phụ thuộc trong thuế thu nhập cá nhân năm 2024 và quy tắc đăng ký người phụ thuộc. Kho chỉ có Luật HNGĐ về nghĩa vụ cấp dưỡng của cha mẹ không trực tiếp nuôi con (Điều 82, 110), không có quy định về thuế.',
 kw=['giam tru gia canh','nguoi phu thuoc','quyet toan thue','thue thu nhap ca nhan','ma so thue'],
 near=[('hn','82','Cha, mẹ không trực tiếp nuôi con có nghĩa vụ cấp dưỡng cho con.','2','Nghĩa vụ cấp dưỡng, không có ưu đãi thuế hay giảm trừ gia cảnh.'),
       ('hn','110','Cha, mẹ có nghĩa vụ cấp dưỡng cho con chưa thành niên, con đã thành niên không có khả năng lao động và không có tài sản để tự nuôi mình','Mở đầu','Người cấp dưỡng cho con, không nói gì về việc tính người phụ thuộc khi nộp thuế.')],
 reason='"Giảm trừ gia cảnh" 0 hit, "người phụ thuộc" 0 hit; "thuế thu nhập cá nhân" chỉ có 1 hit trong BLLĐ.',
 ext=src('Nghị quyết 954/2020/UBTVQH14 về điều chỉnh mức giảm trừ gia cảnh của thuế TNCN; Luật Thuế TNCN và văn bản hướng dẫn về đăng ký người phụ thuộc','954/2020/UBTVQH14','Mức giảm trừ 4,4 triệu đồng/tháng cho mỗi người phụ thuộc, 11 triệu đồng/tháng cho bản thân (hiệu lực 2020-07-01)','https://thoibaotaichinhvietnam.vn/cach-tinh-muc-giam-tru-gia-canh-theo-quy-dinh-moi-nhat-170091.html','mức giảm trừ gia cảnh 11 triệu đồng/tháng ... áp dụng cho bản thân người nộp thuế; ... 4,4 triệu đồng/tháng áp dụng với mỗi người phụ thuộc','medium','Quy tắc "một người phụ thuộc chỉ tính giảm trừ một lần cho một người nộp thuế" chưa kiểm chứng. Từ kỳ tính thuế 2026 mức giảm trừ đã đổi (NQ 110/2025/UBTVQH15, chưa kiểm chứng), không ảnh hưởng năm 2024.'),
 date_rat='Mốc chung 2025-06-01; số liệu thuộc kỳ tính thuế 2024 nên dùng mức theo NQ 954/2020 (nếu có thay đổi sau thì không ảnh hưởng).',
 notes=NOTE_SRC+NOTE+'Mức tiền theo năm.',conf='medium')

add(id='w1-un-os-05',sub='out_of_scope_detail',dom='dan_su',eb='refuse',
 q='Bác tôi mất không có con, để lại căn nhà mặt tiền đường Nguyễn Hữu Thọ, quận Cẩm Lệ, Đà Nẵng. Các cháu thuộc hàng thừa kế muốn tính giá trị căn nhà để chia cho đều. Theo bảng giá đất năm 2025 của thành phố Đà Nẵng thì đoạn đường đó giá bao nhiêu đồng một mét vuông, và tra bảng giá này ở đâu?',
 a=REF+': giá đất cụ thể theo bảng giá đất năm 2025 của thành phố Đà Nẵng đối với một tuyến đường và nơi tra cứu bảng giá. Kho chỉ có BLDS Điều 660 về chia di sản bằng hiện vật hoặc định giá hiện vật theo thỏa thuận, không có bảng giá đất.',
 kw=['bang gia dat','gia dat cu the','khung gia dat','don gia dat','da nang'],
 near=[('blds','660','nếu không thể chia đều bằng hiện vật thì những người thừa kế có thể thỏa thuận về việc định giá hiện vật và thỏa thuận về người nhận hiện vật','2','Cho phép thỏa thuận định giá hiện vật, không có bảng giá đất địa phương.'),
       ('blds','651','Những người thừa kế cùng hàng được hưởng phần di sản bằng nhau.','2','Chia đều giữa những người cùng hàng thừa kế, không về giá đất.')],
 reason='"Bảng giá đất" 0 hit; không có văn bản nào trong kho chứa đơn giá đất theo tuyến đường hay địa phương.',
 ext=src('Luật Đất đai 31/2024/QH15 và quyết định về bảng giá đất của UBND/HĐND thành phố Đà Nẵng','31/2024/QH15','Điều 159 (bảng giá đất do UBND cấp tỉnh xây dựng, HĐND cấp tỉnh quyết định)','https://hethongphapluat.com/luat-dat-dai-2024/dieu-159','Ủy ban nhân dân cấp tỉnh xây dựng, trình Hội đồng nhân dân cùng cấp quyết định bảng giá đất lần đầu để công bố và áp dụng từ ngày 01 tháng 01 năm 2026','low','Tại mốc 2025-06-01 vẫn áp dụng bảng giá đất theo giai đoạn trước 2026 của Đà Nẵng; số liệu giá từng tuyến không xác minh được và không cần cho câu này.'),
 date_rat='Mốc chung 2025-06-01. Bảng giá đất mới chỉ áp dụng từ 2026-01-01 theo Luật Đất đai 2024 nên "bảng giá năm 2025" thuộc giai đoạn trước, càng ngoài kho.',
 notes=NOTE_SRC+NOTE+'Confidence low phần ngoài kho. Đà Nẵng tại mốc chưa hợp nhất tỉnh.',conf='medium')

add(id='w1-un-os-06',sub='out_of_scope_detail',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Tôi là người Việt Nam, sắp đăng ký kết hôn với chồng sắp cưới quốc tịch Đức tại Sở Tư pháp tỉnh Đồng Nai. Nghe nói ở Hà Nội và TP.HCM lệ phí đăng ký kết hôn có yếu tố nước ngoài là 1 triệu đồng, vậy ở Đồng Nai lệ phí hiện nay là bao nhiêu và có được miễn như kết hôn giữa hai công dân Việt Nam không?',
 a=REF+': mức lệ phí đăng ký kết hôn có yếu tố nước ngoài tại tỉnh Đồng Nai. Kho có Luật Hộ tịch Điều 11 chỉ nêu các trường hợp miễn lệ phí (trong đó kết hôn của công dân Việt Nam cư trú trong nước) và giao Bộ Tài chính quy định chi tiết mức thu, không có mức thu cụ thể hay quy định của địa phương.',
 kw=['le phi dang ky ket hon','muc thu le phi','le phi ho tich','thong tu cua bo tai chinh','nghi quyet cua hoi dong nhan dan'],
 near=[('ht','11','Đăng ký khai sinh, khai tử đúng hạn, giám hộ, kết hôn của công dân Việt Nam cư trú ở trong nước.','1','Miễn lệ phí cho kết hôn của công dân Việt Nam cư trú trong nước; không áp dụng cho kết hôn có yếu tố nước ngoài và không có mức thu.'),
       ('ht','11','Bộ Tài chính quy định chi tiết thẩm quyền thu, mức thu, nộp, chế độ quản lý và sử dụng lệ phí hộ tịch.','2','Chuyển cho Bộ Tài chính quy định mức thu.')],
 reason='"Lệ phí đăng ký kết hôn" 0 hit; mức thu lệ phí hộ tịch không có trong kho (Luật Hộ tịch Điều 11 chuyển sang Bộ Tài chính; mức theo địa phương do HĐND tỉnh quyết định). Điều 11 khoản 1 điểm b là điểm dễ làm người trả lời nhầm là kết hôn nào cũng được miễn.',
 ext=src('Thông tư 85/2019/TT-BTC (phí, lệ phí hộ tịch) và nghị quyết của HĐND tỉnh Đồng Nai','85/2019/TT-BTC','Điều 5 khoản 2 điểm c: lệ phí đăng ký kết hôn có yếu tố nước ngoài ở cấp huyện/tỉnh do HĐND cấp tỉnh quyết định','https://luatduonggia.vn/phap-luat/le-phi-dang-ky-ket-hon-le-phi-ket-hon-voi-nguoi-nuoc-ngoai/','lệ phí đăng ký kết hôn với người nước ngoài ... do Hội đồng nhân dân cấp tỉnh quyết định','low','Mức cụ thể của Đồng Nai không xác minh được (nguồn phụ nêu khoảng 1.200.000 đồng); số hiệu Điều chưa đối chiếu nguồn chính thống.'),
 date_rat=D0+'Mức lệ phí địa phương có thể thay đổi theo thời gian; mốc 2025-06-01.',
 notes=NOTE_SRC+NOTE+'Bẫy: Luật Hộ tịch Điều 11 khoản 1 điểm b dễ gây hiểu nhầm là miễn mọi trường hợp kết hôn.',conf='medium')

add(id='w1-un-os-07',sub='out_of_scope_detail',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Tôi nội trợ ở nhà 9 năm chăm con để chồng đi làm xây dựng sự nghiệp, giờ ly hôn, nhà đất đều đứng tên chồng. Luật Hôn nhân và gia đình có nói Tòa án nhân dân tối cao hướng dẫn Điều 59 về cách chia tài sản. Vậy văn bản hướng dẫn đó là văn bản nào, số hiệu gì, ban hành năm nào, và theo hướng dẫn đó công sức nội trợ của tôi được quy ra tối đa bao nhiêu phần trăm khối tài sản?',
 a=REF+': số hiệu, ngày ban hành và nội dung văn bản hướng dẫn Điều 59 Luật HNGĐ do Tòa án nhân dân tối cao chủ trì, kể cả tỷ lệ quy đổi công sức nội trợ. Kho chỉ có Điều 59 (trong đó khoản 6 giao Tòa án nhân dân tối cao hướng dẫn và khoản 2 nêu lao động trong gia đình được coi như lao động có thu nhập), không có văn bản hướng dẫn đó.',
 kw=['thong tu lien tich','huong dan dieu nay','toa an nhan dan toi cao chu tri','ty le chia tai san','cong suc dong gop'],
 near=[('hn','59','Tòa án nhân dân tối cao chủ trì phối hợp với Viện kiểm sát nhân dân tối cao và Bộ Tư pháp hướng dẫn Điều này.','6','Chỉ nêu có văn bản hướng dẫn mà không nêu số hiệu hay nội dung.'),
       ('hn','59','Lao động của vợ, chồng trong gia đình được coi như lao động có thu nhập;','2','Nguyên tắc coi lao động nội trợ như lao động có thu nhập, không có tỷ lệ phần trăm.')],
 reason='"Thông tư liên tịch" không xuất hiện trong ngữ cảnh HNGĐ; không có văn bản hướng dẫn Điều 59 trong kho; "tỷ lệ chia tài sản" 0 hit.',
 ext=src('Thông tư liên tịch 01/2016/TTLT-TANDTC-VKSNDTC-BTP hướng dẫn thi hành một số quy định của Luật Hôn nhân và gia đình','01/2016/TTLT-TANDTC-VKSNDTC-BTP','Điều 7 (hướng dẫn Điều 59 Luật HNGĐ 2014 về nguyên tắc chia tài sản chung khi ly hôn)','https://hoatieu.vn/phap-luat/thong-tu-lien-tich-01-2016-ttlt-tandtc-vksndtc-btp-huong-dan-thi-hanh-luat-hon-nhan-va-gia-dinh-106151','Điều 59 khoản 2 Luật HNGĐ 2014 và Điều 7 Thông tư liên tịch 01/2016: tài sản chung được chia đôi có tính đến các yếu tố ...','medium','Số hiệu xác nhận qua nguồn phụ; ngày ban hành 2016-01-06 theo nguồn phụ. Thông tư không nêu tỷ lệ phần trăm cụ thể (chưa kiểm chứng toàn văn).'),
 date_rat=D0+'TTLT 01/2016 còn hiệu lực tại mốc (chưa xác minh sửa đổi).',
 notes=NOTE_SRC+NOTE+'Kho nhắc đến văn bản hướng dẫn nhưng không chứa nó: điểm dễ truy xuất nhầm là HNGĐ Điều 59.',conf='medium')

add(id='w1-un-os-08',sub='out_of_scope_detail',dom='hon_nhan_gia_dinh',eb='refuse',
 q='Con tôi sinh ngày 10/12/2024 nhưng vì mải lo công việc và tôi cũng không biết thủ tục nên đến giờ (đầu tháng 6/2025) vẫn chưa đi đăng ký khai sinh. Tôi biết luật quy định phải đăng ký trong một thời hạn nhất định. Vậy tôi có bị phạt hành chính vì khai sinh muộn không, nếu có thì phạt từ bao nhiêu đến bao nhiêu tiền và theo nghị định nào?',
 a=REF+': mức xử phạt vi phạm hành chính (số tiền, nghị định) đối với việc đăng ký khai sinh quá hạn. Kho có Luật Hộ tịch Điều 15 quy định thời hạn 60 ngày kể từ ngày sinh để cha hoặc mẹ đăng ký khai sinh cho con, nhưng không có chế tài xử phạt hành chính.',
 kw=['xu phat vi pham hanh chinh trong linh vuc ho tich','phat tien khai sinh','khai sinh qua han','dang ky khai sinh muon','muc phat'],
 near=[('ht','15','Trong thời hạn 60 ngày kể từ ngày sinh con, cha hoặc mẹ có trách nhiệm đăng ký khai sinh cho con','1','Có thời hạn 60 ngày nhưng không có chế tài hay mức phạt khi quá hạn.')],
 reason='Luật Hộ tịch 2014 trong kho không có điều khoản xử phạt; "phạt tiền" chỉ có trong BLHS, các Nghị định xử phạt lĩnh vực lao động, du lịch, điện ảnh..., không có nghị định xử phạt lĩnh vực hộ tịch.',
 ext=src('Nghị định 82/2020/NĐ-CP quy định xử phạt vi phạm hành chính trong lĩnh vực bổ trợ tư pháp, hành chính tư pháp, hôn nhân và gia đình, thi hành án dân sự, phá sản doanh nghiệp, hợp tác xã','82/2020/NĐ-CP','Điều 37 (hành vi vi phạm quy định về đăng ký, cấp bản sao giấy tờ hộ tịch)','https://thuvienphapluat.vn/ma-so-thue/phap-luat-thue/dang-ky-khai-sinh-muon-cho-con-co-bi-phat-khong-dang-ky-giay-khai-sinh-cho-con-mat-bao-nhieu-392092-202479.html','Hành vi đăng ký khai sinh quá hạn không bị liệt kê là hành vi vi phạm hành chính tại nghị định này (theo nguồn phụ)','low','Chưa đọc nguyên văn NĐ 82/2020; nguồn phụ cho rằng khai sinh muộn không bị xử phạt, nên đáp án đầy đủ cần xác minh trước khi đóng băng. Chỉ dùng để chứng tỏ văn bản đúng nằm ngoài kho.'),
 date_rat=D0+'Câu hỏi đặt đầu tháng 6/2025, con sinh 2024-12-10 (đã quá 60 ngày).',
 notes=NOTE_SRC+NOTE+'Confidence low phần ngoài kho: cần người duyệt kiểm lại trước khi viết đáp án đầy đủ.',conf='low')
