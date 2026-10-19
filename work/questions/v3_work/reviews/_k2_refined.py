# -*- coding: utf-8 -*-
"""K2 refined checks: missing gold tokens, per-bullet support vs evidence article and whole law."""
import json, re, unicodedata, os
from collections import Counter, defaultdict

BASE = r"F:\RAG\work"
PATCH = BASE + r"\questions\v3_work\final\master_patch_v3d.json"
MASTER = BASE + r"\questions\eval_v2\master.json"
CACHE = BASE + r"\data\fulltext_cache"
AINDEX = BASE + r"\data\article_index"
OUT = BASE + r"\questions\v3_work\reviews"

STOP = set("""và của thì là mà những các một người được có không phải cho với trong khi nếu
thì đã sẽ đang bị bởi về theo trên dưới từ đến tại do nên nhưng hoặc vì nên này đó kia
ấy mỗi mọi tất cả các việc trường hợp quy định pháp luật theo tại đồng thời còn
""".split())

NUMWORD = {"một":"1","hai":"2","ba":"3","bốn":"4","năm":"5","sáu":"6","bảy":"7","tám":"8",
           "chín":"9","mười":"10","mười một":"11","mười hai":"12","mười lăm":"15",
           "hai mươi":"20","ba mươi":"30","một trăm":"100"}

def nfc(s): return unicodedata.normalize("NFC", s)
def clean_text(t):
    t = re.sub(r"=====PAGE \d+=====", " ", t)
    lines=[]
    for ln in t.split("\n"):
        if re.match(r"\s*CÔNG BÁO/Số", ln): continue
        if re.match(r"\s*\d+\s*$", ln): continue
        lines.append(ln)
    return re.sub(r"\s+"," "," ".join(lines)).strip()
def norm_string(s):
    s = nfc(s).lower(); s = re.sub(r"[“”\"'`]","",s); return re.sub(r"\s+"," ",s).strip()
def norm_num(s):
    s = re.sub(r"\b0+(\d)", r"\1", s)
    for w,d in sorted(NUMWORD.items(), key=lambda x:-len(x[0])):
        s = re.sub(r"\b"+re.escape(w)+r"\b", d, s)
    return s
def tokens(s): return re.findall(r"\w+", nfc(s).lower(), re.UNICODE)
def content_tokens(s): return [w for w in tokens(s) if w not in STOP and len(w)>1]
def trigrams(ws): return [" ".join(ws[i:i+3]) for i in range(len(ws)-2)]

patch = json.load(open(PATCH, encoding="utf-8"))
master = json.load(open(MASTER, encoding="utf-8"))
byid = {x["id"]: x for x in master}

_head_re = re.compile(r"Điều\s+(\d+[a-zA-Z]?)\s*\.", re.UNICODE)
_text_cache={}; _law_norm={}
def base_name(f):
    return f[:-4] if f.lower().endswith(".pdf") else f
def load_text(f):
    b=base_name(f); tf=os.path.join(CACHE,b+".txt")
    if tf not in _text_cache:
        _text_cache[tf]=clean_text(open(tf,encoding="utf-8").read()) if os.path.exists(tf) else None
    return _text_cache[tf]
def extract_article(f, aid):
    txt=load_text(f)
    if txt is None: return None
    jf=os.path.join(AINDEX, base_name(f)+".json")
    title=""
    if os.path.exists(jf):
        idx=json.load(open(jf,encoding="utf-8"))
        for a in idx.get("articles",[]):
            if str(a.get("article_id"))==str(aid): title=a.get("title",""); break
    ms=list(_head_re.finditer(txt))
    cand=[m for m in ms if m.group(1)==str(aid)]
    if not cand: return None
    best=cand[0]
    if title:
        tks=set(content_tokens(title)); bestscore=-1
        for m in cand:
            sc=len(tks & set(content_tokens(txt[m.end():m.end()+160])))
            if sc>bestscore: bestscore,best=sc,m
    start=best.start()
    nxt=[m for m in ms if m.start()>start]
    end=nxt[0].start() if nxt else len(txt)
    return txt[start:end]

rows=json.load(open(os.path.join(OUT,"_k2_metrics2.json"),encoding="utf-8"))
rmap={r["id"]:r for r in rows}

report=[]
def p(*a):
    s=" ".join(str(x) for x in a); report.append(s); print(s)

p("== GOLD RECALL DETAIL (content tokens, stopwords removed) ==")
low=[]
for i,e in sorted(patch.items()):
    x=byid[i]; kf=e["set"]["key_facts"]
    all_b=" ".join(kf)
    gold=x.get("answer","")
    gt=[t for t in content_tokens(norm_num(gold))]
    bt=set(tokens(norm_num(all_b)))
    hit=[t for t in gt if t in bt]
    miss=[t for t in gt if t not in bt]
    cr=(len(hit)/len(gt)) if gt else 1.0
    if cr<1.0:
        low.append((i,x.get("split"),round(cr,3),gold,miss))
for i,sp,cr,gold,miss in sorted(low,key=lambda z:z[2])[:60]:
    p(f"{i} {sp} content_recall={cr} missing={miss} gold={gold[:90]!r}")
p("items content_recall<1:",len(low),"/",len(patch))

p("\n== PER-BULLET SUPPORT: evidence article vs whole law ==")
weak=[]
for i,e in sorted(patch.items()):
    x=byid[i]; ev=x.get("evidence") or []
    arts=[]; laws=[]
    for evi in ev:
        at=extract_article(evi.get("file",""),str(evi.get("article_id","")))
        if at: arts.append(at)
        lt=load_text(evi.get("file",""))
        if lt: laws.append(norm_string(lt))
    artn=norm_string(" ".join(arts)); lawn=" ".join(laws)
    for bi,b in enumerate(e["set"]["key_facts"]):
        bclean=re.sub(r"\s*\(Điều[^)]*\)\s*"," ",b)
        btr=trigrams(tokens(norm_string(bclean)))
        s_art=sum(1 for g in btr if g in artn)/len(btr) if btr else 0
        s_law=sum(1 for g in btr if g in lawn)/len(btr) if btr else 0
        if s_law<0.6:
            weak.append((i,bi,round(s_art,2),round(s_law,2),b))
for w in sorted(weak,key=lambda z:(z[3],z[2]))[:80]:
    p(f"{w[0]} b{w[1]} art={w[2]} law={w[3]} :: {w[4][:150]}")
p("bullets with whole-law trigram support <0.6:",len(weak),"/ 743")

json.dump({"gold_low":low,"weak_bullets":weak},open(os.path.join(OUT,"_k2_refined.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
open(os.path.join(OUT,"_k2_refined.txt"),"w",encoding="utf-8").write("\n".join(report))
print("WROTE",os.path.join(OUT,"_k2_refined.txt"))
