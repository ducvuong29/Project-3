# -*- coding: utf-8 -*-
"""K1 helper: print a batch of target items with Article text.
Usage: python _k1_show.py <split> <start> <end>
"""
import json, os, sys, re

HERE = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(HERE, '_k1_items.json'), encoding='utf-8'))


def clean(t):
    t = re.sub(r'=====PAGE \d+=====\s*', '', t)
    t = re.sub(r'\n\s*\n+', '\n', t)
    # drop common running footers
    lines = []
    for ln in t.split('\n'):
        s = ln.strip()
        if re.fullmatch(r'\d{1,3}', s):
            continue
        if s.startswith('CÔNG BÁO/Số'):
            continue
        lines.append(ln.rstrip())
    return '\n'.join(lines).strip()


def main():
    split = sys.argv[1]
    a, b = int(sys.argv[2]), int(sys.argv[3])
    sel = sorted([x for x in d if x['split'] == split], key=lambda x: x['id'])
    for x in sel[a:b]:
        print('=' * 100)
        print(f"ID {x['id']} | Điều {x['article_id']} {x['file']}")
        print('Q:', x['question'])
        print('GOLD:', x['answer'].replace('\n', ' | '))
        print('LAW:', clean(x['article_text']))


if __name__ == '__main__':
    main()
