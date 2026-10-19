from lib import E
B,H='91','52'
C=[]  # list of convs; each list of turns dict
def conv(*turns): C.append(turns)
def t(q,a,kf,evs,rw=None,notes=''): return dict(q=q,a=a,kf=kf,evs=evs,rw=rw,notes=notes)

conv(
 t("Tôi cho người quen vay 100 triệu và hai bên thỏa thuận lãi 2%/tháng. Mức lãi này có được không?",
   "Không hoàn toàn. 2%/tháng tương đương 24%/năm, vượt giới hạn 20%/năm; phần lãi vượt quá mức này không có hiệu lực.",
   ["20%/năm","phần vượt quá không có hiệu lực"],
   [E(B,468,'1',"Trường hợp các bên có thỏa thuận về lãi suất thì lãi suất theo thỏa thuận không được vượt quá 20%/năm","của khoản tiền vay"),
    E(B,468,'1',"Trường hợp lãi suất theo thỏa thuận vượt quá","không có hiệu lực.")]),
 t("Nếu hai bên chỉ nói là có tính lãi mà không ghi rõ lãi bao nhiêu rồi sau đó tranh chấp thì sao?",
   "Lãi suất được xác định bằng 50% mức lãi suất giới hạn 20%/năm, tức 10%/năm, tính tại thời điểm trả nợ.",
   ["50% mức lãi suất giới hạn","10%/năm"],
   [E(B,468,'2',"2. Trường hợp các bên có thỏa thuận về việc trả lãi","tại thời điểm trả nợ.")],
   "Nếu hợp đồng vay có thỏa thuận trả lãi nhưng không xác định rõ lãi suất và có tranh chấp thì lãi suất được tính thế nào?"),
 t("Còn nếu cho vay không tính lãi mà đến hạn người ta không trả thì tôi có đòi lãi được không?",
   "Có. Bên cho vay có quyền yêu cầu lãi theo mức tại khoản 2 Điều 468 (50% lãi suất giới hạn) trên số tiền chậm trả, tương ứng thời gian chậm trả, trừ khi có thỏa thuận khác.",
   ["được yêu cầu lãi","theo khoản 2 Điều 468","trên số tiền chậm trả"],
   [E(B,466,'4',"4. Trường hợp vay không có lãi","hoặc luật có quy định khác."),
    E(B,468,'2',"2. Trường hợp các bên có thỏa thuận về việc trả lãi","tại thời điểm trả nợ.")],
   "Nếu hợp đồng vay không có lãi mà đến hạn bên vay không trả nợ thì bên cho vay có quyền đòi lãi không và tính thế nào?"),
 t("Thế khi đã đến hạn, việc trả nợ diễn ra ở đâu nếu hai bên không nói gì?",
   "Địa điểm trả nợ là nơi cư trú hoặc nơi đặt trụ sở của bên cho vay, trừ khi có thỏa thuận khác.",
   ["nơi cư trú hoặc trụ sở của bên cho vay"],
   [E(B,466,'3',"3. Địa điểm trả nợ","trừ trường hợp có thỏa thuận khác.")],
   "Nếu hai bên không có thỏa thuận về địa điểm trả nợ trong hợp đồng vay thì bên vay phải trả nợ ở đâu?"))

conv(
 t("Tôi đặt cọc 50 triệu để mua một mảnh đất. Nếu sau đó hai bên ký hợp đồng và thực hiện xong thì số tiền cọc được xử lý ra sao?",
   "Tiền đặt cọc được trả lại cho bên đặt cọc hoặc được trừ vào khoản tiền phải thanh toán theo hợp đồng.",
   ["trả lại cho bên đặt cọc","trừ vào nghĩa vụ trả tiền"],
   [E(B,328,'2',"2. Trường hợp hợp đồng được giao kết, thực hiện","để thực hiện nghĩa vụ trả tiền;")]),
 t("Nếu tôi tự ý không mua nữa thì sao?",
   "Nếu bên đặt cọc từ chối giao kết, thực hiện hợp đồng thì tiền đặt cọc thuộc về bên nhận đặt cọc, tức là bạn mất 50 triệu.",
   ["tài sản đặt cọc thuộc về bên nhận đặt cọc"],
   [E(B,328,'2',"nếu bên đặt cọc từ chối","thuộc về bên nhận đặt cọc;")],
   "Nếu bên đặt cọc mua đất tự ý từ chối giao kết, thực hiện hợp đồng thì tiền đặt cọc 50 triệu xử lý thế nào?"),
 t("Còn nếu bên bán đổi ý không bán nữa thì sao?",
   "Bên bán phải trả lại 50 triệu tiền cọc và thêm một khoản tiền tương đương giá trị tiền cọc (50 triệu), trừ khi có thỏa thuận khác.",
   ["trả lại tiền đặt cọc","thêm khoản tiền tương đương giá trị tiền cọc"],
   [E(B,328,'2',"nếu bên nhận đặt cọc từ chối","trừ trường hợp có thỏa thuận khác.")],
   "Nếu bên nhận đặt cọc (bên bán đất) từ chối giao kết, thực hiện hợp đồng thì họ phải làm gì với khoản tiền cọc 50 triệu?"))

conv(
 t("Tôi thuê một chiếc xe tải của người quen nhưng hợp đồng không ghi thời hạn thuê. Thời hạn thuê được xác định theo đâu?",
   "Thời hạn thuê do các bên thỏa thuận; nếu không có thỏa thuận thì được xác định theo mục đích thuê.",
   ["do các bên thỏa thuận","theo mục đích thuê"],
   [E(B,474,'1',"1. Thời hạn thuê do các bên thỏa thuận","theo mục đích thuê.")]),
 t("Nếu theo mục đích thuê cũng không xác định được thì sao?",
   "Mỗi bên có quyền chấm dứt hợp đồng bất cứ lúc nào, nhưng phải thông báo cho bên kia trước một thời gian hợp lý.",
   ["bất cứ lúc nào","thông báo trước một thời gian hợp lý"],
   [E(B,474,'2',"2. Trường hợp các bên không thỏa thuận về thời hạn thuê","trước một thời gian hợp lý.")],
   "Nếu các bên không thỏa thuận thời hạn thuê xe tải và cũng không xác định được theo mục đích thuê thì việc chấm dứt hợp đồng thế nào?"),
 t("Giả sử chủ xe giao xe chậm hơn ngày hẹn thì tôi làm được gì?",
   "Bên thuê có thể gia hạn thời gian giao xe hoặc hủy bỏ hợp đồng và yêu cầu bồi thường thiệt hại.",
   ["gia hạn giao tài sản hoặc hủy bỏ hợp đồng","yêu cầu bồi thường thiệt hại"],
   [E(B,476,'2',"2. Trường hợp bên cho thuê chậm giao tài sản","yêu cầu bồi thường thiệt hại;")],
   "Nếu bên cho thuê chậm giao xe tải thuê thì bên thuê có quyền gì?"),
 t("Còn khi trả xe, nếu giá trị xe bị giảm so với lúc nhận thì sao?",
   "Chủ xe có quyền yêu cầu bồi thường thiệt hại cho phần giá trị giảm sút, trừ phần hao mòn tự nhiên.",
   ["yêu cầu bồi thường thiệt hại","trừ hao mòn tự nhiên"],
   [E(B,482,'1',"1. Bên thuê phải trả lại tài sản thuê","trừ hao mòn tự nhiên.")],
   "Khi bên thuê trả lại xe tải mà giá trị xe giảm sút so với lúc nhận thì bên cho thuê có quyền gì?"))

conv(
 t("Con trai tôi 13 tuổi tự đi mua chiếc điện thoại giá mấy triệu mà không hỏi bố mẹ. Giao dịch này có vấn đề gì không?",
   "Người từ đủ 6 đến chưa đủ 15 tuổi khi giao dịch phải được người đại diện theo pháp luật đồng ý, trừ giao dịch phục vụ nhu cầu sinh hoạt hàng ngày phù hợp lứa tuổi; mua điện thoại đắt tiền cần bố mẹ đồng ý.",
   ["phải được người đại diện theo pháp luật đồng ý","trừ nhu cầu sinh hoạt hàng ngày phù hợp lứa tuổi"],
   [E(B,21,'3',"3. Người từ đủ sáu tuổi đến chưa đủ mười lăm tuổi","phù hợp với lứa tuổi.")],
   None,"Việc điện thoại đắt tiền không phải nhu cầu sinh hoạt hàng ngày là suy luận"),
 t("Nếu cháu 16 tuổi thì sao?",
   "Người từ đủ 15 đến chưa đủ 18 tuổi tự mình xác lập giao dịch, trừ giao dịch liên quan đến bất động sản, động sản phải đăng ký và giao dịch khác luật yêu cầu người đại diện đồng ý; mua điện thoại cháu có thể tự làm.",
   ["tự mình xác lập, thực hiện giao dịch","trừ bất động sản, động sản phải đăng ký"],
   [E(B,21,'4',"4. Người từ đủ mười lăm tuổi","phải được người đại diện theo pháp luật đồng ý.")],
   "Người 16 tuổi tự mua điện thoại, xác lập giao dịch dân sự thì có cần người đại diện theo pháp luật đồng ý không?"),
 t("Giả sử cháu 16 tuổi đánh nhau làm người khác bị thương thì ai phải đền?",
   "Cháu phải bồi thường bằng tài sản của mình; nếu không đủ thì cha, mẹ phải bồi thường phần còn thiếu bằng tài sản của mình.",
   ["bồi thường bằng tài sản của mình","cha, mẹ bồi thường phần còn thiếu"],
   [E(B,586,'2',"Người từ đủ mười lăm tuổi đến chưa đủ mười tám tuổi gây thiệt hại","tài sản của mình.")],
   "Người 16 tuổi gây thiệt hại cho người khác thì ai phải bồi thường?"))

conv(
 t("Em gái tôi bị mất năng lực hành vi dân sự sau tai nạn, cô ấy chưa chồng chưa con. Ai sẽ làm người giám hộ?",
   "Cha, mẹ là người giám hộ đương nhiên của người thành niên mất năng lực hành vi dân sự chưa có vợ, chồng, con (khi chưa có người giám hộ theo khoản 2 Điều 48).",
   ["cha, mẹ là người giám hộ"],
   [E(B,53,'3',"3. Trường hợp người thành niên mất năng lực hành vi dân sự chưa có vợ","cha, mẹ là người giám hộ.")]),
 t("Còn nếu cả bố và mẹ tôi đều mất năng lực hành vi dân sự thì ai giám hộ?",
   "Người con cả là người giám hộ; nếu người con cả không đủ điều kiện thì người con tiếp theo có đủ điều kiện làm người giám hộ.",
   ["người con cả là người giám hộ"],
   [E(B,53,'2',"2. Trường hợp cha và mẹ đều mất năng lực hành vi dân sự","làm người giám hộ là người giám hộ.")],
   "Nếu cả cha và mẹ đều mất năng lực hành vi dân sự thì ai là người giám hộ của họ?"),
 t("Việc giám hộ này có phải đăng ký không?",
   "Có, phải đăng ký tại cơ quan nhà nước có thẩm quyền theo pháp luật về hộ tịch; người giám hộ đương nhiên không đăng ký vẫn phải thực hiện nghĩa vụ của người giám hộ.",
   ["phải đăng ký theo pháp luật về hộ tịch","giám hộ đương nhiên không đăng ký vẫn phải thực hiện nghĩa vụ"],
   [E(B,46,'3',"3. Việc giám hộ phải được đăng ký","nghĩa vụ của người giám hộ.")],
   "Việc giám hộ có phải đăng ký không, và người giám hộ đương nhiên mà không đăng ký thì có phải thực hiện nghĩa vụ không?"))

conv(
 t("Tôi muốn ủy quyền cho anh trai đi làm thủ tục thay tôi, hai bên không ghi thời hạn ủy quyền. Hợp đồng ủy quyền có hiệu lực bao lâu?",
   "Nếu không có thỏa thuận và pháp luật không quy định thì hợp đồng ủy quyền có hiệu lực 01 năm kể từ ngày xác lập việc ủy quyền.",
   ["01 năm","kể từ ngày xác lập việc ủy quyền"],
   [E(B,563,None,"Thời hạn ủy quyền do các bên thỏa thuận","xác lập việc ủy quyền.")]),
 t("Em họ tôi mới 16 tuổi, nhờ em ấy làm người đại diện cho tôi được không?",
   "Được. Người từ đủ 15 đến chưa đủ 18 tuổi có thể là người đại diện theo ủy quyền, trừ khi pháp luật quy định giao dịch đó phải do người từ đủ 18 tuổi trở lên thực hiện.",
   ["người từ đủ 15 đến chưa đủ 18 tuổi có thể là người đại diện theo ủy quyền"],
   [E(B,138,'3',"3. Người từ đủ mười lăm tuổi","trở lên xác lập, thực hiện.")],
   "Người 16 tuổi có thể làm người đại diện theo ủy quyền cho người khác không?"))

conv(
 t("Bố tôi mất, không để lại di chúc. Những ai thuộc hàng thừa kế thứ nhất?",
   "Hàng thừa kế thứ nhất gồm vợ, chồng, cha đẻ, mẹ đẻ, cha nuôi, mẹ nuôi, con đẻ, con nuôi của người chết.",
   ["vợ, chồng","cha mẹ đẻ, cha mẹ nuôi","con đẻ, con nuôi"],
   [E(B,651,'1.a',"a) Hàng thừa kế thứ nhất gồm","con nuôi của người chết;")]),
 t("Mẹ tôi và ba anh em chúng tôi thì chia như thế nào?",
   "Những người thừa kế cùng hàng được hưởng phần di sản bằng nhau, nên mẹ và ba anh em mỗi người được một phần bằng nhau.",
   ["cùng hàng được hưởng phần di sản bằng nhau"],
   [E(B,651,'2',"2. Những người thừa kế cùng hàng","từ chối nhận di sản.")],
   "Vợ và các con của người chết không để lại di chúc cùng ở hàng thừa kế thứ nhất thì phần di sản được chia như thế nào?"),
 t("Ông bà nội tôi vẫn còn sống thì có được chia phần không?",
   "Có. Cha đẻ, mẹ đẻ của người chết (tức ông bà nội bạn) thuộc hàng thừa kế thứ nhất nên được hưởng phần bằng với vợ và các con.",
   ["cha đẻ, mẹ đẻ thuộc hàng thừa kế thứ nhất"],
   [E(B,651,'1.a',"a) Hàng thừa kế thứ nhất gồm","con nuôi của người chết;"),
    E(B,651,'2',"2. Những người thừa kế cùng hàng","từ chối nhận di sản.")],
   "Cha đẻ, mẹ đẻ của người chết (ông bà nội của tôi) còn sống thì có được hưởng thừa kế cùng hàng với vợ và các con không?",
   "Bẫy: ông bà nội của con là cha mẹ đẻ của người chết nên thuộc hàng 1"),
 t("Nếu bố tôi lập di chúc để lại hết cho người khác thì mẹ tôi có được gì không?",
   "Có. Vợ vẫn được hưởng phần bằng hai phần ba suất của một người thừa kế theo pháp luật nếu không được cho hưởng hoặc được cho ít hơn mức đó.",
   ["hai phần ba suất"],
   [E(B,644,'1',"Những người sau đây vẫn được hưởng","b) Con thành niên mà không có khả năng lao động.")],
   "Nếu người chết lập di chúc để lại toàn bộ tài sản cho người khác thì vợ của người chết có còn được hưởng phần di sản nào không?"))

conv(
 t("Ông tôi không biết chữ và muốn lập di chúc. Làm thế nào để di chúc hợp pháp?",
   "Di chúc của người không biết chữ phải được người làm chứng lập thành văn bản và có công chứng hoặc chứng thực.",
   ["người làm chứng lập thành văn bản","công chứng hoặc chứng thực"],
   [E(B,630,'3',"3. Di chúc của người bị hạn chế về thể chất","công chứng hoặc chứng thực.")]),
 t("Nếu ông chỉ kịp nói miệng trước mặt vài người thân thì sao?",
   "Hợp pháp nếu ông nói ý chí cuối cùng trước ít nhất hai người làm chứng, họ ghi chép lại và cùng ký hoặc điểm chỉ ngay; trong 05 ngày làm việc phải được công chứng hoặc chứng thực xác nhận chữ ký.",
   ["ít nhất hai người làm chứng","05 ngày làm việc"],
   [E(B,630,'5',"5. Di chúc miệng được coi là hợp pháp","cùng ký tên hoặc điểm chỉ."),
    E(B,630,'5',"Trong thời hạn 05 ngày làm việc","của người làm chứng.")],
   "Di chúc miệng của ông có được coi là hợp pháp khi ông chỉ nói trước mặt vài người thân không, và cần điều kiện gì?"),
 t("Còn người thừa kế từ chối nhận di sản chỉ để khỏi trả nợ của mình thì có được không?",
   "Không. Người thừa kế có quyền từ chối nhận di sản, trừ khi việc từ chối nhằm trốn tránh thực hiện nghĩa vụ tài sản của mình đối với người khác.",
   ["trừ trường hợp từ chối để trốn tránh nghĩa vụ tài sản"],
   [E(B,620,'1',"1. Người thừa kế có quyền từ chối nhận di sản","đối với người khác.")],
   "Người thừa kế từ chối nhận di sản nhằm trốn tránh việc trả nợ của chính mình thì có được không?"))

conv(
 t("Bố tôi mất, giờ chủ nợ của bố đòi tôi trả khoản ông còn nợ. Họ có thời hạn bao lâu để yêu cầu?",
   "Thời hiệu yêu cầu người thừa kế thực hiện nghĩa vụ về tài sản của người chết để lại là 03 năm, kể từ thời điểm mở thừa kế.",
   ["03 năm","kể từ thời điểm mở thừa kế"],
   [E(B,623,'3',"3. Thời hiệu yêu cầu người thừa kế thực hiện nghĩa vụ","thời điểm mở thừa kế.")]),
 t("Còn anh trai tôi muốn nhờ Tòa xác nhận quyền thừa kế của anh ấy thì có hạn nào không?",
   "Có. Thời hiệu yêu cầu xác nhận quyền thừa kế của mình hoặc bác bỏ quyền thừa kế của người khác là 10 năm, kể từ thời điểm mở thừa kế.",
   ["10 năm","kể từ thời điểm mở thừa kế"],
   [E(B,623,'2',"2. Thời hiệu để người thừa kế yêu cầu xác nhận quyền thừa kế","thời điểm mở thừa kế.")],
   "Thời hiệu để người thừa kế yêu cầu xác nhận quyền thừa kế của mình là bao lâu?"))

conv(
 t("Tôi bị hàng xóm đánh gây thương tích, tốn nhiều tiền viện phí. Tôi được đòi bồi thường những gì và có thể thỏa thuận mức đền bù với họ không?",
   "Thiệt hại thực tế phải được bồi thường toàn bộ và kịp thời. Các bên có thể thỏa thuận về mức, hình thức bồi thường (tiền, hiện vật hoặc làm một công việc) và bồi thường một lần hay nhiều lần.",
   ["bồi thường toàn bộ và kịp thời","các bên có thể thỏa thuận về mức bồi thường"],
   [E(B,585,'1',"1. Thiệt hại thực tế phải được bồi thường","trừ trường hợp pháp luật có quy định khác.")]),
 t("Còn thời hạn để tôi khởi kiện là bao lâu?",
   "Thời hiệu khởi kiện yêu cầu bồi thường thiệt hại là 03 năm, kể từ ngày người có quyền biết hoặc phải biết quyền, lợi ích hợp pháp của mình bị xâm phạm.",
   ["03 năm","biết hoặc phải biết quyền, lợi ích bị xâm phạm"],
   [E(B,588,None,"Thời hiệu khởi kiện yêu cầu bồi thường thiệt hại là 03 năm","bị xâm phạm.")],
   "Thời hiệu khởi kiện yêu cầu bồi thường thiệt hại do bị đánh gây thương tích là bao lâu và tính từ khi nào?"))

conv(
 t("Con bò nhà hàng xóm húc bị thương con tôi. Ai phải bồi thường?",
   "Chủ sở hữu súc vật phải bồi thường thiệt hại do súc vật gây ra cho người khác.",
   ["chủ sở hữu súc vật phải bồi thường"],
   [E(B,603,'1',"1. Chủ sở hữu súc vật phải bồi thường","trừ trường hợp có thỏa thuận khác.")],
   None,"Quote dài hơn câu đầu nhưng chứa cả vế người chiếm hữu"),
 t("Nếu con bò đó đang gửi cho người khác chăn giữ lúc húc người thì sao?",
   "Người chiếm hữu, sử dụng súc vật phải bồi thường thiệt hại trong thời gian chiếm hữu, sử dụng, trừ khi có thỏa thuận khác.",
   ["người chiếm hữu, sử dụng phải bồi thường trong thời gian chiếm hữu, sử dụng"],
   [E(B,603,'1',"Người chiếm hữu, sử dụng súc vật phải bồi thường","trừ trường hợp có thỏa thuận khác.")],
   "Nếu súc vật gây thiệt hại đang do người khác chiếm hữu, sử dụng (chăn giữ) thì ai phải bồi thường?"))

conv(
 t("Cô gái 17 tuổi và bạn trai 22 tuổi muốn đăng ký kết hôn. Về độ tuổi có đủ điều kiện không?",
   "Chưa. Nữ phải từ đủ 18 tuổi trở lên (nam từ đủ 20 tuổi), nên cô gái 17 tuổi chưa đủ điều kiện.",
   ["nữ từ đủ 18 tuổi trở lên"],
   [E(H,8,'1.a',"1. Nam, nữ kết hôn với nhau phải tuân theo","tuổi trở lên;")]),
 t("Ngoài tuổi ra còn điều kiện nào nữa không?",
   "Việc kết hôn phải do nam và nữ tự nguyện quyết định, không bị mất năng lực hành vi dân sự và không thuộc các trường hợp cấm kết hôn.",
   ["tự nguyện","không bị mất năng lực hành vi dân sự","không thuộc trường hợp cấm kết hôn"],
   [E(H,8,'1.b-d',"b) Việc kết hôn do nam và nữ tự nguyện quyết định;","khoản 2 Điều 5 của Luật này.")],
   "Ngoài độ tuổi, điều kiện để nam nữ được kết hôn còn gồm những gì?"),
 t("Hai vợ chồng đã ly hôn rồi, giờ muốn quay lại thì có phải làm gì không?",
   "Vợ chồng đã ly hôn muốn xác lập lại quan hệ vợ chồng thì phải đăng ký kết hôn.",
   ["phải đăng ký kết hôn"],
   [E(H,9,'2',"2. Vợ chồng đã ly hôn","phải đăng ký kết hôn.")],
   "Vợ chồng đã ly hôn muốn xác lập lại quan hệ vợ chồng thì có phải đăng ký kết hôn lại không?"))

conv(
 t("Sau khi cưới, vợ chồng tôi mua một mảnh đất, sổ chỉ đứng tên chồng. Đất này là tài sản chung hay riêng?",
   "Quyền sử dụng đất có được sau khi kết hôn là tài sản chung của vợ chồng, trừ khi được thừa kế riêng, tặng cho riêng hoặc có được qua giao dịch bằng tài sản riêng.",
   ["quyền sử dụng đất có được sau khi kết hôn là tài sản chung"],
   [E(H,33,'1',"Quyền sử dụng đất mà vợ, chồng có được sau khi kết hôn","thông qua giao dịch bằng tài sản riêng.")]),
 t("Nếu chồng muốn bán mảnh đất đó, anh ấy có cần tôi đồng ý không?",
   "Có. Việc định đoạt bất động sản là tài sản chung phải có thỏa thuận bằng văn bản của cả vợ và chồng.",
   ["thỏa thuận bằng văn bản của vợ chồng","bất động sản"],
   [E(H,35,'2',"2. Việc định đoạt tài sản chung phải có sự thỏa thuận bằng văn bản","a) Bất động sản;")],
   "Chồng muốn bán bất động sản là tài sản chung của vợ chồng thì có cần sự đồng ý của vợ không?"),
 t("Vợ chồng muốn chia bớt một phần tài sản chung ngay khi vẫn đang là vợ chồng thì có được không?",
   "Được. Vợ chồng có thể thỏa thuận chia một phần hoặc toàn bộ tài sản chung; thỏa thuận phải lập thành văn bản, công chứng theo yêu cầu hoặc quy định; không thỏa thuận được thì yêu cầu Tòa án.",
   ["được thỏa thuận chia","lập thành văn bản"],
   [E(H,38,'1',"1. Trong thời kỳ hôn nhân, vợ chồng có quyền thỏa thuận chia","giải quyết."),
    E(H,38,'2',"2. Thỏa thuận về việc chia tài sản chung phải lập thành văn bản","theo quy định của pháp luật.")],
   "Trong thời kỳ hôn nhân, vợ chồng có được chia một phần tài sản chung không và thủ tục thế nào?"))

conv(
 t("Vợ chồng tôi sắp ly hôn, con mới 2 tuổi. Con thường được giao cho ai nuôi?",
   "Con dưới 36 tháng tuổi được giao cho mẹ trực tiếp nuôi, trừ khi người mẹ không đủ điều kiện hoặc cha mẹ có thỏa thuận khác phù hợp với lợi ích của con.",
   ["con dưới 36 tháng tuổi giao cho mẹ"],
   [E(H,81,'3',"3. Con dưới 36 tháng tuổi","lợi ích của con.")]),
 t("Nếu con đã 9 tuổi thì sao, Tòa có hỏi ý kiến cháu không?",
   "Tòa giao con cho một bên nuôi căn cứ vào quyền lợi mọi mặt của con; con từ đủ 07 tuổi trở lên thì phải xem xét nguyện vọng của con.",
   ["từ đủ 07 tuổi","xem xét nguyện vọng của con"],
   [E(H,81,'2',"trường hợp không thỏa thuận được thì Tòa án quyết định","phải xem xét nguyện vọng của con.")],
   "Nếu con đã 9 tuổi mà cha mẹ ly hôn không thỏa thuận được người nuôi thì Tòa có xem xét nguyện vọng của con không?"),
 t("Người không được nuôi con thì có nghĩa vụ gì với con?",
   "Có nghĩa vụ cấp dưỡng cho con và tôn trọng quyền của con được sống chung với người trực tiếp nuôi.",
   ["nghĩa vụ cấp dưỡng cho con"],
   [E(H,82,'1-2',"1. Cha, mẹ không trực tiếp nuôi con có nghĩa vụ tôn trọng","cấp dưỡng cho con.")],
   "Cha hoặc mẹ không trực tiếp nuôi con sau ly hôn có nghĩa vụ gì đối với con?"))

conv(
 t("Chồng tôi thường xuyên đánh đập tôi, tôi muốn đơn phương ly hôn thì Tòa có cho không?",
   "Nếu hòa giải tại Tòa không thành, Tòa cho ly hôn khi có căn cứ về hành vi bạo lực gia đình hoặc vi phạm nghiêm trọng quyền, nghĩa vụ vợ chồng khiến hôn nhân lâm vào tình trạng trầm trọng.",
   ["bạo lực gia đình","hòa giải không thành"],
   [E(H,56,'1',"1. Khi vợ hoặc chồng yêu cầu ly hôn mà hòa giải tại Tòa án không thành","mục đích của hôn nhân không đạt được.")]),
 t("Còn nếu chồng tôi bị Tòa tuyên bố mất tích thì sao?",
   "Nếu vợ hoặc chồng của người bị Tòa tuyên bố mất tích yêu cầu ly hôn thì Tòa án giải quyết cho ly hôn.",
   ["Tòa án giải quyết cho ly hôn"],
   [E(H,56,'2',"2. Trong trường hợp vợ hoặc chồng của người bị Tòa án tuyên bố mất tích","giải quyết cho ly hôn.")],
   "Nếu chồng bị Tòa án tuyên bố mất tích và vợ yêu cầu ly hôn thì Tòa giải quyết thế nào?"))
