"""Build reports/alqac_laws.json.
Usage: python3 -I build_alqac_laws.py <alqac2026_profile.json> <out.json>

Inputs:
 - ALQAC 2026 law corpus profile (computed from raw/vizeroljp/corpus_law_pub.json).
 - VMTEB-ALQAC qrels per-law counts: hand-tallied from the 620 corpus_id values read via
   the HF datasets-server /rows API through WebFetch (offsets 0-619). Chunk sums verified = 620.
   These are qrels ROWS (query-article pairs); queries config also has 620 rows.
 - ViRE ALQAC.csv (530 questions): law attribution by exact text match of context to 2026 corpus.
"""
import json, sys

prof = json.load(open(sys.argv[1], encoding="utf-8"))

NAMES = {  # name_vi, how determined
    "91/2015/QH13": ("Bộ luật Dân sự 2015", "corpus first article (2026 corpus)"),
    "100/2015/QH13": ("Bộ luật Hình sự 2015", "corpus first article (2026 corpus)"),
    "01/VBHN-VPQH": ("Bộ luật Hình sự (văn bản hợp nhất 01/VBHN-VPQH năm 2017)", "web search"),
    "45/2019/QH14": ("Bộ luật Lao động 2019", "prior knowledge, not web-verified"),
    "24/2018/QH14": ("Luật An ninh mạng 2018", "prior knowledge, not web-verified"),
    "54/2010/QH12": ("Luật Trọng tài thương mại 2010", "prior knowledge, not web-verified"),
    "68/2020/QH14": ("Luật Cư trú 2020", "web search"),
    "52/2014/QH13": ("Luật Hôn nhân và gia đình 2014", "corpus first article (2026 corpus + VMTEB row)"),
    "73/2021/QH14": ("Luật Phòng, chống ma túy 2021", "corpus first article (VMTEB corpus row via WebFetch)"),
    "43/2019/QH14": ("Luật Giáo dục 2019", "prior knowledge, not web-verified"),
    "05/2022/QH15": ("Luật Điện ảnh 2022", "web search"),
    "09/2017/QH14": ("Luật Du lịch 2017", "web search"),
    "58/2010/QH12": ("Luật Viên chức 2010", "prior knowledge, not web-verified"),
    # 2026 corpus laws: names inferred from first-article text (snippets in alqac2026_profile.json)
    "47/2010/QH12": ("Luật Các tổ chức tín dụng 2010", "corpus first article"),
    "66/2014/QH13": ("Luật Kinh doanh bất động sản 2014", "corpus first article"),
    "24/2012/NĐ-CP": ("Nghị định về quản lý hoạt động kinh doanh vàng", "corpus first article"),
    "60/2014/QH13": ("Luật Hộ tịch 2014", "corpus first article"),
    "52/2010/QH12": ("Luật Nuôi con nuôi 2010", "corpus first article"),
    "26/2008/QH12": ("Luật Thi hành án dân sự 2008", "corpus first article"),
    "19/2011/NĐ-CP": ("Nghị định quy định chi tiết thi hành một số điều của Luật Nuôi con nuôi", "corpus first article (partly inferred)"),
    "326/2016/UBTVQH14": ("Nghị quyết 326/2016/UBTVQH14 về án phí, lệ phí Tòa án", "corpus first article"),
    "92/2015/QH13": ("Bộ luật Tố tụng dân sự 2015", "corpus first article"),
    "39/2009/QH12": ("Luật Người cao tuổi 2009", "corpus first article"),
    "45/2013/QH13": ("Luật Đất đai 2013", "corpus first article"),
    "37/2015/NĐ-CP": ("Nghị định quy định chi tiết về hợp đồng xây dựng", "corpus first article"),
    "02/2011/QH13": ("Luật Khiếu nại 2011", "corpus first article"),
    "93/2015/QH13": ("Luật Tố tụng hành chính 2015", "corpus first article"),
    "50/2014/QH13": ("Luật Xây dựng 2014", "corpus first article"),
}

VMTEB_QRELS = {  # law_id -> qrels rows referencing it (VMTEB-ALQAC-retrieval data_ir, 620 rows)
    "91/2015/QH13": 202, "01/VBHN-VPQH": 159, "45/2019/QH14": 80, "24/2018/QH14": 79,
    "54/2010/QH12": 19, "68/2020/QH14": 17, "52/2014/QH13": 16, "73/2021/QH14": 13,
    "43/2019/QH14": 12, "05/2022/QH15": 12, "09/2017/QH14": 7, "58/2010/QH12": 4,
}
VIRE_ALQAC_Q = {k.upper(): v for k, v in prof["vire_alqac_match"]["questions_per_law_via_match"].items()}


def typ(l):
    u = l.upper()
    if "NĐ-CP" in u: return "nghi_dinh"
    if "/TT" in u or "TTLT" in u: return "thong_tu"
    if "UBTVQH" in u: return "other"  # nghị quyết UBTVQH
    if "VBHN" in u: return "luat"  # consolidated text of a code/law
    if "QH" in u: return "luat"
    return "other"


c26 = {l["law_id"].upper(): l["n_articles"] for l in prof["corpus"]["laws"]}
ids = sorted(set(c26) | set(VMTEB_QRELS), key=lambda x: (-(VMTEB_QRELS.get(x, 0)), x))
out = []
for lid in ids:
    years = []
    if lid in VMTEB_QRELS: years.append("VMTEB-ALQAC (ALQAC-derived, year(s) unknown)")
    if lid in c26: years.append("2026 (law corpus, LJP task)")
    if lid in VIRE_ALQAC_Q: years.append("ViRE ALQAC.csv (year unknown, matched by text)")
    name = NAMES.get(lid)
    out.append({
        "law_id": lid,
        "name_vi": name[0] if name else None,
        "name_source": name[1] if name else None,
        "type": typ(lid),
        "type_note": "Nghị quyết UBTVQH" if "UBTVQH" in lid else ("văn bản hợp nhất" if "VBHN" in lid else None),
        "n_articles_in_corpus": c26.get(lid),
        "n_articles_corpus_source": "ALQAC 2026 corpus_law_pub.json" if lid in c26 else None,
        "n_questions_referencing": VMTEB_QRELS.get(lid),
        "n_questions_source": "VMTEB-ALQAC qrels rows (hand-tallied via HF datasets-server)" if lid in VMTEB_QRELS else None,
        "n_questions_vire_alqac_csv_matched": VIRE_ALQAC_Q.get(lid),
        "source_years": years,
    })
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(out), "laws written")
