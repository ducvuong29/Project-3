import re
p='items_mt.py'; t=open(p,encoding='utf-8').read()
a=t.index("add(id='w1-un-mt-05'"); b=t.index("add(id='w1-un-mt-06'")
new5='''add(id='w1-un-mt-05',sub='multi_turn',dom='dan_su',eb='refuse',
 hist=[{'question':'Bố mẹ tôi mất sớm, em trai tôi 15 tuổi còn tôi 22 tuổi. Tôi có thể làm người giám hộ cho em không?',
        'answer':'Có thể. Theo Điều 52 khoản 1 BLDS 2015, người giám hộ đương nhiên của người chưa thành niên được xác định theo thứ tự, trước hết anh cả hoặc chị cả là người giám hộ; nếu anh cả hoặc chị cả không có đủ điều kiện thì anh hoặc chị tiếp theo. Cá nhân làm người giám hộ phải có năng lực hành vi dân sự đầy đủ, có tư cách đạo đức tốt và các điều kiện cần thiết để thực hiện quyền, nghĩa vụ giám hộ, không thuộc các trường hợp bị loại trừ (Điều 49).'}],
 q='Em tôi chưa có thẻ căn cước. Em có bắt buộc phải làm thẻ căn cước không, làm ở đâu, và tôi là người giám hộ thì có đi làm thay em được không?',
 rewrite='Người em 15 tuổi mồ côi, đang được người anh 22 tuổi giám hộ, chưa có thẻ căn cước. Em có bắt buộc phải làm thẻ căn cước không, làm ở đâu, và người giám hộ có đi làm thay được không?',
 a=REF+': độ tuổi bắt buộc cấp thẻ căn cước, nơi làm thủ tục và việc người giám hộ làm thay. Kho chỉ có BLDS về người giám hộ đương nhiên (Điều 52) và điều kiện của người giám hộ (Điều 49); các văn bản cư trú trong kho chỉ nhắc thẻ căn cước như một loại giấy tờ trong hồ sơ, không có Luật Căn cước.',
 kw=['luat can cuoc','cap the can cuoc','co quan quan ly can cuoc','do tuoi cap the can cuoc','14 tuoi'],
 near=[('blds','52','Anh ruột là anh cả hoặc chị ruột là chị cả là người giám hộ; nếu anh cả hoặc chị cả không có đủ điều kiện làm người giám hộ thì anh ruột hoặc chị ruột tiếp theo là người giám hộ','1','Xác định người giám hộ đương nhiên, không về thẻ căn cước.'),
       ('blds','59','Người giám hộ của người chưa thành niên, người mất năng lực hành vi dân sự có trách nhiệm quản lý tài sản của người được giám hộ như tài sản của chính mình','1','Quản lý tài sản của người được giám hộ, không nói thủ tục giấy tờ tùy thân.')],
 reason='"Luật căn cước" chỉ xuất hiện như câu viện dẫn trong Luật Cư trú 2020 và NĐ 154/2024; "thẻ căn cước" xuất hiện nhiều trong hồ sơ cư trú/việc làm nhưng như một loại giấy tờ nộp kèm, không quy định đối tượng, độ tuổi, thủ tục cấp. Không có quy định về việc người giám hộ làm thay thủ tục căn cước.',
 ext=src('Luật Căn cước 26/2023/QH15','26/2023/QH15','Điều 21 (độ tuổi cấp đổi thẻ căn cước: 14, 25, 40, 60 tuổi); điều khoản về cấp thẻ lần đầu và người đại diện làm thay chưa xác định','https://hethongphapluat.com/luat-can-cuoc-2023/dieu-21','Công dân Việt Nam phải thực hiện cấp đổi thẻ căn cước khi đạt các độ tuổi 14, 25, 40 và 60 tuổi (theo nguồn phụ)','low','Luật có hiệu lực 2024-07-01. Chưa xác minh việc bắt buộc cấp thẻ lần đầu, nơi nộp và quyền làm thay của người giám hộ; chỉ dùng chứng minh văn bản đúng nằm ngoài kho.'),
 date_rat=D0+'Luật Căn cước 2023 có hiệu lực từ 2024-07-01, trước mốc.',notes=NOTE_SRC+NOTE+'Confidence low phần ngoài kho.',conf='low')

'''
t=t[:a]+new5+t[b:]
def R(x,y):
    global t
    assert x in t, x[:50]
    t=t.replace(x,y)
R("q='Vậy đăng ký sang tên chiếc xe cho con ở công an cần hồ sơ gì, và con tôi có phải nộp lệ phí trước bạ không, mức là bao nhiêu phần trăm?'","q='Vậy đăng ký sang tên chiếc xe cho con ở công an thì cần hồ sơ gì, nộp ở công an cấp nào, và có phải làm thủ tục gì trước khi làm thủ tục sang tên không?'")
R("rewrite='Tặng cho ô tô từ cha cho con ruột: đăng ký sang tên xe tại cơ quan công an cần hồ sơ gì, và người con có phải nộp lệ phí trước bạ không, mức bao nhiêu phần trăm?'","rewrite='Tặng cho ô tô từ cha cho con ruột: đăng ký sang tên xe tại cơ quan công an cần hồ sơ gì, nộp ở công an cấp nào, và có thủ tục nào phải làm trước khi sang tên?'")
R("a=REF+': hồ sơ đăng ký sang tên xe ô tô được tặng cho và lệ phí trước bạ (mức, trường hợp miễn). Kho chỉ có BLDS Điều 457, 458 về hợp đồng tặng cho và hiệu lực từ thời điểm đăng ký đối với động sản, không có quy định về đăng ký xe hay lệ phí trước bạ.'","a=REF+': hồ sơ và cơ quan đăng ký sang tên xe ô tô được tặng cho. Kho chỉ có BLDS Điều 457, 458 về hợp đồng tặng cho và hiệu lực từ thời điểm đăng ký đối với động sản, không có quy định về đăng ký xe.'")
R("kw=['dang ky xe','sang ten xe','le phi truoc ba','giay dang ky xe','bien so xe']","kw=['dang ky xe','sang ten xe','giay dang ky xe','bien so xe','thu hoi dang ky xe']")
R("reason='\"Đăng ký xe\", \"sang tên xe\", \"lệ phí trước bạ\" 0 hit;","reason='\"Đăng ký xe\", \"sang tên xe\" 0 hit;")
R("Thông tư 24/2023/TT-BCA (cấp, thu hồi đăng ký, biển số xe cơ giới); Nghị định 10/2022/NĐ-CP về lệ phí trước bạ','24/2023/TT-BCA; 10/2022/NĐ-CP','TT 24/2023/TT-BCA: hồ sơ đăng ký sang tên xe (Điều 10, 11); NĐ 10/2022/NĐ-CP Điều 10: miễn lệ phí trước bạ khi chuyển giao tài sản giữa cha mẹ và con (số khoản chưa xác minh)'","Thông tư 24/2023/TT-BCA (cấp, thu hồi đăng ký, biển số xe cơ giới)','24/2023/TT-BCA','Hồ sơ đăng ký sang tên xe (Điều 10, 11)'")
R("'Nếu chủ sở hữu tài sản chuyển giao tài sản của mình cho vợ (chồng), con, cha, mẹ thì người nhận tài sản không phải nộp lệ phí trước bạ (theo nguồn phụ)'","'Hồ sơ đăng ký sang tên xe gồm giấy khai thu hồi đăng ký, biển số xe; giấy tờ của chủ xe (Điều 10); chứng từ chuyển quyền sở hữu xe (Điều 11 khoản 2), theo nguồn phụ'")
R("Thông tư 24/2023/TT-BCA có hiệu lực 2023-08-15; số khoản của NĐ 10/2022 chưa xác minh.","Thông tư 24/2023/TT-BCA có hiệu lực 2023-08-15; thẩm quyền công an cấp nào và thủ tục thu hồi biển số chưa xác minh.")
open(p,'w',encoding='utf-8').write(t)

q='items_nm.py'; s=open(q,encoding='utf-8').read()
def S(x,y):
    global s
    assert x in s, x[:50]
    s=s.replace(x,y)
S("khoản 200 triệu tôi nhận có bị tính thuế không, và khi sang tên sổ thì lệ phí trước bạ tính bao nhiêu phần trăm?'","khoản 200 triệu tôi nhận có bị tính thuế không, và nếu tôi tặng luôn phần của mình cho bác cả thì ai là người phải nộp thuế?'")
S("nghĩa vụ thuế thu nhập cá nhân và mức lệ phí trước bạ khi nhận thừa kế nhà đất.","nghĩa vụ thuế thu nhập cá nhân khi nhận thừa kế hoặc nhượng/tặng lại phần thừa kế nhà đất.")
S("không có quy định về thuế, lệ phí trước bạ.","không có quy định về thuế.")
S("kw=['thue thu nhap ca nhan','le phi truoc ba','mien thue','nop thue','phi truoc ba']","kw=['thue thu nhap ca nhan','nop thue','mien thue','nghia vu thue','thue chuyen nhuong bat dong san']")
S("thuế/lệ phí khi sang tên.","thuế khi nhận hoặc tặng lại phần thừa kế.")
S("không nói gì về thuế hay lệ phí.","không nói gì về thuế.")
S("Từ khóa thuế thu nhập cá nhân chỉ có 1 hit trong BLLĐ (thuế trên tiền lương), lệ phí trước bạ 0 hit. Các Điều thừa kế của BLDS trả lời ai được hưởng và chia thế nào, không trả lời về thuế/lệ phí.","\"Thuế thu nhập cá nhân\" chỉ có 1 hit trong BLLĐ (thuế trên tiền lương), \"nghĩa vụ thuế\" 0 hit trong ngữ cảnh thừa kế. Các Điều thừa kế của BLDS trả lời ai được hưởng và chia thế nào, không trả lời về thuế.")
S("Luật TNCN Điều 4 khoản 4 (miễn thuế nhận thừa kế, quà tặng là bất động sản giữa người thân); NĐ 10/2022 Điều 8 (mức 0,5% nhà đất) và Điều 10 (miễn)","Luật TNCN Điều 4 khoản 4 (miễn thuế nhận thừa kế, quà tặng là bất động sản giữa người thân)")
S("Luật Thuế thu nhập cá nhân 04/2007/QH12 (sửa đổi 26/2012/QH13); Nghị định 10/2022/NĐ-CP về lệ phí trước bạ','04/2007/QH12; 10/2022/NĐ-CP'","Luật Thuế thu nhập cá nhân 04/2007/QH12 (sửa đổi 26/2012/QH13)','04/2007/QH12'")
S("Số khoản của NĐ 10/2022 chưa kiểm chứng; mức 0,5% và nhóm miễn xác nhận qua nguồn phụ. Trường hợp","Nhóm người thân được miễn xác nhận qua nguồn phụ. Trường hợp")
S("nhưng điểm hỏi là thuế/lệ phí.","nhưng điểm hỏi là thuế.")
open(q,'w',encoding='utf-8').write(s)
print('ok')
