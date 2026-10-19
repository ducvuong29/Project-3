import json,re,pymupdf,collections
R='raw/pdfs/'
d=json.load(open('questions/civil/new_unanswerable_compare.json'))
W=lambda s:re.sub(r'\s+',' ',s).strip()
cache={}
def rng(f,a,b):
    if f not in cache: cache[f]=pymupdf.open(R+f)
    doc=cache[f]
    return W(" ".join(doc[p-1].get_text() for p in range(a,b+1)))
bad=0;n=0
for r in d:
    for fld in ('evidence','related_evidence'):
        for e in r.get(fld,[]):
            n+=1; nw=len(e['quote'].split())
            ok=W(e['quote']) in rng(e['file'],e['start_page'],e['end_page'])
            if not ok or not 15<=nw<=80: bad+=1; print("FAIL",r['id'],e['article_id'],nw,ok)
print("quotes checked",n,"fail",bad)
print(collections.Counter((r['question_type'],r.get('subtype')) for r in d))
ids=[r['id'] for r in d]; print(len(set(ids))==len(ids))
for r in d:
    assert set(['id','question','answer','answer_type','key_facts','evidence','question_type','source','split','notes'])<=set(r)
    if r['question_type']=='compare': assert 2<=len(r['key_facts'])<=4 and len(r['answer'].split())<=60 and len({e['article_id']+e['file'] for e in r['evidence']})>=2
    else: assert r['key_facts']==[] and r['evidence']==[] and r['answer'].startswith("Tài liệu không có căn cứ để trả lời:")
print("schema ok")
