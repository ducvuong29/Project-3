import json
from v_build import *
F293='guid_293-2025-ND-CP_muc-luong-toi-thieu.pdf';F238='guid_238-2025-ND-CP_hoc-phi.pdf'
F11='guid_11-2020-TT-BLDTBXH_danh-muc-nghe-nang-nhoc-doc-hai.pdf';F135='guid_135-2020-ND-CP_tuoi-nghi-huu.pdf'
T=[]
def addt(id,q,a,kf,evs,notes):
    T.append({"id":id,"question":q,"answer":a,"answer_type":"free_text","key_facts":kf,"evidence":evs,"question_type":"table","source":"self_written","split":None,"notes":notes})
def e(f,law,aid,s,en,clause=None,minw=5):
    return ev(f,aid,s,en,clause=clause,law=law,minw=minw)
L293='293/2025/NĐ-CP';L238='238/2025/NĐ-CP';L11='11/2020/TT-BLĐTBXH';L135='135/2020/NĐ-CP'
addt("tbl-001","Từ 01/01/2026, mức lương tối thiểu giờ áp dụng đối với người lao động làm việc ở địa bàn vùng III là bao nhiêu?",
 "20.000 đồng/giờ (Nghị định 293/2025/NĐ-CP, Điều 3 khoản 1).",["Vùng III","20.000 đồng/giờ"],
 [e(F293,L293,'3','Mức lương tối thiểu tháng (Đơn vị: đồng/tháng) Mức lương tối thiểu giờ (Đơn vị: đồng/giờ) Vùng I 5.310.000 25.500 Vùng II 4.730.000 22.700 Vùng III 4.140.000 20.000','Vùng III 4.140.000 20.000',clause=1)],
 "Bảng Điều 3.1: hàng 'Vùng III', cột 'Mức lương tối thiểu giờ' = 20.000 (cột tháng = 4.140.000 là cột gây nhiễu).")
addt("tbl-002","Một doanh nghiệp hoạt động tại phường Cam Đường, tỉnh Lào Cai thì từ 01/01/2026 mức lương tối thiểu tháng áp dụng là bao nhiêu?",
 "Phường Cam Đường thuộc vùng II nên mức lương tối thiểu tháng là 4.730.000 đồng/tháng (Nghị định 293/2025/NĐ-CP).",["vùng II","4.730.000 đồng/tháng"],
 [e(F293,L293,'Phụ lục (mục 7 - Tỉnh Lào Cai)','7. Tỉnh Lào Cai - Vùng II, gồm các phường Cam Đường, Lào Cai và các xã Cốc San, Hợp Thành, Gia Phú.','Gia Phú.'),
  e(F293,L293,'3','Mức lương tối thiểu tháng (Đơn vị: đồng/tháng) Mức lương tối thiểu giờ (Đơn vị: đồng/giờ) Vùng I 5.310.000 25.500 Vùng II 4.730.000 22.700','Vùng II 4.730.000 22.700',clause=1)],
 "Hai bước: tra Phụ lục (Lào Cai, dòng Vùng II có phường Cam Đường) rồi tra bảng Điều 3.1 (hàng Vùng II, cột mức lương tháng).")
addt("tbl-003","Mức trần học phí năm học 2026 - 2027 đối với nhóm ngành công nghệ thông tin ở cơ sở giáo dục đại học công lập chưa tự bảo đảm chi thường xuyên là bao nhiêu?",
 "1 triệu 2.090 nghìn đồng/người học/tháng, tức 2.090 nghìn đồng (khoảng 2,09 triệu đồng) mỗi người học mỗi tháng (Nghị định 238/2025/NĐ-CP, Điều 10 khoản 1 điểm a).",["2.090 nghìn đồng/người học/tháng","năm học 2026 - 2027"],
 [e(F238,L238,'10','5 Toán, thống kê máy tính, công nghệ thông tin, công nghệ kỹ thuật, kỹ thuật, sản xuất và chế biến, kiến trúc và xây dựng, nông lâm nghiệp và thủy sản, thú y 746, 748, 751, 752, 754, 758, 762, 764 1.850 2.090','1.850 2.090',clause='1.a'),
  e(F238,L238,'10','Đơn vị: Nghìn đồng/người học/tháng TT Tên ngành Mã ngành Năm học 2025 - 2026 Năm học 2026 - 2027 1 Khoa học giáo dục và đào tạo giáo viên 714 1.590 1.790','1.590 1.790',clause='1.a')],
 "Bảng Điều 10.1.a: hàng STT 5 (Toán, thống kê máy tính, CNTT, ...), cột 'Năm học 2026 - 2027' = 2.090 (cột 2025 - 2026 = 1.850). Đơn vị nghìn đồng/người học/tháng.")
T[-1]['answer']="2.090 nghìn đồng/người học/tháng (khoảng 2,09 triệu đồng) theo Nghị định 238/2025/NĐ-CP, Điều 10 khoản 1 điểm a."
addt("tbl-004","Khung học phí năm học 2025 - 2026 đối với trung học phổ thông công lập chưa tự bảo đảm chi thường xuyên (mức sàn - mức trần) là bao nhiêu?",
 "Từ 100 đến 650 nghìn đồng/người học/tháng (Nghị định 238/2025/NĐ-CP, Điều 8 khoản 2 điểm a).",["từ 100 đến 650","nghìn đồng/người học/tháng"],
 [e(F238,L238,'8','Năm học 2025 - 2026 Mầm non Tiểu học Trung họccơ sở Trung học phổ thông Từ 50 đến 540 Từ 50 đến 540 Từ 50 đến 650 Từ 100 đến 650','Từ 100 đến 650',clause='2.a'),
  e(F238,L238,'8','Đơn vị: Nghìn đồng/người học/tháng','Nghìn đồng/người học/tháng',clause='2.a')],
 "Bảng Điều 8.2.a: cột 'Trung học phổ thông' (cột thứ 4; THCS là cột thứ 3 = 50-650).")
addt("tbl-005","Mức trần học phí năm học 2026 - 2027 đối với nhóm ngành, nghề Kỹ thuật và công nghệ thông tin trình độ cao đẳng, trung cấp tại cơ sở giáo dục nghề nghiệp công lập chưa tự đảm bảo chi thường xuyên là bao nhiêu?",
 "2.400 nghìn đồng/người học/tháng (Nghị định 238/2025/NĐ-CP, Điều 9 khoản 1 điểm a).",["2.400 nghìn đồng/người học/tháng","năm học 2026 - 2027"],
 [e(F238,L238,'9','TT Nhóm ngành, nghề đào tạo Năm học 2025 - 2026 Năm học 2026 - 2027 2 Khoa học, pháp luật và toán 1.445 1.700 3 Kỹ thuật và công nghệ thông tin 2.040 2.400','2.040 2.400',clause='1.a')],
 "Bảng Điều 9.1.a (trang 8): hàng STT 3 'Kỹ thuật và công nghệ thông tin', cột 'Năm học 2026 - 2027' = 2.400 (cột 2025 - 2026 = 2.040).")
addt("tbl-006","Theo danh mục nghề, công việc nặng nhọc, độc hại, nguy hiểm, công việc vận hành điện, vận hành máy trong hang hầm nhà máy thủy điện thuộc điều kiện lao động loại mấy?",
 "Điều kiện lao động loại V (mục VI. Điện, Thông tư 11/2020/TT-BLĐTBXH).",["loại V","mục VI. Điện"],
 [e(F11,L11,'Danh mục - mục VI. ĐIỆN','VI. ĐIỆN TT Tên nghề hoặc công việc Đặc điểm điều kiện lao động của nghề, công việc Điều kiện lao động loại V','Điều kiện lao động loại V'),
  e(F11,L11,'Danh mục - mục VI. ĐIỆN','2 Vận hành điện, vận hành máy trong hang hầm nhà máy thủy điện Giải quyết công việc phức tạp, phải đi lại nhiều, nơi làm việc thông thoáng khí kém, ảnh hưởng của ồn, rung trong suốt ca làm việc','trong suốt ca làm việc')],
 "Bảng mục VI. ĐIỆN: STT 2 nằm dưới tiêu đề cột 'Điều kiện lao động loại V' (cần ghép tiêu đề loại với hàng).")
addt("tbl-007","Trong mục Khai thác khoáng sản của danh mục nghề, công việc nặng nhọc, độc hại, nguy hiểm, nghề 'Đội viên cứu hộ mỏ' thuộc điều kiện lao động loại mấy và có đặc điểm gì?",
 "Điều kiện lao động loại VI; đặc điểm: nghề đặc biệt nguy hiểm (Thông tư 11/2020/TT-BLĐTBXH, mục I. Khai thác khoáng sản).",["loại VI","đặc biệt nguy hiểm"],
 [e(F11,L11,'Danh mục - mục I. KHAI THÁC KHOÁNG SẢN','I. KHAI THÁC KHOÁNG SẢN TT Tên nghề hoặc công việc Đặc điểm điều kiện lao động của nghề, công việc Điều kiện lao động loại VI','Điều kiện lao động loại VI'),
  e(F11,L11,'Danh mục - mục I. KHAI THÁC KHOÁNG SẢN','5 Đội viên cứu hộ mỏ Nghề đặc biệt nguy hiểm','Nghề đặc biệt nguy hiểm')],
 "Bảng mục I (trang 4): STT 5 'Đội viên cứu hộ mỏ', cột đặc điểm 'Nghề đặc biệt nguy hiểm', nằm dưới tiêu đề 'Điều kiện lao động loại VI'.")
addt("tbl-008","Lao động nam làm nghề, công việc nặng nhọc, độc hại, nguy hiểm đủ điều kiện nghỉ hưu ở tuổi thấp hơn thì nếu nghỉ hưu vào năm 2025, tuổi nghỉ hưu thấp nhất là bao nhiêu?",
 "56 tuổi 3 tháng (Nghị định 135/2020/NĐ-CP, Điều 5 khoản 2).",["năm 2025","56 tuổi 3 tháng","lao động nam"],
 [e(F135,L135,'5','Lao động nam Lao động nữ Năm nghỉ hưu Tuổi nghỉ hưu thấp nhất Năm nghỉ hưu Tuổi nghỉ hưu thấp nhất 2021 55 tuổi 3 tháng 2021 50 tuổi 4 tháng 2022 55 tuổi 6 tháng 2022 50 tuổi 8 tháng 2023 55 tuổi 9 tháng 2023 51 tuổi 2024 56 tuổi 2024 51 tuổi 4 tháng 2025 56 tuổi 3 tháng 2025 51 tuổi 8 tháng','2025 51 tuổi 8 tháng',clause=2)],
 "Bảng Điều 5.2 (nghỉ hưu sớm): dòng năm nghỉ hưu 2025, cột 'Lao động nam' = 56 tuổi 3 tháng (cột 'Lao động nữ' cùng năm = 51 tuổi 8 tháng). Khác sup-002 (nữ, 2030).")
out=json.load(open('/tmp/_v.json'))+T
json.dump(out,open(L.B+'/questions/civil/new_version_table.json','w'),ensure_ascii=False,indent=1)
print(len(out))
for x in T:
    for e_ in x['evidence']: print(x['id'],e_['start_page'],e_['end_page'],len(e_['quote'].split()))
