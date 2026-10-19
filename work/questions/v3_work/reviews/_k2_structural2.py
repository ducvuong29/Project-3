# -*- coding: utf-8 -*-
"""K2 structural check for K1 key_facts patch (written fresh)."""
import json, re, sys, unicodedata
from collections import Counter, defaultdict

BASE = r"F:\RAG\work"
PATCH = BASE + r"\questions\v3_work\final\master_patch_v3d.json"
MASTER = BASE + r"\questions\eval_v2\master.json"
SKIP = BASE + r"\questions\v3_work\final\_k1_skipped.json"

def norm(s):
    s = unicodedata.normalize("NFC", s)
    s = s.lower()
    s = re.sub(r"\s+", " ", s).strip()
    return s

patch = json.load(open(PATCH, encoding="utf-8"))
master = json.load(open(MASTER, encoding="utf-8"))
skipped = json.load(open(SKIP, encoding="utf-8"))
byid = {x["id"]: x for x in master}

targets = [x for x in master
           if str(x.get("source", "")).startswith("alqac")
           and x.get("answer_type") == "free_text"
           and x.get("domain") in ("dan_su", "hon_nhan_gia_dinh")]
tid = set(x["id"] for x in targets)
pid = set(patch)

out = []
def p(*a):
    s = " ".join(str(x) for x in a)
    out.append(s)
    print(s)

p("== K2 STRUCTURAL CHECK (fresh) ==")
p("targets:", len(targets), "patch:", len(patch), "skipped:", len(skipped))
p("targets dev/test:", Counter(x.get("split") for x in targets))
p("patch dev/test:", Counter(byid[i].get("split") for i in pid if i in byid))

# 1. ids
missing = sorted(tid - pid)
extra = sorted(pid - tid)
p("missing from patch (target but absent):", len(missing), missing[:20])
p("extra in patch (not target):", len(extra), extra[:20])
p("patch id not in master at all:", sorted(i for i in pid if i not in byid))

# 2. properties of patched ids
bad_prop = []
for i in sorted(pid):
    if i not in byid:
        continue
    x = byid[i]
    src_ok = str(x.get("source", "")).startswith("alqac")
    ft_ok = x.get("answer_type") == "free_text"
    dom_ok = x.get("domain") in ("dan_su", "hon_nhan_gia_dinh")
    if not (src_ok and ft_ok and dom_ok):
        bad_prop.append((i, x.get("source"), x.get("answer_type"), x.get("domain")))
p("patched ids failing ALQAC/free_text/domain condition:", len(bad_prop), bad_prop[:10])

# 3. shape
shape_bad, kf_bad, dup_items, near_dup_items = [], [], [], []
bullet_owner = defaultdict(list)
bullets_total = 0
len_dist = Counter()
for i, e in sorted(patch.items()):
    if not isinstance(e, dict):
        shape_bad.append((i, "entry not dict")); continue
    if set(e) != {"set", "reason", "source"}:
        shape_bad.append((i, "keys=" + repr(sorted(e))))
    st = e.get("set")
    if not isinstance(st, dict) or set(st) != {"key_facts"}:
        shape_bad.append((i, "set=" + repr(st)[:80]))
        continue
    kf = st["key_facts"]
    if not isinstance(kf, list):
        kf_bad.append((i, "key_facts not list")); continue
    len_dist[len(kf)] += 1
    if not (3 <= len(kf) <= 6):
        kf_bad.append((i, "len=" + str(len(kf))))
    for b in kf:
        if not isinstance(b, str) or not b.strip():
            kf_bad.append((i, "empty/non-str bullet"))
            continue
        bullets_total += 1
        bullet_owner[(i, norm(b))].append(b)
    ns = [norm(b) for b in kf if isinstance(b, str)]
    if len(ns) != len(set(ns)):
        dup_items.append(i)
        dups = [k for k, v in Counter(ns).items() if v > 1]
        p("  DUP bullets", i, dups)
    # near dup: one normalized bullet fully contains another and length ratio close
    for a in range(len(ns)):
        for b in range(a + 1, len(ns)):
            A, B = ns[a], ns[b]
            if A == B:
                continue
            if (A in B or B in A) and min(len(A), len(B)) / max(1, max(len(A), len(B))) > 0.6:
                near_dup_items.append((i, A[:60], B[:60]))
    if e.get("source") != "K1":
        shape_bad.append((i, "source=" + repr(e.get("source"))))
    if not isinstance(e.get("reason"), str) or not e.get("reason"):
        shape_bad.append((i, "reason missing"))

p("len distribution:", dict(sorted(len_dist.items())))
p("bullets total:", bullets_total)
p("shape_bad:", len(shape_bad), shape_bad[:10])
p("kf_bad:", len(kf_bad), kf_bad[:10])
p("items with exact duplicate bullets:", len(dup_items), dup_items[:20])
p("items with near-duplicate bullets (containment >0.6):", len(near_dup_items), near_dup_items[:10])

# 4. law distribution from evidence
lawc = Counter()
for i in sorted(pid):
    x = byid.get(i)
    if not x: continue
    ev = x.get("evidence") or []
    laws = tuple(sorted(set(e.get("law_id", "?") for e in ev)))
    lawc[laws] += 1
p("evidence law_id combos:", lawc.most_common())

# 5. bullets without dieu citation
nocite = []
for i, e in sorted(patch.items()):
    for b in e["set"]["key_facts"]:
        if "Điều" not in b:
            nocite.append((i, b[:80]))
p("bullets without 'Điều':", len(nocite), nocite[:10])

# 6. cross-item identical bullets (copy/paste signal)
by_bullet = defaultdict(list)
for i, e in sorted(patch.items()):
    for b in e["set"]["key_facts"]:
        by_bullet[norm(b)].append(i)
cross = {k: v for k, v in by_bullet.items() if len(set(v)) > 1}
p("exact bullets reused across different items:", len(cross), "distinct bullet texts")
p("  examples:", list(cross.items())[:5])

# 7. duplicate item content: two items with identical full key_facts list
fullsets = defaultdict(list)
for i, e in sorted(patch.items()):
    fullsets[tuple(sorted(norm(b) for b in e["set"]["key_facts"]))].append(i)
dup_full = [v for v in fullsets.values() if len(v) > 1]
p("items sharing identical full key_facts set:", len(dup_full), dup_full[:10])

# 8. skipped check
p("skipped ids in target:", [i for i in skipped if i in tid])
p("skipped ids in patch:", [i for i in skipped if i in pid])

# 9. questions with same cluster (variants) - informational
cl = defaultdict(list)
for x in targets:
    cl[x.get("cluster_id")].append(x["id"])
multi = {k: v for k, v in cl.items() if len(v) > 1}
p("target clusters with >1 item:", len(multi), "largest:", sorted((len(v) for v in multi.values()), reverse=True)[:10])

open(BASE + r"\questions\v3_work\reviews\_k2_structural2.txt", "w", encoding="utf-8").write("\n".join(out))
print("WROTE", BASE + r"\questions\v3_work\reviews\_k2_structural2.txt")
