"""Apply master_patch.json / manifest_patch.json in memory and check date validity (F3 Viec 3)."""
import json, csv, sys, copy, collections
sys.path.insert(0, 'F:/RAG/work/tools')
W = 'F:/RAG/work/questions/v3_work/final/'
master = json.load(open('F:/RAG/work/questions/eval_v2/master.json', encoding='utf-8'))
mp = json.load(open(W + 'master_patch.json', encoding='utf-8'))
fp = json.load(open(W + 'manifest_patch.json', encoding='utf-8'))
rows = {r['law_id']: r for r in csv.DictReader(open('F:/RAG/work/corpus/manifest.csv', encoding='utf-8-sig'))}
rows = copy.deepcopy(rows)

# --- apply manifest patch ---
for lid, p in fp.items():
    for f in ('effective_date', 'expiry_date', 'replaced_by', 'amended_by'):
        if f in p: rows[lid][f] = p[f]
    if p.get('note_append'): rows[lid]['notes'] = (rows[lid].get('notes') or '') + ' | ' + p['note_append']

# --- apply master patch ---
items = {}
dropped = []
for q in copy.deepcopy(master):
    p = mp.get(q['id'])
    if p:
        if p.get('drop'): dropped.append(q['id']); continue
        q.update(p['set'])
    items[q['id']] = q

def valid(lid, d):
    r = rows.get(lid)
    if r is None: return None
    e, x = r.get('effective_date') or '', r.get('expiry_date') or ''
    if not e: return None
    return e <= d and (not x or x >= d)

def gold(q):
    ev = list(q.get('evidence') or [])
    for p in q.get('parts') or []:
        if p.get('answerable'): ev += p.get('evidence') or []
    return ev

viol = []
unknown = collections.Counter()
for qid, q in items.items():
    d = q.get('question_date')
    if not d:
        viol.append({'id': qid, 'kind': 'no_question_date'}); continue
    dep = bool(q.get('depends_on_text_signal'))
    for e in gold(q):
        v = valid(e['law_id'], d)
        if v is None: unknown[e['law_id']] += 1; continue
        if not v and not dep:
            r = rows[e['law_id']]
            viol.append({'id': qid, 'kind': 'gold_not_in_force', 'date': d, 'law_id': e['law_id'], 'article_id': e['article_id'],
                         'eff': r['effective_date'], 'exp': r['expiry_date'], 'question_type': q['question_type'], 'source': q['source']})
    for e in q.get('distractor_evidence') or []:
        v = valid(e['law_id'], d)
        if v is None: unknown[e['law_id']] += 1; continue
        if v:
            r = rows[e['law_id']]
            viol.append({'id': qid, 'kind': 'distractor_in_force', 'date': d, 'law_id': e['law_id'], 'article_id': e['article_id'],
                         'eff': r['effective_date'], 'exp': r['expiry_date'], 'depends_on_text_signal': dep, 'question_type': q['question_type'], 'source': q['source']})

# schema check on patched items
import schema
errs = []
for q in items.values():
    errs += schema.validate_question(q)
res = {'n_items_after_patch': len(items), 'dropped': dropped, 'violations': viol,
       'unknown_or_undated_laws': dict(unknown), 'schema_errors': errs}
json.dump(res, open(W + '_f3_src/simulate_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('items', len(items), 'dropped', dropped, 'violations', len(viol), 'schema_errors', len(errs), 'unknown', dict(unknown))
c = collections.Counter((v['kind'], v['law_id']) for v in viol if 'law_id' in v)
for k, n in c.most_common(): print(k, n)
