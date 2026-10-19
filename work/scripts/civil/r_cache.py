import pymupdf,os
os.chdir(os.path.expanduser('~/mnt/Downloads/legal-rag-dataset/work'))
for s in ['dist_22-2000-QH10_luat-hon-nhan-gia-dinh-2000','dist_33-2005-QH11_bo-luat-dan-su-2005']:
    d=pymupdf.open(f'raw/pdfs/{s}.pdf');t="".join(f"\n=====PAGE {i+1}=====\n"+p.get_text() for i,p in enumerate(d))
    open(f'data/fulltext_cache/{s}.txt','w').write(t);print(s,len(d),len(t))
