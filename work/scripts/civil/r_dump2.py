import json,sys,os
sys.path.insert(0,os.path.dirname(__file__))
import r_dump as d
fn,a,b=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
R=json.load(open(f'{d.B}/questions/civil/{fn}'))
seen=set()
M=int(os.environ.get('M','1500'))
for r in R[a:b]:
    print('###',r['id'],r.get('subtype',''))
    if r.get('history'):
        print('H-last:',r['history'][-1]['question'],'=>',r['history'][-1]['answer'][:200]);print('SR:',r.get('standalone_rewrite'))
    print('Q:',r['question']);print('A:',r['answer']);print('KF:',r['key_facts'])
    for e in r['evidence']:
        k=(e['file'],e['article_id']);print(' EV',e['file'][:12],e['article_id'],e.get('clause'),'|',e['quote'][:80])
        if k not in seen:
            seen.add(k);print('  TEXT:',d.art(e['file'],e['article_id'])[:M])
