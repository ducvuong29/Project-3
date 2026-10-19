import pymupdf,glob,os
for f in sorted(glob.glob('raw/pdfs/*.pdf')):
    d=pymupdf.open(f); out=[]
    for i,p in enumerate(d): out.append(f"\n=====PAGE {i+1}=====\n"+p.get_text())
    t="".join(out)
    open('data/fulltext_cache/'+os.path.basename(f)[:-4]+'.txt','w').write(t)
    print(os.path.basename(f)[:30],len(d),len(t))
