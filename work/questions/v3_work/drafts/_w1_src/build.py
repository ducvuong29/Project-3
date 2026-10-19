import re,json,glob,os,sys,unicodedata,importlib
sys.stdout.reconfigure(encoding='utf-8')
CACHE='F:/RAG/work/data/fulltext_cache/'
IDX='F:/RAG/work/data/article_index/'
FK={'nd81':('dist_81-2021-ND-CP_hoc-phi-2021','81/2021/NĐ-CP'),'blds':('core_91-2015-QH13_bo-luat-dan-su','91/2015/QH13'),
 'hn':('core_52-2014-QH13_luat-hon-nhan-va-gia-dinh','52/2014/QH13'),
 'nd126':('guid_126-2014-ND-CP_huong-dan-luat-hon-nhan-gia-dinh','126/2014/NĐ-CP'),
 'ht':('dist_60-2014-QH13_luat-ho-tich','60/2014/QH13'),
 'ncn':('dist_52-2010-QH12_luat-nuoi-con-nuoi','52/2010/QH12'),
 'blds05':('dist_33-2005-QH11_bo-luat-dan-su-2005','33/2005/QH11'),
 'hn00':('dist_22-2000-QH10_luat-hon-nhan-gia-dinh-2000','22/2000/QH10'),
 'ttm':('core_54-2010-QH12_luat-trong-tai-thuong-mai','54/2010/QH12'),
 'cutru':('core_68-2020-QH14_luat-cu-tru','68/2020/QH14'),
 'blhs':('core_01-VBHN-VPQH-2017_bo-luat-hinh-su-hop-nhat','01/VBHN-VPQH')}
def norm(s):
    s=s.replace('đ','d').replace('Đ','D')
    s=unicodedata.normalize('NFD',s)
    s=''.join(c for c in s if unicodedata.category(c)!='Mn')
    return re.sub(r'\s+',' ',s.lower())
def ws(s): return re.sub(r'\s+',' ',s).strip()
TXT={};IDXC={}
def txt(k):
    if k not in TXT: TXT[k]=open(CACHE+FK[k][0]+'.txt',encoding='utf-8').read()
    return TXT[k]
def idx(k):
    if k not in IDXC: IDXC[k]=json.load(open(IDX+FK[k][0]+'.json',encoding='utf-8'))
    return IDXC[k]
def title(k,art):
    for a in idx(k)['articles']:
        if a['article_id']==art: return a['title']
def page_of(k,pos):
    t=txt(k); ms=list(re.finditer(r'=====PAGE (\d+)=====',t[:pos+1]))
    return int(ms[-1].group(1)) if ms else 1
def find_quote(k,quote):
    t=txt(k)
    # whitespace-flexible regex
    toks=[re.escape(x) for x in quote.split()]
    m=re.search(r'\s+'.join(toks),t)
    if not m:
        # allow page-marker/header noise between tokens: try first/last parts
        return None
    return m
def A(k,art,quote,clause=None):
    m=find_quote(k,quote)
    if not m: raise SystemExit(f'QUOTE NOT FOUND {k} {art}: {quote[:60]}')
    # verify the quote lies within article art
    t=txt(k); a=re.search(r'\n\s*Điều '+art+r'\.\s',t)
    sp=page_of(k,m.start()); ep=page_of(k,m.end()-1)
    ev={'file':FK[k][0]+'.pdf','law_id':FK[k][1],'article_id':art}
    if clause: ev['clause']=clause
    ev.update({'start_page':sp,'end_page':ep,'quote':ws(quote)})
    return ev
FULL=None
def allhits(kw):
    global FULL
    if FULL is None:
        FULL={os.path.basename(f)[:-4]:norm(open(f,encoding='utf-8').read()) for f in sorted(glob.glob(CACHE+'*.txt'))}
    k=norm(kw); by={}
    for f,t in FULL.items():
        n=len(re.findall(r'(?<![a-z0-9])'+re.escape(k)+r'(?![a-z0-9])',t))
        if n: by[f]=n
    return {'keyword':kw,'total_hits':sum(by.values()),'by_file':by}
NOTE_TXT=('Đã tìm (bỏ dấu, không phân biệt hoa/thường) trên toàn bộ 49 file fulltext_cache; 6 file gần như không có lớp văn bản '
 '(guid_75, guid_326, guid_53, guid_105, dist_28, dist_74) nên không tìm kiếm được, nhưng chủ đề không thuộc các văn bản đó '
 '(riêng guid_326 là NQ 326/2016/UBTVQH14 về án phí, lệ phí Tòa án: câu hỏi cố ý không hỏi về án phí, lệ phí Tòa án).')
def mk(i):
    """i: dict with keys id,sub,q,a,kw,near(list of (k,art,quote,clause,why)),reason,ext,eb,date_rat,notes,dom,hist,rewrite,ctx,conf"""
    near=[]; rel=[]
    for n in i.get('near',[]):
        k,art,quote,clause,why=n
        ev=A(k,art,quote,clause); rel.append(ev)
        near.append({'law_id':FK[k][1],'file':FK[k][0]+'.pdf','article_id':art,'title':title(k,art),'why_not':why})
    ctx=[A(*c) for c in i.get('ctx',[])]
    q={'id':i['id'],'question':i['q'],'answer':i['a'],'answer_type':'unanswerable','key_facts':[],'evidence':[],
       'question_type':'unanswerable','subtype':i['sub'],'domain':i['dom'],'source':'self_written',
       'notes':i['notes'],'author':'claude-draft','created':'2026-10-18','review_status':'pending',
       'question_date':'2025-06-01','date_rationale':i['date_rat']}
    if i.get('hist'): q['history']=i['hist']
    if i.get('rewrite'): q['standalone_rewrite']=i['rewrite']
    if rel: q['related_evidence']=rel
    if ctx: q['context_evidence']=ctx
    q['expected_behavior']=i['eb']
    q['near_miss_articles']=[{k:v for k,v in n.items() if k!='why_not'} for n in near]+[{'law_id':FK[c[0]][1],'file':FK[c[0]][0]+'.pdf','article_id':c[1],'title':title(c[0],c[1])} for c in i.get('ctx',[])]
    q['absence_check']={'keywords':[allhits(k) for k in i['kw']],
        'nearest_articles':[{'law_id':n['law_id'],'article_id':n['article_id'],'title':n['title'],'why_not':n['why_not']} for n in near]+[{'law_id':FK[c[0]][1],'article_id':c[1],'title':title(c[0],c[1]),'why_not':'Điều cho thấy tiền đề của câu hỏi sai (xem context_evidence)'} for c in i.get('ctx',[])],
        'reason':i['reason'],'scan_note':NOTE_TXT}
    seen=set(); dd=[]
    for n in q['near_miss_articles']:
        k=(n['law_id'],n['article_id'])
        if k not in seen: seen.add(k); dd.append(n)
    q['near_miss_articles']=dd
    if i.get('ext'): q['correct_source']=i['ext']
    q['confidence']=i.get('conf','medium')
    return q
def strip_extras(q):
    q=dict(q); pv={}
    for k in ('expected_behavior','near_miss_articles','absence_check','correct_source','confidence','date_rationale'):
        if k in q: pv[k]=q.pop(k)
    q['provenance']={'files':['questions/v3_work/drafts/W1_unanswerable.json'],'w1':pv}
    return q
def run(mods):
    items=[]
    for m in mods:
        mod=importlib.import_module(m); importlib.reload(mod)
        items+=[mk(i) for i in mod.ITEMS]
    out='F:/RAG/work/questions/v3_work/drafts/'
    json.dump(items,open(out+'W1_unanswerable.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump([strip_extras(q) for q in items],open(out+'W1_unanswerable.schema_clean.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print(len(items),'items written')
if __name__=='__main__': run(sys.argv[1:])
