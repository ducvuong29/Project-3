# LLM r1 (accessed 2026-10-13)
- deepseek-flash = current name (DeepSeek-V4.1-Flash); legacy deepseek-v4-flash retired — api-docs.deepseek.com/quick_start/pricing — high
- flash & v4-pro: 1M ctx, JSON output, tool calls — same — high
- Flash $/1M peak/off-peak: hit 0.006/0.003, miss 0.30/0.15, out 1.20/0.60; Pro: 0.044/0.022, 1.32/0.66, 3.96/1.98 — same — high
- JSON mode json_object, may return empty content; no strict schema documented — api-docs.deepseek.com/guides/json_mode — med-high
- V4-Flash-0731 AA index 50, ~122.7 tok/s — DeepLearning.AI ~2026-08 — med
- gpt-5-mini 0.25/0.025/2.00; gpt-5-nano 0.05/0.005/0.40; gpt-4.1-mini 0.40/0.10/1.60; gpt-4.1-nano 0.10/0.025/0.40 — developers.openai.com/api/docs/pricing — high
- gpt-5.4-nano 0.20/0.02/1.25, 400K ctx, Structured Outputs; gpt-5.4-mini 0.75/0.075/4.50 — OpenAI model pages — high
- VLegal-Bench arXiv 2512.14554 (10,450 VN legal samples) — scores not extracted
- MiniCheck 770M ≈ GPT-4 on LLM-AggreFact at ~400x lower cost — arXiv 2404.10774 — med
Cost smoke 50q×4 calls: flash ~$0.48 peak/$0.24 off-peak; gpt-5.4-nano ~$0.37.
