import json,re,sys,os
import pymupdf
B=os.path.expanduser('~/mnt/Downloads/legal-rag-dataset/work')
_c={}
def norm(s): return re.sub(r'\s+',' ',s).strip()
def text(f,a,b):
    p=f'{B}/raw/pdfs/{f}'
    if p not in _c:_c[p]=pymupdf.open(p)
    return norm(' '.join(_c[p][i-1].get_text() for i in range(a,b+1)))
ok=bad=0;fails=[]
for fn in sys.argv[1:]:
    for r in json.load(open(fn)):
        for key in ('evidence','related_evidence','distractor_evidence'):
            for e in [x for x in (r.get(key) or []) if 'quote' in x]:  # ALQAC/sup items carry no quote: skip
                t=text(e['file'],e['start_page'],e['end_page'])
                if norm(e['quote']) in t: ok+=1
                else: bad+=1;fails.append((r['id'],key,e.get('article_id')))
print('pass',ok,'fail',bad)
for f in fails:print('FAIL',f)
