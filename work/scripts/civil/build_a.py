from lib import E
B,H='91','52'
A=[]
def a(k,q,ans,kf,evs,notes=''):
    A.append(dict(q=q,a=ans,kf=kf,evs=evs,notes=notes))
# ---- BLDS
a(B,"Tôi cho một người quen vay 50 triệu và hai bên thỏa thuận lãi 3%/tháng. Mức lãi này có được pháp luật chấp nhận không?",
 "Không hoàn toàn. Lãi thỏa thuận không được vượt quá 20%/năm; 3%/tháng tức 36%/năm nên phần lãi vượt quá 20%/năm không có hiệu lực.",
 ["20%/năm","phần vượt quá không có hiệu lực"],
 [E(B,468,'1',"Trường hợp các bên có thỏa thuận về lãi suất thì lãi suất theo thỏa thuận không được vượt quá 20%/năm","của khoản tiền vay"),
  E(B,468,'1',"Trường hợp lãi suất theo thỏa thuận vượt quá","không có hiệu lực.")])
a(B,"Tôi cho bạn vay tiền, hai bên có nói là sẽ tính lãi nhưng không ghi con số lãi cụ thể, giờ hai bên cãi nhau. Lãi tính theo mức nào?",
 "Lãi suất được xác định bằng 50% mức lãi suất giới hạn (20%/năm), tức 10%/năm, tính tại thời điểm trả nợ.",
 ["50% mức lãi suất giới hạn","10%/năm"],
 [E(B,468,'2',"2. Trường hợp các bên có thỏa thuận về việc trả lãi","tại thời điểm trả nợ.")])
a(B,"Tôi đặt cọc 100 triệu để mua nhà, giờ chủ nhà đổi ý không bán nữa. Tôi được đòi lại những gì?",
 "Chủ nhà phải trả lại tiền cọc và thêm một khoản tiền tương đương giá trị tiền cọc (tức thêm 100 triệu), trừ khi hai bên có thỏa thuận khác.",
 ["trả lại tiền đặt cọc","một khoản tiền tương đương giá trị tài sản đặt cọc"],
 [E(B,328,'2',"nếu bên đặt cọc từ chối","trừ trường hợp có thỏa thuận khác.")])
a(B,"Tôi vay tiền của anh bạn ở tỉnh khác và hai bên chưa nói rõ sẽ trả nợ ở đâu. Vậy tôi phải trả nợ ở đâu?",
 "Trả tại nơi cư trú của bên cho vay (hoặc nơi đặt trụ sở nếu là tổ chức), trừ khi hai bên có thỏa thuận khác.",
 ["nơi cư trú của bên cho vay"],
 [E(B,466,'3',"3. Địa điểm trả nợ","trừ trường hợp có thỏa thuận khác.")])
a(B,"Tôi thuê một máy phát điện của một cửa hàng, hai bên không nói thuê bao lâu và cũng không thể suy ra từ mục đích thuê. Khi nào mỗi bên có thể dừng hợp đồng?",
 "Mỗi bên có quyền chấm dứt hợp đồng bất cứ lúc nào, nhưng phải thông báo cho bên kia trước một thời gian hợp lý.",
 ["bất cứ lúc nào","thông báo trước một thời gian hợp lý"],
 [E(B,474,'2',"2. Trường hợp các bên không thỏa thuận về thời hạn thuê","trước một thời gian hợp lý.")])
a(B,"Tôi thuê một máy photocopy nhưng khi nhận về thì máy chạy kém hơn nhiều so với chất lượng chủ cam kết lúc thỏa thuận. Tôi có thể yêu cầu gì?",
 "Bạn có quyền yêu cầu chủ máy sửa chữa, giảm giá thuê, hoặc hủy bỏ hợp đồng và yêu cầu bồi thường thiệt hại.",
 ["sửa chữa","giảm giá thuê","hủy bỏ hợp đồng"],
 [E(B,476,'2',"nếu tài sản thuê không đúng chất lượng","yêu cầu bồi thường thiệt hại.")])
a(B,"Tôi thuê một chiếc máy ảnh, lúc trả lại thì máy bị xuống cấp nhiều so với lúc nhận. Chủ máy có quyền đòi tôi điều gì?",
 "Bên thuê phải trả lại tài sản trong tình trạng như khi nhận; nếu giá trị bị giảm sút thì chủ có quyền yêu cầu bồi thường thiệt hại, trừ phần hao mòn tự nhiên.",
 ["bồi thường thiệt hại","trừ hao mòn tự nhiên"],
 [E(B,482,'1',"1. Bên thuê phải trả lại tài sản thuê","trừ hao mòn tự nhiên.")])
a(B,"Em họ tôi 16 tuổi muốn tự bán chiếc xe máy đã đăng ký đứng tên em. Em có tự làm được hay phải có bố mẹ đồng ý?",
 "Phải có người đại diện theo pháp luật (cha mẹ) đồng ý, vì người từ đủ 15 đến dưới 18 tuổi không được tự mình giao dịch đối với động sản phải đăng ký như xe máy.",
 ["động sản phải đăng ký","người đại diện theo pháp luật đồng ý"],
 [E(B,21,'4',"4. Người từ đủ mười lăm tuổi","phải được người đại diện theo pháp luật đồng ý.")])
a(B,"Chồng tôi bị mất năng lực hành vi dân sự sau một tai nạn nghiêm trọng. Ai là người giám hộ cho anh ấy?",
 "Vợ là người giám hộ của chồng (người giám hộ đương nhiên, khi chưa có người giám hộ theo khoản 2 Điều 48).",
 ["vợ là người giám hộ"],
 [E(B,53,'1',"1. Trường hợp vợ là người mất năng lực hành vi dân sự","thì vợ là người giám hộ.")])
a(B,"Mẹ tôi lớn tuổi, đầu óc lúc tỉnh lúc lẫn, không còn tự quyết định được mọi việc nhưng chưa đến mức mất hẳn khả năng. Có cách nào để pháp luật hỗ trợ bà?",
 "Theo yêu cầu của người có quyền, lợi ích liên quan, Tòa án dựa trên kết luận giám định pháp y tâm thần có thể tuyên bố bà là người có khó khăn trong nhận thức, làm chủ hành vi và chỉ định người giám hộ.",
 ["giám định pháp y tâm thần","Tòa án chỉ định người giám hộ"],
 [E(B,23,'1',"theo yêu cầu của người này","xác định quyền, nghĩa vụ của người giám hộ.")])
a(B,"Nhà tôi và nhà hàng xóm tranh chấp ranh giới đất, không có giấy tờ ghi rõ nhưng hàng rào hiện tại đã có từ hơn 30 năm nay không ai tranh chấp. Ranh giới được xác định dựa vào đâu?",
 "Ranh giới xác định theo thỏa thuận hoặc quyết định của cơ quan có thẩm quyền; cũng có thể theo tập quán hoặc ranh giới đã tồn tại từ 30 năm trở lên mà không có tranh chấp.",
 ["ranh giới đã tồn tại từ 30 năm trở lên mà không có tranh chấp"],
 [E(B,175,'1',"Ranh giới giữa các bất động sản liền kề được xác định","mà không có tranh chấp.")])
a(B,"Cây mít nhà hàng xóm mọc cành sang sân nhà tôi, che hết nắng. Theo luật thì phần cành cây vượt qua ranh giới phải xử lý thế nào?",
 "Phần rễ, cành cây vượt quá ranh giới phải được xén, cắt, tỉa bỏ, trừ khi hai bên có thỏa thuận khác.",
 ["xén rễ, cắt, tỉa cành phần vượt quá"],
 [E(B,175,'2',"Người sử dụng đất chỉ được trồng cây","trừ trường hợp có thỏa thuận khác.")])
a(B,"Ba anh em góp tiền mua chung một mảnh đất, mỗi người có phần riêng ghi rõ (50%, 30%, 20%). Quyền và nghĩa vụ của mỗi người đối với mảnh đất được tính thế nào?",
 "Mỗi người có quyền, nghĩa vụ đối với mảnh đất chung tương ứng với phần quyền sở hữu của mình, trừ khi có thỏa thuận khác.",
 ["tương ứng với phần quyền sở hữu của mình"],
 [E(B,209,'2',"Mỗi chủ sở hữu chung theo phần có quyền, nghĩa vụ","trừ trường hợp có thỏa thuận khác.")])
a(B,"Ông A mất, không để lại di chúc, còn vợ, hai con, mẹ ruột và một anh trai. Trong số này ai thuộc hàng thừa kế thứ nhất?",
 "Hàng thứ nhất gồm vợ, chồng, cha mẹ đẻ, cha mẹ nuôi, con đẻ, con nuôi của người chết; nên vợ, hai con và mẹ ruột thuộc hàng thứ nhất, còn anh trai thuộc hàng thứ hai.",
 ["vợ, hai con và mẹ ruột thuộc hàng thứ nhất","anh trai thuộc hàng thứ hai"],
 [E(B,651,'1.a',"a) Hàng thừa kế thứ nhất gồm","con nuôi của người chết;"),
  E(B,651,'1.b',"b) Hàng thừa kế thứ hai gồm","em ruột của người chết;")])
a(B,"Cụ ông mất không có di chúc, để lại 600 triệu, cụ bà và hai người con đều còn sống. Số tiền sẽ được chia như thế nào?",
 "Vợ và hai con cùng ở hàng thừa kế thứ nhất nên được hưởng phần di sản bằng nhau, mỗi người 200 triệu.",
 ["phần di sản bằng nhau","200 triệu"],
 [E(B,651,'2',"2. Những người thừa kế cùng hàng","từ chối nhận di sản.")],
 "Phép chia 600/3 là suy ra từ nguyên tắc chia đều")
a(B,"Bố tôi lập di chúc để toàn bộ tài sản cho người em trai của ông, không cho mẹ tôi gì cả. Mẹ tôi có còn được hưởng chút nào không?",
 "Có. Vợ vẫn được hưởng phần di sản bằng hai phần ba suất của một người thừa kế theo pháp luật, nếu không được cho hưởng hoặc được cho ít hơn mức đó.",
 ["hai phần ba suất"],
 [E(B,644,'1',"Những người sau đây vẫn được hưởng","b) Con thành niên mà không có khả năng lao động.")])
a(B,"Con gái tôi 16 tuổi, sắp phải phẫu thuật nặng nên muốn lập di chúc. Cháu có được lập không và cần điều kiện gì?",
 "Được, nhưng di chúc phải lập thành văn bản và phải được cha, mẹ hoặc người giám hộ đồng ý về việc lập di chúc.",
 ["lập thành văn bản","cha, mẹ hoặc người giám hộ đồng ý"],
 [E(B,630,'2',"2. Di chúc của người từ đủ mười lăm tuổi","đồng ý về việc lập di chúc.")])
a(B,"Bà ngoại mất để lại căn nhà, tôi không muốn nhận phần của mình mà để cho dì tôi. Tôi phải làm thủ tục thế nào và trước thời điểm nào?",
 "Phải lập văn bản từ chối gửi đến người quản lý di sản, những người thừa kế khác, người được giao phân chia di sản; và phải thể hiện trước thời điểm phân chia di sản.",
 ["lập thành văn bản","trước thời điểm phân chia di sản"],
 [E(B,620,'2-3',"2. Việc từ chối nhận di sản","trước thời điểm phân chia di sản.")])
a(B,"Ông nội mất cách đây 12 năm để lại một mảnh đất và một chiếc xe máy, gia đình chưa chia. Giờ muốn chia thì còn kịp không?",
 "Mảnh đất (bất động sản) còn kịp vì thời hiệu là 30 năm. Xe máy (động sản) thời hiệu 10 năm đã hết, nên thuộc về người thừa kế đang quản lý nó.",
 ["30 năm đối với bất động sản","10 năm đối với động sản"],
 [E(B,623,'1',"Thời hiệu để người thừa kế yêu cầu chia di sản","thuộc về người thừa kế đang quản lý di sản đó.")])
a(B,"Tôi bị người khác gây tai nạn làm hỏng xe và tôi biết rõ người gây ra. Tối đa bao lâu thì tôi phải khởi kiện đòi bồi thường, tính từ khi nào?",
 "Thời hiệu khởi kiện là 03 năm, kể từ ngày người bị thiệt hại biết hoặc phải biết quyền, lợi ích hợp pháp của mình bị xâm phạm.",
 ["03 năm","kể từ ngày biết hoặc phải biết quyền, lợi ích bị xâm phạm"],
 [E(B,588,None,"Thời hiệu khởi kiện yêu cầu bồi thường thiệt hại là 03 năm","bị xâm phạm.")])
a(B,"Con trai tôi 12 tuổi đá bóng làm vỡ cửa kính nhà hàng xóm. Ai phải đền?",
 "Con chưa đủ 15 tuổi mà còn cha, mẹ thì cha, mẹ phải bồi thường toàn bộ; nếu tài sản của cha mẹ không đủ mà con có tài sản riêng thì lấy tài sản đó bồi thường phần còn thiếu.",
 ["cha, mẹ phải bồi thường toàn bộ thiệt hại"],
 [E(B,586,'2',"Người chưa đủ mười lăm tuổi gây thiệt hại","trừ trường hợp quy định tại Điều 599 của Bộ luật này.")])
a(B,"Con tôi 9 tuổi vô tình làm bạn bị thương khi đang học trên lớp. Nhà trường hay gia đình tôi phải bồi thường?",
 "Nhà trường đang trực tiếp quản lý phải bồi thường; nếu trường chứng minh được mình không có lỗi trong quản lý thì cha, mẹ hoặc người giám hộ của học sinh phải bồi thường.",
 ["trường học phải bồi thường","không có lỗi trong quản lý thì cha mẹ bồi thường"],
 [E(B,599,'1',"1. Người chưa đủ mười lăm tuổi","phải bồi thường thiệt hại xảy ra."),
  E(B,599,'3',"3. Trường học, bệnh viện, pháp nhân khác quy định","người mất năng lực hành vi dân sự phải bồi thường.")])
a(B,"Bức tường nhà bên cạnh bị sập đè hỏng chiếc xe của tôi. Ai phải bồi thường cho tôi?",
 "Chủ sở hữu, người chiếm hữu hoặc người được giao quản lý, sử dụng ngôi nhà phải bồi thường; nếu người thi công có lỗi thì phải liên đới bồi thường.",
 ["chủ sở hữu, người chiếm hữu, người được giao quản lý, sử dụng nhà cửa phải bồi thường"],
 [E(B,605,None,"Chủ sở hữu, người chiếm hữu, người được giao quản lý, sử dụng nhà cửa","phải liên đới bồi thường.")])
a(B,"Bố tôi muốn cho tôi căn nhà đã có sổ đỏ bằng một tờ giấy viết tay có hai bên ký. Việc tặng cho này có giá trị không, khi nào có hiệu lực?",
 "Tặng cho bất động sản phải lập văn bản có công chứng, chứng thực hoặc phải đăng ký nếu bất động sản phải đăng ký quyền sở hữu; hợp đồng có hiệu lực từ thời điểm đăng ký.",
 ["công chứng, chứng thực hoặc đăng ký","hiệu lực kể từ thời điểm đăng ký"],
 [E(B,459,'1',"1. Tặng cho bất động sản phải","theo quy định của luật."),
  E(B,459,'2',"2. Hợp đồng tặng cho bất động sản có hiệu lực","thời điểm chuyển giao tài sản.")])
# ---- HNGĐ
a(H,"Cháu trai 19 tuổi và bạn gái 18 tuổi, cả hai hoàn toàn tự nguyện, muốn đi đăng ký kết hôn. Về độ tuổi đã đủ điều kiện chưa?",
 "Chưa. Nam phải từ đủ 20 tuổi trở lên, nữ từ đủ 18 tuổi trở lên; cháu trai mới 19 tuổi nên chưa đủ điều kiện.",
 ["nam từ đủ 20 tuổi","nữ từ đủ 18 tuổi"],
 [E(H,8,'1.a',"1. Nam, nữ kết hôn với nhau phải tuân theo","tuổi trở lên;")])
a(H,"Hai chúng tôi sống chung và đã tổ chức đám cưới theo phong tục nhưng chưa đăng ký ở ủy ban. Về pháp lý chúng tôi có được coi là vợ chồng không?",
 "Không. Kết hôn phải được đăng ký tại cơ quan nhà nước có thẩm quyền; việc kết hôn không đăng ký thì không có giá trị pháp lý.",
 ["phải đăng ký","không có giá trị pháp lý"],
 [E(H,9,'1',"1. Việc kết hôn phải được đăng ký","không có giá trị pháp lý.")])
a(H,"Vợ chồng tôi đang tranh chấp một khoản tiền tiết kiệm, chồng nói là của riêng anh ấy nhưng không có giấy tờ gì chứng minh. Tòa sẽ coi đó là tài sản gì?",
 "Nếu không có căn cứ chứng minh là tài sản riêng của mỗi bên thì khoản tiền đang tranh chấp được coi là tài sản chung của vợ chồng.",
 ["được coi là tài sản chung"],
 [E(H,33,'3',"3. Trong trường hợp không có căn cứ để chứng minh","được coi là tài sản chung.")])
a(H,"Trước khi cưới tôi đã có căn nhà đứng tên mình, và sau cưới lại được bố mẹ tặng riêng một mảnh đất. Hai tài sản này là của chung hay riêng của tôi?",
 "Đều là tài sản riêng: tài sản có trước khi kết hôn và tài sản được thừa kế riêng, tặng cho riêng trong thời kỳ hôn nhân là tài sản riêng của vợ, chồng.",
 ["tài sản có trước khi kết hôn là tài sản riêng","được tặng cho riêng là tài sản riêng"],
 [E(H,43,'1',"1. Tài sản riêng của vợ, chồng gồm","trong thời kỳ hôn nhân;")])
a(H,"Vợ tôi đang mang thai 5 tháng, tôi muốn nộp đơn xin ly hôn thì có được không?",
 "Không. Chồng không có quyền yêu cầu ly hôn khi vợ đang có thai, sinh con hoặc đang nuôi con dưới 12 tháng tuổi.",
 ["chồng không có quyền yêu cầu ly hôn","vợ đang có thai"],
 [E(H,51,'3',"3. Chồng không có quyền yêu cầu ly hôn","dưới 12 tháng tuổi.")])
a(H,"Vợ chồng tôi đều muốn ly hôn êm thấm, đã thống nhất việc chia tài sản và nuôi con. Khi nào Tòa án sẽ công nhận cho thuận tình ly hôn?",
 "Khi Tòa thấy hai bên thật sự tự nguyện ly hôn và đã thỏa thuận về chia tài sản, nuôi dưỡng con, bảo đảm quyền lợi chính đáng của vợ và con.",
 ["thật sự tự nguyện","quyền lợi chính đáng của vợ và con"],
 [E(H,55,None,"Trong trường hợp vợ chồng cùng yêu cầu ly hôn","quyền lợi chính đáng của vợ và con thì Tòa án công nhận thuận tình ly hôn;")])
a(H,"Tòa án vừa tuyên cho vợ chồng tôi ly hôn. Từ thời điểm nào thì quan hệ hôn nhân của chúng tôi chính thức chấm dứt?",
 "Kể từ ngày bản án, quyết định ly hôn của Tòa án có hiệu lực pháp luật.",
 ["ngày bản án, quyết định ly hôn có hiệu lực pháp luật"],
 [E(H,57,'1',"1. Quan hệ hôn nhân chấm dứt","có hiệu lực pháp luật.")])
a(H,"Ly hôn rồi, vợ chồng tôi không thỏa thuận được ai nuôi bé 9 tuổi. Tòa sẽ dựa vào gì để giao con, và có hỏi ý kiến con không?",
 "Tòa giao con cho một bên trực tiếp nuôi căn cứ vào quyền lợi về mọi mặt của con; con từ đủ 07 tuổi trở lên thì phải xem xét nguyện vọng của con.",
 ["quyền lợi về mọi mặt của con","từ đủ 07 tuổi"],
 [E(H,81,'2',"trường hợp không thỏa thuận được thì Tòa án quyết định","phải xem xét nguyện vọng của con.")])
a(H,"Sau ly hôn con ở với mẹ, tôi là bố nhưng bị mẹ cháu cấm đến thăm. Tôi có quyền thăm con không?",
 "Có. Người không trực tiếp nuôi con có quyền, nghĩa vụ thăm nom con mà không ai được cản trở.",
 ["có quyền thăm nom con","không ai được cản trở"],
 [E(H,82,'3',"3. Sau khi ly hôn, người không trực tiếp nuôi con","không ai được cản trở.")])
a(H,"Sau ly hôn tôi phải cấp dưỡng cho con. Nếu hai bên không đồng ý với nhau thì mức cấp dưỡng được quyết định thế nào?",
 "Hai bên thỏa thuận dựa trên thu nhập, khả năng thực tế của người cấp dưỡng và nhu cầu thiết yếu của người được cấp dưỡng; không thỏa thuận được thì yêu cầu Tòa án giải quyết.",
 ["thu nhập, khả năng thực tế","yêu cầu Tòa án giải quyết"],
 [E(H,116,'1',"1. Mức cấp dưỡng do","yêu cầu Tòa án giải quyết.")])
a(H,"Mẹ tôi già yếu, không đi làm được và không có tài sản, còn tôi đã lập gia đình ở riêng. Tôi có bắt buộc phải cấp dưỡng cho mẹ không?",
 "Có. Con đã thành niên không sống chung với cha, mẹ có nghĩa vụ cấp dưỡng khi cha, mẹ không có khả năng lao động và không có tài sản để tự nuôi mình.",
 ["con đã thành niên có nghĩa vụ cấp dưỡng cho cha mẹ","không có khả năng lao động và không có tài sản"],
 [E(H,111,None,"Con đã thành niên không sống chung với cha, mẹ","tài sản để tự nuôi mình.")])
a(H,"Ly hôn xong, tôi không có việc làm, sức khỏe yếu nên rất túng thiếu. Tôi có thể yêu cầu chồng cũ giúp đỡ về tiền bạc không?",
 "Có thể. Nếu bên khó khăn, túng thiếu yêu cầu cấp dưỡng và có lý do chính đáng thì bên kia có nghĩa vụ cấp dưỡng theo khả năng của mình.",
 ["lý do chính đáng","cấp dưỡng theo khả năng của mình"],
 [E(H,115,None,"Khi ly hôn nếu bên khó khăn, túng thiếu","theo khả năng của mình.")])
a(H,"Vợ chồng tôi ly hôn xong, 8 tháng sau chị ấy sinh con. Đứa bé có được coi là con chung của chúng tôi không?",
 "Có. Con sinh ra trong thời hạn 300 ngày kể từ thời điểm chấm dứt hôn nhân được coi là con do người vợ có thai trong thời kỳ hôn nhân, nên là con chung của vợ chồng.",
 ["300 ngày","con chung của vợ chồng"],
 [E(H,88,'1',"Con sinh ra trong thời kỳ hôn nhân hoặc","trong thời kỳ hôn nhân.")],"Câu 'có thai trong thời kỳ hôn nhân là con chung' đã nằm trong quote")
a(H,"Tôi 25 tuổi và muốn nhận lại người cha ruột, nhưng mẹ tôi không đồng ý. Tôi có cần mẹ đồng ý mới được nhận cha không?",
 "Không. Con đã thành niên nhận cha thì không cần sự đồng ý của mẹ.",
 ["không cần phải có sự đồng ý của mẹ"],
 [E(H,90,'1-2',"Con có quyền nhận cha, mẹ của mình","không cần phải có sự đồng ý của cha.")])
a(H,"Vợ chồng tôi chưa có con và vợ tôi không thể mang thai. Chị gái tôi đã từng sinh con, đồng ý mang thai hộ. Cần những điều kiện gì?",
 "Phải tự nguyện, lập văn bản; vợ có xác nhận y tế không thể mang thai, vợ chồng chưa có con chung, đã được tư vấn; người mang thai hộ là người thân cùng hàng, đã từng sinh con và chỉ mang thai hộ một lần.",
 ["vợ chồng chưa có con chung","người thân thích cùng hàng","chỉ được mang thai hộ một lần"],
 [E(H,95,'2',"2. Vợ chồng có quyền nhờ người mang thai hộ","tư vấn về y tế, pháp lý, tâm lý."),
  E(H,95,'3',"3. Người được nhờ mang thai hộ","chỉ được mang thai hộ một lần;")],"Answer rút gọn, bỏ điều kiện độ tuổi/xác nhận sức khỏe")
a(H,"Sau ly hôn, căn nhà là tài sản riêng của chồng cũ nhưng tôi không có chỗ ở nào khác. Tôi có được ở lại tạm không?",
 "Có thể: người có khó khăn về chỗ ở được lưu cư trong thời hạn 06 tháng kể từ ngày quan hệ hôn nhân chấm dứt, trừ khi các bên có thỏa thuận khác.",
 ["06 tháng","từ ngày quan hệ hôn nhân chấm dứt"],
 [E(H,63,None,"Nhà ở thuộc sở hữu riêng của vợ, chồng","các bên có thỏa thuận khác.")])
