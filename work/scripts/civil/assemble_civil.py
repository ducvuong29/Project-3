#!/usr/bin/env python3
"""Assemble civil (BLDS + HNGD) splits, probe set, README and review workbook. Seed 42, deterministic."""
import collections
import json
import math
import os
import random
import re

import pymupdf
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

SEED = 42
B = os.path.expanduser('~/mnt/Downloads/legal-rag-dataset/work')
CIV = f'{B}/questions/civil'
XLSX = f'{B}/reports/civil_review.xlsx'
FLAG_IDS = {'civ-un-022', 'civ-un-033', 'civ-un-037', 'civ-ver-009', 'civ-ver-010', 'civ-ver-012'}
DOUBT_KW = ['suy luận', 'không chắc', 'chưa chắc', 'nghi ngờ', 'chưa rõ', 'doubt', 'không rõ']
TYPES = ['alqac', 'everyday', 'follow_up', 'unanswerable', 'compare', 'version', 'table']
HEAD_FILL = PatternFill('solid', fgColor='D9E1F2')
SHADE = PatternFill('solid', fgColor='F3F6FA')
WRAP = Alignment(wrap_text=True, vertical='top')


def load(p):
    with open(os.path.join(CIV, p), encoding='utf-8') as f:
        return json.load(f)


def dump(obj, p):
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write('\n')


def conv_of(q):
    return q['id'].split('#')[0]


def cite(e):
    s = f"{e.get('law_id', '')} Điều {e.get('article_id', '')}"
    if e.get('clause'):
        s += f" khoản {e['clause']}"
    return f"{s} – {e.get('file', '')} trang {e.get('start_page', '')}–{e.get('end_page', '')}"


def count_table(lists):
    out = ['| File | ' + ' | '.join(TYPES) + ' | Total |', '|' + '---|' * (len(TYPES) + 2)]
    for name, qs in lists:
        c = collections.Counter(q['question_type'] for q in qs)
        out.append(f'| {name} | ' + ' | '.join(str(c.get(t, 0)) for t in TYPES) + f' | {len(qs)} |')
    return '\n'.join(out)


def split_table(qs):
    types = sorted({q['question_type'] for q in qs})
    out = ['| Question type | dev | test | probe | Total |', '|---|---:|---:|---:|---:|']
    for t in types:
        c = collections.Counter(q['split'] for q in qs if q['question_type'] == t)
        out.append(f"| {t} | {c['dev']} | {c['test']} | {c['probe']} | {sum(c.values())} |")
    return '\n'.join(out)


def main():
    rng = random.Random(SEED)
    alq = {s: load(f'alqac_civil_{s}.json') for s in ('smoke', 'dev', 'test')}
    ef = load('new_everyday_followup.reviewed.json')
    un = load('new_unanswerable_compare.reviewed.json')
    nv = load('new_version_table.json')
    review_list = load('review_v1.json')
    review = {r['id']: r for r in review_list}
    pdf = load('../pdf_set.json')

    new = ef + un + nv
    ids = [q['id'] for q in new]
    assert len(ids) == len(set(ids)) == 156, 'duplicate ids in new questions'
    nontable = [q for q in new if q['question_type'] != 'table']
    table_new = [q for q in new if q['question_type'] == 'table']
    assert len(nontable) == 148 and len(table_new) == 8

    # ---- STEP 1: split non-table new questions ----
    groups = collections.defaultdict(list)
    for q in nontable:
        q['split'] = None
        if q['question_type'] != 'follow_up':
            groups[(q['question_type'], q.get('subtype') or '')].append(q)
    for key in sorted(groups):
        items = sorted(groups[key], key=lambda q: q['id'])
        rng.shuffle(items)
        n_dev = (len(items) + 1) // 2
        for i, q in enumerate(items):
            q['split'] = 'dev' if i < n_dev else 'test'
    convs = collections.OrderedDict()
    for q in sorted((q for q in nontable if q['question_type'] == 'follow_up'), key=lambda q: q['id']):
        convs.setdefault(conv_of(q), []).append(q)
    turns = {'dev': 0, 'test': 0}
    cids = sorted(convs)
    rng.shuffle(cids)
    for cid in cids:
        s = 'dev' if turns['dev'] <= turns['test'] else 'test'
        for q in convs[cid]:
            q['split'] = s
        turns[s] += len(convs[cid])
    for q in table_new:
        q['split'] = 'probe'

    # ---- STEP 2: smoke, probe, outputs ----
    dev_new = [q for q in nontable if q['split'] == 'dev']
    smoke_new = []
    for qt, sub, n in [('everyday', None, 4), ('unanswerable', 'near_miss', 2),
                       ('unanswerable', 'out_of_corpus', 2), ('compare', None, 2), ('version', None, 2)]:
        pool = sorted((q for q in dev_new if q['question_type'] == qt and (sub is None or q.get('subtype') == sub)),
                      key=lambda q: q['id'])
        smoke_new += rng.sample(pool, n)
    dev_convs = sorted(c for c in convs if convs[c][0]['split'] == 'dev')
    smoke_conv_ids = sorted(rng.sample(dev_convs, 2))
    for c in smoke_conv_ids:
        smoke_new += convs[c]

    def by_type(qs):
        return sorted(qs, key=lambda q: (q['question_type'], q['id']))

    dev_list = by_type(q for q in nontable if q['split'] == 'dev')
    test_list = by_type(q for q in nontable if q['split'] == 'test')
    smoke_list = by_type(smoke_new)
    civil_dev = alq['dev'] + dev_list
    civil_test = alq['test'] + test_list
    civil_smoke = alq['smoke'] + smoke_list
    probe = [dict(q, split='probe') for q in table_new] + \
            [dict(q, split='probe') for q in pdf if q.get('question_type') == 'table']

    # ---- self-checks ----
    dev_ids = {q['id'] for q in civil_dev}
    test_ids = {q['id'] for q in civil_test}
    assert not (dev_ids & test_ids), 'id in both dev and test'
    assert not ({q['id'] for q in alq['smoke']} & (dev_ids | test_ids)), 'ALQAC smoke overlaps'
    assert not ({q['id'] for q in alq['dev']} & {q['id'] for q in alq['test']}), 'ALQAC dev/test overlap'
    for cid, ts in convs.items():
        assert len({q['split'] for q in ts}) == 1, f'conversation split {cid}'
    for cid in smoke_conv_ids:
        assert all(q in smoke_new for q in convs[cid]), f'partial conversation in smoke {cid}'
    assert len(civil_dev) == 120 + len(dev_list) and len(civil_test) == 235 + len(test_list)
    assert len(civil_smoke) == 30 + len(smoke_list) and len(probe) == 15
    assert all(q['id'] in dev_ids for q in smoke_list)
    assert all(q['split'] == 'dev' for q in smoke_list)

    dump(civil_dev, f'{CIV}/civil_dev.json')
    dump(civil_test, f'{CIV}/civil_test.json')
    dump(civil_smoke, f'{CIV}/civil_smoke.json')
    dump(probe, f'{CIV}/probe_table.json')

    smoke_turns = sum(len(convs[c]) for c in smoke_conv_ids)
    lists = [('civil_dev.json', civil_dev), ('civil_test.json', civil_test),
             ('civil_smoke.json', civil_smoke), ('probe_table.json', probe)]
    readme = f"""# Civil question sets (BLDS 2015 + Luật HNGĐ 2014)

Generated by `scripts/civil/assemble_civil.py` (seed {SEED}). Do not edit by hand; re-run the script to rebuild.

## Files and purpose

- `civil_dev.json`: development set = ALQAC dev (120) + new dev questions. Use for prompt and retrieval tuning.
- `civil_test.json`: **FROZEN test set** = ALQAC test (235) + new test questions. Do not re-split, edit, or tune on it.
- `civil_smoke.json`: quick check = ALQAC smoke (30) + 12 new dev questions (4 everyday; 4 unanswerable: 2 near_miss and 2 out_of_corpus; 2 compare; 2 version) + 2 whole follow-up conversations ({', '.join(smoke_conv_ids)}; {smoke_turns} turns). The new questions in smoke are also in `civil_dev` (smoke overlaps dev for new questions only); their `split` stays `dev`.
- `probe_table.json`: 8 new table questions (`tbl-*`) + 7 existing table questions from `questions/pdf_set.json` (`sup-001`..`sup-007`). All 15 have `split` = `probe`, so they are in neither dev nor test. The 7 `sup-*` items keep all other fields; their `split` in pdf_set.json is unchanged.
- ALQAC smoke, dev and test (from `alqac_civil_*.json`, not re-split) are disjoint.

## Split rule

- New non-table questions (148 = everyday 40, follow_up 43 turns, unanswerable 35, compare 15, version 15) are split about 50/50 with `random.Random({SEED})`.
- Stratified by `question_type`, and by `subtype` for unanswerable (near_miss, out_of_corpus). Within each stratum, after shuffling, the first ceil(n/2) items go to dev and the rest to test.
- Follow-up conversations (id prefix before `#`) are kept whole. Conversations are shuffled, then each goes to the split with fewer turns so far.
- Table questions are not split; they are all `probe`.
- Version questions were not covered by `review_v1.json`; they show "chưa soát" in the review workbook.

## Counts: file x question_type (questions)

{count_table(lists)}

## Counts: new questions per split

{split_table(new)}

## Self-checks (passed in script)

- No id is in both civil_dev and civil_test.
- All turns of each follow-up conversation share one split.
- Smoke new questions are all drawn from new dev; smoke conversations are complete.
- Counts: civil_dev = 120 + {len(dev_list)}; civil_test = 235 + {len(test_list)}; civil_smoke = 30 + {len(smoke_list)}; probe = 15.
- ALQAC smoke, dev and test are disjoint.
"""
    with open(f'{CIV}/README_civil.md', 'w', encoding='utf-8') as f:
        f.write(readme)

    rejects = [r for r in review_list if r['verdict'] == 'reject']
    build_xlsx(new, review, alq, rejects)
    print('dev', len(civil_dev), 'test', len(civil_test), 'smoke', len(civil_smoke), 'probe', len(probe))
    print('new dev', len(dev_list), 'new test', len(test_list), 'smoke new', len(smoke_list))


# ---------------- workbook ----------------
def est_height(row, widths):
    lines = 1
    for v, w in zip(row, widths):
        if v is None or v == '':
            continue
        cpl = max(8, int(w * 1.05))
        n = sum(max(1, math.ceil(len(p) / cpl)) for p in str(v).split('\n'))
        lines = max(lines, n)
    return min(409, 15 * lines + 4)


def fill_sheet(ws, headers, rows, widths):
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical='center')
    ws.row_dimensions[1].height = 32
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for r_i, row in enumerate(rows, 2):
        ws.append(row)
        for c in ws[r_i]:
            c.alignment = WRAP
            if r_i % 2 == 0:
                c.fill = SHADE
        ws.row_dimensions[r_i].height = est_height(row, widths)
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = f'A1:{get_column_letter(len(headers))}{ws.max_row}'
    return ws.max_row


_docs, _idx = {}, {}


def article_text(ev):
    stem = ev['file'][:-4]
    if stem not in _idx:
        arts = json.load(open(f'{B}/data/article_index/{stem}.json', encoding='utf-8'))['articles']
        _idx[stem] = {str(a['article_id']): a for a in arts}
    path = f"{B}/raw/pdfs/{ev['file']}"
    if path not in _docs:
        _docs[path] = pymupdf.open(path)
    n = str(ev['article_id'])
    a = _idx[stem].get(n)
    s, e = (a['start_page'], a['end_page']) if a else (ev['start_page'], ev['end_page'])
    txt = re.sub(r'\s+', ' ', ' '.join(_docs[path][i - 1].get_text() for i in range(s, e + 1)))
    m = re.search(r'Điều\s+%s\.' % re.escape(n), txt)
    if not m:
        return ''
    nxt = re.search(r'Điều\s+%d\.' % (int(n) + 1), txt[m.end():])
    body = (txt[m.start(): m.end() + nxt.start()] if nxt else txt[m.start():]).strip()
    return body if len(body) <= 1500 else body[:1500] + ' …'


def cau_moi_rows(new, review):
    rows = []
    for q in sorted(new, key=lambda q: (q['question_type'], q['id'])):
        hist = '\n'.join(f"Hỏi: {h['question']} / Đáp: {h['answer']}" for h in (q.get('history') or []))
        ev = q.get('evidence') or []
        basis = '\n'.join(cite(e) for e in ev)
        if not basis and q.get('answer_type') == 'unanswerable':
            basis = '(Không có căn cứ trong kho văn bản)'
        quotes = '\n'.join(e['quote'] for e in ev if e.get('quote'))
        dist = '\n'.join(f"{cite(e)}: {e.get('quote', '')}"
                         for e in (q.get('distractor_evidence') or []) + (q.get('related_evidence') or []))
        rv = review.get(q['id'])
        if rv:
            agent = rv['verdict'] + (f" – {rv['issue']}" if rv.get('issue') else '')
            verdict = rv['verdict']
        else:
            agent, verdict = 'chưa soát', None
        flag = 'Có' if (verdict == 'fix' or q['id'] in FLAG_IDS or
                        any(k in (q.get('notes') or '').lower() for k in DOUBT_KW)) else ''
        rows.append([q['id'], q['question_type'], q.get('subtype') or '', q['split'], hist, q['question'],
                     q.get('standalone_rewrite') or '', q['answer'], '; '.join(q.get('key_facts') or []),
                     basis, quotes, dist, q.get('notes') or '', agent, flag, '', ''])
    return rows


CAU_HEAD = ['ID', 'Loại', 'Phân loại phụ', 'Tập (dev/test/probe)', 'Lịch sử hội thoại', 'Câu hỏi',
            'Câu hỏi viết lại độc lập', 'Đáp án mẫu', 'Ý chính bắt buộc', 'Căn cứ',
            'Trích dẫn nguyên văn', 'Căn cứ gây nhiễu / liên quan', 'Ghi chú người soạn',
            'Agent soát', 'Cần chú ý', 'Kết luận', 'Ghi chú của bạn']
CAU_W = [14, 13, 14, 11, 42, 40, 40, 45, 36, 46, 60, 50, 36, 30, 11, 12, 30]


def build_xlsx(new, review, alq, rejects):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Huong_dan'

    rows = cau_moi_rows(new, review)
    ws_c = wb.create_sheet('Cau_moi')
    last = fill_sheet(ws_c, CAU_HEAD, rows, CAU_W)
    kl = get_column_letter(CAU_HEAD.index('Kết luận') + 1)
    dv = DataValidation(type='list', formula1='"OK,Sửa,Bỏ"', allow_blank=True)
    ws_c.add_data_validation(dv)
    dv.add(f'{kl}2:{kl}{last}')
    flagged = sum(1 for r in rows if r[14] == 'Có')

    rng = random.Random(SEED)
    pool_all = sorted(alq['dev'] + alq['test'], key=lambda q: q['id'])
    alloc = [('core_91', 'free_text', 10), ('core_91', 'true_false', 3), ('core_91', 'multiple_choice', 2),
             ('core_52', 'free_text', 2), ('core_52', 'true_false', 2), ('core_52', 'multiple_choice', 1)]
    sample = []
    for stem, at, k in alloc:
        pool = sorted((q for q in pool_all if q['evidence'][0]['file'].startswith(stem) and q['answer_type'] == at),
                      key=lambda q: q['id'])
        sample += rng.sample(pool, k)
    sample.sort(key=lambda q: q['id'])
    assert len(sample) == 20
    a_rows = [[q['id'], q['question'], q['answer'], '\n'.join(cite(e) for e in q['evidence']),
               article_text(q['evidence'][0]), '', ''] for q in sample]
    wa = wb.create_sheet('ALQAC_mau20')
    a_last = fill_sheet(wa, ['ID', 'Câu hỏi', 'Đáp án ALQAC', 'Căn cứ', 'Nội dung điều luật', 'Kết luận', 'Ghi chú'],
                        a_rows, [13, 50, 22, 44, 90, 14, 30])
    dv2 = DataValidation(type='list', formula1='"Khớp,Không khớp"', allow_blank=True)
    wa.add_data_validation(dv2)
    dv2.add(f'F2:F{a_last}')

    wr = wb.create_sheet('Bi_loai')
    fill_sheet(wr, ['ID', 'Lý do'], [[r['id'], r['issue']] for r in rejects], [14, 120])

    ws.column_dimensions['A'].width = 100
    for col in 'BCDE':
        ws.column_dimensions[col].width = 13
    lines = [
        ('HƯỚNG DẪN RÀ SOÁT BỘ CÂU HỎI DÂN SỰ (BLDS 2015 và Luật HNGĐ 2014)', True),
        ('1. Mỗi dòng trong sheet Cau_moi là một câu hỏi. Với câu hỏi theo hội thoại (follow_up), mỗi dòng là một lượt hỏi; cột Lịch sử hội thoại ghi các lượt trước.', False),
        ('2. Đọc câu hỏi, đáp án mẫu, ý chính bắt buộc, căn cứ và trích dẫn nguyên văn. Đối chiếu trích dẫn với văn bản gốc khi cần.', False),
        ('3. Chọn ở cột Kết luận: OK (đúng, dùng được), Sửa (cần sửa; ghi cụ thể ở Ghi chú của bạn), Bỏ (loại khỏi bộ).', False),
        ('4. Ghi chú bất kỳ điều gì cần lưu ý vào cột Ghi chú của bạn.', False),
        ('5. Ưu tiên duyệt các dòng có Cần chú ý = Có trước. Cột Agent soát là kết quả soát tự động trước đó; "chưa soát" nghĩa là câu version hoặc table chưa được soát.', False),
        ('6. Sheet ALQAC_mau20: 20 câu ALQAC lấy ngẫu nhiên (seed 42) để kiểm tra đáp án với nội dung điều luật; chọn Khớp hoặc Không khớp.', False),
        ('7. Sheet Bi_loai: các câu đã bị loại khi soát, chỉ để tham khảo.', False),
    ]
    for i, (t, bold) in enumerate(lines, 1):
        c = ws.cell(row=i, column=1, value=t)
        c.font = Font(bold=bold, size=13 if bold else 11)
        c.alignment = WRAP
        ws.row_dimensions[i].height = est_height([t], [100])
    r0 = len(lines) + 2
    ws.cell(row=r0, column=1, value='TỔNG HỢP').font = Font(bold=True)
    summary = [
        ('Số câu mới trong Cau_moi', len(rows)),
        ('Số câu có Cần chú ý = Có', flagged),
        ('Agent soát: ok', sum(1 for r in rows if r[13].startswith('ok'))),
        ('Agent soát: fix (đã sửa)', sum(1 for r in rows if r[13].startswith('fix'))),
        ('Agent soát: chưa soát', sum(1 for r in rows if r[13] == 'chưa soát')),
        ('Số câu ALQAC mẫu (ALQAC_mau20)', len(a_rows)),
        ('Số câu bị loại (Bi_loai)', len(rejects)),
    ]
    for i, (k, v) in enumerate(summary, r0 + 1):
        ws.cell(row=i, column=1, value=k).alignment = WRAP
        ws.cell(row=i, column=2, value=v)
    r1 = r0 + len(summary) + 2
    ws.cell(row=r1, column=1, value='Số câu theo loại và tập').font = Font(bold=True)
    for j, h in enumerate(['Loại', 'dev', 'test', 'probe', 'Tổng'], 1):
        c = ws.cell(row=r1 + 1, column=j, value=h)
        c.font = Font(bold=True)
        c.fill = HEAD_FILL
    for i, t in enumerate(sorted({r[1] for r in rows}), r1 + 2):
        cnt = collections.Counter(r[3] for r in rows if r[1] == t)
        for j, v in enumerate([t, cnt['dev'], cnt['test'], cnt['probe'], sum(cnt.values())], 1):
            ws.cell(row=i, column=j, value=v)
    wb.save(XLSX)
    print('xlsx Cau_moi rows', len(rows), 'ALQAC_mau20 rows', len(a_rows), 'Bi_loai rows', len(rejects),
          'flagged', flagged, 'sheets', wb.sheetnames)


if __name__ == '__main__':
    main()
