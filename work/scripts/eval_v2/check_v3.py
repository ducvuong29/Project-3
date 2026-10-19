"""Independent v3 checks on questions/eval_v2/master.json: every item has question_date; every quote is verbatim
in data/fulltext_cache (NFC); gold Documents in force and distractors not in force at question_date (items with
depends_on_text_signal exempt); Civil-Family dev/test counts per type.   cd F:/RAG/work && python scripts/eval_v2/check_v3.py
"""
import json,csv,unicodedata,re,glob,os,collections
def n(s): return re.sub(r'\s+',' ',unicodedata.normalize('NFC',s)).strip().lower()
cache={os.path.basename(f)[:-4]:n(open(f,encoding='utf-8').read()) for f in glob.glob('data/fulltext_cache/*.txt')}
man={r['law_id']:r for r in csv.DictReader(open('corpus/manifest.csv',encoding='utf-8'))}
q=json.load(open('questions/eval_v2/master.json',encoding='utf-8'))
def inforce(l,D):
    r=man.get(l); 
    if not r: return None
    return (r['effective_date'] or '0')<=D<=(r['expiry_date'] or '9')
def evs(i,key):
    out=list(i.get(key) or [])
    if key=='evidence':
        for p in i.get('parts') or []: out+=p.get('evidence') or []
    return out
miss=nodate=0; gold_bad=[]; dis_bad=[]; unknown_law=set()
for i in q:
    D=i.get('question_date')
    if not D: nodate+=1; continue
    for e in evs(i,'evidence')+evs(i,'distractor_evidence'):
        if e.get('quote'):
            k=e['file'][:-4]
            if not (k in cache and n(e['quote']) in cache[k]): miss+=1
    sig=i.get('depends_on_text_signal')
    for e in evs(i,'evidence'):
        v=inforce(e['law_id'],D)
        if v is None: unknown_law.add(e['law_id'])
        elif v is False and not sig: gold_bad.append((i['id'],e['law_id'],D))
    for e in evs(i,'distractor_evidence'):
        if inforce(e['law_id'],D) and not sig: dis_bad.append((i['id'],e['law_id'],D))
print('items',len(q),'no_date',nodate,'quote_miss',miss)
print('gold_not_in_force',len(gold_bad),gold_bad[:10]); print('distractor_in_force',len(dis_bad),dis_bad[:10]); print('unknown laws',unknown_law)
print('dates',collections.Counter(i['question_date'] for i in q).most_common(12))
CF={'dan_su','hon_nhan_gia_dinh'}
c=collections.Counter((i['question_type'],i['split']) for i in q if i.get('domain') in CF)
print('CF total',sum(c.values()))
for t in ['unanswerable','partial','exception','version','compare','everyday','follow_up','alqac']: print(t,'dev',c[(t,'dev')],'test',c[(t,'test')])
print('all dev',sum(i['split']=='dev' for i in q),'test',sum(i['split']=='test' for i in q))
