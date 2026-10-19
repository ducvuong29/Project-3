import sys,re,json,os
sys.path.insert(0,'scripts/civil')
from u_art import ST,LAW,pages
from u_grep import search,norm
from u_kws import KW
KW.update({
'O1':["thue thu nhap ca nhan","thue thu nhap tu thua ke","thue thua ke","thue suat","thue chuyen nhuong"],
'O4':["van phong dang ky dat dai","luat dat dai","cap giay chung nhan quyen su dung dat","so hong","giay chung nhan quyen so huu nha o"],
'O5':["the tam tru","gia han the tam tru","thi thuc nhap canh","visa","luat xuat nhap canh"],
'N10':["so nguoi tham gia ho toi da","so ky gop","muc gop ho","chu hui","cho vay nang lai"],
'N12':["chi phi mai tang","mai tang","muc toi da chi phi mai tang","tien mai tang","chi phi hop ly theo tap quan"],
'N8':["muc phat vi pham toi da","muc phat toi da","phan tram gia tri nghia vu bi vi pham","8%","tam phan tram"],
})
FILE={k:v+'.pdf' for k,v in ST.items()}
PG={}
def getp(k):
    if k not in PG: PG[k]=pages(ST[k])
    return PG[k]
IDX={}
def art_range(k,n):
    if k not in IDX: IDX[k]=json.load(open(f'data/article_index/{ST[k]}.json'))['articles']
    a=[x for x in IDX[k] if str(x['article_id'])==str(n)][0]
    return a['start_page'],a['end_page']
def W(s): return re.sub(r'\s+',' ',s).strip()
def quote(k,n,s,e):
    sp,ep=art_range(k,n); P=getp(k)
    txt=""; marks=[]
    for p in range(sp,ep+1):
        marks.append((len(txt),p)); txt+=W(P[p])+" "
    i=txt.find(s)
    assert i>=0,("start not found",k,n,s)
    j=txt.find(e,i)
    assert j>=0,("end not found",k,n,e)
    j+=len(e); q=txt[i:j].strip()
    assert 'CÔNG BÁO' not in q,("header in quote",k,n,q)
    nw=len(q.split()); assert 15<=nw<=80,("words",nw,k,n,q)
    def pg(pos):
        r=sp
        for off,p in marks:
            if off<=pos: r=p
        return r
    return dict(file=FILE[k],law_id=LAW[k],article_id=str(n),start_page=pg(i),end_page=pg(j-1),quote=q)
def ev(k,n,s,e,clause=None):
    d=quote(k,n,s,e)
    if clause: d['clause']=clause
    # reorder keys
    out={x:d[x] for x in ['file','law_id','article_id']}
    if clause: out['clause']=clause
    for x in ['start_page','end_page','quote']: out[x]=d[x]
    return out
def kwnote(key,why):
    parts=[]
    for kw in KW[key]:
        parts.append(f"'{kw}' ({len(search(kw,0))})")
    return "Tìm trên toàn bộ 45 PDF (đã chuẩn hóa bỏ dấu, không phân biệt hoa/thường) các từ khóa: "+"; ".join(parts)+". "+why
