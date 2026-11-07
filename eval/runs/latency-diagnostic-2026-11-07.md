# Latency diagnostic: where the generate time goes (2026-11-07)

Scope: diagnosis only, no product code changed. Branch `develop`. Raw per-call rows: `eval/runs/latency-diagnostic-2026-11-07.json`.

## Answer in one paragraph

DeepSeek-V4.1-Flash runs in **thinking mode by default** and the adapter never turns it off. About 91% of the completion tokens the adapter pays for and waits on are hidden reasoning tokens (`completion_tokens_details.reasoning_tokens`). The model streams at a steady ~170-190 tokens/s, so wall time is proportional to reasoning length (2-15k tokens per call). Time to first token of any kind is under 1.2 s in every call; time to first *content* token equals the reasoning time. Sending `"thinking": {"type": "disabled"}` cut the same requests from a median 19.0 s to 2.2 s (claims), 31.4 s to 1.7 s (exceptions) and 2.6 s to 1.0 s (split). The V0 generate path is also two serial calls (claims, then exceptions), so the pre-fix cost doubles.

## Setup (facts)

- 5 Dev items, one per type: `alqac_0014` (alqac), `civ-cmp-004` (compare), `civ-ev-003` (everyday), `civ-ver-004` (version), `e1-001` (exception). `dev.json` only; `test.json` untouched.
- Requests captured by running the real V0 pipeline in-process (`run_pipeline`, real embed + Qdrant `live__fixed__word` + Postgres hydrate, read-only) with a wrapper generator that recorded each `GenerateRequest`. The split call went to the real DeepSeek adapter so the parts (and hence the claims prompt) are real; claims/exceptions were recorded and answered with `{"claims": []}`. The three requests per item (`split`, `claims`, `exceptions`) are therefore what the pipeline sends. V0 sends no `max_tokens`, a single `user` message, `temperature 0`, `stream`, `stream_options.include_usage`.
- Prompt sizes: split ~310-600 tokens; claims/exceptions ~5.6-6.6k tokens each (DeepSeek count; the OpenAI count for nano is ~3.9-4.4k).
- Variants, direct HTTPS streaming, sequential, 2 repetitions on `claims`:
  - (a) `deepseek-flash`, payload exactly as `api/adapters/llm/deepseek.py`.
  - (b) same plus `"thinking": {"type": "disabled"}`. DeepSeek docs (api-docs.deepseek.com/guides/thinking_mode): OpenAI-format parameters are `thinking: {type: enabled|disabled}` and `reasoning_effort: low|high|max`; "Thinking mode is enabled by default, with the default effort being high". The parameter exists and was accepted (HTTP 200, no `reasoning_tokens` field, no `reasoning_content`).
  - (b2, extra) `reasoning_effort: "low"` with thinking left on, once per request.
  - (c) `gpt-5.4-nano` via chat completions, same messages, `temperature 0`, comparison only.
  - Also timed: `split` on (a) x2 and (b) x1; `exceptions` on (a) and (b) x1.
- Timing: calls ran 2026-11-07 06:20-06:32 UTC, a **Saturday**. 0 of 60 calls fall in the DeepSeek peak window (01-04, 06-10 UTC Mon-Fri). All DeepSeek calls were off-peak, so these numbers are a best case for load; Week-4 (2026-11-03, a Tuesday) may have run in peak (its JSON has no run time).
- 60 calls, 0 failures, no 429/5xx, no backoff needed. Port 8000 not touched (no backend).

## Summary tables (facts)

Seconds. "ttft any" = first token of any kind including reasoning; "ttft content" = first answer token (what the adapter reports as `ttft_ms`). Decode tok/s = completion tokens / (total - ttft any).

| stage | variant | n | ttft any p50 | ttft content p50 | total p50 | total max | completion tok p50 | reasoning tok p50 | decode tok/s p50 |
|---|---|---|---|---|---|---|---|---|---|
| claims | (a) adapter | 10 | 0.8 | 18.0 | 19.0 | 66.7 | 3155 | 2878 | 184 |
| claims | (b) thinking disabled | 10 | 0.8 | 0.8 | 2.2 | 4.8 | 372 | 0 | 260 |
| claims | (b2) effort low, thinking on | 5 | 0.8 | 10.3 | 11.6 | 54.9 | 2074 | 1696 | 192 |
| claims | (c) gpt-5.4-nano | 10 | 1.1 | 1.1 | 2.1 | 6.7 | 154 | 0 | 182 |
| exceptions | (a) adapter | 5 | 0.6 | 30.6 | 31.4 | 90.8 | 5329 | 5076 | 168 |
| exceptions | (b) thinking disabled | 5 | 0.7 | 0.7 | 1.7 | 3.0 | 264 | 0 | 257 |
| split | (a) adapter | 10 | 0.7 | 2.4 | 2.6 | 15.5 | 328 | 253 | 190 |
| split | (b) thinking disabled | 5 | 0.7 | 1.0 | 1.0 | 2.4 | 75 | 0 | 224 |

Per item (mean of repetitions), and the V0 model path = split + claims + exceptions back to back:

| item | type | reasoning tok, claims (a) r1 / r2 | claims (a) s | claims (b) s | V0 model path (a) s | V0 model path (b) s |
|---|---|---|---|---|---|---|
| alqac_0014 | alqac | 2590 / 1428 | 17.5 / 10.2 | 1.9 / 1.6 | 26.4 | 4.4 |
| civ-cmp-004 | compare | 1633 / 3765 | 11.2 / 21.8 | 1.6 / 1.7 | 50.3 | 4.6 |
| civ-ev-003 | everyday | 3166 / 2289 | 20.5 / 15.4 | 2.2 / 2.3 | 57.0 | 4.5 |
| civ-ver-004 | version | 2012 / 3513 | 13.5 / 22.2 | 2.8 / 2.7 | 69.9 | 6.3 |
| e1-001 | exception | 10731 / 11670 | 64.5 / 66.7 | 3.6 / 4.8 | 171.3 | 9.7 |
| median | | | | | **57.0** | **4.6** |

Cost: DeepSeek at the off-peak tier ($0.15 in / $0.60 out per 1M, `eval/prices.yaml`; cache hits not discounted, so an upper bound), gpt-5.4-nano $0.20 / $1.25. The 60 diagnostic calls cost **$0.1147**; the capture step (5 real split calls plus embeddings) under $0.002. Total about **$0.117**.

## Findings

### Facts (directly measured)

1. **Reasoning tokens are the cause.** 91.4% of completion tokens across the 25 (a) calls were reasoning. Time tracks output length almost linearly because decode speed is flat (~170-190 tok/s). `e1-001` reasoned 10.7-14.6k tokens per call, giving 64-91 s calls.
2. **Time to first *any* token is fast** (0.5-1.2 s in all 60 calls). The Week-4 `generate_ttft` p50 of 20.8 s is time to first *content* token, i.e. the length of the hidden reasoning, not network or queueing. Our (a) claims content-ttft p50 of 18.0 s is in line with it.
3. **Disabling thinking works**: claims 19.0 -> 2.2 s (-88%), exceptions 31.4 -> 1.7 s (-95%), split 2.6 -> 1.0 s (-62%); worst single call 90.8 -> 4.8 s. Output tokens fall about 8x (claims median 3155 -> 372).
4. **V0 generate is two serial calls** (`claims`, then `exceptions`; `features.exceptions_prompt: true`, `pipeline.py` `generate_drafts`). Pre-fix their times add (median pair ~50 s here; Week-4 generate p50 62.7 s is the same order).
5. **Split is also thinking-bound**: p50 2.6 s but max 15.5 s, because a complex-sounding question makes the model reason ~2k tokens to produce a 100-400 token JSON.
6. **gpt-5.4-nano**: 0 reasoning tokens, content ttft p50 1.1 s, total p50 2.1 s, max 6.7 s, equal to flash with thinking off (2.2 s). Its outputs are shorter (154 vs 372 tokens), so the claim JSON differs; answer quality was not compared.
7. **Prompt caching is active** on DeepSeek: repeat calls show ~5.5-6.4k of ~5.9-6.6k prompt tokens as cache hits. Prefill is not a bottleneck (ttft any under 1.2 s even on cache misses).
8. `reasoning_effort: "low"` with thinking on helped only partly: claims p50 11.6 s, yet `civ-ev-003` still took 21 s and `e1-001` 54.9 s (n = 1 per item).
9. Environment hygiene: the shell session had a stale `OPENAI_API_KEY` in the process environment that differs from the key in the repo dotenv file and returns 401. Any backend or script started from that shell with the process env winning would fail every embedding call. My scripts let the file win. (OpenAI's own 401 message echoes a masked fragment of the key it receives; one such line appeared in tool output once during debugging. It was the stale, invalid key. No key value is in any file produced here.)

### Hypotheses (not proven by this run)

- H1. Week-4's p95 (188 s total, 96 s content ttft) is the same long-reasoning tail as `e1-001`-type items (exception and multi-clause legal questions), possibly amplified by peak-hour load. This run was off-peak, so the peak effect is unmeasured.
- H2. With thinking off, answer quality (claim recall, citation correctness, exception detection) may drop on hard items; output per call falls ~8x, which can mean fewer or terser claims. Not measured (claims were not graded). The prompts were developed with thinking implicitly on.
- H3. The remaining ~0.7 s per call (ttft) is network plus queue and unaffected by this change.
- H4. Merging `claims` and `exceptions` into one call, or running them in parallel, could save a further ~1.5-2 s at p50 once thinking is off. Not tested.

## Recommendations

1. **Send `thinking: {"type": "disabled"}` from `deepseek.py`** (one payload field; make it a `models.yaml` setting so it can be switched back for an ablation). Expected V0 model path p50: 57 s -> about 4.6 s (n = 5, off-peak). Adding the non-generate stages from Week-4 (roughly 1-1.5 s) gives an expected end-to-end p50 around 6 s and p95 under about 15 s.
2. **Gate it on quality**: rerun the Dev split with thinking off and compare to the current Dev numbers before freezing (tune on Dev only, per AGENTS.md). If quality drops on exception/multi-hop items, keep thinking on only for `exceptions`, or use `reasoning_effort: low` there, and keep the rest off. Output cost also falls ~8x.
3. After 1 and 2, merge `claims` + `exceptions` into one call or run them in parallel to save one 1.5-2 s round trip (a prompt/product decision).
4. Keep `gpt-5.4-nano` as checker only. It is as fast as flash-without-thinking, but generator and checker families must differ (`models.yaml`).
5. Re-run the Week-4 style measurement (30 requests via the backend) after the fix, once in a peak window (06-10 UTC weekday), to quantify peak effects. Also fix or unset the stale `OPENAI_API_KEY` in the shell environment.

## Appendix: reproduction

Run from `F:\RAG` with the repo venv (`.venv\Scripts\python.exe`, `PYTHONUTF8=1`). The scripts read the repo dotenv file internally (file values override the process environment) and print only set/empty states. Order: `capture.py` (writes `requests.json`) then `diag.py` (writes `rows.jsonl`, about 12 min, about $0.12) then `analyze.py`. Keep all four files in one directory.

### envload.py

```python
"""Load dotenv files into os.environ inside this process only. Prints names/booleans, never values."""
import os
import pathlib


def load(root="F:/RAG"):
    loaded = []
    for base in (pathlib.Path(root), pathlib.Path(root) / "api"):
        for p in sorted(base.glob(".en*")):
            if not p.is_file() or p.name.endswith((".example", ".template", ".sample")):
                continue
            for line in p.read_text(encoding="utf-8-sig").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip().removeprefix("export ").strip()
                v = v.strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                    v = v[1:-1]
                if k:
                    os.environ[k] = v
            loaded.append(str(p))
    return loaded


if __name__ == "__main__":
    print("files:", len(load()))
    for k in ("DEEPSEEK_API_KEY", "OPENAI_API_KEY", "DATABASE_URL", "QDRANT_URL", "QDRANT_API_KEY",
              "SUPABASE_URL", "DEEPSEEK_BASE_URL", "APP_ENV"):
        print(k, "set" if os.environ.get(k) else "empty")

```

### capture.py

```python
"""Capture the real split/claims/exceptions requests V0 would send for 5 Dev items.

Runs the real pipeline in-process (real embed + Qdrant + Postgres retrieval, read-only) with a
generator wrapper: the first call (split) goes to the real DeepSeek adapter so the parts are
real, later calls (claims/exceptions) are recorded and answered with an empty claims JSON.
"""
import json
import os
import sys
import dataclasses
from datetime import datetime, timezone

sys.path.insert(0, "F:/RAG/api")
sys.path.insert(0, os.path.dirname(__file__))
import envload

envload.load()

from app.deps.ask import build_ask_services, build_env
from app.ask_gate import resolve_ask, Privilege
from config.settings import load_settings
from rag.config import load_rungs
from rag.model_ports import GenerateResult
from rag.pipeline import PipelinePorts, run_pipeline
from rag.tokens import DeepSeekTokenCounter
from rag.contracts import AskRequest  # noqa: F401

IDS = ["alqac_0014", "civ-cmp-004", "civ-ev-003", "civ-ver-004", "e1-001"]
OUT = os.path.join(os.path.dirname(__file__), "requests.json")


class Dbg:
    def __init__(self, inner, name):
        self._i = inner; self._n = name
    def __getattr__(self, a):
        f = getattr(self._i, a)
        if not callable(f): return f
        def w(*x, **k):
            try: return f(*x, **k)
            except Exception as e:
                print("PORTERR", self._n, a, type(e).__name__, str(e)[:300]); raise
        return w


class Capturing:
    def __init__(self, real):
        self.real = real
        self.calls = []

    def generate_stream(self, request):
        idx = len(self.calls)
        rec = {"messages": [m.model_dump() for m in request.messages],
               "max_tokens": request.max_tokens, "temperature": request.temperature}
        if idx == 0:
            try:
                r = self.real.generate_stream(request)
            except Exception as e:
                print("SPLIT EXC", type(e).__name__, str(e)[:200]); raise
            rec["stage"] = "split"
            rec["real_text"] = r.text
            self.calls.append(rec)
            return r
        rec["stage"] = ["claims", "exceptions"][idx - 1] if idx <= 2 else f"call{idx}"
        self.calls.append(rec)
        return GenerateResult(text='{"claims": []}', ttft_ms=1.0)


def main():
    dev = {i["id"]: i for i in json.load(open("F:/RAG/work/questions/eval_v2/dev.json", encoding="utf-8"))}
    settings = dataclasses.replace(load_settings(), app_env="prod")
    rungs = load_rungs()
    counter = DeepSeekTokenCounter()
    out = []
    for qid in IDS:
        item = dev[qid]
        body = {"question": item["question"], "rung": "V0", "question_date": item["question_date"],
                "debug": False}
        resolved = resolve_ask(body, Privilege.eval, rungs)
        svc = build_ask_services(settings, os.environ, counter)
        cap = Capturing(svc.ports.generator)
        ports = dataclasses.replace(svc.ports, generator=cap, embedder=Dbg(svc.ports.embedder,"emb"), search_index=Dbg(svc.ports.search_index,"qd"), chunks=Dbg(svc.ports.chunks,"chunks"))
        env = build_env(settings, resolved, svc.conn, datetime.now(timezone.utc).date())
        types = []
        for ev in run_pipeline(resolved, ports, env):
            types.append(ev.type)
            if ev.type == "error": print("ERR", ev.code, getattr(ev,"message",""))
        svc.conn.close()
        print(qid, item["question_type"], [c["stage"] for c in cap.calls], types[-1],
              [len(c["messages"][0]["content"]) for c in cap.calls])
        out.append({"id": qid, "question_type": item["question_type"], "question": item["question"],
                    "calls": cap.calls})
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


main()

```

### diag.py

```python
"""Latency diagnostic: stream captured pipeline requests straight to the providers.

Reads requests.json (made by capture.py), loads keys inside this process only, writes one JSON
row per call to rows.jsonl. Never prints or stores a key. Sequential calls, one backoff on 429/5xx.
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

import httpx

sys.path.insert(0, os.path.dirname(__file__))
import envload

envload.load()

HERE = os.path.dirname(__file__)
ROWS = os.path.join(HERE, "rows.jsonl")
BUDGET_USD = 0.45
# USD / 1M tokens, from eval/prices.yaml (as_of 2026-11-05). DeepSeek uses the tier of the call time.
PRICE = {
    "deepseek-flash": {"peak": (0.30, 1.20), "off_peak": (0.15, 0.60)},
    "gpt-5.4-nano": {"all": (0.20, 1.25)},
}
KEYRE = re.compile(r"sk-[A-Za-z0-9*_\-]{4,}")

TARGETS = {
    "deepseek": ("https://api.deepseek.com/v1/chat/completions", "DEEPSEEK_API_KEY", "deepseek-flash"),
    "openai": ("https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY", "gpt-5.4-nano"),
}
# variant -> (target, extra top-level body fields). (a) is the adapter payload unchanged.
VARIANTS = {
    "a_flash_adapter": ("deepseek", {}),
    "b_flash_thinking_disabled": ("deepseek", {"thinking": {"type": "disabled"}}),
    "b2_flash_effort_low": ("deepseek", {"reasoning_effort": "low"}),
    "c_gpt54nano": ("openai", {}),
}


def is_peak(dt):
    return dt.weekday() < 5 and (1 <= dt.hour < 4 or 6 <= dt.hour < 10)


def sanitize(text):
    return KEYRE.sub("<redacted>", " ".join(str(text).split()))[:300]


def cost_of(model, usage, dt):
    if not usage:
        return 0.0
    p = PRICE[model]
    pin, pout = p["all"] if "all" in p else p["peak" if is_peak(dt) else "off_peak"]
    return (usage.get("prompt_tokens", 0) * pin + usage.get("completion_tokens", 0) * pout) / 1e6


def one_call(variant, req_id, stage, rep, messages, max_tokens, attempt=1):
    target, extra = VARIANTS[variant]
    url, key_env, model = TARGETS[target]
    body = {"model": model, "messages": messages, "temperature": 0, "stream": True,
            "stream_options": {"include_usage": True}}
    if max_tokens is not None:
        body["max_tokens" if target == "deepseek" else "max_completion_tokens"] = max_tokens
    body.update(extra)
    headers = {"Authorization": "Bearer " + os.environ[key_env], "Accept": "text/event-stream"}
    start_dt = datetime.now(timezone.utc)
    row = {"variant": variant, "model": model, "request_id": req_id, "stage": stage, "rep": rep,
           "attempt": attempt, "start_utc": start_dt.isoformat(timespec="seconds"),
           "weekday": start_dt.strftime("%a"), "peak_hours": is_peak(start_dt),
           "request_extra_fields": extra, "status": None, "error": None}
    t0 = time.perf_counter()
    first_any = first_content = None
    content_chars = reasoning_chars = 0
    usage = None
    finish = None
    try:
        with httpx.Client(timeout=120.0) as c:
            with c.stream("POST", url, json=body, headers=headers) as r:
                row["status"] = r.status_code
                if r.status_code != 200:
                    r.read()
                    row["error"] = sanitize(r.text)
                else:
                    for line in r.iter_lines():
                        line = line.strip()
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        ch = json.loads(data)
                        if ch.get("usage"):
                            usage = ch["usage"]
                        for choice in ch.get("choices") or []:
                            if choice.get("finish_reason"):
                                finish = choice["finish_reason"]
                            d = choice.get("delta") or {}
                            now = time.perf_counter() - t0
                            rc, ct = d.get("reasoning_content"), d.get("content")
                            if rc:
                                reasoning_chars += len(rc)
                                first_any = first_any if first_any is not None else now
                            if ct:
                                content_chars += len(ct)
                                first_any = first_any if first_any is not None else now
                                first_content = first_content if first_content is not None else now
    except Exception as exc:  # network/timeouts
        row["error"] = sanitize(f"{type(exc).__name__}: {exc}")
    total = time.perf_counter() - t0
    row.update(ttft_any_s=first_any, ttft_content_s=first_content, total_s=round(total, 3),
               content_chars=content_chars, reasoning_chars=reasoning_chars,
               finish_reason=finish, usage=usage)
    if usage:
        det = usage.get("completion_tokens_details") or {}
        comp = usage.get("completion_tokens", 0)
        row["prompt_tokens"] = usage.get("prompt_tokens")
        row["completion_tokens"] = comp
        row["reasoning_tokens"] = det.get("reasoning_tokens")
        row["cache_hit_tokens"] = usage.get("prompt_cache_hit_tokens",
                                            (usage.get("prompt_tokens_details") or {}).get("cached_tokens"))
        decode = total - (first_any or 0)
        row["decode_tok_per_s"] = round(comp / decode, 1) if decode > 0 else None
        row["e2e_tok_per_s"] = round(comp / total, 1) if total > 0 else None
    row["cost_usd"] = round(cost_of(model, usage, start_dt), 6)
    return row


STOPPED = set()
SPENT = 0.0


def run(variant, req_id, stage, rep, messages, max_tokens):
    global SPENT
    if variant in STOPPED:
        return
    if SPENT > BUDGET_USD:
        print("BUDGET STOP"); sys.exit(0)
    row = one_call(variant, req_id, stage, rep, messages, max_tokens)
    if row["status"] == 429 or (row["status"] or 0) >= 500:
        SPENT += row["cost_usd"]
        open(ROWS, "a", encoding="utf-8").write(json.dumps(row, ensure_ascii=False) + "\n")
        time.sleep(30)
        row = one_call(variant, req_id, stage, rep, messages, max_tokens, attempt=2)
        if row["status"] == 429 or (row["status"] or 0) >= 500:
            STOPPED.add(variant)
            row["note"] = "variant stopped after second 429/5xx"
    SPENT += row["cost_usd"]
    open(ROWS, "a", encoding="utf-8").write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f'{row["start_utc"][11:19]} {variant:26s} {req_id:12s} {stage:10s} r{rep} st={row["status"]} '
          f'any={row["ttft_any_s"] and round(row["ttft_any_s"],1)} content={row["ttft_content_s"] and round(row["ttft_content_s"],1)} '
          f'tot={row["total_s"]} comp={row.get("completion_tokens")} reas={row.get("reasoning_tokens")} '
          f'${row["cost_usd"]:.4f} total${SPENT:.3f} {row["error"] or ""}', flush=True)


def main():
    reqs = json.load(open(os.path.join(HERE, "requests.json"), encoding="utf-8"))
    by = {r["id"]: {c["stage"]: c for c in r["calls"]} for r in reqs}
    ids = [r["id"] for r in reqs]

    def go(variant, rid, stage, rep):
        c = by[rid][stage]
        run(variant, rid, stage, rep, c["messages"], c["max_tokens"])

    # 1. generate (claims prompt): a, b, c interleaved, 2 reps
    for rid in ids:
        for rep in (1, 2):
            for v in ("a_flash_adapter", "b_flash_thinking_disabled", "c_gpt54nano"):
                go(v, rid, "claims", rep)
    # 2. split on (a) x2, and (b) x1 for comparison
    for rid in ids:
        go("a_flash_adapter", rid, "split", 1)
        go("a_flash_adapter", rid, "split", 2)
        go("b_flash_thinking_disabled", rid, "split", 1)
    # 3. second sequential generate call of V0 (exceptions prompt): a and b once
    for rid in ids:
        go("a_flash_adapter", rid, "exceptions", 1)
        go("b_flash_thinking_disabled", rid, "exceptions", 1)
    # 4. reasoning_effort=low, claims, once
    for rid in ids:
        go("b2_flash_effort_low", rid, "claims", 1)
    print("DONE spent", round(SPENT, 4))


main()

```

### analyze.py

```python
import json, statistics as st, collections, os
H = os.path.dirname(__file__)
rows = [json.loads(l) for l in open(os.path.join(H, "rows.jsonl"), encoding="utf-8")]
# drop accidental duplicate rows (same variant/request/stage/rep/attempt, keep the first started)
seen, uniq = set(), []
for r in rows:
    k = (r["variant"], r["request_id"], r["stage"], r["rep"], r["attempt"])
    if k in seen:
        continue
    seen.add(k); uniq.append(r)
rows = uniq
ok = [r for r in rows if r["status"] == 200 and not r["error"]]


def pct(v, p):
    v = sorted(v)
    import math
    return v[max(0, math.ceil(p * len(v)) - 1)] if v else None


def f(x, d=1):
    return "-" if x is None else f"{x:.{d}f}"


groups = collections.defaultdict(list)
for r in ok:
    groups[(r["stage"], r["variant"])].append(r)
print("| stage | variant | n | ttft any p50 | ttft content p50 | total p50 | total p95 | total max | completion tok p50 | reasoning tok p50 | decode tok/s p50 | cost $ |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for (stage, var), g in sorted(groups.items()):
    g_ = lambda k: [x[k] for x in g if x.get(k) is not None]
    print(f"| {stage} | {var} | {len(g)} | {f(st.median(g_('ttft_any_s')))} | {f(st.median(g_('ttft_content_s')))} | "
          f"{f(st.median(g_('total_s')))} | {f(pct(g_('total_s'),.95))} | {f(max(g_('total_s')))} | "
          f"{f(st.median(g_('completion_tokens')),0)} | {f(st.median(g_('reasoning_tokens')) if g_('reasoning_tokens') else None,0)} | "
          f"{f(st.median(g_('decode_tok_per_s')))} | {sum(x['cost_usd'] for x in g):.4f} |")
print()
print("failures:", [(r["variant"], r["request_id"], r["stage"], r["status"], r["error"]) for r in rows if r not in ok])
print("total cost", round(sum(r["cost_usd"] for r in rows), 4), "rows", len(rows))
print("peak calls", sum(r["peak_hours"] for r in rows), "of", len(rows), "span", rows[0]["start_utc"], rows[-1]["start_utc"])

```
