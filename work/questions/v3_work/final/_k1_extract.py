# -*- coding: utf-8 -*-
"""K1 helper: extract target ALQAC free-text items + Article text from fulltext_cache."""
import json, os, re, sys

WORK = r'F:\RAG\work'
MASTER = os.path.join(WORK, 'questions', 'eval_v2', 'master.json')
FT = os.path.join(WORK, 'data', 'fulltext_cache')
AI = os.path.join(WORK, 'data', 'article_index')


def load_items():
    items = json.load(open(MASTER, encoding='utf-8'))
    return [it for it in items
            if str(it.get('source', '')).startswith('alqac')
            and it.get('answer_type') == 'free_text'
            and it.get('domain') in ('dan_su', 'hon_nhan_gia_dinh')]


def article_text(fname, aid):
    base = fname.replace('.pdf', '')
    tp = os.path.join(FT, base + '.txt')
    txt = open(tp, encoding='utf-8').read()
    # find heading at line start: "Điều 232. Title" or "Điều 232 ."
    pat = re.compile(r'^Điều\s+' + re.escape(str(aid)) + r'\s*\.', re.M)
    m = pat.search(txt)
    if not m:
        return None, None
    start = m.start()
    # title line
    line_end = txt.find('\n', start)
    title = txt[start:line_end].strip()
    # next article heading
    nxt = re.compile(r'^Điều\s+\d+\s*\.', re.M).search(txt, line_end)
    end = nxt.start() if nxt else len(txt)
    body = txt[start:end].strip()
    # cut page markers out for readability, keep text
    return title, body


def main():
    out = []
    problems = []
    for it in load_items():
        e = it['evidence'][0]
        title, body = article_text(e['file'], e['article_id'])
        if body is None:
            problems.append((it['id'], 'heading not found', e['file'], e['article_id']))
            body = ''
        else:
            body = re.sub(r'=====PAGE \d+=====\s*', '', body)
            body = re.sub(r'\n\s*\n+', '\n', body)
        out.append({
            'id': it['id'], 'split': it['split'], 'cluster_id': it['cluster_id'],
            'source': it['source'], 'question': it['question'], 'answer': it['answer'],
            'file': e['file'], 'law_id': e['law_id'], 'article_id': e['article_id'],
            'clause': e.get('clause'), 'title': title, 'article_text': body,
        })
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_k1_items.json')
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote', dst, len(out))
    print('problems', len(problems))
    for p in problems:
        print(p)


if __name__ == '__main__':
    main()
