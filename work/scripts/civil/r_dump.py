import json,re,sys,pymupdf,os
B=os.path.expanduser('~/mnt/Downloads/legal-rag-dataset/work')
_c={}
def art(f,n):
    st=f[:-4]
    A=json.load(open(f'{B}/data/article_index/{st}.json'))['articles']
    for x in A:
        if str(x['article_id'])==str(n):
            p=f'{B}/raw/pdfs/{f}'
            if p not in _c:_c[p]=pymupdf.open(p)
            t=' '.join(_c[p][i-1].get_text() for i in range(x['start_page'],x['end_page']+1))
            t=re.sub(r'\s+',' ',t)
            m=re.search(r'Điều %s\.'%n,t)
            if not m: return t[:2500]
            e=re.search(r'Điều %d\.'%(int(n)+1),t[m.end():])
            return t[m.start():m.end()+e.start()] if e else t[m.start():]
    return 'NOTFOUND'
if __name__=='__main__':
    fn,a,b=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
    R=json.load(open(f'{B}/questions/civil/{fn}'))
    seen=set()
    for r in R[a:b]:
        print('###',r['id'],r.get('question_type'),r.get('subtype',''))
        if r.get('history'): print('H:',json.dumps(r['history'],ensure_ascii=False)[:700]); print('SR:',r.get('standalone_rewrite'))
        print('Q:',r['question']);print('A:',r['answer']);print('KF:',r['key_facts'])
        for e in r['evidence']:
            k=(e['file'],e['article_id'])
            print(' EV',e['file'][:12],e['article_id'],e.get('clause'),'|',e['quote'][:90])
            if k not in seen:
                seen.add(k);print('  TEXT:',art(e['file'],e['article_id'])[:int(os.environ.get('M','2200'))])
