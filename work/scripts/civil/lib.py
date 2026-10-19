import re,json
from art import idx,pages
LAW={'91':('core_91-2015-QH13_bo-luat-dan-su.pdf','91/2015/QH13'),'52':('core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.pdf','52/2014/QH13')}
def norm(s): return re.sub(r'\s+',' ',s).strip()
_ai={}
def E(k,n,clause,start,end):
    if k not in _ai:_ai[k]={str(a['article_id']):a for a in idx(k)['articles']}
    a=_ai[k][str(n)]
    t=norm(' '.join(pages(k,a['start_page'],a['end_page'])))
    h=t.find('Điều %s. '%n); assert h>=0,('nohead',k,n)
    i=t.find(start,h); assert i>=0,('nostart',k,n,start)
    j=t.find(end,i); assert j>=0,('noend',k,n,end)
    q=t[i:j+len(end)]
    assert 'CÔNG BÁO' not in q,('footer',k,n,q)
    w=len(q.split()); assert 15<=w<=80,('words',w,k,n,q)
    e={'file':LAW[k][0],'law_id':LAW[k][1],'article_id':str(n)}
    if clause: e['clause']=clause
    e.update(start_page=a['start_page'],end_page=a['end_page'],quote=q)
    return e
