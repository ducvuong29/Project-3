# Embedding bake-off: BGE-M3 vs Qwen3-Embedding-8B, 3-large reference - 2026-11-08

n = 484 answerable Dev questions, paired; 5176 article_bc chunks; git 4a373b2ee3c074c5cc0177db30daa604c9e10fb1. Every arm embeds the raw question (no LLM split); absolute numbers are not V3 numbers.

Outcome: **adopt_bge** (provisional: 3-large check not evaluated) (picked bge). Rule: hybrid Recall@50 (RRF k=60, legs top-100), article mode; Qwen iff delta >= +0.02 and the bootstrap 95% CI lower bound > 0; keep 3-large if the pick trails it by >= 0.02.

| Arm | Mode | Stratum | n | Recall@5 | MRR@10 | Recall@50 |
|---|---|---|---:|---:|---:|---:|
| bge | dense | overall | 484 | 0.9105 | 0.8450 | 0.9619 |
| bge | dense | alqac | 343 | 0.9670 | 0.8828 | 0.9942 |
| bge | dense | self_written | 141 | 0.7730 | 0.7531 | 0.8836 |
| bge | hybrid | overall | 484 | 0.8898 | 0.8435 | 0.9583 |
| bge | hybrid | alqac | 343 | 0.9572 | 0.9098 | 0.9942 |
| bge | hybrid | self_written | 141 | 0.7258 | 0.6823 | 0.8712 |
| qwen | dense | overall | 484 | 0.9365 | 0.8940 | 0.9740 |
| qwen | dense | alqac | 343 | 0.9694 | 0.9042 | 0.9913 |
| qwen | dense | self_written | 141 | 0.8564 | 0.8694 | 0.9320 |
| qwen | hybrid | overall | 484 | 0.9063 | 0.8674 | 0.9725 |
| qwen | hybrid | alqac | 343 | 0.9631 | 0.9212 | 0.9956 |
| qwen | hybrid | self_written | 141 | 0.7683 | 0.7366 | 0.9161 |
| openai | unavailable | openai: missing query vector for alqac_0004; run embed --arm openai | | | | |

Primary (hybrid Recall@50): qwen 0.9725, bge 0.9583, 3-large n/a. Qwen - BGE delta +0.0141, 95% CI [+0.0060, +0.0236], p 0.0002. Picked minus 3-large: n/a. 3-large check: not_evaluated: 3-large arm unavailable (OpenAI 401).
McNemar on hybrid hit@50 (BGE vs Qwen): {'a_only': 0, 'b_only': 4, 'p_value': 0.125}

| Qwen - BGE | Delta | CI low | CI high | p |
|---|---:|---:|---:|---:|
| recall5_dense | +0.0260 | +0.0095 | +0.0437 | 0.0026 |
| mrr10_dense | +0.0490 | +0.0251 | +0.0732 | 0.0000 |
| recall50_dense | +0.0121 | +0.0024 | +0.0227 | 0.0152 |
| recall5_hybrid | +0.0165 | +0.0052 | +0.0300 | 0.0054 |
| mrr10_hybrid | +0.0239 | +0.0101 | +0.0383 | 0.0012 |
| recall50_hybrid | +0.0141 | +0.0060 | +0.0236 | 0.0002 |

Over-long chunks (token usage of chunks embedded alone, at or above the model context):
- bge: 0 over 8192 tokens []
- qwen: 0 over 32768 tokens []
- openai: 0 over 8191 tokens []
- chunks flagged for solo measurement (> 16000 chars): 0

Dimensions: bge: native 1024, `dimensions` honoured True; qwen: native 4096, `dimensions` honoured True
Cost: bge: 1657336 tokens; qwen: 2002421 tokens; openai: 0 tokens

Headroom: follow_up/version/table misses (recall@5 < 1) of the 2026-11-07 V3 run, n = 17 {'follow_up': 5, 'version': 9, 'table': 3}. Share with gold in the arm's hybrid top-50:

| Arm | Any gold in top-50 | All gold in top-50 |
|---|---:|---:|
| bge | 0.4706 | 0.1176 |
| qwen | 0.4706 | 0.1765 |
