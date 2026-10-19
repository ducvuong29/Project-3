import re,sys,glob,os,unicodedata
B=os.path.expanduser('~/mnt/Downloads/legal-rag-dataset/work/data/fulltext_cache/')
def norm(s):
    s=s.replace('đ','d').replace('Đ','D')
    return unicodedata.normalize('NFD',s).encode('ascii','ignore').decode().lower()
T={}
for f in glob.glob(B+'*.txt'):
    t=open(f,errors='ignore').read()
    t=re.sub(r'\s+',' ',norm(t));T[os.path.basename(f)[:28]]=t
def g(pat,w=110,maxn=4):
    n=0
    for k,t in T.items():
        for m in re.finditer(pat,t):
            n+=1
            if n<=maxn: print(f'  [{k}] ...{t[max(0,m.start()-w):m.end()+w]}...')
    print(f' => {pat}: {n} hits')
if __name__=='__main__':
    for p in sys.argv[1:]: g(p)
