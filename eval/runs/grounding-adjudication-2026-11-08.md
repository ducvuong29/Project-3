# Story 3.7 — Đối chiếu claim với bằng chứng

Ngày: 08/11/2026. Commit của lượt chạy thật: ba49e5eb36a9a1f2049a7231bd781a49985b6086.

## Kết luận và phạm vi nghiệm thu

Phần triển khai checker và luồng V5a đã vượt qua kiểm thử tự động và lượt chạy thật Dev20. Spec 3.7 đang ở trạng thái done; bảng sprint đang ở review để chủ dự án nghiệm thu.

Tiêu chí 3.7 tập trung vào việc gửi đủ claim trong một batch, xử lý verdict/support, retry và lỗi, giữ nguyên draft trong nhánh observe, cùng ghi nhận usage. Chưa có ngưỡng độ chính xác checker được đặt làm điều kiện nghiệm thu trong story này. Việc đối chiếu dưới đây ghi nhận chất lượng thực tế và các điểm cần cải thiện, không tự bổ sung một ngưỡng nghiệm thu mới.

Bản triển khai có thể được nghiệm thu với giới hạn chất lượng được ghi rõ. Chưa đủ bằng chứng để gọi checker là chính xác hoặc đã được hiệu chuẩn cho sản phẩm. Hai kết luận này cần được ghi tách biệt khi đóng story.

## Kết quả đối chiếu

| Nhóm | Phù hợp với bằng chứng theo đánh giá tạm thời | Có dấu hiệu bị loại nhầm | Chưa chốt |
|---|---:|---:|---:|
| Toàn bộ 7 claim bị unsupported | 4 | 2 | 1 |
| Mẫu 12 claim được grounded | 11 | 0 | 1 |

Đây là đánh giá hỗ trợ bằng AI, chưa phải nhãn chuẩn độc lập do người duyệt. Không dùng bảng này để tính accuracy, precision hoặc recall của toàn bộ checker.

## Các trường hợp cần xem

| ID câu/claim | Checker | Đánh giá tạm thời | Nội dung cần xác nhận |
|---|---|---|---|
| e1-002/c5 | unsupported | Có dấu hiệu bị loại nhầm | Điều 410, Bộ luật Dân sự 91/2015/QH13 nêu rõ dẫn chiếu ngoại lệ. Claim chỉ nhắc lại ngoại lệ đó. Lượt kiểm tra lại đổi sang grounded, nhưng context đã được khôi phục, chưa có bản chụp nguyên payload ban đầu. |
| civ-ev-013/c5 | unsupported | Có dấu hiệu bị loại nhầm | Khoản 2 Điều 209 nêu cả quyền và nghĩa vụ. Claim giữ phần nghĩa vụ cùng ngoại lệ về thỏa thuận; việc bỏ phần quyền không làm mở rộng nghĩa vụ. Lượt kiểm tra lại vẫn trả unsupported. |
| civ-cmp-009/c2 | grounded | Cần chốt cách chấm phạm vi claim | Khi đọc riêng c2, có vẻ thiếu điều kiện chứng thực ở khoản 5 Điều 630. Tuy nhiên c3 nêu điều kiện này và c6 ghép đầy đủ. Chưa xác nhận có lỗi bỏ điều kiện trong toàn bộ câu trả lời. |
| w1-un-os-06/c4 | unsupported | Cần chốt phạm vi ngầm hiểu | Điều 38 Luật Hộ tịch 60/2014/QH13 nêu yêu cầu rõ trong một thủ tục cụ thể. Claim không nhắc lại tên thủ tục. Cần chốt có được kế thừa phạm vi từ context hay không. |
| alqac_0120/c3 | unsupported | Tạm phù hợp quy tắc chặt; độ tin cậy vừa | Đã xem riêng nội bộ: claim ghép có phần khẳng định vượt quá bằng chứng đang có. Cần chủ dự án xác nhận. Không sao chép hoặc diễn đạt lại nội dung ALQAC trong báo cáo. |

Ba trường hợp còn lại bị unsupported là e1-001/c4, v2-par-029/c2 và civ-ev-013/c1. Chúng đưa dữ kiện hoặc con số của tình huống vào kết luận, trong khi checker chỉ nhận các văn bản luật làm bằng chứng. Việc bị loại phù hợp quy tắc document-only hiện tại; điều đó không chứng minh dữ kiện người hỏi đưa ra là sai.

Cả 12 claim grounded trong mẫu đều trỏ citation tới chunk nguồn đã được đối chiếu. Một trường hợp vẫn còn vướng cách chấm điều kiện nằm ở claim lân cận.

## Bạn cần xác nhận gì để nghiệm thu 3.7?

1. Xác nhận phạm vi nghiệm thu là luồng checker/V5a theo spec đã duyệt. Bằng chứng kỹ thuật đã có: kiểm thử tự động đạt; 40/40 lượt V3/V5a trả stream hợp lệ; không có lỗi vận hành trong mẫu live.
2. Đọc hai hàng e1-002/c5 và civ-ev-013/c5 trong phiếu duyệt để xác nhận việc ghi nhận hai trường hợp nghi loại nhầm có đúng không. Chúng được giữ như vấn đề chất lượng model cần theo dõi; chưa có ngưỡng chất lượng trong 3.7 buộc phải sửa hết trước nghiệm thu.
3. Xác nhận kết quả V3/V5a được hiểu theo quyết định 2A: kiểm thử offline dùng cùng draft chứng minh nhánh observe không sửa draft; hai lượt sinh độc lập khi chạy live có thể tạo draft khác nhau. Lượt live có 8 cặp giống và 12 cặp khác draft, đã ghi riêng trong artifact.

Khuyến nghị: nghiệm thu phần kỹ thuật 3.7 và ghi rõ giới hạn chất lượng trên. Các quyết định về cách chấm từng claim và bộ hiệu chuẩn nên được xử lý thành bước cải thiện có phạm vi rõ trước khi tuyên bố checker đạt chất lượng sản phẩm.

## Cách đối chiếu và giới hạn

- Xem toàn bộ 7 claim bị loại và 12 claim được chấp nhận: 6 answer, 6 exception, chọn theo quy tắc xác định trước từ 12 câu Dev tự viết khác nhau. Mẫu 12 claim chỉ có 10 nội dung riêng biệt vì có câu luật được lặp lại.
- Nhãn checker được ẩn trong lượt chấm đầu tiên của 18 hàng. Tuy nhiên người chấm đã biết báo cáo sơ bộ trước đó, nên đây chưa phải đánh giá hoàn toàn mù hoặc độc lập. Hàng ALQAC được xem riêng sau khi mở nhãn.
- Lượt chấm riêng ban đầu nghi civ-cmp-009/c2 thiếu điều kiện. Sau khi xem c3/c6, đánh giá cuối được hạ xuống chưa chốt. Cả hai lượt đánh giá đều được giữ nội bộ.
- Đã lưu claim phát ra và ID context, chưa lưu nguyên payload/response checker ban đầu. Đã khôi phục đủ 61/61 chunk theo các ID đã lưu, thuộc 14 nhóm context. Chunk không có article_ids có thể không xuất hiện trong danh sách ID từ SSE.
- Có 59 chunk khớp sau chuẩn hóa với fulltext cache. Hai khoảng trang còn lại của Điều 38/Điều 71 đã được xem: nội dung liên quan có trong nguồn, nhưng tiêu đề trang ngắt giữa câu làm phép tìm chuỗi đơn giản không khớp.
- Chỉ đánh giá mức hỗ trợ từ văn bản được cấp theo prompt hiện tại; không chứng nhận hiệu lực pháp luật hiện hành hay tính đúng của dữ kiện người hỏi.
- Mẫu draft tự nhiên không có verdict contradicted. Smoke kiểm soát có kiểm tra nhánh này, nhưng chưa đo được chất lượng phát hiện mâu thuẫn trên tập đa dạng.
- Lượt đối chiếu này không gọi thêm API có phí và không sửa prompt, model, code hoặc dữ liệu đóng băng.

## Tài liệu để chủ dự án duyệt

Phiếu nội bộ chứa claim tự viết, bằng chứng và ô quyết định: work/data/live37/owner-adjudication.md.

File JSON cùng tên báo cáo chứa đủ 19 kết quả tạm thời, ID nguồn và độ tin cậy. Packet đầy đủ và các lượt chú giải nằm trong work/data/live37/, được gitignore. Nội dung hạn chế của ALQAC không được đưa vào tài liệu có thể công bố.

## Đối chiếu bổ sung trên nguồn chính thống cho hai claim bị loại

Theo yêu cầu của chủ dự án, đã tìm trên web và đối chiếu lại với fulltext cache của corpus. Kết luận của người đánh giá AI: **cả e1-002/c5 và civ-ev-013/c5 nên được chấm grounded**; nhãn unsupported trong lượt live là hai trường hợp loại nhầm theo đánh giá có căn cứ này. Đây vẫn là nhãn đánh giá hỗ trợ bằng AI, không được đổi thành nhãn chuẩn độc lập do con người duyệt.

### e1-002/c5

Khoản 1 Điều 410 nêu quy tắc đối với hợp đồng song vụ đã thỏa thuận thời hạn, đồng thời dẫn chiếu ngoại lệ tại Điều 411 và Điều 413. Claim đang kiểm tra mô tả đúng phần ngoại lệ của quy tắc đó; không khẳng định mọi bên đều được hoãn vô điều kiện. Vì vậy nội dung claim được hỗ trợ trực tiếp.

Nguồn chính thống: [Bộ luật Dân sự 91/2015/QH13 trên Cổng Thông tin điện tử Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2016/01/91_.pdf). Đã đối chiếu thêm nội dung được lập chỉ mục của [bản gốc trên Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/FileData/TW/Lists/vbpq/Attachments/95942/VanBanGoc_91.2015.QH13.P2.pdf) và Điều 410 trong fulltext cache cục bộ.

### civ-ev-013/c5

Khoản 2 Điều 209 quy định quyền và nghĩa vụ theo phần sở hữu, kèm ngoại lệ về thỏa thuận. Claim chỉ nêu phần nghĩa vụ và giữ nguyên ngoại lệ. Về logic, nguồn khẳng định đồng thời hai thành phần thì hỗ trợ việc nêu riêng một thành phần; không bắt buộc sao chép cả phần quyền để nghĩa vụ được grounded.

Nguồn chính thống: [Bộ luật Dân sự 91/2015/QH13 trên Cổng Thông tin điện tử Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2016/01/91.signed.pdf). Nội dung Điều 209 cũng khớp fulltext cache cục bộ.

### Giới hạn và ảnh hưởng tới nghiệm thu

Đã đọc nội dung liên quan từ kết quả lập chỉ mục web của nguồn chính thống và đối chiếu văn bản cục bộ. PDF Chính phủ mở được nhưng công cụ không trích xuất được dòng; truy cập trực tiếp một số trang vbpl.vn trả 403/502. Không tuyên bố đã kiểm tra toàn bộ tình trạng sửa đổi của Bộ luật; nhiệm vụ ở đây là chấm mức hỗ trợ của hai claim bởi đúng điều luật trong corpus.

Giới hạn snapshot của lượt live vẫn giữ nguyên: không có nguyên payload checker ban đầu. Có thể ghi nhận hai lỗi loại nhầm này để nghiệm thu luồng 3.7 kèm hạn chế chất lượng; chưa cần yêu cầu chủ dự án tự tra lại hai điều luật này. Chưa sửa prompt/model và chưa gọi thêm checker.
