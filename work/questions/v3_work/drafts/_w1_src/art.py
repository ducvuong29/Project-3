import sys,re,json
F={'blds':'core_91-2015-QH13_bo-luat-dan-su','hn':'core_52-2014-QH13_luat-hon-nhan-va-gia-dinh','nd126':'guid_126-2014-ND-CP_huong-dan-luat-hon-nhan-gia-dinh','ht':'dist_60-2014-QH13_luat-ho-tich','ncn':'dist_52-2010-QH12_luat-nuoi-con-nuoi','blds05':'dist_33-2005-QH11_bo-luat-dan-su-2005','cutru':'core_68-2020-QH14_luat-cu-tru','ttm':'core_54-2010-QH12_luat-trong-tai-thuong-mai','blhs':'core_01-VBHN-VPQH-2017_bo-luat-hinh-su-hop-nhat'}
f=F[sys.argv[1]]
t=open(f'F:/RAG/work/data/fulltext_cache/{f}.txt',encoding='utf-8').read()
idx=json.load(open(f'F:/RAG/work/data/article_index/{f}.json',encoding='utf-8'))
for n in sys.argv[2:]:
    m=re.search(r'\n\s*Điều '+n+r'\.\s',t)
    if not m: print('NOTFOUND',n); continue
    e=re.search(r'\n\s*Điều \d+\.\s',t[m.end():])
    seg=t[m.start():m.end()+(e.start() if e else 3000)]
    pg=[a for a in idx['articles'] if a['article_id']==n]
    print('=====',sys.argv[1],n,pg[0]['start_page'],pg[0]['end_page'] if pg else '');print(seg[:2500])
