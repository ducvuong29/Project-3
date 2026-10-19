import sys,glob,os,re,unicodedata
def norm(s):
    s=unicodedata.normalize('NFD',s.replace('đ','d').replace('Đ','D'))
    s=''.join(c for c in s if unicodedata.category(c)!='Mn')
    return re.sub(r'\s+',' ',s.lower())
_cache=None
def load():
    global _cache
    if _cache is None:
        _cache={}
        for f in sorted(glob.glob('data/fulltext_cache/*.txt')):
            _cache[os.path.basename(f)[:-4]]=norm(open(f).read())
    return _cache
def search(kw,ctx=50):
    k=norm(kw); res=[]
    for f,t in load().items():
        for m in re.finditer(re.escape(k),t):
            res.append((f[:22],t[max(0,m.start()-ctx):m.end()+ctx]))
    return res
if __name__=='__main__':
    n=int(os.environ.get('N','3'))
    for kw in sys.argv[1:]:
        r=search(kw)
        from collections import Counter
        c=Counter(f for f,_ in r)
        print(f"## {kw}: {len(r)} | "+", ".join(f"{f}:{v}" for f,v in c.items()))
        for f,s in r[:n]: print("   ",f,"|",s)
