---
title: 'domain research: RAG domain selection for Vietnamese official sources'
type: 'domain'
topic: 'Which domain to build a Vietnamese RAG on: official crawlable sources + clean eval dataset'
decision: 'Choose the document domain for a solo Vietnamese RAG thesis (trust labels, per-claim grounding) that solves a real problem, is legally crawlable and has a clean QA dataset'
source: 'run'
status: complete
preset: 'standard (subagents pinned 4)'
validation: 'normal'
created: '2026-10-15'
updated: '2026-10-15'
claims_verified: 15
claims_unverified: 11
---

# Domain research: choosing a domain for a Vietnamese RAG system

**Decision this research serves:** choose the document domain for a solo Vietnamese RAG thesis that solves a real problem, has legally crawlable official sources and a clean QA dataset for continuous evaluation.

## Executive summary

> **Scope note.** Part A compared sub-fields *within* law, because the parent framed the candidate list that way. The user then asked for **non-legal** domains, so Part B answers that question. Part A is kept as the legal baseline (best legal score **64–66**).

**Answer to the real question: outside law, the strongest domain is healthcare information.** It is scoped to drug information and the Ministry of Health (Bộ Y tế) diagnosis and treatment guidelines, and scores **~80** against the legal baseline of 64. The next two are **university academic regulations and student handbooks (~59)** and **listed-company financial disclosures (~59)**.

**Why healthcare leads:**
1. **Very high stakes and no grounded competitor.** The only Vietnamese LLM health assistant we found shows no citations [16]. A wrong drug answer causes real harm, so honest refusal and per-claim checking matter most here.
2. **It is the only non-legal domain with usable evaluation data.** ViMedAQA has 44.3k questions with context passages and source URLs [22]. ViHERMES covers health regulations under CC BY 4.0 [12].
3. **Official sources lean crawlable.** moh.gov.vn allows crawling [19]. The guidelines are issued as Quyết định, but whether their technical annex is free of copyright is unresolved [21].

**Biggest caveats:**
- **ViMedAQA's passages do not come from the official corpus.** They come from pharmacist-written articles, not Bộ Y tế documents, and its license is unstated [22]. Gold answers will not always be supported by an official-only corpus.
- **Medical advice carries ethical and regulatory risk.** The scope must be "drug and guideline information", never diagnosis.
- **Continuity drops.** The legal chunker and the ALQAC data do not transfer.

**The low-risk alternative is university academic regulations.**
- The corpus is small and clean, made of administrative documents that are likely free to reuse under Điều 15.
- It is structured in Chương/Điều like law, so the chunker transfers.
- The users are real students, and the thesis committee can verify the answers.
- No dataset exists, so one must be built [17].

# Part A — Legal sub-fields (baseline)

## D1. Demand

- **Usage on AI Pháp luật:**
  - It had about 230,000 questions by 22/12/2025 [1] and 265,683 by 01/4/2026 [2].
  - **Land/real estate is the most-asked field and tax the second** [1]. This comes from a news report of official figures, not the primary report.
- **Tax:**
  - The lump-sum (khoán) regime for household businesses ends on 01/01/2026 [3]. The figure of "millions of households" affected has no source.
  - Tax authorities in Hà Nội and HCMC have set up dedicated hotlines, but call volumes were not published (D1 digest).
- **BHXH:** the main pain point is missing contribution records on VssID, which is data lookup rather than legal interpretation. A legal RAG system cannot fix that (D1 digest).
- **No quantified evidence found:**
  - for labor, health/medicines and admissions;
  - for legal aid broken down by field;
  - for the cost of a wrong answer.

**Inferred ranking:** land and tax high; administrative procedures (TTHC) and BHXH medium-high; Civil–Family and traffic medium; court precedents low. *Confidence: medium. Only the top two places come from data.*

## D2. Competition

| Domain | Existing players | Cite sources? | Refuse when unsure? | Saturation |
|---|---|---|---|---|
| Civil–Family / general law | AI Pháp luật (33 fields) [4], AI Luật, Clex | Yes (claimed) | No evidence | High |
| Land | Only the general legal AIs | Yes (claimed) | No evidence | Low–medium |
| Personal income / household tax | Cục Thuế chatbot (05/10/2026) [5], Zalo/eTax bots | Yes (article links) | Feedback loop only | Medium, very new |
| TTHC / public services | Provincial and ministry bots, handing off to staff | Unknown | Hand-off to staff | Medium |
| BHXH/BHYT | Provincial bots (Hà Tĩnh is staff-only) [6], VssID | Partial | Unknown | Medium |
| Health regulations / medicines | No official bot found (light search) | — | — | Low (unverified) |
| Admissions | Per-university bots | Partial | Hand-off to staff | Fragmented |
| Traffic | Fine-lookup apps by licence plate, no legal Q&A | n/a | n/a | Low for legal Q&A |
| Court precedents | Not found | — | — | Low |

Across all domains, **no published independent evaluation** of accuracy, hallucination or refusal was found [7]. This is absence of evidence from one search round.

## D3. Official sources and crawl legality

- **Legal basis:** Luật SHTT Điều 15 excludes VBQPPL and administrative and judicial documents from copyright protection [9]. This rests on two secondary sources; the statute text itself was not fetched.
- **vbpl.vn:**
  - robots.txt allows crawling except `/api/` and `/Pages/` [8].
  - The site renders client-side, so a headless browser or the original PDFs under `/FileData/` are needed.
  - Consolidated texts (văn bản hợp nhất) are within the scope of the database, but their count is unknown.
- **dichvucong.gov.vn:**
  - robots.txt blocks only login and dossier paths.
  - There is **no per-procedure sitemap and no export**, so TTHC pages can only be collected through the dynamic search UI [15].
- **chinhphu.vn:** replies to voters' petitions are index pages that link to a signed PDF. The HTML has no article citations, and reuse requires attribution.
- **gdt.gov.vn:** Q&A from online dialogues is posted. Its robots.txt and terms could not be read because of a TLS error.
- **Court precedents:** 90 so far, as of 29/5/2026.
- **Private sites:** **luatvietnam.vn's terms forbid crawlers and building a data store from its database [10], so exclude it.** thuvienphapluat.vn's terms are unread (403), so treat it as risky.

## D4. Vietnamese QA datasets

| Domain | Dataset | Gold citation | Unanswerable questions | License | Verdict |
|---|---|---|---|---|---|
| General law | ALQAC 2025, Zalo 2021 (2,556 Qs), BKAI TVPL (165k/10k) [11] | Yes (article) | No | ALQAC/Zalo unknown | **Partial**: has citations, no refusal set |
| General law | VLegal-Bench 10,450 [13] | Partial | No | CC BY-NC-ND | Task-style benchmark, not open QA |
| General law (environment) | NamSyntax 420 rows | Context only | **Yes** | Apache-2.0 | Small, unclear provenance |
| Health regulations | **ViHERMES**, test 1,560 [12] | Evidence spans | No | **CC BY 4.0** | **Partial, good** |
| Medicine | ViMedAQA ~44k | No | No | Unknown | Not legal |
| TTHC / public services | HVU_QA 30k (auto-generated, no citations) | No | No | CC BY 4.0 | No |
| BHXH, tax, traffic, admissions, judgments | None found [14] | — | — | — | **No**. Building one from Q&A portals is plausible but unverified |
| General domain (unanswerable) | UIT-ViQuAD2.0 (12k+ unanswerable, Wikipedia) | Passage | Yes | Unclear | Only a reference for design |

## Cross-dimension insights

1. **Demand and competition overlap.** The busiest domains (land, tax) are already covered by general legal AIs and a new tax bot. The domains with room (health regulations, precedents) lack demand evidence. There is no domain that is both busy and empty.
2. **The evaluation dataset binds, not demand.** Only general law and health regulations have eval-ready sets. Any other domain costs weeks of dataset building, which a 10-week solo schedule can hardly absorb.
3. **The differentiator does not depend on the domain.** No bot publishes accuracy or refusal results, so "measured honesty" is open in every domain. Switching domains does not make the contribution stronger.
4. **Rapidly changing rules suit trust labels.** Household tax (from 01/01/2026) and land (2024 law plus local price tables) are where version handling and "not yet in force" status show their value. That is a reason to lean toward land or tax within the legal domain.
5. **Clean official sources ≠ easy to collect.** dichvucong has no export and vbpl renders client-side. Domains that rely on TTHC data carry an engineering cost that the solo schedule cannot afford.

## Decision matrix

Scores run 1–5 and the weights are those the user approved. **Re-weight as you see fit.** Low-confidence cells are marked *.

| Criterion (weight) | Civil–Family (current) | Land/housing | Household & PIT tax | TTHC | Health regulations |
|---|---|---|---|---|---|
| Need (25) | 3 | **5** | **5** | 4* | 2* |
| Gap vs existing (20) | 1 | 2 | 2 | 3* | 4* |
| Eval dataset (20) | **4** | 2* | 2* | 1 | **4** |
| Source cleanliness (15) | 3 | 3 | 3* | 2 | 3* |
| Trust-label fit (10) | 5 | 5 | 4 | 4 | 4 |
| Continuity (10) | 5 | 3 | 3 | 2 | 2 |
| **Total /100** | **64** | **66** | **64** | **56** | **63** |

**Hard gates:**
- **Court precedents were cut**: demand is low and there is no QA dataset.
- **Traffic was cut**: there is no dataset and the decree is being amended.
- **Admissions was cut**: low legal stakes, rules change every year, and the sources are fragmented across universities.
- **BHXH was cut**: the main pain point is data lookup, which RAG cannot solve.

## Recommendations

1. **Top 1 — legal domain, focused on family property + land/housing** (Civil–Family + Luật Đất đai 2024 + Luật Nhà ở).
   - **Why:** land has the highest demand [1]. It keeps the existing corpus, chunker and ALQAC data. It reuses UJ-1 (the pre-marital house question).
   - **Tradeoff:** general legal AIs already answer land questions, so the gap rests only on the honesty method [7]. The land part of the evaluation set must be built, because no ALQAC land subset has been verified.
   - **Confidence:** medium.
   - **Feeds:** PRD §1, §3 Shared Corpus, FR-30.
2. **Runner-up — household and personal income tax 2026.**
   - **Why:** very high demand, a regime change on 01/01/2026 [3] that suits trust labels and version handling, and an official chatbot that publishes no evaluation [5].
   - **Tradeoff:** no QA dataset [14]; the official chatbot already has article links; the rules keep changing.
   - **When it wins:** if gdt.gov.vn Q&A, or the Cục Thuế's published replies, can be collected legally into ≥ 300 questions with answers and legal basis.
   - **Confidence:** medium-low.
3. **Hedge — health regulations with ViHERMES** [12].
   - **Why:** the cleanest dataset (CC BY 4.0, evidence spans) and low competition.
   - **Tradeoff:** demand not evidenced, discontinuity with the current work, no unanswerable set.
   - **When it wins:** if the thesis prioritizes rigorous, reproducible evaluation over end-user need.
   - **Confidence:** low on demand.

**Strongest argument against the top pick:** AI Pháp luật already handles land questions at scale [1][4]. If a test shows it already refuses well, the space left for "honesty" shrinks to per-claim checking and the ⚠️ label.

**Cheapest hedge:** the pipeline after chunking does not depend on the domain. Run a ViHERMES Basic-Mode experiment (the generality check already planned for the thesis phase) to keep the health option open.

## Open questions

- Is there an ALQAC/Zalo subset for land and housing law? Filter `work/questions` by law_id.
- Can gdt.gov.vn and bhxh.gov.vn be accessed with a real browser (the tool hit TLS/DNS errors), and how many Q&A items with legal basis do they hold?
- How many consolidated texts does vbpl publish, and are the PDF originals text or scans?
- The primary text of Luật SHTT Điều 15, and vbpl's terms of use.
- Does AI Pháp luật refuse when there is no basis? Test it directly with 5 free questions.
- What is the license of the corpus behind ViHERMES (crawled from Bộ Y tế portals)?

## Sources

| # | Supports | Publisher | Published | Accessed | Confidence |
|---|---|---|---|---|---|
| [1] | AI Pháp luật ~230k Qs; land #1, tax #2 | [Báo Pháp luật VN](https://baophapluat.vn/gan-230-nghin-cau-hoi-duoc-gui-den-ai-phap-luat-tren-cong-phap-luat-quoc-gia.html) | ~2025-12 | 2026-10-15 | medium-high |
| [2] | 265,683 Qs by 01/4/2026 | [Báo Đại biểu Nhân dân](https://daibieunhandan.vn/cong-phap-luat-quoc-gia-nen-tang-so-dua-phap-luat-den-gan-nguoi-dan-10412162.html) | 2026-04-03 | 2026-10-15 | high |
| [3] | Household business lump-sum tax ends 01/01/2026 | [VietnamFinance](https://vietnamfinance.vn/tu-ke-khai-thue-tu-2026-hang-trieu-ho-kinh-doanh-phai-thay-doi-cach-lam-an-d147778.html) | 2025–2026 | 2026-10-15 | medium |
| [4] | AI Pháp luật: LuatVietnam, 33 fields, cites sources | [LuatVietnam](https://luatvietnam.vn/su-kien-luatvietnam/lluatvietnamvn-duoc-lua-chon-phat-trien-ai-phap-luat-tren-cong-phap-luat-quoc-gia-216-103004-article.html) | ~2025-06 | 2026-10-15 | medium |
| [5] | Cục Thuế chatbot 05/10/2026 with article links | [Tạp chí KT-TC](https://thuehaiquan.tapchikinhtetaichinh.vn/cuc-thue-trien-khai-chatbot-ai-ho-tro-hoi-dap-chinh-sach-thue-169355.html) | 2026-10 | 2026-10-15 | medium-high |
| [6] | BHXH Hà Tĩnh AI assistant | [Báo Hà Tĩnh](https://baohatinh.vn/sau-15-giay-ai-bao-hiem-xa-hoi-se-giai-dap-moi-cau-hoi-cho-nguoi-dan-post291428.html) | 2025-07 | 2026-10-15 | medium-high |
| [7] | No independent evaluation found | Search, D2 digest | — | 2026-10-15 | low (absence) |
| [8] | robots.txt for vbpl and chinhphu | [vbpl.vn/robots.txt](https://vbpl.vn/robots.txt) | live | 2026-10-15 | high |
| [9] | SHTT Điều 15 | [THƯ VIỆN PHÁP LUẬT](https://thuvienphapluat.vn/hoi-dap-phap-luat/cac-doi-tuong-khong-thuoc-pham-vi-bao-ho-quyen-tac-gia-235097.html), [Luật Minh Khuê](https://luatminhkhue.vn/doi-tuong-khong-thuoc-pham-vi-bao-ho-quyen-tac-gia--.aspx) | — | 2026-10-15 | medium-high |
| [10] | luatvietnam terms forbid crawlers | [LuatVietnam terms](https://luatvietnam.vn/quy-uoc-chung-su-dung-website-luat-viet-nam-519-12078-article.html) | — | 2026-10-15 | medium-high |
| [11] | Zalo 2021, BKAI TVPL | [arXiv 2412.00657](https://arxiv.org/html/2412.00657v1) | 2024-12 | 2026-10-15 | medium |
| [12] | ViHERMES | [arXiv 2602.07361](https://arxiv.org/html/2602.07361) | 2026-02 | 2026-10-15 | medium |
| [13] | VLegal-Bench | [arXiv 2512.14554](https://arxiv.org/abs/2512.14554v4) | 2025-12 | 2026-10-15 | medium |
| [14] | No eval sets for other domains | [HF API search](https://huggingface.co/api/datasets?search=vietnamese%20legal), D4 digest | 2026-10 | 2026-10-15 | low (absence) |
| [15] | dichvucong has no per-procedure sitemap or export | [dichvucong sitemap](https://dichvucong.gov.vn/sitemap.xml) | live | 2026-10-15 | medium-high |

Full claims and remaining sources are in `digests/D1–D4`.

## Staleness map

Computed by `recon_kit.py staleness`.
- **Regulatory claims** [3][8][9][10] and **source claims** [15] must be re-checked within 6 months; [3] is already past its window.
- **Evaluation claims** [7] age within 6 months.
- **Datasets** age within 12 months, and **players and usage** within 18 months.
- **Earliest re-check: now, for [3]** (the household tax regime).
- This report is a selection. **Refresh it after two quarters** before acting on it.

# Part B — Non-legal domains

## B1. Demand and competition

| Domain | Demand | Competitors found | Cite / refuse | Harm if wrong |
|---|---|---|---|---|
| Healthcare: drugs, BYT guidelines | **High**. Antibiotic self-medication is widespread (low-confidence source), and ChatGPT Health is reaching Vietnam | BookingCare LLM assistant, no citations seen [16]; general LLMs; Long Châu (reminders only) | No evidence of either | **Very high** |
| Education: admissions | High (seasonal) | Many university chatbots; HUTECH reports tens of thousands of visits per month [17] | Preset scripts, hand-off to staff | Low–medium |
| Education: academic regulations, student handbooks | Medium (inferred) | None found | — | Medium (credits, graduation, deadlines) |
| Agriculture / extension | Medium | Academic Messenger pest bot (30 farmers, 85% intent accuracy) [18]; no Viettel/VNPT product | Knowledge base validated, no citations | Medium–high |
| Finance: disclosures, bank terms | Medium–high (10.2M securities accounts, vendor figure) | Fintech AI apps, bank service bots | Not evidenced | High |
| Disaster preparedness | Medium (seasonal) | Forecasting AI only, no Q&A bot | — | **Very high** |
| Statistics, academic journals, standards, culture/tourism, IT docs | Low / not evidenced | Few or none | — | Low (standards: medium–high) |

In no non-legal domain did we find a competitor that does per-claim grounding or refusal. This is absence of evidence from one search round.

## B2. Official sources and legality

| Domain | Sources | Verdict |
|---|---|---|
| Healthcare | moh.gov.vn: robots.txt allows all [19]. kcb.vn: guidelines issued as Quyết định; robots.txt blocks `/content/download/`, but mirrors exist [19][21]. DAV drug-registration portal: query only, no bulk download. Dược thư quốc gia 2022: issued under QĐ 3445/QĐ-BYT, copyright unresolved | **Leaning usable**. Copyright of the technical annex is unresolved |
| Education | moet.gov.vn Thông tư; university quy chế, which are administrative documents (inferred free under Điều 15). **Textbooks (SGK) are copyrighted, and the copyright is enforced** [20] | Regulations: **usable**. Textbooks: **excluded** |
| Agriculture | khuyennongvn.gov.vn PDF/DOCX; robots.txt allows content; license unknown, probably a copyrighted work | Unclear |
| Finance | HSX/HNX financial statements, disclosure mandatory under TT 96/2020; site terms not found; PDFs are table-heavy | Unclear |
| Statistics | nso.gov.vn: a polite crawl is allowed; Luật Thống kê requires attribution | Usable, but numeric tables suit text RAG poorly |
| Academic | VJOL: licensed per journal (one example: CC BY-NC) | Mixed |
| Culture | viwiki dump is 1.16 GB compressed; CC BY-SA not verified | Too large unless filtered |
| Standards | Reports conflict on whether TCVN texts are sold or free to view | Unresolved |

## B3. Datasets

| Domain | Dataset | Gold evidence | Unanswerable items | License | Verdict |
|---|---|---|---|---|---|
| Healthcare | **ViMedAQA**: 44.3k (39.9k/2.22k/2.22k) [22] | Context passage + URL | No | Not stated on original | **Partial, strong**, but the corpus does not match official sources |
| Health regulations | ViHERMES: test set 1,560 [12] | Evidence spans | No | CC BY 4.0 | Partial |
| Health | ViHealthQA, UIT-ViCoV19QA | None | No | Inconsistent | Weak |
| Education | EduCoQA in ViRE (EACL 2026) [26]; VNHSGE, 19k MCQ | Qrels / none | — | Unknown | No QA dataset for regulations |
| Finance | ViNumQA, >4k numeric items [25] | Tables/text | No | Unverified | Not RAG-shaped |
| Refusal (any domain) | UIT-ViQuAD 2.0, ~11.5k unanswerable, Wikipedia [23]; EvalRAGData, 120 items, Apache-2.0 [24] | — | **Yes** | Unclear / Apache-2.0 | Templates for building a refusal set |
| Agriculture, culture, disaster | None found | — | — | — | No |

## B. Cross-dimension insights

1. **Healthcare is the only non-legal domain that has all four:** high demand, high stakes, weak grounded competition and a usable dataset. Every other domain lacks at least two.
2. **The medical dataset and the official corpus come from different sources.** ViMedAQA is built on pharmacist-authored articles [22]; the official corpus is Bộ Y tế and DAV documents. There are two options:
   - (a) Use the ViMedAQA articles as the corpus. Evaluation is clean, but the corpus is not official and its license is unclear.
   - (b) Use the official corpus, and treat the ViMedAQA questions as a mixed pool of answerable and unanswerable items. This requires relabeling.
3. **University regulations is the legal pipeline in disguise.** It has the same Chương/Điều structure, administrative-document status and closed-world honesty, at a fraction of the risk. Its users and judges (students, faculty) are close at hand.
4. **No domain has a native refusal set.** UIT-ViQuAD 2.0 and EvalRAGData can serve as design templates for building one.

## B. Decision matrix

Same weights as Part A. * = low confidence.

| Criterion (weight) | Healthcare (drugs + BYT guidelines) | University regulations | Finance disclosures | Disaster preparedness | Agriculture | *Legal baseline (Part A)* |
|---|---|---|---|---|---|---|
| Need (25) | 5* | 3* | 4* | 3* | 3 | 5 (land) / 3 (family) |
| Gap (20) | 4* | 4 | 3 | 5* | 4 | 1–2 |
| Eval dataset (20) | 4 | 1 | 2 | 1 | 1 | 2–4 |
| Source cleanliness (15) | 3* | 4* | 3* | 2* | 2 | 3 |
| Trust-label fit / harm (10) | 5 | 3 | 4 | 5 | 4 | 5 |
| Continuity (10) | 2 | 3 | 1 | 1 | 1 | 3–5 |
| **Total /100** | **80** | **59** | **59** | **57** | **51** | **64–66** |

**Cut at the hard gates:**
- Textbooks: copyrighted [20].
- Statistics: numeric tables, weak demand.
- Academic journals: per-journal non-commercial licenses, low demand.
- Culture/tourism: Wikipedia too large, low stakes, no dataset.
- Standards: licensing unresolved.
- IT docs: low demand.

## B. Recommendations

1. **Top 1: healthcare, scoped as "drug and treatment-guideline information", never diagnosis.**
   - **Corpus:** Bộ Y tế guidelines and DAV labels, possibly the Dược thư.
   - **Evaluation:** ViMedAQA and ViHERMES, plus a self-built refusal set.
   - **Confidence:** medium-low on demand, medium on the dataset.
   - **It wins if** the corpus mismatch is solved, either by using the ViMedAQA corpus with its license confirmed or by relabeling against official documents, and you accept the work of ethical framing.
2. **Runner-up: university academic regulations, for example your own university's.**
   - **For:** lowest risk, a clean small corpus, chunker reuse, real users, and a committee that can verify the answers.
   - **Against:** no dataset, so about 300 questions must be built and reviewed; lower stakes; only one institution.
   - **It wins if** schedule safety and demo credibility matter more than impact.
3. **Third: listed-company financial disclosures.**
   - **For:** high stakes, ViNumQA as a partial evaluation set, public disclosure is mandatory.
   - **Against:** table-heavy PDFs, which are hard to handle; unclear site terms; data not RAG-shaped.
   - **It wins if** the thesis wants a table-RAG angle.

**Strongest argument against healthcare:**
- An honest medical RAG can still be read as medical advice.
- The demand evidence here is weak: one low-confidence claim about antibiotics.
- Switching domains discards the legal work and data.

**Cheapest hedge:** everything after chunking is domain-agnostic. Run ViMedAQA, or a regulations set, as the Basic-Mode generality check before committing.

## B. Open questions
- ViMedAQA license and corpus provenance: check the paper or GitHub, or contact the authors.
- Are BYT guideline annexes free to reuse? Read Điều 15 and the 2025 SHTT amendment (Luật 131/2025) in their primary text.
- Are the kcb.vn guideline PDFs text or scanned?
- Is a university regulations corpus larger than about 300 pages? Can 300 gold questions be written and reviewed in about 2 weeks?
- Real demand data for drug-information questions in Vietnam (pharmacy hotlines, DAV).

## Sources (Part B)

| # | Supports | Publisher | Published | Accessed | Confidence |
|---|---|---|---|---|---|
| [16] | BookingCare LLM health assistant, no citations seen | [VnExpress](https://vnexpress.net/bookingcare-ra-mat-tro-ly-ai-4798819.html) | 2024-10-01 | 2026-10-15 | medium |
| [17] | University admissions chatbots | [Tuổi Trẻ](https://tuoitre.vn/bung-no-chatbot-ai-tu-van-xet-tuyen-dai-hoc-20250711230350267.htm) | 2025-07-12 | 2026-10-15 | medium |
| [18] | Pest-diagnosis bot tested with 30 farmers | [J. Forestry Sci & Tech](https://journal.vnuf.edu.vn/en/article/view/2057) | 2026-05-15 | 2026-10-15 | medium |
| [19] | robots.txt: moh allows all, kcb blocks downloads, nso | [moh.gov.vn](https://moh.gov.vn/robots.txt), [kcb.vn](https://kcb.vn/robots.txt), [nso.gov.vn](https://www.nso.gov.vn/robots.txt) | live | 2026-10-15 | medium |
| [20] | SGK copyright is enforced | [Báo Văn hóa](https://baovanhoa.vn/xuat-ban/nha-xuat-ban-giao-duc-viet-nam-yeu-cau-lam-ro-hanh-vi-xam-pham-ban-quyen-sach-giao-khoa-124832.html), [Tiền Phong](https://tienphong.vn/phat-hien-co-so-in-lau-sach-giao-khoa-post1881849.tpo) | 2025–2026 | 2026-10-15 | medium-high |
| [21] | BYT guidelines issued as Quyết định; status of the annex unresolved | B2 digest, claim 14 | — | 2026-10-15 | low |
| [22] | ViMedAQA | [HF card](https://huggingface.co/datasets/tmnam20/ViMedAQA), [ACL SRW 2024](https://aclanthology.org/2024.acl-srw.31/) | 2024 | 2026-10-15 | medium |
| [23] | UIT-ViQuAD 2.0 unanswerable questions | [arXiv 2203.11400](https://arxiv.org/abs/2203.11400) | 2022 | 2026-10-15 | medium |
| [24] | EvalRAGData | [HF](https://huggingface.co/datasets/AITeamVN/EvalRAGData) | — | 2026-10-15 | medium |
| [25] | ViNumQA | [ACL Anthology VLSP 2025](https://aclanthology.org/2025.vlsp-1.26) | 2025 | 2026-10-15 | low-medium |
| [26] | ViRE / EduCoQA | [GitHub ViRE](https://github.com/longstnguyen/ViRE) | 2026 | 2026-10-15 | medium |
