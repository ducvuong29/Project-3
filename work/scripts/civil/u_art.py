import re,sys,json,glob
ST={'blds':'core_91-2015-QH13_bo-luat-dan-su','hn':'core_52-2014-QH13_luat-hon-nhan-va-gia-dinh','nd':'guid_126-2014-ND-CP_huong-dan-luat-hon-nhan-gia-dinh','ht':'dist_60-2014-QH13_luat-ho-tich','ncn':'dist_52-2010-QH12_luat-nuoi-con-nuoi'}
LAW={'blds':'91/2015/QH13','hn':'52/2014/QH13','nd':'126/2014/NĐ-CP','ht':'60/2014/QH13','ncn':'52/2010/QH12'}
def pages(stem):
    t=open(f'data/fulltext_cache/{stem}.txt').read()
    parts=re.split(r'\n=====PAGE (\d+)=====\n',t)
    return {int(parts[i]):parts[i+1] for i in range(1,len(parts),2)}
def article(k,n):
    stem=ST[k]; P=pages(stem)
    j=json.load(open(f'data/article_index/{stem}.json'))
    a=[x for x in j['articles'] if str(x['article_id'])==str(n)][0]
    txt="\n".join(P[p] for p in range(a['start_page'],a['end_page']+1))
    m=re.search(r'Điều\s+%s\s*\.'%n,txt)
    s=txt[m.start():] if m else txt
    m2=re.search(r'\nĐiều\s+%d\s*\.'%(int(n)+1),s)
    if m2: s=s[:m2.start()]
    return a,s
if __name__=='__main__':
    k=sys.argv[1]
    for n in sys.argv[2:]:
        a,s=article(k,n)
        print(f"@@ {k} Đ{n} p{a['start_page']}-{a['end_page']}\n"+re.sub(r'\s+',' ',s)[:int(__import__('os').environ.get('L','1500'))])
