"""Profile ALQAC 2026 files (ViZeroLJP copy) and cross-match.
Usage: python3 -I profile_alqac2026.py <corpus_law_pub.json> <ALQAC2026_public_test.json> <vire_ALQAC.csv> <vire_profile.json> <out.json>
"""
import csv, json, sys, re, collections, unicodedata

csv.field_size_limit(10**9)
corpus_p, test_p, alqac_csv, vire_prof, out_p = sys.argv[1:6]
corpus = json.load(open(corpus_p, encoding="utf-8"))
test = json.load(open(test_p, encoding="utf-8"))


def norm(s):
    s = unicodedata.normalize("NFC", s or "").lower()
    return re.sub(r"\s+", " ", s).strip()


def typ(l):
    l = l.lower()
    if "nđ-cp" in l or "nd-cp" in l: return "nghi_dinh"
    if "ttlt" in l or "/tt-" in l or "/tt" in l: return "thong_tu"
    if "qh" in l: return "luat"
    return "other"


res = {"corpus": {}, "test": {}}
res["corpus"]["top_level_type"] = type(corpus).__name__
res["corpus"]["n_laws"] = len(corpus)
res["corpus"]["entry_keys"] = sorted(corpus[0].keys())
res["corpus"]["article_keys"] = sorted(corpus[0]["content"][0].keys())
laws = []
art_index = {}  # normalized prefix -> (law_id, aid)
for e in corpus:
    arts = e["content"]
    first = arts[0]["content_Article"] if arts else ""
    laws.append({"law_id": e["law_id"], "type": typ(e["law_id"]), "n_articles": len(arts),
                 "aid_min": min(a["aid"] for a in arts) if arts else None,
                 "aid_max": max(a["aid"] for a in arts) if arts else None,
                 "first_article_snippet": first[:220]})
    for a in arts:
        art_index.setdefault(norm(a["content_Article"])[:200], []).append((e["law_id"], a["aid"]))
res["corpus"]["n_articles_total"] = sum(l["n_articles"] for l in laws)
res["corpus"]["aid_globally_unique"] = len({a["aid"] for e in corpus for a in e["content"]}) == res["corpus"]["n_articles_total"]
res["corpus"]["laws"] = laws

# test (LJP)
res["test"]["n_cases"] = len(test)
res["test"]["keys"] = sorted(test[0].keys())
for k in ("verdict_label", "type", "domain"):
    if k in test[0]:
        res["test"][f"dist_{k}"] = dict(collections.Counter(str(t.get(k)) for t in test))
# law references inside test items, if any
law_ref_keys = [k for k in test[0].keys() if "law" in k.lower()]
res["test"]["law_ref_keys"] = law_ref_keys
lawref = collections.Counter()
for t in test:
    for k in law_ref_keys:
        v = t.get(k)
        if isinstance(v, list):
            for x in v:
                if isinstance(x, dict) and "law_id" in x:
                    lawref[x["law_id"]] += 1
res["test"]["law_id_refs"] = dict(lawref)
res["test"]["sample"] = {k: (v[:200] if isinstance(v, str) else v) for k, v in test[0].items()}

# match ViRE ALQAC.csv contexts to 2026 corpus articles (exact normalized prefix match after dropping first line title)
with open(alqac_csv, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
ctxs = sorted({r["context"] for r in rows})
matched = collections.Counter()
law_q = collections.Counter()
nmatch = 0
ctx_law = {}
for c in ctxs:
    lines = [l for l in c.split("\n") if l.strip()]
    body = norm("\n".join(lines[1:]))[:200] if len(lines) > 1 else norm(c)[:200]
    hit = art_index.get(body)
    if not hit:
        # try prefix search on shorter key
        key = body[:120]
        hit = [v for k, vs in art_index.items() if k.startswith(key) for v in vs] if len(key) >= 60 else None
    if hit:
        nmatch += 1
        ls = sorted({h[0] for h in hit})
        ctx_law[c] = ls
        for l in ls:
            matched[l] += 1
for r in rows:
    for l in ctx_law.get(r["context"], []):
        law_q[l] += 1
res["vire_alqac_match"] = {"n_distinct_contexts": len(ctxs), "n_matched_to_2026_corpus": nmatch,
                           "laws_by_matched_contexts": dict(matched.most_common()),
                           "questions_per_law_via_match": dict(law_q.most_common()),
                           "n_questions_with_matched_context": sum(1 for r in rows if r["context"] in ctx_law)}

# overlap with Zalo law ids
vp = json.load(open(vire_prof, encoding="utf-8"))
zl = {l["law_id"].lower() for l in vp["ZaloLegalQA"]["laws"]}
cl = {l["law_id"].lower() for l in laws}
res["overlap_zalo_vs_2026corpus"] = sorted(zl & cl)
json.dump(res, open(out_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok")
