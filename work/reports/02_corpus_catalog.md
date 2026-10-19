# 02 — PDF corpus catalog (core / guidance / distractor)

Dates: 2026-10-09/10. Workspace: `/home/claude/legal-rag-dataset`. Machine-readable version: `corpus/manifest.draft.csv` (46 rows; `python tools/manifest.py validate corpus/manifest.draft.csv` → 0 errors).

Legend:
- **[V]** read on an official page (vanban.chinhphu.vn / congbao.chinhphu.vn / datafiles.chinhphu.vn) via WebFetch, which returns a summary, not the raw bytes.
- **[U]** read on an unofficial site (thuvienphapluat, luatvietnam, hoatieu, caselaw, hethongphapluat, press).
- **[I]** inferred or from prior knowledge.

No PDF was downloaded (see §4), so the `pages`, `has_text_layer` and `n_table_pages` columns are empty.

## 1. Summary

| role | docs | est. pages | table-bearing (verified / likely) |
|---|---|---|---|
| core | 12 | ~1,180 | 0 |
| guidance | 18 | ~750 | 6 verified + 2 likely |
| distractor | 16 | ~990 | 2 verified + 1 likely |
| **total** | **46** | **~2,900** | **8 verified + 3 likely = 11** |

**Table-bearing documents.**
- Verified [U/V]: 135/2020 (retirement-age tables), 293/2025 (minimum wage by region), 11/2020/TT-BLĐTBXH (hazardous-job list), 09/2020/TT-BLĐTBXH (weight-limit table, report forms), 75/2022/TT-BTC (residence fee schedule), 57/2022 (drug lists), plus the distractors 74/2024 (old minimum wage) and 81/2021 (old tuition framework).
- Likely but structure not seen: 238/2025 (tuition), 326/2016/UBTVQH14 (court-fee list), 28/2026 (new drug lists).
- Guidance alone: 6 verified + 2 likely = 8, which meets the 6–8 target.

### Key facts the thesis must handle (verified)

1. **Three core laws are no longer in force as of 2026-10-10:**
   - 24/2018/QH14 Luật An ninh mạng was replaced by 116/2025/QH15 from 2026-07-01.
   - 58/2010/QH12 Luật Viên chức was replaced by 129/2025/QH15 from 2026-07-01, per Art. 43(2) [V xaydungchinhsach.chinhphu.vn].
   - 73/2021/QH14 Luật PCMT was replaced by 120/2025/QH15 [U]. The effective date conflicts: Công báo shows "07/01/2026" and thuvienphapluat says "01/07/2026".

   The ALQAC labels still refer to the old texts, so keep the original versions and state the version date in the thesis.
2. **Most other core laws were amended in 2024–2026:**
   - BLLĐ: 3 laws, 2025 [U].
   - Luật Giáo dục: 123/2025/QH15 [V, from VBHN 72].
   - Cư trú: 59/2024/QH15 and 118/2025/QH15 [U].
   - HNGĐ: 81/2025/QH15 [U].
   - BLHS base text: 59/2024/QH15 and 86/2025/QH15 [U].
   - Trọng tài TM: a 2025 VBHN exists, but the amending law is unknown.
   - BLDS: one unofficial claim of 142/2025/QH15 [U, unconfirmed].

   For every core law, use the original issued text named by the law_id. Newer consolidations are distractors.
3. **"01/VBHN-VPQH" is ambiguous.** The same number was issued again on 2025-02-21 for **Luật Cư trú** (Công báo id 44375). The ALQAC one is the **2017-07-10 BLHS consolidation** (Công báo id 24866, signed by Nguyễn Hạnh Phúc), which consolidates 100/2015/QH13 and 12/2017/QH14 [V+U].
4. **Several guidance decrees from the brief's candidate list have been superseded:**
   - 62/2021 → 154/2024 (Cư trú).
   - 57/2022 + 90/2024 → 28/2026 (drug lists).
   - 81/2021 + 97/2023 → 238/2025 (tuition).
   - 38/2022 → 74/2024 → 293/2025 (minimum wage).
   - 12/2022 → 283/2026 (labour sanctions, from 2026-09-10).
   - 115/2020 → reportedly 259/2026 [U, unverified].

   The catalog turns these old/new pairs into **table distractors**: same table shape, different numbers.
5. **Name and date corrections versus `alqac_laws.json`:**
   - All 12 names were confirmed.
   - **58/2010/QH12** has conflicting dates: Công báo says issued 15/11/2010, vanban.chinhphu.vn says 29/11/2010 (both [V]). It took effect 2012-01-01.
   - The Công báo page labels 45/2019/QH14 as "Nghị quyết", which is a metadata error.

### Changes from the brief (and why)

- **Not used as given:** 81/2006/QH11 (Cư trú 2006), 38/2005/QH11 (Giáo dục 2005) and 33/2005/QH11 (BLDS 2005). The official site has them only as .rtf/.doc, with no PDF. The Cư trú and Giáo dục slots use their official Công báo **consolidated** texts instead (03/VBHN-VPQH 2013 and 07/VBHN-VPQH 2015). BLDS 2005 is listed under optional extras.
- **Moved to optional to stay near 3,000 pages:** 135/VBHN-VPQH (BLHS 2025 consolidation, ~320 pp) and 92/2015/QH13 (BLTTDS, ~330 pp). Both are good distractors if you have the page budget.
- **Kept, but not table-bearing:** 12/2022/NĐ-CP. Its penalty amounts are written in prose, and the decree was replaced on 2026-09-10.
- **Added:** 135/2020 (retirement-age tables), 293/2025 (minimum wage), 11/2020 and 09/2020/TT-BLĐTBXH (job lists), 75/2022/TT-BTC (residence fees) and 326/2016/UBTVQH14 (court fees). These are daily-life topics that come with real tables.

## 2. Catalog by role

"est. pp" is an estimate (method in §3). "official_page" means the URL is a Công báo or vanban page from which you click the PDF. "pdf_direct" means the URL is the file itself.

### Core

| law_id | title | issued → effective | source (kind) | scan risk | tables | amended / status | est. pp |
|---|---|---|---|---|---|---|---|
| 91/2015/QH13 | Bộ luật Dân sự | 2015-11-24 → 2017-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-91-2015-qh13-18397.htm) | low | none (prose) | UNVERIFIED: luatvietnam.vn (unofficial) says amended by 142/2025/QH15; no official confirmation found | 310 |
| 01/VBHN-VPQH | Bộ luật Hình sự (văn bản hợp nhất 01/VBHN-VPQH ngày 10/7/2017: BLHS 100/2015/QH13 + Luật 12/2017/QH14) | 2017-07-10 → 2018-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-01-vbhn-vpqh-24866.htm) | low | none (prose) | Base law later amended by 59/2024/QH15 and 86/2025/QH15 (eff. 2025-07-01, hoatieu.vn [unofficial]); newer consolidation 135/VBHN-VPQH (2025-09-05, Công báo) - NOT the label version | 300 |
| 45/2019/QH14 | Bộ luật Lao động | 2019-11-20 → 2021-01-01 | [official_page](https://congbao.chinhphu.vn/tai-ve-van-ban-so-45-2019-qh14-30232-29070?format=pdf) | low | none (prose) | 71/2025/QH15 (eff 2026-01-01); 113/2025/QH15 Luật Dân số (eff 2026-07-01); 124/2025/QH15 Luật GDNN (eff 2026-01-01); consolidated 18/VBHN-VPQH 2026-02-12 [source: thuvienphapluat/legalzone - unofficial] | 145 |
| 24/2018/QH14 | Luật An ninh mạng | 2018-06-12 → 2019-01-01 | [pdf_direct](https://datafiles.chinhphu.vn/cpp/files/vbpq/2022/07/24-2018-qh14..pdf) | low | none (prose) | REPLACED by Luật An ninh mạng 116/2025/QH15 from 2026-07-01 (Art. 44, text via hethongphapluat.com [unofficial]; dates via Công báo) | 30 |
| 54/2010/QH12 | Luật Trọng tài thương mại | 2010-06-17 → 2011-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-54-2010-qh12-2994.htm) | low | none (prose) | Consolidated text 60/VBHN-VPQH (2025-08-15) exists on vanban.chinhphu.vn => some amendment(s) exist; amending laws NOT identified (PDF has no text layer) | 55 |
| 68/2020/QH14 | Luật Cư trú | 2020-11-13 → 2021-07-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-68-2020-qh14-32684.htm) | low | none (prose) | 59/2024/QH15 Luật Tư pháp người chưa thành niên (eff 2026-01-01; per 01/VBHN-VPQH 2025); 118/2025/QH15 (amends 10 security laws incl. Cư trú, eff 2026-07-01, per lsvn.vn [unofficial]); latest consolidation 06/VBHN-VPQH 2026-02-05 | 25 |
| 52/2014/QH13 | Luật Hôn nhân và gia đình | 2014-06-19 → 2015-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-52-2014-qh13-6127.htm) | low | none (prose) | 81/2025/QH15 (amends Luật Tổ chức TAND; eff 2025-07-01) per 121/VBHN-VPQH 2025-08-27 [read via thuvienphapluat, unofficial] | 85 |
| 73/2021/QH14 | Luật Phòng, chống ma túy | 2021-03-30 → 2022-01-01 | [pdf_direct](https://datafiles.chinhphu.vn/cpp/files/vbpq/2022/01/73luat.pdf) | low | none (prose) | 81/2025/QH15 (eff 2025-07-01; 117/VBHN-VPQH 2025-08-27, per baolamdong.vn); REPLACED by Luật PCMT 120/2025/QH15 (Công báo lists effective '07/01/2026', other sources 01/07/2026 - conflict) | 31 |
| 05/2022/QH15 | Luật Điện ảnh | 2022-06-15 → 2023-01-01 | [pdf_direct](https://datafiles.chinhphu.vn/cpp/files/vbpq/2022/07/05-2022-qh15..pdf) | low | none (prose) | none found (searched; unverified) | 31 |
| 43/2019/QH14 | Luật Giáo dục | 2019-06-14 → 2020-07-01 | [official_page](https://congbao.chinhphu.vn/tai-ve-van-ban-so-43-2019-qh14-29267-27317?format=pdf) | low | none (prose) | 123/2025/QH15 (eff 2026-01-01) per consolidated 72/VBHN-VPQH (datafiles 2026/3/72-vbhn-vpqh.pdf, read) | 75 |
| 09/2017/QH14 | Luật Du lịch | 2017-06-19 → 2018-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-09-2017-qh14-24241/18448.htm) | low | none (prose) | none found (unverified; an amendment bill was under discussion per press) | 50 |
| 58/2010/QH12 | Luật Viên chức | 2010-11-15 → 2012-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-58-2010-qh12-52.htm) | low | none (prose) | 52/2019/QH14; REPLACED by Luật Viên chức 129/2025/QH15 from 2026-07-01 (Art. 43(2), xaydungchinhsach.chinhphu.vn) | 40 |

### Guidance

| law_id | title | issued → effective | source (kind) | scan risk | tables | amended / status | est. pp |
|---|---|---|---|---|---|---|---|
| 145/2020/NĐ-CP | Nghị định quy định chi tiết và hướng dẫn BLLĐ về điều kiện lao động và quan hệ lao động | 2020-12-14 → 2021-02-01 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-145-2020-nd-cp-32732.htm) | low | Phụ lục I, III = forms (Mẫu 01/PLI..07/PLIII); Phụ lục II = list of 20 jobs allowed for labour leasing (format unverified) | replacement decree in draft (datafiles duthaovbpl 2026/Thang7) - not issued as of check | 80 |
| 135/2020/NĐ-CP | Nghị định quy định về tuổi nghỉ hưu | 2020-11-18 → 2021-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-135-2020-nd-cp-32525.htm) | low | TABLE: PL I & II = retirement age by birth month/year, male/female blocks (tháng/năm sinh, tuổi nghỉ hưu, thời điểm hưởng lương hưu), ~11 pages; PL III = list of 24 hầm lò jobs | none found | 17 |
| 293/2025/NĐ-CP | Nghị định quy định mức lương tối thiểu đối với người lao động làm việc theo hợp đồng lao động | 2025-11-10 → 2026-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-293-2025-nd-cp-46568.htm) | low | TABLE (Art.3): 4 vùng × monthly/hourly minimum wage (5.310.000/25.500 ... 3.700.000/17.800); appendix = long list of localities per vùng (prose list, not a table) | none (current); replaces 74/2024/NĐ-CP | 40 |
| 11/2020/TT-BLĐTBXH | Thông tư ban hành Danh mục nghề, công việc nặng nhọc, độc hại, nguy hiểm và đặc biệt nặng nhọc, độc hại, nguy hiểm | 2020-11-12 → 2021-03-01 | [official_page](https://congbao.chinhphu.vn/van-ban/thong-tu-so-11-2020-tt-bldtbxh-33183.htm) | low | TABLE: TT \| Tên nghề hoặc công việc \| Đặc điểm điều kiện lao động; grouped by sector and điều kiện lao động loại VI/V/IV; hundreds of rows (sector I ~108, II ~133 seen) | 19/2023/TT-BLĐTBXH (bổ sung danh mục, eff 2024-02-15) | 150 |
| 09/2020/TT-BLĐTBXH | Thông tư quy định chi tiết BLLĐ về lao động chưa thành niên | 2020-11-12 → 2021-03-15 | [official_page](https://congbao.chinhphu.vn/van-ban/thong-tu-so-09-2020-tt-bldtbxh-33378.htm) | low | PL I forms (Mẫu 05 report & 06 register are tables); PL II-V numbered lists of jobs/workplaces; PL III item 68 = weight-limit TABLE by age × gender | none found | 30 |
| 12/2022/NĐ-CP | Nghị định quy định xử phạt vi phạm hành chính trong lĩnh vực lao động, bảo hiểm xã hội, người lao động Việt Nam đi làm việc ở nước ngoài theo hợp đồng | 2022-01-17 → 2022-01-17 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-12-2022-nd-cp-36716.htm) | low | penalty levels in prose (no appendix confirmed) - not counted as table-bearing | REPLACED by 283/2026/NĐ-CP from 2026-09-10 (xaydungchinhsach.chinhphu.vn) | 50 |
| 154/2024/NĐ-CP | Nghị định quy định chi tiết một số điều và biện pháp thi hành Luật Cư trú | 2024-11-26 → 2025-01-10 | [official_page](https://congbao.chinhphu.vn/tai-ve-van-ban-so-154-2024-nd-cp-43275-52924?format=pdf) | low | unknown (no appendix mentioned on Công báo page) | none found; replaces 62/2021/NĐ-CP (luatvietnam.vn) | 20 |
| 75/2022/TT-BTC | Thông tư quy định mức thu, chế độ thu, nộp và quản lý lệ phí đăng ký cư trú | 2022-12-22 → 2023-02-05 | [pdf_direct](https://datafiles.chinhphu.vn/cpp/files/vbpq/2023/01/75-btc.pdf) | high | TABLE: Biểu mức thu (STT \| Nội dung \| Đơn vị tính \| Mức thu: nộp trực tiếp / trực tuyến), 4 rows: thường trú 20.000/10.000; tạm trú 15.000/7.000; theo danh sách 10.000/5.000; tách hộ 10.000/5.000 | status after Thông tư 117/2026/TT-BTC (miễn, giảm phí) not checked | 5 |
| 53/2022/NĐ-CP | Nghị định quy định chi tiết một số điều của Luật An ninh mạng | 2022-08-15 → 2022-10-01 | [pdf_direct](https://datafiles.chinhphu.vn/cpp/files/vbpq/2022/08/53-cp.signed.pdf) | high | Phụ lục = 7 forms (Mẫu 01-07), no data tables found | base law replaced 2026-07-01; draft new decree reported (thuvienphapluat) | 40 |
| 105/2021/NĐ-CP | Nghị định quy định chi tiết và hướng dẫn thi hành một số điều của Luật Phòng, chống ma túy | 2021-12-04 → 2022-01-01 | [pdf_direct](https://datafiles.chinhphu.vn/cpp/files/vbpq/2021/12/105.signed_02.pdf) | high | unknown (not visible on official page) | unverified | 40 |
| 57/2022/NĐ-CP | Nghị định quy định các danh mục chất ma túy và tiền chất | 2022-08-25 → 2022-08-25 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-57-2022-nd-cp-37734.htm) | low | TABLE-HEAVY: Danh mục I (IA 16, IB 27, IC 1, ID 3 rows), II (IIA 87, IIB 15 rows), III, IV (IVA/IVB precursors); columns STT \| Tên chất \| Tên khoa học \| Mã CAS | 90/2024/NĐ-CP (amends lists, eff 2024-07-17); REPLACED by 28/2026/NĐ-CP from 2026-01-19 | 50 |
| 168/2017/NĐ-CP | Nghị định quy định chi tiết một số điều của Luật Du lịch | 2017-12-31 → 2018-01-01 | [official_page](https://congbao.chinhphu.vn/noi-dung-van-ban-so-168-2017-nd-cp-26028?cbid=21615) | low | unknown (appendices not shown); Art.14 ký quỹ levels (prose) | 94/2021/NĐ-CP (amends Art.14 ký quỹ lữ hành) | 25 |
| 131/2022/NĐ-CP | Nghị định quy định chi tiết một số điều của Luật Điện ảnh | 2022-12-31 → 2023-01-01 | [pdf_direct](https://datafiles.chinhphu.vn/cpp/files/vbpq/2023/01/131-nd.signed.pdf) | high | unknown | unverified | 30 |
| 238/2025/NĐ-CP | Nghị định quy định về chính sách học phí, miễn, giảm, hỗ trợ học phí, hỗ trợ chi phí học tập và giá dịch vụ trong lĩnh vực giáo dục, đào tạo | 2025-09-03 → 2025-09-03 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-238-2025-nd-cp-46152/58861.htm) | low | LIKELY TABLE: tuition frameworks (khung học phí) carried over from 81/2021 & 97/2023 (press report) - table layout NOT verified | none (current); replaces 81/2021/NĐ-CP and 97/2023/NĐ-CP (baolaocai.vn) | 40 |
| 115/2020/NĐ-CP | Nghị định quy định về tuyển dụng, sử dụng và quản lý viên chức | 2020-09-25 → 2020-09-29 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-115-2020-nd-cp-32142.htm) | low | unknown | 85/2023/NĐ-CP; reportedly replaced by 259/2026/NĐ-CP (not verified) | 60 |
| 63/2011/NĐ-CP | Nghị định quy định chi tiết và hướng dẫn thi hành một số điều của Luật Trọng tài thương mại | 2011-07-28 → 2011-09-20 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-63-2011-nd-cp-4518.htm) | low | unknown (likely none) | amended (consolidated text 1073/VBHN-BTP exists; amending decree not identified) | 15 |
| 126/2014/NĐ-CP | Nghị định quy định chi tiết một số điều và biện pháp thi hành Luật Hôn nhân và gia đình | 2014-12-31 → 2015-02-15 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-126-2014-nd-cp-4232.htm) | low | unknown | unverified | 20 |
| 326/2016/UBTVQH14 | Nghị quyết quy định về mức thu, miễn, giảm, thu, nộp, quản lý và sử dụng án phí và lệ phí Tòa án | 2016-12-30 → 2017-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-quyet-so-326-2016-ubtvqh14-22191.htm) | low | LIKELY TABLE: 'Danh mục án phí, lệ phí Tòa án' appendix with section A (án phí) referenced by Art.6 - columns/rows NOT verified | none found | 40 |

### Distractor

| law_id | title | issued → effective | source (kind) | scan risk | tables | amended / status | est. pp |
|---|---|---|---|---|---|---|---|
| 10/2012/QH13 | Bộ luật Lao động 2012 | 2012-06-18 → 2013-05-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-10-2012-qh13-2771/11278.htm) | low | none | superseded by 45/2019/QH14 from 2021-01-01 | 150 |
| 03/VBHN-VPQH | Luật Cư trú (văn bản hợp nhất 2013 của Luật 81/2006/QH11 và Luật sửa đổi 2013) | 2013-07-11 → — | [official_page](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-03-vbhn-vpqh-6961/3668.htm) | low | none | superseded by 68/2020/QH14 from 2021-07-01 | 30 |
| 07/VBHN-VPQH | Luật Giáo dục (văn bản hợp nhất 2015 của Luật 38/2005/QH11 và các luật sửa đổi) | 2015-12-31 → — | [official_page](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-07-vbhn-vpqh-18895.htm) | low | none | superseded by 43/2019/QH14 from 2020-07-01 | 70 |
| 44/2005/QH11 | Luật Du lịch 2005 | 2005-06-14 → 2006-01-01 | [official_page](https://vanban.chinhphu.vn/?pageid=27160&docid=32495) | unknown | none | superseded by 09/2017/QH14 from 2018-01-01 | 55 |
| 100/2015/QH13 | Bộ luật Hình sự 2015 (văn bản gốc, trước sửa đổi 2017) | 2015-11-27 → 2016-07-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-100-2015-qh13-18442/28631.htm) | unknown | none | 12/2017/QH14 (consolidated in 01/VBHN-VPQH); later 59/2024/QH15, 86/2025/QH15 | 300 |
| 116/2025/QH15 | Luật An ninh mạng 2025 | 2025-12-10 → 2026-07-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-116-2025-qh15-468678.htm) | low | none | n/a | 35 |
| 120/2025/QH15 | Luật Phòng, chống ma túy 2025 | 2025-12-10 → 2026-07-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-120-2025-qh15-468574.htm) | low | none | n/a | 40 |
| 129/2025/QH15 | Luật Viên chức 2025 | 2025-12-10 → 2026-07-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-129-2025-qh15-468689/61766.htm) | low | none | n/a | 35 |
| 26/VBHN-VPQH | Luật Điện ảnh (văn bản hợp nhất 2013, Luật 62/2006/QH11 sửa đổi 2009) | 2013-12-18 → — | [official_page](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-26-vbhn-vpqh-1307/423.htm) | low | none | superseded by 05/2022/QH15 from 2023-01-01 | 35 |
| 60/2014/QH13 | Luật Hộ tịch | 2014-11-20 → 2016-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-60-2014-qh13-5264.htm) | low | none | not checked | 45 |
| 52/2010/QH12 | Luật Nuôi con nuôi | 2010-06-17 → 2011-01-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-52-2010-qh12-2961.htm) | low | none | not checked | 30 |
| 02/2011/QH13 | Luật Khiếu nại | 2011-11-11 → 2012-07-01 | [official_page](https://congbao.chinhphu.vn/van-ban/luat-so-02-2011-qh13-1007.htm) | low | none | 42/2013/QH13, 81/2025/QH15, 84/2025/QH15, 136/2025/QH15 (per 28/VBHN-VPQH 2026, read) | 40 |
| 74/2024/NĐ-CP | Nghị định quy định mức lương tối thiểu (2024) | 2024-06-30 → 2024-07-01 | [pdf_direct](https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/7/74-cp.signed.pdf) | high | TABLE: same 4-vùng table with older values (4.960.000/23.800 ... 3.450.000/16.600) + locality list | REPLACED by 293/2025/NĐ-CP from 2026-01-01; it replaced 38/2022/NĐ-CP | 20 |
| 28/2026/NĐ-CP | Nghị định quy định các danh mục chất ma túy và tiền chất (2026) | 2026-01-19 → 2026-01-19 | [pdf_direct](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/01/28-cp.signed.pdf) | high | TABLE-HEAVY: 4 danh mục (same format as 57/2022, updated substances) - structure not verified | n/a (replaces 57/2022 and 90/2024) | 50 |
| 62/2021/NĐ-CP | Nghị định quy định chi tiết một số điều Luật Cư trú (2021) | 2021-06-29 → 2021-07-01 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-62-2021-nd-cp-33956.htm) | low | unknown | REPLACED by 154/2024/NĐ-CP from 2025-01-10 | 15 |
| 81/2021/NĐ-CP | Nghị định quy định về cơ chế thu, quản lý học phí ... (2021) | 2021-08-27 → 2021-10-15 | [official_page](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-81-2021-nd-cp-34258.htm) | low | TABLE (Art.9(2)): khung học phí 2022-2023 rows Thành thị/Nông thôn/Vùng DTTS-miền núi × cols Mầm non/Tiểu học/THCS/THPT (đồng/tháng ranges) | 97/2023/NĐ-CP; REPLACED by 238/2025/NĐ-CP from 2025-09-03 | 40 |

### Why each distractor is useful

| law_id | distractor type | why it confuses a retriever but cannot answer core questions |
|---|---|---|
| 10/2012/QH13 | superseded version | Same topics as BLLĐ 2019 (contracts, working hours, retirement age) with different article numbers and limits |
| 03/VBHN-VPQH (2013) | superseded version | Old Cư trú law (sổ hộ khẩu era); the 2020 law abolished the household book |
| 07/VBHN-VPQH (2015) | superseded version | Giáo dục 2005 as amended; same chapter layout as 2019 |
| 44/2005/QH11 | superseded version | Du lịch 2005 rules for guides and tour operators |
| 26/VBHN-VPQH (2013) | superseded version | Old Điện ảnh law; different film classification and distribution rules |
| 100/2015/QH13 | pre-amendment original | Same numbering as 01/VBHN-VPQH, but the pre-2017 wording. This is the hardest distractor for criminal questions |
| 116/2025, 120/2025, 129/2025/QH15 | successor laws | Newer laws on the same topics; answers differ from the label version |
| 60/2014/QH13, 52/2010/QH12, 02/2011/QH13 | same domain (ALQAC-2026 corpus) | Vocabulary of family law and complaints overlaps with BLDS, HNGĐ and Viên chức |
| 74/2024, 28/2026, 81/2021, 62/2021/NĐ-CP | old/new guidance pairs | Same table schema with different values. Tests whether the system grounds answers in the correct version |

### Optional extras (not in the manifest; add one if a gap appears)

| law_id | why | URL | est. pp |
|---|---|---|---|
| 135/VBHN-VPQH (2025-09-05) | BLHS consolidation after 2024–2025 amendments | https://congbao.chinhphu.vn/tai-ve-van-ban-so-135-vbhn-vpqh-46165-58885?format=pdf (4 Công báo PDFs) | ~320 |
| 92/2015/QH13 | BLTTDS; in the ALQAC-2026 corpus | https://congbao.chinhphu.vn/van-ban/luat-so-92-2015-qh13-18411.htm | ~330 |
| 33/2005/QH11 | BLDS 2005 | https://vanban.chinhphu.vn/?pageid=27160&docid=14754 (RTF only) | ~330 |
| 283/2026/NĐ-CP | New labour sanctions decree, in force from 2026-09-10, issued 2026-07-15 | https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-283-2026-nd-cp-470103.htm | ~50 |
| 154/2024 → also Thông tư 116/2026/TT-BCA | New Cư trú circular | https://congbao.chinhphu.vn/van-ban/thong-tu-so-116-2026-tt-bca-470078/67091.htm | ? |

## 3. Page estimate (how estimated)

- **Measured from Công báo page headers (WebFetch)**, giving lower bounds because the extraction was truncated:
  - 24/2018/QH14: gazette pp. 42–69, at least 28 pages.
  - 73/2021/QH14: pp. 4–33, at least 30 pages.
  - 05/2022/QH15: pp. 69–98, at least 30 pages.
  - 135/2020/NĐ-CP: about 17 pages (third-party copy of the Công báo).

  These give about **0.55–0.6 Công báo pages per article** for laws.
- **Other laws:** article count × 0.55. Article counts come from the ALQAC-2026 corpus [V] for BLDS (689), HNGĐ (133), BLTTDS, Hộ tịch, Nuôi con nuôi and Khiếu nại. For the rest they come from prior knowledge [I].
- **Decrees and circulars:** rough guesses (15–80 pages), plus appendix size where it is known.
- **Total: ~2,900 pages (±30%).** The largest uncertainties are 11/2020/TT-BLĐTBXH (guessed at 150 pp) and the two codes (BLDS and BLHS, ~300 pp each).

## 4. Access test results

- **Shell (curl through the agent proxy): BLOCKED.** `CONNECT tunnel failed, response 403` for vbpl.vn, congbao.chinhphu.vn, datafiles.chinhphu.vn, chinhphu.vn, vanban.chinhphu.vn, quochoi.vn, g7.cdnchinhphu.vn, thuvienphapluat.vn and luatvietnam.vn, including the direct PDF `https://datafiles.chinhphu.vn/cpp/files/vbpq/2019/12/45.signed.pdf`. No file was saved; `raw/pdf_probe/` was left empty and removed. `check_pdf.py` was therefore **not run**.
- **WebFetch** (a model summarizes the fetched content, so these results are indicative only):
  - **Works:** vanban.chinhphu.vn, congbao.chinhphu.vn (metadata and download links) and datafiles.chinhphu.vn PDFs.
  - **Fails:** vbpl.vn (fetch error), g7.cdnchinhphu.vn ("robots disallowed"), and vbpl.moj.gov.vn (robots).
- **Text-layer evidence from WebFetch on datafiles PDFs:**
  - Every `*.signed.pdf` / `*_.pdf` tested came back as "empty or no machine-readable text", which suggests a **scan or image-only file**. Tested: 45, 91 (both files), 68, 43, 09, 52, 38/2022, 57/2022, 75/2022 (`75-btc.pdf`), 60-vbhn and 06-vbhn.
  - Công báo reprints on datafiles (`24-2018-qh14..pdf`, `73luat.pdf`, `05-2022-qh15..pdf`, `72-vbhn-vpqh.pdf`) and a congbaocdn issue PDF **have text**.
  - **Rule of thumb:** prefer the **Công báo PDF** (file names like `2020_1179 + 1180_68-2020-QH14.pdf`) over vanban's `*.signed.pdf`. Rows with `scan_risk=high` have only a signed PDF located.
  - Exception: 100/2015 and 92/2015 Công báo files are named `In_CB … .signed.signed.pdf`, so their text layer is unknown.

## 5. How to download (checklist for the student)

1. Use a normal browser. The CDN serves the downloads, and it blocks robots.
2. For each `official_page` row on **congbao.chinhphu.vn/van-ban/…**:
   - Click the **PDF** icon next to each Công báo issue.
   - Some documents span 2–4 issues: 91/2015 has 2, 01/VBHN-VPQH has 4, 145/2020 has 2, 11/2020 has 2, and 100/2015 has 4. Download all parts and merge them in issue order, e.g. `qpdf --empty --pages a.pdf b.pdf -- out.pdf`.
   - A Công báo issue PDF may also contain *other* documents. Crop to the document's pages and record the page range in `notes`.
3. For `congbao.chinhphu.vn/tai-ve-van-ban-so-…?format=pdf` URLs, open the link in a browser; it serves or links the PDF.
4. For `pdf_direct` (datafiles) rows, the link is the file. If it is a `*.signed.pdf`, expect a scan: run `check_pdf.py`, and if it is scanned, look for the same number on congbao.chinhphu.vn (search box), or OCR it.
5. **vbpl.vn** is the fallback. On a document page, open the **"Văn bản gốc"** tab and download the PDF attachment (often a scan). vbpl.vn could not be reached from here, so no vbpl URL was verified.
6. Save each file as the name in the `file` column into `raw/pdfs/`. Then run:
   - `python tools/check_pdf.py raw/pdfs --out reports/pdf_check.csv --pages-out reports/pdf_pages.csv`
   - `python tools/manifest.py init raw/pdfs --out data/manifest.csv`

   Merge the manual columns from `corpus/manifest.draft.csv` into the new manifest, fill `downloaded_at`, then run `python tools/manifest.py validate data/manifest.csv --pdf-dir raw/pdfs`.
7. Spot-check heading detection on the two codes: `python tools/article_pages.py <pdf> --dump`. Công báo running headers repeat on every page and should be stripped by the header filter.

## 6. Gaps and uncertainties

- **Nothing was measured.** Pages, text layer and table pages are estimates until the student downloads and runs `check_pdf`.
- **Table structure not verified** for 238/2025 (tuition), 326/2016 (court fees), 28/2026, 145/2020 Phụ lục II, 168/2017, 131/2022, 105/2021, 115/2020, 126/2014 and 63/2011. Their appendices were not visible on the official pages.
- **Amendments not confirmed officially:** BLDS (142/2025/QH15, single unofficial source), Trọng tài TM (the 60/VBHN-VPQH PDF has no text layer), Du lịch and Điện ảnh (none found), and Luật Cư trú 118/2025/QH15 (press only).
- **Date conflicts:** 58/2010/QH12 issued 15/11 vs 29/11/2010; 120/2025/QH15 effective 07/01 vs 01/07/2026; and the 81/2021 Công báo page shows the impossible effective date 02/10/2015 (2021-10-15 was used, from vanban).
- **Missing official PDFs:** 44/2005/QH11 (HTML only) and 33/2005/QH11 (RTF only). Công báo pages for 53/2022, 105/2021, 131/2022, 74/2024, 28/2026 and 75/2022 were not found, leaving only signed or scanned PDFs.
- **01/VBHN-VPQH effective date:** the consolidated text has none of its own. The manifest uses 2018-01-01, the in-force date of 100/2015 + 12/2017 [I].
- **No consolidated-text distractors are included for Lao động, Giáo dục 2019 or HNGĐ** (e.g. 18/VBHN-VPQH 2026, 72/VBHN-VPQH 2026, 121/VBHN-VPQH 2025). They are available if harder version distractors are wanted.
- **vbpl.vn could not be fetched**, so "văn bản gốc" availability there is unknown.
