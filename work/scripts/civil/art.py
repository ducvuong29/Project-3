import json,re,sys,pymupdf,os
B=os.path.expanduser('~/mnt/Downloads/legal-rag-dataset/work')
S={'91':'core_91-2015-QH13_bo-luat-dan-su','52':'core_52-2014-QH13_luat-hon-nhan-va-gia-dinh'}
_c={}
def idx(k):
    return json.load(open(f'{B}/data/article_index/{S[k]}.json'))
def pages(k,a,b):
    p=f'{B}/raw/pdfs/{S[k]}.pdf'
    if p not in _c:_c[p]=pymupdf.open(p)
    return [_c[p][i-1].get_text() for i in range(a,b+1)]
def art(k,n):
    d=idx(k);A=d['articles']
    for i,x in enumerate(A):
        if str(x['article_id'])==str(n):
            t=' '.join(pages(k,x['start_page'],x['end_page']))
            t=re.sub(r'\s+',' ',t)
            m=re.search(r'Điều %s\.'%n,t)
            e=re.search(r'Điều %d\.'%(int(n)+1),t[m.end():]) if m else None
            return x,t[m.start():m.end()+e.start()] if e else t[m.start():]
if __name__=='__main__':
    k=sys.argv[1]
    for n in sys.argv[2:]:
        x,t=art(k,n);print('##',n,x['start_page'],x['end_page']);print(t[:int(os.environ.get('M','2500'))])
