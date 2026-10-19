import re,os,sys,json,pymupdf
B=os.path.expanduser('~/mnt/Downloads/legal-rag-dataset/work')
_d={}
def norm(s): return re.sub(r'\s+',' ',s).strip()
def doc(f):
    if f not in _d:_d[f]=pymupdf.open(f'{B}/raw/pdfs/{f}')
    return _d[f]
def page(f,p): return norm(doc(f)[p-1].get_text())
def span(f,a,b): return norm(' '.join(doc(f)[i-1].get_text() for i in range(a,b+1)))
def grep(f,pat,ctx=200,maxn=8):
    n=0
    for p in range(1,len(doc(f))+1):
        t=page(f,p)
        for m in re.finditer(pat,t):
            print(f'[p{p}]',t[max(0,m.start()-ctx):m.end()+ctx]);print('--');n+=1
            if n>=maxn:return
def quote(f,a,b,start,nw=40):
    t=span(f,a,b); i=t.find(norm(start))
    assert i>=0,('nf',start)
    w=t[i:].split(' ')[:nw]; return ' '.join(w)
def art(f,aid):
    d=json.load(open(f'{B}/data/article_index/{f[:-4]}.json'))
    return [a for a in d['articles'] if str(a['article_id'])==str(aid)]
