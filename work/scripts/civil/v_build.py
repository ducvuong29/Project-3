import json,sys,os
import v_lib as L
norm=L.norm
O='dist_33-2005-QH11_bo-luat-dan-su-2005.pdf';N='core_91-2015-QH13_bo-luat-dan-su.pdf'
H='dist_22-2000-QH10_luat-hon-nhan-gia-dinh-2000.pdf';M='core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.pdf'
LAW={O:'33/2005/QH11',N:'91/2015/QH13',H:'22/2000/QH10',M:'52/2014/QH13'}
def ev(f,aid,start,end,clause=None,law=None,after=1,minw=15,maxw=80,**kw):
    start=norm(start);end=norm(end)
    n=len(L.doc(f))
    for p in range(after,n+1):
        t=L.page(f,p);i=t.find(start)
        if i<0: continue
        for q in range(p,min(p+2,n)+1):
            tt=L.span(f,p,q);i=tt.find(start)
            j=tt.find(end,i)
            if j>=0:
                quote=tt[i:j+len(end)];w=len(quote.split())
                assert minw<=w<=maxw,(f,aid,w,quote)
                d={"file":f,"law_id":law or LAW[f],"article_id":str(aid)}
                if clause: d["clause"]=str(clause)
                d.update({"start_page":p,"end_page":q,"quote":quote});d.update(kw);return d
        raise Exception(('end not found',start,end))
    raise Exception(('start not found',start))
