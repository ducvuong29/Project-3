# D3 Official sources and crawl legality, round 1 digest
Accessed 2026-10-15. Budget used: 18 tool calls. Class: P = primary (fetched this run from the site itself), S = secondary (search snippet or third-party summary). WebFetch summarises via a small model, so robots.txt text is "as reported by the fetch tool", not byte-verified.

## (a) Claims
| # | Claim | Source URL | Publisher | pub_date | Confidence | Class |
|---|---|---|---|---|---|---|
| 1 | vbpl.vn robots.txt: `User-Agent: *`, `Allow: /`, `Disallow: /api/`, `Disallow: /Pages/`, Sitemap https://vbpl.vn/sitemap.xml | https://vbpl.vn/robots.txt | Bộ Tư pháp | n/a (live) | medium-high | P |
| 2 | vbpl.vn home page renders client-side ("Đang tải dữ liệu..."); footer names Bộ Tư pháp as manager; no terms/copyright notice visible in the fetched HTML. | https://vbpl.vn | Bộ Tư pháp | n/a | medium | P |
| 3 | thuvienphapluat.vn robots.txt: `User-agent: *`, `Allow: /`, two sitemaps. robots.txt does not forbid crawling. | https://thuvienphapluat.vn/robots.txt | LuatVietnam/THƯ VIỆN PHÁP LUẬT | n/a | medium-high | P |
| 4 | dichvucong.gov.vn robots.txt: allows by default; disallows citizen profile, dossier submission, SSO/login and asset paths; sitemap https://dichvucong.gov.vn/sitemap.xml | https://dichvucong.gov.vn/robots.txt | VPCP (Cổng DVC quốc gia) | n/a | medium | P |
| 5 | chinhphu.vn robots.txt: `User-agent: *`, `Allow: /` only. | https://chinhphu.vn/robots.txt | Cổng TTĐT Chính phủ | n/a | medium-high | P |
| 6 | congbobanan.toaan.gov.vn robots.txt NOT retrievable: "unable to verify the first certificate" (TLS chain error). | https://congbobanan.toaan.gov.vn/robots.txt | TANDTC | n/a | high (about the failure) | P |
| 7 | data.gov.vn did not resolve from the fetch tool (ENOTFOUND); robots/license unverified. | https://data.gov.vn/robots.txt | n/a | n/a | high (about the failure) | P |
| 8 | Luật SHTT Điều 15 khoản 2: VBQPPL, văn bản hành chính, văn bản khác thuộc lĩnh vực tư pháp and official translations are not protected by copyright. | https://thuvienphapluat.vn/hoi-dap-phap-luat/doi-tuong-khong-thuoc-pham-vi-bao-ho-quyen-tac-gia-21491.html (search snippet) and WIPO/ English summary at https://www.wipo.int/wipolex/fr/legislation/details/14093 (search snippet) | THƯ VIỆN PHÁP LUẬT; WIPO Lex | unknown | medium-high (two independent snippets agree; statute text itself not fetched, thuvienphapluat returned 403) | S |
| 9 | The scope of "văn bản" in Điều 15.2 covers documents issued by state agencies, political and social organisations, armed forces units (per Nghị định hướng dẫn, cited in search snippet). | WIPO/Tilleke snippet: https://www.tilleke.com/wp-content/uploads/2011/05/VN_IP_Vietnam_Amends_IP_Law.pdf | Tilleke & Gibbins | 2011 | low-medium (decree number in snippet is garbled) | S |
| 10 | Nghị định 47/2020/NĐ-CP: dữ liệu mở = data published by competent state agencies for anyone to freely use, reuse, share; data.gov.vn is the national data portal for open data. Giấy phép dữ liệu mở is the provider's declaration of terms. | https://hoatieu.vn/phap-luat/nghi-dinh-47-2020-nd-cp-quan-ly-ket-noi-va-chia-se-du-lieu-so-cua-co-quan-nha-nuoc-197692 ; https://thuvienphapluat.vn/van-ban/EN/Cong-nghe-thong-tin/Decree-47-2020-ND-CP-management-connection-and-share-of-digital-data-of-regulatory-agencies/440168/tieng-anh.aspx | Hoatieu; THƯ VIỆN PHÁP LUẬT | 2020 | medium (secondary, search snippets) | S |
| 11 | data.gov.vn reported "hơn 10.605 tập dữ liệu" (date of figure unknown, likely stale). | https://tapchicongthuong.vn/du-lieu-mo-trong-chuyen-doi-chinh-phu-so-tai-viet-nam-78628.htm | Tạp chí Công Thương | unknown | low | S |
| 12 | Luật Tiếp cận thông tin 2016 (104/2016/QH13): Điều 3 principles; Điều 11 prohibits using information to oppose the State, insult honour, etc. Text found does not itself grant a bulk reuse/crawl licence; it governs request-based access and mandatory publication. | https://caselaw.vn/van-ban-phap-luat/115578-luat-tiep-can-thong-tin-so-104-2016-qh13-ngay-06-04-2016-cua-quoc-hoi ; https://hoatieu.vn/phap-luat/luat-tiep-can-thong-tin-so-104-2016-qh13-110787 | caselaw.vn; Hoatieu | 2016 | medium | S |
| 13 | CSDL quốc gia về TTHC was set up by QĐ 1699/QĐ-TTg of 20/10/2009 to publish all TTHC at four levels; csdl.dichvucong.gov.vn is accessed via account. Thông tư 19/2014/TT-BTP governs entry/exploitation of data. One snippet cites 786 TTHC (498 cut, 244 abolished), probably a specific reform batch, not the DB total. | https://caselaw.vn/van-ban-phap-luat/264577-thong-tu-19-2014-tt-btp-... ; https://vov.vn/chinh-tri/lien-thong-du-lieu-498-thu-tuc-hanh-chinh-duoc-cat-giam-244-thu-tuc-duoc-bai-bo-post1329714.vov | caselaw.vn; VOV | 2014/unknown | low-medium | S |
| 14 | Court judgments portal launched July 2017 under Nghị quyết 03/2017/NQ-HĐTP (16/3/2017); effective judgments must be published within 30 days (Điều 6); 116,781 judgments published as of 27/7/2018. | https://tapchitoaan.vn/cong-khai-ban-an-quyet-dinh-tren-cong-thong-tin-dien-tu-cua-toa-an-y-nghia-thuc-trang-va-giai-phap ; https://dulieuphapluat.vn/van-ban/.../nghi-quyet-032017nq-hdtp-... | Tạp chí Tòa án; dulieuphapluat.vn | 2018 | medium (count is old; current total likely much larger, unverified) | S |
| 15 | Drugbank.vn launched 12 Aug (year not captured in snippet) by Cục Quản lý Dược: >10,000 drugs in circulation, ~41,000 pharma facilities/pharmacists. Dược thư quốc gia VN, lần 3: 743 drug monographs + 25 general monographs. | https://www.sggp.org.vn/lan-dau-tien-viet-nam-co-ngan-hang-du-lieu-hon-10000-loai-thuoc-post527418.html ; https://luatvietnam.vn/tin-phap-luat/central-pharmacy-ra-mat-cong-cu-tra-cuu-duoc-thu-quoc-gia-2022-online-mien-phi-230-95149-article.html | SGGP; LuatVietnam | unknown | medium | S |
| 16 | thuvienphapluat.vn terms page (key=86) and Điều 15 article returned HTTP 403 to the fetch tool; no clause forbidding scraping was verified. Search surfaced only privacy/personal-data pages (key=92/93/96). | https://thuvienphapluat.vn/page/viewcontentleft.aspx?key=86 | THƯ VIỆN PHÁP LUẬT | n/a | high (about the failure) | P |
| 17 | luatvietnam.vn has "Quy ước sử dụng dịch vụ" and "Chính sách bảo vệ dữ liệu cá nhân" pages; scraping clauses not retrieved. | https://luatvietnam.vn/quy-uoc-su-dung/quy-uoc-su-dung-dich-vu-535-12126-article.html | LuatVietnam | unknown | low | S |

## (b) Per-source table
| Source | Content | Format | Structure quality | Consolidated? | Size estimate | Crawl verdict |
|---|---|---|---|---|---|---|
| vbpl.vn | National VBQPPL database (Bộ Tư pháp) | SPA/HTML with attached PDF/DOC originals; /api/ disallowed | unverified this round (prior knowledge: metadata + text) | Unverified this round | unverified | **Unclear leaning allowed**: robots allows `/` except `/api/`, `/Pages/` (claim 1); no ToS found. Reuse basis: Luật SHTT Điều 15.2 (claims 8-9). Two independent legal sources for the copyright point; nothing independent on crawling terms. |
| phapluat.gov.vn | not researched | - | - | - | - | not checked |
| csdl.dichvucong.gov.vn / dichvucong.gov.vn | TTHC records (fees, times, dossier, legal basis) | Account-gated DB; public portal pages with sitemap | unverified | n/a | unverified (tens of thousands of records at four levels is a belief, not evidenced) | **Unclear**: dichvucong.gov.vn robots allows public content, blocks profile/dossier/SSO (claim 4); csdl.* needs account (claim 13); no ToS found. |
| chinhphu.vn hỏi đáp | not fetched | HTML | - | - | - | robots `Allow: /` (claim 5); ToS not checked: **unclear leaning allowed** |
| bhxh.gov.vn, gdt.gov.vn | not researched | - | - | - | - | not checked |
| congbobanan.toaan.gov.vn / anle.toaan.gov.vn | Published judgments, effective ones within 30 days | HTML list + PDF/text | unverified | n/a | >=116,781 as of 2018 (stale) | **Unclear**: robots not retrievable (TLS error, claim 6). Publication mandated by NQ 03/2017 (claim 14), but personal-data redaction rules apply and judgments contain personal data; check Luật BVDLCN. anle: not researched. |
| data.gov.vn | National open-data portal | CSV/JSON/XLS downloads | unverified | n/a | ~10.6k datasets, stale (claim 11) | **Unclear**: host did not resolve (claim 7); open-data legal framework ND 47/2020 says reuse is free subject to per-dataset licence (claim 10). |
| vanban.chinhphu.vn | not researched | - | - | - | - | not checked |
| drugbank.vn / Dược thư | Drug DB >10k drugs; Dược thư 743+25 monographs | App/web DB; Dược thư published by QĐ BYT | unverified | n/a | small text corpus (Dược thư) | not checked (robots/ToS unfetched). Dược thư is a BYT-issued document; whether Điều 15.2 covers it is unverified. |
| thuvienphapluat.vn | Private; consolidated + English translations | HTML | high (prior belief) | Yes (prior belief, unverified here) | very large | **robots allows (claim 3); ToS forbidding scraping NOT verified** (403, claim 16). Treat as risky: robots permission does not override contractual ToS; lean forbidden by belief only. |
| luatvietnam.vn | Private | HTML | - | - | - | **Unverified**; ToS clause not found (claim 17). |

## (c) Source to domain mapping
- Văn bản pháp luật (general law RAG): vbpl.vn (primary), plus chinhphu/vanban portals.
- Thủ tục hành chính (procedures): dichvucong.gov.vn / csdl, structured fee/time fields (structure is belief, unverified).
- Án lệ / bản án: toaan portals.
- Dược / y tế: drugbank.vn, Dược thư.
- Open data: data.gov.vn.
- Hỏi đáp (BHXH, thuế, chinhphu): not checked this round.

## (d) Leads
1. Fetch real ToS/legal notices for vbpl.vn ("Quy chế", "Điều khoản"), dichvucong.gov.vn, toaan, drugbank.vn using a browser tool (chrome-devtools) since vbpl is an SPA and thuvienphapluat blocks the fetch tool.
2. Read Luật SHTT 2005 (sửa đổi 2009, 2019, 2022) Điều 15 on a primary host (vbpl.vn / quochoi.vn / WIPO Lex https://www.wipo.int/wipolex/fr/legislation/details/14093) for the exact wording and Nghị định 22/2018/NĐ-CP.
3. Nghị định 47/2020/NĐ-CP, Nghị định 13/2023 (personal data) and Luật BVDLCN 2025 for court-judgment reuse.
4. vbpl.vn sitemap.xml to size the corpus and check consolidated (hợp nhất) coverage; Luật Ban hành VBQPPL on văn bản hợp nhất (Pháp lệnh 01/2014/UBTVQH13 style).
5. data.gov.vn from a different network or via the browser; look for dataset licence field.
6. Check Thông tư 19/2014/TT-BTP for whether TTHC data is publicly exploitable.

## (e) Not found
- Terms of use / robots for: phapluat.gov.vn, vanban.chinhphu.vn, bhxh.gov.vn, gdt.gov.vn, anle.toaan.gov.vn, drugbank.vn, congbobanan (robots).
- Any explicit anti-scraping clause for thuvienphapluat.vn or luatvietnam.vn (pages 403 or not surfaced).
- Sizes in MB or record counts for any source (only stale counts).
- Whether vbpl.vn offers consolidated versions and API/bulk download.
- Actual statute text of Điều 15 from a primary host.
- Any data.gov.vn licence text.
