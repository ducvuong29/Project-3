# K2 review helper: dump sample items + full article text from fulltext cache.
import json, re, os

ROOT = r"F:\RAG\work"
M = json.load(open(os.path.join(ROOT, "questions/eval_v2/master.json"), encoding="utf-8"))
P = json.load(open(os.path.join(ROOT, "questions/v3_work/final/master_patch_v3d.json"), encoding="utf-8"))
byid = {x["id"]: x for x in M}

FILES = {
    "91/2015/QH13": os.path.join(ROOT, "data/fulltext_cache/core_91-2015-QH13_bo-luat-dan-su.txt"),
    "52/2014/QH13": os.path.join(ROOT, "data/fulltext_cache/core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.txt"),
}

texts = {}
for law, path in FILES.items():
    texts[law] = open(path, encoding="utf-8").read()

HEAD = re.compile(r"^\s*Điều\s+(\d+)\s*\.", re.M)

def article_text(law, art):
    t = texts[law]
    ms = list(HEAD.finditer(t))
    for i, m in enumerate(ms):
        if m.group(1) == str(art):
            end = ms[i + 1].start() if i + 1 < len(ms) else len(t)
            body = t[m.start():end]
            body = re.sub(r"=====PAGE \d+=====", "", body)
            body = re.sub(r"^\s*(CÔNG BÁO|Số .*?/Ngày .*?)\s*$", "", body, flags=re.M)
            body = re.sub(r"\n{3,}", "\n\n", body)
            return body.strip()
    return "[KHÔNG TÌM THẤY ĐIỀU]"

SAMPLE = [
    # HNGĐ 2014 (all 6)
    "alqac_0096", "alqac_0454", "alqac_0455", "alqac_0456", "alqac_0400", "alqac_0401",
    # BLDS 2015 - Dev
    "alqac_1360", "alqac_1362", "alqac_1363", "alqac_1368", "alqac_1385", "alqac_1391",
    "alqac_1396", "alqac_1402", "alqac_1410", "alqac_1078", "alqac_1085", "alqac_1100",
    "alqac_0542", "alqac_0994", "alqac_1010", "alqac_1021", "alqac_1025", "alqac_1031",
    # BLDS 2015 - Test
    "alqac_1354", "alqac_1357", "alqac_1365", "alqac_1370", "alqac_1380", "alqac_1395",
    "alqac_1416", "alqac_1411", "alqac_1421", "alqac_1423", "alqac_1405", "alqac_1430",
    "alqac_0306", "alqac_1097", "alqac_1116", "alqac_1127", "alqac_1133", "alqac_1139",
    "alqac_0999", "alqac_1014", "alqac_1026", "alqac_1034",
]

out = []
for qid in SAMPLE:
    x = byid[qid]
    e = x["evidence"][0]
    out.append("=" * 100)
    out.append(f"ID: {qid} | split={x['split']} | law={e['law_id']} | article={e['article_id']} | source={x['source']}")
    out.append(f"QUESTION: {x['question']}")
    out.append(f"GOLD: {x['answer']}")
    out.append("KEY_FACTS:")
    for b in P[qid]["set"]["key_facts"]:
        out.append(f"  - {b}")
    out.append(f"--- ARTICLE TEXT ({e['law_id']} Điều {e['article_id']}) ---")
    out.append(article_text(e["law_id"], e["article_id"]))
    out.append("")

open(os.path.join(ROOT, "questions/v3_work/reviews/_k2_sample_dump.txt"), "w", encoding="utf-8").write("\n".join(out))
print("written", len(SAMPLE), "items")
