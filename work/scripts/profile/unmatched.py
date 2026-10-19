"""List titles of ViRE ALQAC.csv contexts. Usage: python3 -I unmatched.py <ALQAC.csv> <corpus_law_pub.json>"""
import csv, json, sys, re, unicodedata, collections
csv.field_size_limit(10**9)
def norm(s): return re.sub(r"\s+"," ",unicodedata.normalize("NFC",s or "").lower()).strip()
rows=list(csv.DictReader(open(sys.argv[1],encoding="utf-8-sig",newline="")))
corpus=json.load(open(sys.argv[2],encoding="utf-8"))
idx=set(norm(a["content_Article"])[:120] for e in corpus for a in e["content"])
um=collections.Counter()
for c in {r["context"] for r in rows}:
    lines=[l for l in c.split("\n") if l.strip()]
    body=norm("\n".join(lines[1:]))[:120]
    if body not in idx: um[lines[0][:90]]+=1
print(len(um)); [print(k) for k in list(um)[:60]]
