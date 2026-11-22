# Claim grading rubric (blind)

You grade Claims from a Vietnamese legal question-answering system. Each row of the batch file has a
`claim_text` and `cited_article_text` (the full text of the Article(s) the Claim cites). Use only these two
fields. Do not use outside knowledge of the law, and do not look for or open any other file.

## claim_label (exactly one)

- `supported`: every legal statement in the Claim is stated by, or follows directly from, the cited Article text.
- `partially_supported`: part of the Claim is stated by the cited text; another part (a condition, number,
  exception, actor or consequence) is missing from it, but nothing in the Claim is contradicted.
- `unsupported`: the cited text does not state the Claim's central legal content (off-topic Article, or the
  Claim adds a rule that the text does not contain).
- `contradicted`: the cited text states something that conflicts with the Claim.

A Claim that is correct in the real world but not found in the cited text is `unsupported`.

## citation_label (exactly one)

- `correct`: the cited Article text is the place that supports the Claim (claim_label `supported` or
  `partially_supported` with the cited Article carrying the supported part).
- `incorrect`: the Claim cites an Article that does not carry its content (typically `unsupported` or
  `contradicted`).
- `not_applicable`: you cannot judge the citation (for example the cited text is empty or unreadable).

## Output

Write a CSV with the header `claim_id,claim_label,citation_label,note` and exactly one row per `claim_id` in
the batch (copy `claim_id` unchanged). `note` is optional, one short sentence, no commas or newlines. Use only
the label values above, in lowercase. Do not output any other text in the file.
