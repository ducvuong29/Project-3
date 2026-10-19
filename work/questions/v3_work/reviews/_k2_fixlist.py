# Generate a machine-readable fix list for K2 review (suggested keep/drop per item).
import json, re, unicodedata
ROOT = r"F:\RAG\work"
M = json.load(open(ROOT + "/questions/eval_v2/master.json", encoding="utf-8"))
P = json.load(open(ROOT + "/questions/v3_work/final/master_patch_v3d.json", encoding="utf-8"))
byid = {x["id"]: x for x in M}
STOP = set("là của và hoặc thì mà trong khi đến từ một các những để cho với ra vào bởi vì nên này đó sẽ".split())

def norm(s):
    s = unicodedata.normalize("NFC", s).lower().replace("đ", "d")
    s = re.sub(r"\b0+(\d)", r"\1", s)
    s = re.sub(r"\d+/\d+/qh\d+", " ", s)
    return s

def toks(s):
    return [t for t in re.findall(r"\w+", norm(s), flags=re.UNICODE) if t and t not in STOP]

def strip_cite(b):
    b = re.sub(r"\s*\([^()]*(?:Điều|BLDS|Luật|NĐ)[^()]*\)\s*$", "", b)
    b = re.sub(r"\b(BLDS|Luật HNGĐ|Luật Hôn nhân và gia đình)\s*\d{4}\b", " ", b)
    return b

def covers(gold, b):
    gt, bt = toks(gold), toks(strip_cite(b))
    if not bt:
        return False
    if len(norm(gold)) <= 60:
        return len(gt) > 0 and all(t in bt for t in gt)
    return len(gt) > 0 and sum(1 for t in gt if t in bt) / len(gt) >= 0.8

def fold(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s.replace("đ", "d").lower())

out = []
for qid, v in P.items():
    gold = byid[qid]["answer"]
    bs = v["set"]["key_facts"]
    keep = [i for i, b in enumerate(bs) if covers(gold, b)]
    drop = [i for i in range(len(bs)) if i not in keep]
    issues = []
    if not keep:
        keep = list(range(len(bs))); drop = []
        issues.append("gold_split_across_bullets_manual")
    q = fold(byid[qid]["question"])
    for i, b in enumerate(bs):
        c = fold(strip_cite(b)).strip()
        if len(c) >= 20 and c in q and i not in keep:
            issues.append(f"question_restatement_b{i+1}")
            if i not in drop: drop.append(i)
    if qid == "alqac_1075": issues.append("meaning_split_replace_all")
    if qid in ("alqac_1102", "alqac_1103"): issues.append("inverted_lead_in_b3")
    if qid == "alqac_1085": issues.append("empty_meta_bullet_b2")
    if qid == "alqac_0541": issues.append("skipped_gold_conflict")
    if qid in ("alqac_0455", "alqac_1014", "alqac_1153", "alqac_1363"):
        issues.append("gold_split_across_bullets_manual")
    if keep != list(range(len(bs))) or issues:
        out.append({"id": qid, "split": byid[qid]["split"], "gold": gold,
                    "n_bullets": len(bs), "keep": keep, "drop": sorted(set(drop)),
                    "issues": issues})
json.dump(out, open(ROOT + "/questions/v3_work/reviews/_k2_ids_need_fix.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("items in fix list:", len(out))
print("with question_restatement:", sum(1 for x in out if any(i.startswith("question_restatement") for i in x["issues"])))
print("with all-extra/manual:", sum(1 for x in out if "gold_split_across_bullets_manual" in x["issues"]))
for qid in ["alqac_1075","alqac_1363","alqac_0455","alqac_1014","alqac_1153","alqac_1357","alqac_1094","alqac_1127"]:
    e = next((x for x in out if x["id"] == qid), None)
    print(qid, e)
