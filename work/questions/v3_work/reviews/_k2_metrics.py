# K2 metrics: gold-vs-bullet coverage, extra bullets, SM-12 ceiling proxy.
# Metric is a heuristic proxy, not the official SM-12 scorer (scorer not specified in docs).
import json, re, unicodedata, statistics, os
from collections import Counter

ROOT = r"F:\RAG\work"
M = json.load(open(os.path.join(ROOT, "questions/eval_v2/master.json"), encoding="utf-8"))
P = json.load(open(os.path.join(ROOT, "questions/v3_work/final/master_patch_v3d.json"), encoding="utf-8"))
byid = {x["id"]: x for x in M}

# Only pure function words. Negation / modality / condition words are KEPT.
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

def bullet_covers_gold(gold, b):
    """Heuristic: does this bullet contain the gold fact?"""
    gt, bt = toks(gold), toks(strip_cite(b))
    if not bt:
        return False
    if len(norm(gold)) <= 60:
        return len(gt) > 0 and all(t in bt for t in gt)
    return len(gt) > 0 and sum(1 for t in gt if t in bt) / len(gt) >= 0.8

def gold_covers_bullet(gold, b, threshold):
    """Heuristic: would a displayed answer identical to gold cover this bullet's content?"""
    gt, bt = set(toks(gold)), toks(strip_cite(b))
    if not bt:
        return True
    return sum(1 for t in bt if t in gt) / len(bt) >= threshold

rows = []
for qid, v in P.items():
    gold = byid[qid]["answer"]
    bs = v["set"]["key_facts"]
    covered = [bullet_covers_gold(gold, b) for b in bs]
    n = len(bs)
    extra = n - sum(covered)
    rows.append({
        "id": qid, "n": n, "gold": gold, "extra": extra,
        "majority_extra": extra > n / 2,
        "all_extra": extra == n,
    })

def extra_stats(sel, label):
    n = len(sel)
    ge1 = sum(1 for r in sel if r["extra"] >= 1)
    maj = sum(1 for r in sel if r["majority_extra"])
    alle = sum(1 for r in sel if r["all_extra"])
    print(f"{label}: n={n} >=1_extra={ge1} ({ge1/n*100:.1f}%) majority_extra={maj} ({maj/n*100:.1f}%) all_extra={alle}")

print("== EXTRA-BULLET STATS (bullet derived from Article, not gold) ==")
extra_stats(rows, "ALL")
SAMPLE = ["alqac_0096","alqac_0454","alqac_0455","alqac_0456","alqac_0400","alqac_0401",
"alqac_1360","alqac_1362","alqac_1363","alqac_1368","alqac_1385","alqac_1391",
"alqac_1396","alqac_1402","alqac_1410","alqac_1078","alqac_1085","alqac_1100",
"alqac_0542","alqac_0994","alqac_1010","alqac_1021","alqac_1025","alqac_1031",
"alqac_1354","alqac_1357","alqac_1365","alqac_1370","alqac_1380","alqac_1395",
"alqac_1416","alqac_1411","alqac_1421","alqac_1423","alqac_1405","alqac_1430",
"alqac_0306","alqac_1097","alqac_1116","alqac_1127","alqac_1133","alqac_1139",
"alqac_0999","alqac_1014","alqac_1026","alqac_1034"]
sample_rows = [r for r in rows if r["id"] in SAMPLE]
extra_stats(sample_rows, "SAMPLE46")
b3short = [r for r in rows if r["n"] == 3 and len(norm(r["gold"])) <= 60]
extra_stats(b3short, "3-BULLET, GOLD<=60CH")

print("\n== BULLET-LEVEL GOLD COVERAGE ==")
total = sum(r["n"] for r in rows)
covered_total = sum(r["n"] - r["extra"] for r in rows)
print(f"bullets={total} covering_gold={covered_total} zero_gold={total-covered_total} all_zero_items={sum(1 for r in rows if r['all_extra'])}")
print("items with >=1 gold bullet:", sum(1 for r in rows if r["extra"] < r["n"]), "/", len(rows))
print("gold-bullet count per item:", dict(sorted(Counter(r["n"] - r["extra"] for r in rows).items())))
print("extra per item median:", statistics.median(r["extra"] for r in rows))

print("\n== GOLD LENGTH / VERBATIM ==")
gl = sorted(len(r["gold"]) for r in rows)
print("gold chars min/median/max:", gl[0], statistics.median(gl), gl[-1])
print("gold<=25:", sum(1 for x in gl if x <= 25), "gold>100:", sum(1 for x in gl if x > 100))

# gold is verbatim substring of the evidence Article
HEAD = re.compile(r"^\s*Điều\s+(\d+)\s*\.", re.M)
texts = {}
for law, path in {"91/2015/QH13": "data/fulltext_cache/core_91-2015-QH13_bo-luat-dan-su.txt",
                  "52/2014/QH13": "data/fulltext_cache/core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.txt"}.items():
    texts[law] = open(os.path.join(ROOT, path), encoding="utf-8").read()
def article_text(law, art):
    t = texts[law]; ms = list(HEAD.finditer(t))
    for i, m in enumerate(ms):
        if m.group(1) == str(art):
            end = ms[i+1].start() if i+1 < len(ms) else len(t)
            return re.sub(r"=====PAGE \d+=====", "", t[m.start():end])
    return ""
def fold(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = s.replace("đ", "d").lower()
    return re.sub(r"\s+", " ", s)
verb = 0
for qid, v in P.items():
    e = byid[qid]["evidence"][0]
    a = article_text(e["law_id"], e["article_id"])
    if fold(byid[qid]["answer"]).strip() in fold(a):
        verb += 1
print("gold verbatim substring of Article:", verb, "/", len(P))

print("\n== SM-12 CEILING PROXY (displayed answer = gold) ==")
for th in (0.6, 0.8, 0.999):
    fracs = []
    for qid, v in P.items():
        gold = byid[qid]["answer"]
        bs = v["set"]["key_facts"]
        fracs.append(sum(1 for b in bs if gold_covers_bullet(gold, b, th)) / len(bs))
    zero = sum(1 for f in fracs if f == 0)
    full = sum(1 for f in fracs if f >= 0.999)
    print(f"threshold={th}: median={statistics.median(fracs):.2f} mean={statistics.mean(fracs):.2f} zero_items={zero} full_items={full}")
for lo, hi, name in [(0,10,"gold<=10 tokens"),(11,25,"11-25 tokens"),(26,999,">25 tokens")]:
    sel = [r for r in rows if lo <= len(toks(r["gold"])) <= hi]
    fracs = []
    for r in sel:
        bs = P[r["id"]]["set"]["key_facts"]
        fracs.append(sum(1 for b in bs if gold_covers_bullet(r["gold"], b, 0.6)) / len(bs))
    print(f"{name}: n={len(sel)} median_ceiling_60={statistics.median(fracs):.2f}")
