# -*- coding: utf-8 -*-
"""Dump selected items with question/gold/key_facts/evidence article/cited articles."""
import json, re, unicodedata, os, sys
BASE = r"F:\RAG\work"
PATCH = BASE + r"\questions\v3_work\final\master_patch_v3d.json"
MASTER = BASE + r"\questions\eval_v2\master.json"
CACHE = BASE + r"\data\fulltext_cache"
AINDEX = BASE + r"\data\article_index"
OUT = BASE + r"\questions\v3_work\reviews"

def clean_text(t):
    t = re.sub(r"=====PAGE \d+=====", " ", t)
    lines=[]
    for ln in t.split("\n"):
        if re.match(r"\s*CÔNG BÁO/Số", ln): continue
        if re.match(r"\s*\d+\s*$", ln): continue
        lines.append(ln)
    return re.sub(r"\s+"," "," ".join(lines)).strip()
_head_re = re.compile(r"Điều\s+(\d+[a-zA-Z]?)\s*\.", re.UNICODE)
def extract(f, aid):
    tf=os.path.join(CACHE, f[:-4]+".txt")
    if not os.path.exists(tf): return None
    txt=clean_text(open(tf,encoding="utf-8").read())
    jf=os.path.join(AINDEX, f[:-4]+".json")
    title=""
    if os.path.exists(jf):
        idx=json.load(open(jf,encoding="utf-8"))
        for a in idx.get("articles",[]):
            if str(a.get("article_id"))==str(aid): title=a.get("title",""); break
    ms=list(_head_re.finditer(txt)); cand=[m for m in ms if m.group(1)==str(aid)]
    if not cand: return None
    start=cand[0].start()
    nxt=[m for m in ms if m.start()>start]
    end=nxt[0].start() if nxt else len(txt)
    return txt[start:end]

patch=json.load(open(PATCH,encoding="utf-8"))
master=json.load(open(MASTER,encoding="utf-8"))
byid={x["id"]:x for x in master}
metrics={r["id"]:r for r in json.load(open(os.path.join(OUT,"_k2_metrics2.json"),encoding="utf-8"))}

ids=sys.argv[1:]
out=[]
for i in ids:
    x=byid[i]; e=patch[i]; m=metrics.get(i,{})
    out.append("="*100)
    out.append(f"ID {i} | split={x.get('split')} | domain={x.get('domain')} | n_bullets={len(e['set']['key_facts'])}")
    out.append(f"METRICS: gold_recall={m.get('gold_recall')} gold_verbatim={m.get('gold_verbatim')} trigram={m.get('trigram')} leak={m.get('leak')} cite_odd={m.get('cite_odd')}")
    out.append("QUESTION: "+x.get("question",""))
    out.append("GOLD: "+x.get("answer",""))
    out.append("KEY_FACTS:")
    for bi,b in enumerate(e["set"]["key_facts"]):
        out.append(f"  b{bi}: {b}")
    evs=x.get("evidence") or []
    out.append("EVIDENCE: "+json.dumps(evs,ensure_ascii=False))
    for evi in evs:
        at=extract(evi.get("file",""),str(evi.get("article_id","")))
        out.append(f"--- ARTICLE {evi.get('article_id')} ({evi.get('file')}) ---")
        out.append((at or "[NOT FOUND]")[:1600])
    cited=set(re.findall(r"Điều\s+(\d+[a-zA-Z]?)"," ".join(e["set"]["key_facts"])))
    evids=set(str(evi.get("article_id")) for evi in evs)
    for c in sorted(cited-evids):
        # fetch from first evidence file's law
        f=evs[0].get("file","") if evs else ""
        at=extract(f,c)
        out.append(f"--- CITED ARTICLE {c} ({f}) ---")
        out.append((at or "[NOT FOUND]")[:800])
    out.append("")
open(os.path.join(OUT,"_k2_dump3.txt"),"w",encoding="utf-8").write("\n".join(out))
print("WROTE", os.path.join(OUT,"_k2_dump3.txt"), len(out), "lines")
