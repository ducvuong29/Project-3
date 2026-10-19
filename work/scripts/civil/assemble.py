import json,os,sys
sys.path.insert(0,os.path.dirname(__file__))
import build_a,build_b
FIX={
"phần vượt quá không có hiệu lực":["không có hiệu lực"],
"trả lại tiền đặt cọc":["trả lại tiền cọc","trả lại 50 triệu tiền cọc"],
"một khoản tiền tương đương giá trị tài sản đặt cọc":["một khoản tiền tương đương giá trị tiền cọc"],
"thông báo trước một thời gian hợp lý":["báo trước","trước một thời gian hợp lý"],
"trừ hao mòn tự nhiên":["trừ phần hao mòn tự nhiên"],
"người đại diện theo pháp luật đồng ý":["người đại diện theo pháp luật (cha mẹ) đồng ý"],
"Tòa án chỉ định người giám hộ":["chỉ định người giám hộ"],
"xén rễ, cắt, tỉa cành phần vượt quá":["xén, cắt, tỉa"],
"lập thành văn bản":["lập văn bản"],
"30 năm đối với bất động sản":["30 năm"],"10 năm đối với động sản":["10 năm"],
"kể từ ngày biết hoặc phải biết quyền, lợi ích bị xâm phạm":["biết hoặc phải biết"],
"cha, mẹ phải bồi thường toàn bộ thiệt hại":["cha, mẹ phải bồi thường toàn bộ"],
"trường học phải bồi thường":["Nhà trường đang trực tiếp quản lý phải bồi thường"],
"không có lỗi trong quản lý thì cha mẹ bồi thường":["không có lỗi trong quản lý"],
"chủ sở hữu, người chiếm hữu, người được giao quản lý, sử dụng nhà cửa phải bồi thường":["Chủ sở hữu, người chiếm hữu hoặc người được giao quản lý"],
"công chứng, chứng thực hoặc đăng ký":["công chứng, chứng thực hoặc phải đăng ký"],
"hiệu lực kể từ thời điểm đăng ký":["hiệu lực từ thời điểm đăng ký"],
"nam từ đủ 20 tuổi":["Nam phải từ đủ 20 tuổi"],
"phải đăng ký":["phải được đăng ký"],
"tài sản có trước khi kết hôn là tài sản riêng":["tài sản có trước khi kết hôn"],
"được tặng cho riêng là tài sản riêng":["tặng cho riêng"],
"ngày bản án, quyết định ly hôn có hiệu lực pháp luật":["ngày bản án, quyết định ly hôn của Tòa án có hiệu lực pháp luật"],
"có quyền thăm nom con":["có quyền, nghĩa vụ thăm nom con"],
"con đã thành niên có nghĩa vụ cấp dưỡng cho cha mẹ":["nghĩa vụ cấp dưỡng"],
"không cần phải có sự đồng ý của mẹ":["không cần sự đồng ý của mẹ"],
"người thân thích cùng hàng":["người thân cùng hàng"],
"chỉ được mang thai hộ một lần":["chỉ mang thai hộ một lần"],
"được yêu cầu lãi":["quyền yêu cầu lãi"],
"theo khoản 2 Điều 468":["khoản 2 Điều 468"],
"nơi cư trú hoặc trụ sở của bên cho vay":["nơi cư trú hoặc nơi đặt trụ sở của bên cho vay"],
"trừ vào nghĩa vụ trả tiền":["trừ vào khoản tiền phải thanh toán"],
"tài sản đặt cọc thuộc về bên nhận đặt cọc":["thuộc về bên nhận đặt cọc"],
"thêm khoản tiền tương đương giá trị tiền cọc":["thêm một khoản tiền tương đương giá trị tiền cọc"],
"gia hạn giao tài sản hoặc hủy bỏ hợp đồng":["gia hạn thời gian giao xe hoặc hủy bỏ hợp đồng"],
"trừ nhu cầu sinh hoạt hàng ngày phù hợp lứa tuổi":["trừ giao dịch phục vụ nhu cầu sinh hoạt hàng ngày phù hợp lứa tuổi"],
"tự mình xác lập, thực hiện giao dịch":["tự mình xác lập giao dịch"],
"trừ bất động sản, động sản phải đăng ký":["trừ giao dịch liên quan đến bất động sản, động sản phải đăng ký"],
"cha, mẹ bồi thường phần còn thiếu":["cha, mẹ phải bồi thường phần còn thiếu"],
"phải đăng ký theo pháp luật về hộ tịch":["phải đăng ký tại cơ quan nhà nước có thẩm quyền"],
"cha mẹ đẻ, cha mẹ nuôi":["cha đẻ, mẹ đẻ, cha nuôi, mẹ nuôi"],
"cha đẻ, mẹ đẻ thuộc hàng thừa kế thứ nhất":["Cha đẻ, mẹ đẻ của người chết"],
"trừ trường hợp từ chối để trốn tránh nghĩa vụ tài sản":["trốn tránh thực hiện nghĩa vụ tài sản"],
"các bên có thể thỏa thuận về mức bồi thường":["Các bên có thể thỏa thuận về mức"],
"biết hoặc phải biết quyền, lợi ích bị xâm phạm":["biết hoặc phải biết"],
"người chiếm hữu, sử dụng phải bồi thường trong thời gian chiếm hữu, sử dụng":["Người chiếm hữu, sử dụng súc vật phải bồi thường"],
"nữ từ đủ 18 tuổi trở lên":["Nữ phải từ đủ 18 tuổi trở lên"],
"không thuộc trường hợp cấm kết hôn":["không thuộc các trường hợp cấm kết hôn"],
"thỏa thuận bằng văn bản của vợ chồng":["thỏa thuận bằng văn bản của cả vợ và chồng"],
"được thỏa thuận chia":["thỏa thuận chia"],
"con dưới 36 tháng tuổi giao cho mẹ":["Con dưới 36 tháng tuổi được giao cho mẹ"],
"hòa giải không thành":["hòa giải tại Tòa không thành"],
}
def fixkf(kf,a):
    out=[]
    for k in kf:
        if k.lower() in a.lower(): out.append(k);continue
        c=[x for x in FIX.get(k,[]) if x.lower() in a.lower()]
        assert c,('kf',k,a[:50])
        out.append(c[0])
    return out
def ev(evs): return [dict(e) for e in evs]
recs=[]
for i,x in enumerate(build_a.A,1):
    r=dict(id='civ-ev-%03d'%i,question=x['q'],answer=x['a'],answer_type='free_text',key_facts=fixkf(x['kf'],x['a']),
      evidence=ev(x['evs']),question_type='everyday',history=[],source='self_written',split=None)
    if x['notes']:r['notes']=x['notes']
    recs.append(r)
for ci,c in enumerate(build_b.C,1):
    hist=[]
    for ti,t in enumerate(c,1):
        r=dict(id='civ-conv%02d#%d'%(ci,ti),question=t['q'],answer=t['a'],answer_type='free_text',key_facts=fixkf(t['kf'],t['a']),
          evidence=ev(t['evs']),question_type='follow_up',history=[dict(h) for h in hist],
          standalone_rewrite=t['rw'] or t['q'],source='self_written',split=None)
        if t['notes']:r['notes']=t['notes']
        recs.append(r); hist.append(dict(question=t['q'],answer=t['a']))
out=os.path.expanduser('~/mnt/Downloads/legal-rag-dataset/work/questions/civil/new_everyday_followup.json')
json.dump(recs,open(out,'w'),ensure_ascii=False,indent=1)
print(len(recs))
