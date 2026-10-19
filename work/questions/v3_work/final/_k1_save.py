# -*- coding: utf-8 -*-
"""K1 helper: merge a batch dict {id: [key_facts]} into the working store and
regenerate master_patch_v3d.json. Also records skipped ids.

Usage: python _k1_save.py batch.json
batch.json = {"facts": {id: [...]}, "skipped": {id: "reason"}}
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, '_k1_patch_work.json')
SKIP = os.path.join(HERE, '_k1_skipped.json')
PATCH = os.path.join(HERE, 'master_patch_v3d.json')
REASON = 'K1: tách key_facts cho chấm SM-12 (nội bộ)'


def load(p, default):
    if os.path.exists(p):
        return json.load(open(p, encoding='utf-8'))
    return default


def main():
    batch = json.load(open(sys.argv[1], encoding='utf-8'))
    work = load(WORK, {})
    skipped = load(SKIP, {})
    dup = [k for k in batch.get('facts', {}) if k in work]
    work.update(batch.get('facts', {}))
    skipped.update(batch.get('skipped', {}))
    json.dump(work, open(WORK, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(skipped, open(SKIP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    patch = {k: {'set': {'key_facts': v}, 'reason': REASON, 'source': 'K1'}
             for k, v in sorted(work.items())}
    json.dump(patch, open(PATCH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('batch facts:', len(batch.get('facts', {})), 'skipped:', len(batch.get('skipped', {})))
    print('total facts:', len(work), 'total skipped:', len(skipped), 'duplicates:', dup)
    bad = [k for k, v in work.items() if not (3 <= len(v) <= 6)]
    print('outside 3-6 bullets:', bad)


if __name__ == '__main__':
    main()
