# -*- coding: utf-8 -*-
"""V4 duplicate checker: IDs, gold pairs, evidence pairs, 4-gram question similarity."""
import json, os, re, unicodedata
from collections import defaultdict

ROOT = r"F:\RAG\work"
E = os.path.join(ROOT, r"questions\v3_work\final\E_exception_final.json")
MASTER = os.path.join(ROOT, r"questions\eval_v2\master.json")
W2 = os.path.join(ROOT, r"questions\v3_work\final\W2_exception_final.json")
F2 = os.path.join(ROOT, r"questions\v3_work\final\F2_dropped.json")


def norm(s):
    s = unicodedata.normalize("NFC", s or "").lower()
    s = re.sub(r"[^0-9a-zA-Zàáảãạâầấẩẫậăằắẳẵặèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def grams(s, n=4):
    toks = norm(s).split()
    return set(" ".join(toks[i:i+n]) for i in range(len(toks)-n+1))


def jac(a, b):
    A, B = grams(a), grams(b)
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


eitems = json.load(open(E, encoding="utf-8"))
master = json.load(open(MASTER, encoding="utf-8"))
w2 = json.load(open(W2, encoding="utf-8"))
f2 = json.load(open(F2, encoding="utf-8"))

print("counts: E", len(eitems), "master", len(master), "W2", len(w2), "F2", len(f2))

# 1) ID collisions
mid = {x.get("id"): x for x in master}
wid = {x.get("id"): x for x in w2}
fid = {x.get("id"): x for x in f2}
for it in eitems:
    qid = it["id"]
    hits = []
    if qid in mid: hits.append("master")
    if qid in wid: hits.append("W2")
    if qid in fid: hits.append("F2")
    if hits:
        print("DUP_ID", qid, hits)
print("dup_self", len([x["id"] for x in eitems]) - len(set(x["id"] for x in eitems)))

# 2) gold pair collisions with master exception/W2 exception items
gold_pairs = defaultdict(list)
for x in master:
    if x.get("question_type") == "exception":
        ea = x.get("exception_article") or {}
        if ea:
            gold_pairs[(ea.get("law_id"), str(ea.get("article_id")))].append(("master", x.get("id"), x.get("question","")[:100]))
for x in w2:
    ea = x.get("exception_article") or {}
    if ea:
        gold_pairs[(ea.get("law_id"), str(ea.get("article_id")))].append(("W2", x.get("id"), x.get("question","")[:100]))

for it in eitems:
    ea = it.get("exception_article") or {}
    k = (ea.get("law_id"), str(ea.get("article_id")))
    if k in gold_pairs:
        print("GOLD_PAIR_COLLISION", it["id"], k, gold_pairs[k])

# 3) evidence (law_id, article_id) pair overlap with master/W2/F2 (all items)
ev_index = defaultdict(list)
for src, arr in (("master", master), ("W2", w2)):
    for x in arr:
        for ev in x.get("evidence") or []:
            ev_index[(ev.get("law_id"), str(ev.get("article_id")))].append((src, x.get("id"), x.get("question_type")))
for it in eitems:
    for ev in it.get("evidence") or []:
        k = (ev.get("law_id"), str(ev.get("article_id")))
        if k in ev_index:
            # only report if the other item is an exception or same issue; print compact
            print("EVID_PAIR_SHARED", it["id"], k, ev_index[k][:6])

# 4) 4-gram top matches
print("\n--- top 5 4-gram matches per E item ---")
allothers = [("master", x) for x in master] + [("W2", x) for x in w2]
for it in eitems:
    scored = sorted(((jac(it["question"], x["question"]), src, x.get("id"), x.get("question_type")) for src, x in allothers), reverse=True)[:5]
    print(it["id"])
    for s, src, oid, qt in scored:
        print("   %.4f %-7s %-14s %s" % (s, src, oid, qt))

# 5) ALQAC civil/family items and max similarity
print("\n--- ALQAC dan_su/hon_nhan_gia_dinh highest matches ---")
alqac = [(x) for x in master if str(x.get("source","")).startswith("alqac") and x.get("domain") in ("dan_su","hon_nhan_gia_dinh")]
print("n_alqac_civil_family", len(alqac))
for it in eitems:
    scored = sorted(((jac(it["question"], x["question"]), x.get("id"), x.get("domain")) for x in alqac), reverse=True)[:3]
    print(it["id"], ["%.4f %s %s" % s for s in scored])

# 6) same exception article anywhere in master (not only exception type) - evidence pairs already cover
# 7) print master exception count and ids
print("\nmaster exception ids:", [x.get("id") for x in master if x.get("question_type")=="exception"])
print("W2 ids:", [x.get("id") for x in w2])
print("F2 ids:", [x.get("id") for x in f2])
