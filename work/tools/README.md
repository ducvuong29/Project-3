# Legal RAG dataset tools

Small command-line tools for building a Vietnamese legal RAG evaluation set: they check the
PDF corpus, map ALQAC article labels to PDF page ranges, validate and split the questions,
load the ViRE ZaloLegalQA text set, and score retrieval runs.

Every tool is a CLI (`python <tool>.py --help`) and an importable module.

## Install

```bash
pip install pymupdf pytest --break-system-packages   # everything else is stdlib (Python 3.10+)
cd tools && python -m pytest -q tests                 # builds synthetic PDFs, runs all tests
```

## Pipeline

```
PDFs ──check_pdf──> manifest.csv ──┐
                                   ├─ map_labels ─> questions_mapped.jsonl ─ split ─> questions_split.jsonl
ALQAC questions ───────────────────┘   (article_pages)         (schema validates every step)
ViRE Zalo CSV + qrels ─ load_zalo_vire ─> queries.jsonl + corpus.jsonl
runs ─ eval_retrieval ─> Recall/MRR/nDCG/HitRate@k, bootstrap CI, McNemar
```

## Commands

| Tool | Purpose | Example |
|---|---|---|
| `check_pdf.py` | Pages, chars/page, scanned pages (< 200 chars and has an image; file is scanned if > 30% of pages are), table pages (`find_tables`) | `python check_pdf.py ../raw/pdfs --out ../reports/pdf_check.csv --pages-out ../reports/pdf_pages.csv` |
| `manifest.py` | `init` creates or updates `manifest.csv` (auto-fills pages, text layer, table pages; keeps manual edits). `validate` checks required fields, enums, dates (YYYY-MM-DD), files exist, unique `law_id` among core docs, and the currency columns `domain`, `effective_status`, `expiry_date` (last day in force), `replaced_by`; `status_on(row, date)` computes the status on a question date | `python manifest.py init ../raw/pdfs --out ../data/manifest.csv`<br>`python manifest.py validate ../data/manifest.csv --pdf-dir ../raw/pdfs` |
| `article_pages.py` | Builds the article index `{article_id, title, start_page, end_page, chapter}` (1-based pages), plus chapters and appendices | `python article_pages.py luat.pdf`<br>`python article_pages.py luat.pdf --json idx.json`<br>`python article_pages.py luat.pdf --dump` (shows every heading candidate and why it was accepted or rejected) |
| `map_labels.py` | Converts ALQAC `relevant_articles` into `evidence` with file and page range, and writes a CSV of unmapped labels (law missing from the manifest, or article not found) | `python map_labels.py --questions alqac.json --manifest ../data/manifest.csv --pdf-dir ../raw/pdfs --out ../data/questions_mapped.jsonl --report ../reports/unmapped.csv --source alqac_2023_train` |
| `schema.py` | Validates the final schema: types, enums, `Đúng`/`Sai` answers, MC answer is a key of `choices`, evidence required unless the question is unanswerable, valid page ranges, `history` for follow-up turns, 2 or more articles for compare questions, unique ids. Eval v2: question types everyday/partial/version/exception, `parts` (partial items need an answerable and a non-answerable part), `exception_article`, `question_date`, `review_status`, evidence `clause`/`quote`, `paraphrase_of` must name a self-written question on the same split | `python schema.py ../data/questions_split.jsonl` (use `--no-split` before splitting, `--no-refs` for subsets such as smoke.json) |
| `split.py` | Deterministic dev/test split (seed, default 1/3 dev), stratified by `question_type`. Ids `conv3#1`, `conv3#2` go to the same split | `python split.py ../data/questions_mapped.jsonl --out ../data/questions_split.jsonl --seed 42` |
| `load_zalo_vire.py` | ViRE ZaloLegalQA CSV + qrels → `queries.jsonl` `{qid, question, positives}` and `corpus.jsonl` `{doc_id, text, title}`. Column names are configurable | `python load_zalo_vire.py --csv ../raw/vire/data/ZaloLegalQA/dataset.csv --qrels ../raw/vire/data/ZaloLegalQA/all.jsonl --csv-qid-col qid --csv-docid-col doc_id --qid-col query-id --docid-col corpus-id --rel-col score --out-dir ../data/zalo` |
| `eval_retrieval.py` | Recall@k, MRR@k, nDCG@k and HitRate@k. Text mode matches doc ids; PDF mode counts a hit when a retrieved chunk has the same file and overlapping pages. `--run-b` adds a paired bootstrap (95% CI of B−A) and an exact McNemar test on hit@k | `python eval_retrieval.py --qrels ../data/questions_split.jsonl --split test --run runs/bm25.jsonl --run-b runs/dense.jsonl --k 1 5 10 --json-out res.json` |

Run file format (JSONL): `{"qid": "q1", "ranked": ["doc_a", ...]}` for text mode, or
`{"qid": "q1", "ranked": [{"file": "luat.pdf", "page": 4}, ...]}` for PDF mode (a chunk can
also use `start_page`/`end_page`). TREC run files work in text mode. Each gold article is
counted at most once, so several chunks from the same article do not inflate Recall or nDCG.

## How article headings are detected

1. Text is normalized to NFC, and the look-alike `Ð` (U+00D0) is replaced with `Đ`.
2. Lines that repeat at the top or bottom of at least half the pages are removed as
   headers/footers, along with bare page numbers.
3. A heading must start the line: `Điều 15.`, `Điều 15:`, `Điều 15 .`, `ĐIỀU 15.`, `Điều 15a.`,
   or a heading split over two lines (`Điều` / `15. Title`, or `Điều 15` / `Title`).
4. A candidate is rejected when it falls inside quotes (`“…”`, `«…»`, `"…"`), which is how
   amendment laws quote the text of other articles.
5. Only the longest strictly increasing run of article numbers is kept. A candidate whose
   previous line is unfinished (it ends in a lowercase letter or a comma, as with a wrapped
   "… quy định tại / Điều 2. …") is kept only if its number is the next one in sequence.
6. An article ends just before the next article, chapter, section (`Mục`) or appendix
   (`Phụ lục`), or at the signature block (`Nơi nhận:`, `TM.`, `KT.`, `Luật này được Quốc hội…`).

## Known limitations

- Scanned PDFs have no text layer, so they need OCR first. `check_pdf` only flags them.
- The quote tracking assumes quotes are balanced. If an extraction drops a closing quote,
  the rest of the document could be hidden, so the state resets after 400 lines; some
  headings in that window may still be missed. Use `--dump` to inspect such files.
- A cross-reference that wraps onto a new line and happens to carry the next expected
  article number (for example "… tại" / "Điều 5. …" placed just before the real Điều 5) is
  accepted as a heading too early.
- Documents whose numbering restarts (consolidated texts with several parts, or appendices
  that contain their own "Điều 1…") keep only the longest increasing run, so the other
  articles are lost.
- An amendment law is indexed by its own articles. A label that points to an article it
  amends (for example Điều 5 of the base law) maps to the base-law PDF, not to the amendment.
- Page ranges are whole pages. When an article starts at the bottom of a page, that page
  still counts as part of the range.
- `find_tables` is heuristic. It can miss tables without ruling lines, and it can flag
  layout boxes that are not tables.
- The tests use synthetic PDFs (`tests/make_synthetic_pdfs.py`), so the detection should be
  spot-checked with `--dump` on real Công báo/vbpl PDFs.
