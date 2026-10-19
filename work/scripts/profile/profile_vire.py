"""Profile ViRE data/ folder. Usage: python3 -I profile_vire.py <vire_data_dir> <out_json>"""
import csv, json, sys, os, re, collections

csv.field_size_limit(10**9)
data_dir, out_path = sys.argv[1], sys.argv[2]
res = {"files": {}}


def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        rows = list(r)
        return r.fieldnames, rows


for root, _, files in os.walk(data_dir):
    for fn in sorted(files):
        p = os.path.join(root, fn)
        rel = os.path.relpath(p, data_dir)
        info = {"bytes": os.path.getsize(p)}
        try:
            if fn.endswith(".csv"):
                with open(p, encoding="utf-8-sig", errors="replace") as f:
                    head = f.read(200)
                if head.startswith("version https://git-lfs"):
                    info["note"] = "git-lfs pointer"
                else:
                    cols, rows = read_csv(p)
                    info["columns"] = cols
                    info["rows"] = len(rows)
                    for c in ("question", "qid", "context", "doc_id", "answer"):
                        if c in (cols or []):
                            vals = [r[c] for r in rows]
                            info[f"distinct_{c}"] = len(set(vals))
                            info[f"nonempty_{c}"] = sum(1 for v in vals if v and v.strip())
            elif fn.endswith(".jsonl"):
                with open(p, encoding="utf-8") as f:
                    lines = [json.loads(l) for l in f if l.strip()]
                info["rows"] = len(lines)
                info["keys"] = sorted(lines[0].keys()) if lines else []
        except Exception as e:  # noqa
            info["error"] = repr(e)
        res["files"][rel] = info

# ZaloLegalQA deep dive
z = os.path.join(data_dir, "ZaloLegalQA")
cols, rows = read_csv(os.path.join(z, "dataset.csv"))
with open(os.path.join(z, "all.jsonl"), encoding="utf-8") as f:
    qrels = [json.loads(l) for l in f if l.strip()]
zl = {}
zl["dataset_rows"] = len(rows)
zl["distinct_qid"] = len({r["qid"] for r in rows})
zl["distinct_doc_id"] = len({r["doc_id"] for r in rows})
zl["qrels_rows"] = len(qrels)
zl["qrels_distinct_queries"] = len({q["query-id"] for q in qrels})
zl["qrels_distinct_docs"] = len({q["corpus-id"] for q in qrels})
zl["qrels_scores"] = dict(collections.Counter(q["score"] for q in qrels))
per_q = collections.Counter(q["query-id"] for q in qrels)
zl["qrels_per_query_dist"] = dict(sorted(collections.Counter(per_q.values()).items()))
ds_q = {r["qid"] for r in rows}
qr_q = {q["query-id"] for q in qrels}
zl["qids_in_dataset_not_qrels"] = len(ds_q - qr_q)
zl["qids_in_qrels_not_dataset"] = len(qr_q - ds_q)
ds_docs = {r["doc_id"] for r in rows}
qr_docs = {q["corpus-id"] for q in qrels}
zl["qrels_docs_not_in_dataset_csv"] = len(qr_docs - ds_docs)
# doc_id format
pat = re.compile(r"^(.+)\+(\d+)$")
bad = [d for d in ds_docs | qr_docs if not pat.match(d)]
zl["doc_ids_not_matching_lawid+article"] = len(bad)
law_docs = collections.defaultdict(set)
law_q = collections.defaultdict(set)
for d in ds_docs | qr_docs:
    m = pat.match(d)
    if m:
        law_docs[m.group(1)].add(d)
for q in qrels:
    m = pat.match(q["corpus-id"])
    if m:
        law_q[m.group(1)].add(q["query-id"])
def typ(l):
    l = l.lower()
    if "nđ-cp" in l or "nd-cp" in l: return "nghi_dinh"
    if "/tt" in l or "ttlt" in l: return "thong_tu"
    if "qh" in l: return "luat_or_qh"
    return "other"
zl["n_laws"] = len(law_docs)
zl["law_type_counts"] = dict(collections.Counter(typ(l) for l in law_docs))
zl["laws"] = sorted(
    [{"law_id": l, "type": typ(l), "n_distinct_articles": len(law_docs[l]), "n_queries": len(law_q[l])} for l in law_docs],
    key=lambda x: -x["n_queries"])
# duplicates (qid, doc_id) & title format
zl["title_starts_with_Dieu"] = sum(1 for r in rows if r["title"].startswith("Điều"))
ctx_len = sorted(len(r["context"]) for r in rows)
zl["context_chars_min_median_max"] = [ctx_len[0], ctx_len[len(ctx_len)//2], ctx_len[-1]]
zl["has_answer_column"] = "answer" in cols
zl["samples"] = [{k: (v[:300] if isinstance(v, str) else v) for k, v in r.items()} for r in rows[:2]]
res["ZaloLegalQA"] = zl

# ALQAC.csv in ViRE
cols, rows = read_csv(os.path.join(data_dir, "ALQAC.csv"))
a = {"columns": cols, "rows": len(rows),
     "distinct_question": len({r["question"] for r in rows}),
     "distinct_context": len({r["context"] for r in rows}),
     "nonempty_answer": sum(1 for r in rows if r.get("answer", "").strip())}
ans = collections.Counter(r.get("answer", "").strip() for r in rows)
a["top_answers"] = ans.most_common(8)
a["samples"] = [{k: (v[:300] if isinstance(v, str) else v) for k, v in r.items()} for r in rows[:2]]
res["ALQAC_vire"] = a

with open(out_path, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print("ok")
