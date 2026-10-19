import sys,re,glob,os,unicodedata
def norm(s):
    s=s.replace('đ','d').replace('Đ','D')
    s=unicodedata.normalize('NFD',s)
    s=''.join(c for c in s if unicodedata.category(c)!='Mn')
    return re.sub(r'\s+',' ',s.lower())
files=sorted(glob.glob(r'F:/RAG/work/data/fulltext_cache/*.txt'))
cache={f:norm(open(f,encoding='utf-8').read()) for f in files}
ctx=int(os.environ.get('CTX','0'))
for kw in sys.argv[1:]:
    k=norm(kw); tot=0; out=[]
    for f,t in cache.items():
        n=t.count(k)
        if n:
            tot+=n; out.append((os.path.basename(f)[:28],n))
            if ctx:
                for m in list(re.finditer(re.escape(k),t))[:ctx]:
                    print('   ',os.path.basename(f)[:14],'..',t[max(0,m.start()-100):m.end()+120])
    print(f'[{kw}] total={tot}',out)
