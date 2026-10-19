# B2 Official sources + legality, round 1 (accessed 2026-10-15)
Budget used: 22 tool calls. Most legal claims have only search-engine-summary evidence (WebSearch returns model summaries, not primary text), so confidence is capped at medium. Two-source rule met only where stated.

## (a) Claims
| # | claim | source URL | publisher | pub_date | accessed | confidence | class |
|---|---|---|---|---|---|---|---|
| 1 | Luật SHTT Điều 15 khoản 2: văn bản hành chính (of state bodies, political/social orgs, armed forces), VBQPPL, judicial documents and their official translations are NOT copyright-protected; also pure news, processes, methods, concepts, data | https://thuvienphapluat.vn/hoi-dap-phap-luat/doi-tuong-khong-thuoc-pham-vi-bao-ho-quyen-tac-gia-96705.html ; https://luatminhkhue.vn/doi-tuong-khong-thuoc-pham-vi-bao-ho-quyen-tac-gia--.aspx | thuvienphapluat.vn; luatminhkhue.vn | n/a | 2026-10-15 | medium (two independent sites surfaced in search; direct fetch of the first returned HTTP 403, neither read directly) | legal |
| 2 | Luật 131/2025/QH15 amending Luật SHTT passed 2025-12-10, effective 2026-04-01. Whether Điều 15 text changed was NOT verified. | https://luatvietnam.vn/bai-viet-lien-quan/luat-131-2025-qh15-423358.html ; https://moj.gov.vn/portal/tin-tuc/infographic/luat-sua-oi-bo-sung-mot-so-ieu-cua-luat-so-huu-tri-tue-chinh-thuc-co-hieu-luc-voi-nhieu-iem-moi-ang-chu-y-tfql690cfa.html | luatvietnam.vn; Bộ Tư pháp | 2025-12 | 2026-10-15 | medium (date); unknown (Điều 15 impact) | legal |
| 3 | kcb.vn robots.txt: User-agent *, Disallow /data/ /lib/ /packages/ /portals/ /pages/ /1/ /content/download/. Note /content/download/ is blocked. | https://kcb.vn/robots.txt | Cục QLKCB | n/a | 2026-10-15 | medium (WebFetch paraphrase) | factual |
| 4 | moh.gov.vn robots.txt contains only "User-agent: *", no Disallow, so crawling is allowed | https://moh.gov.vn/robots.txt | Bộ Y tế | n/a | 2026-10-15 | medium | factual |
| 5 | khuyennongvn.gov.vn robots.txt (DNN CMS): blocks /host/ /cms/ /admin/ /bin/ /Portals/0/ etc. Documents are served at /data/documents/... (seen in a search-result URL), not in the listed rules | https://khuyennongvn.gov.vn/robots.txt | Trung tâm KNQG | n/a | 2026-10-15 | medium | factual |
| 6 | nso.gov.vn (GSO successor domain) robots.txt bans only scraper tools (HTTrack, WebZIP, Teleport, etc.); for * only WordPress admin is blocked. A polite crawler is OK. | https://www.nso.gov.vn/robots.txt | NSO | n/a | 2026-10-15 | medium-high | factual |
| 7 | www.gso.gov.vn does not resolve (ENOTFOUND). Yearbooks are now on nso.gov.vn: Niên giám thống kê 2024 (2025-06) and 2023 summary (2024-12). | https://www.nso.gov.vn/default/2025/06/nien-giam-thong-ke-2024/ | NSO | 2025-06 | 2026-10-15 | medium (from search result titles; format not verified) | factual |
| 8 | Statistics: users must cite the source when using statistical data (Luật Thống kê 89/2015/QH13); misattribution fines up to 1M VND | https://thuvienphapluat.vn/van-ban/EN/Bo-may-hanh-chinh/Law-No-89-2015-QH13-on-statistics/300650/tieng-anh.aspx ; https://baolaocai.vn/bai-viet/349560-trich-dan-khong-ro-nguon-thong-tin-thong-ke-se-bi-phat-den-1-trieu-dong | thuvienphapluat; Báo Lào Cai | 2015 / 2021 | 2026-10-15 | medium | legal |
| 9 | vjol.info.vn robots.txt unreachable (ECONNREFUSED); not verified. | https://www.vjol.info.vn/robots.txt | n/a | n/a | 2026-10-15 | n/a | gap |
| 10 | VJOL is run by Cục Thông tin KH&CN quốc gia (Bộ KH&CN). Licensing appears PER JOURNAL. Only example found: Vinh Univ. J. Sci. uses CC BY-NC 4.0. No platform-wide CC BY found. | https://vjol.info.vn/vinhuni/vi/information/readers | VJOL / Vinh Univ. | n/a | 2026-10-15 | medium (1 journal, 1 source) | legal |
| 11 | viwiki dump (2026-10-01): pages-articles.xml.bz2 about 1.16 GB compressed; multistream 1.23 GB; split into 6 parts. Dump page states no license. | https://dumps.wikimedia.org/viwiki/latest/ | Wikimedia | 2026-10-01 | 2026-10-15 | high (size) | factual |
| 12 | Wikipedia CC BY-SA: NOT verified this run (vi.wikipedia license page fetch returned 404; no second source). Unverified belief only. | n/a | n/a | n/a | 2026-10-15 | low | gap |
| 13 | Dược thư quốc gia VN 2022 (3rd ed.) issued by Quyết định 3445/QĐ-BYT, effective 2022-12-23; 743 specific + 25 general monographs. A free online search tool was launched by Central Pharmacy (not Bộ Y tế). Copyright status of the book NOT verified. | https://luatvietnam.vn/tin-phap-luat/central-pharmacy-ra-mat-cong-cu-tra-cuu-duoc-thu-quoc-gia-2022-online-mien-phi-230-95149-article.html | luatvietnam.vn | 2022-12 | 2026-10-15 | medium | factual |
| 14 | BYT diagnosis/treatment guidelines are issued as Quyết định (4562/QĐ-BYT 2018 COPD; 1514/QĐ-BYT 2020 oncology; 5642/QĐ-BYT 2015 infectious; 315/QĐ-BYT 2015 OB-GYN) and hosted as PDFs on kcb.vn, luatvietnam.vn, provincial health sites, vnras.com. Whether the technical annex counts as "văn bản hành chính" under Điều 15 is NOT settled by any source I found; that reading is my inference only. | https://luatvietnam.vn/y-te/quyet-dinh-4562-qd-byt-2018-huong-dan-chan-doan-benh-phoi-tac-nghen-man-tinh-166051-d1.html ; https://vnras.com/huong-dan-chan-doan-va-dieu-tri-mot-so-benh-ung-buou-theo-bo-y-te-quyet-dinh-so-1514-qd-byt-ngay-01-04-2020/ | luatvietnam.vn; vnras.com | 2015-2020 | 2026-10-15 | medium (existence); low (legal status) | factual/inference |
| 15 | Drug registration data (name, SĐK, dosage form, ingredient, manufacturer, label/HDSD images) is searchable at the DAV portal https://dichvucong.dav.gov.vn/congbothuoc/index. It is a query portal, not a bulk download. DAV registration lists are also published as Quyết định (e.g. 64/QĐ-QLD 2025). drugbank.vn not found in search. | https://lsvn.vn/bo-y-te-huong-dan-cach-tra-cuu-thuoc-duoc-cap-phep-luu-hanh-a156717.html ; https://thuvienphapluat.vn/van-ban/The-thao-Y-te/Quyet-dinh-64-QD-QLD-2025-danh-muc-thuoc-nuoc-ngoai-cap-giay-dang-ky-luu-hanh-Dot-124-2-641671.aspx | lsvn.vn; thuvienphapluat | 2023-2025 | 2026-10-15 | medium | factual |
| 16 | SGK is actively enforced as copyrighted by NXB Giáo dục VN (complaints against Easyclass for audio/derivative materials; pirate printers caught). Derivative works need owner permission. | https://baovanhoa.vn/xuat-ban/nha-xuat-ban-giao-duc-viet-nam-yeu-cau-lam-ro-hanh-vi-xam-pham-ban-quyen-sach-giao-khoa-124832.html ; https://tienphong.vn/phat-hien-co-so-in-lau-sach-giao-khoa-post1881849.tpo | Báo Văn hóa; Tiền Phong | n/a | 2026-10-15 | medium-high (2 sources) | legal |
| 17 | HSX/HNX: disclosure of audited annual FS is mandatory under TT 96/2020/TT-BTC (within 10 days of audit report, max 90 days after FY end). Terms of use/copyright of hsx.vn/hnx.vn NOT found. | https://thoibaotaichinhvietnam.vn/ (search results) | Thời báo Tài chính VN | n/a | 2026-10-15 | medium (mandate); none (license) | legal |
| 18 | QCVN/TCVN: one search summary claimed both are viewable free via thuvienphapluat's lookup. This conflicts with my prior belief that TCVN texts are sold; no primary source read. UNRESOLVED. | https://vietnamnet.vn/dia-chi-tra-cuu-tieu-chuan-viet-nam-nhanh-chong-chinh-xac-i5008504.html | VietnamNet | n/a | 2026-10-15 | low | unresolved |
| 19 | Khuyến nông: Trung tâm KNQG publishes PDFs/DOCX under /data/documents/...; a 14-book set on disaster-damage reduction in agriculture was released (Bộ NN&MT). Licensing not found. | https://mae.gov.vn/ra-mat-bo-tai-lieu-ky-thuat-giam-thiet-hai-do-thien-tai-trong-nong-nghiep-19956.htm | mae.gov.vn | n/a | 2026-10-15 | medium | factual |

## (b) Per-domain source table
| Domain | Source | Format | Structure | Size | robots | Verdict |
|---|---|---|---|---|---|---|
| Healthcare | kcb.vn BYT guideline Quyết định | PDF (text vs scan unverified) | per-disease chapters (inferred) | unverified | blocks /content/download/ and /data/ (c3); mirrors exist on luatvietnam/SYT sites | Lean free/attribution; Điều 15 fit uncertain (c1, c14) |
| Healthcare | moh.gov.vn | HTML + PDF | news + văn bản | large | allow all (c4) | VBQPPL/admin not copyrighted; news facts free |
| Healthcare | dav.gov.vn / dichvucong.dav.gov.vn | portal query, label images/PDF | structured records | tens of thousands of drugs (unverified) | not checked | free to read; bulk-scrape rules unknown (c15) |
| Healthcare | Dược thư quốc gia | book PDF | monographs | 743 monographs (c13) | n/a | unresolved |
| Healthcare | drugbank.vn, viendinhduong.vn | not found / not fetched | | | | not assessed |
| Education | moet.gov.vn regs; university quy chế | HTML / PDF | Thông tư, quy chế | modest | not checked | Free: VBQPPL/admin (c1). Uni quy chế likely admin docs (inference) |
| Education | SGK | PDF/scan | | | | RESTRICTED (c16) |
| Agriculture | khuyennongvn.gov.vn | PDF/DOCX | technical guides | unknown | allowed except CMS dirs; /Portals/0/ blocked (c5) | licence unknown; probably copyrighted work, not admin doc (inference) |
| Agriculture | ppd.gov.vn, Bộ NN&MT quy trình | not checked | | | | gap |
| Finance | hsx/hnx/ssc | PDF (text vs scan unverified) | variable | huge | not fetched | mandatory disclosure; copyright of company reports unclear (c17) |
| Statistics | nso.gov.vn yearbook | PDF/Excel (unverified) | tables | several hundred pages per yearbook (unverified) | scrapers banned, others OK (c6) | attribution (c8); numeric tables, weak for text RAG (inference) |
| Academic | vjol.info.vn | PDF per article | | large | unreachable (c9) | per-journal; CC BY-NC seen (c10) |
| Culture | viwiki dump | XML wikitext | | 1.16 GB compressed (c11) | n/a | CC BY-SA unverified (c12); too large unless filtered |
| Culture | vietnamtourism.gov.vn | not checked | | | | gap |
| Standards | tieuchuan.vsqi.gov.vn | not fetched | | | | unresolved (c18) |
| Disaster | nchmf / phongchongthientai | not checked | | | | gap |

## (c) Leads
- Fetch primary text of Luật SHTT (2005, amended 2009/2019/2022) and Luật 131/2025 Điều 15 on vbpl.vn to settle c1-c2.
- Test a kcb.vn guideline PDF for a text layer, and whether PDFs sit under blocked /content/download/.
- Healthcare VBQPPL (Thông tư/Quyết định on drug lists, BHYT) on moh.gov.vn is clearly Điều 15 material but overlaps the legal domain.
- Check Wikimedia terms of use for CC BY-SA.
- Check dichvucong.dav.gov.vn robots and terms.

## (d) Not found
- Terms of use for kcb.vn, moh.gov.vn, hsx.vn, hnx.vn, ssc.gov.vn, khuyennongvn.gov.vn, nso.gov.vn.
- Any source for Wikipedia CC BY-SA.
- Text vs scan status and page counts for any PDF.
- robots.txt for dav.gov.vn, hsx.vn, hnx.vn, ppd.gov.vn, vsqi, nchmf, vietnamtourism, sbv, moet, drugbank.vn, viendinhduong.vn, vjol (unreachable).
- drugbank.vn itself; Dược thư copyright; whether Điều 15 changed in 2025; TCVN pricing.
