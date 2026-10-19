"""Shared helpers for the Article-cluster split (PRD FR-30, addendum E1).

Edges between questions (union-find):
  (a) shared gold (law_id, article_id)  - evidence, parts[].evidence, exception_article
  (b) paraphrase_of
  (c) same follow-up conversation (id prefix before '#')
  (d) near-duplicate question text (token Jaccard >= 0.85)
  (e) same ALQAC original id (provenance.alqac_refs) in different master items
  (f) extension: 'alqac_*:id,id' tags written by the v2 verifier (same legal fact as an ALQAC question)
"""
from __future__ import annotations

import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from textutil import norm_article_id, norm_law_id  # noqa: E402

JACCARD = 0.85
TAG_RE = re.compile(r"^alqac_[a-z_]+:(.+)$")


class UnionFind:
    def __init__(self, items):
        self.p = {i: i for i in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            # deterministic: smaller id becomes root
            if rb < ra:
                ra, rb = rb, ra
            self.p[rb] = ra


def tokens(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"\w+", unicodedata.normalize("NFC", text).lower()))


def gold_articles(q: dict) -> set[tuple[str, str]]:
    """Gold (law_id, article_id) pairs of a question: evidence, parts evidence, exception article."""
    out = set()
    evs = list(q.get("evidence") or [])
    for p in q.get("parts") or []:
        evs += p.get("evidence") or []
    if q.get("exception_article"):
        evs.append(q["exception_article"])
    for e in evs:
        out.add((norm_law_id(e["law_id"]), norm_article_id(e["article_id"])))
    return out


def conv_group(q: dict) -> str | None:
    return str(q["id"]).split("#", 1)[0] if "#" in str(q["id"]) else None


def near_duplicate_pairs(questions: list[dict], threshold: float = JACCARD) -> list[tuple[str, str, float]]:
    toks = {q["id"]: tokens(q["question"]) for q in questions}
    inv: dict[str, list[str]] = defaultdict(list)
    for i in sorted(toks):
        for t in toks[i]:
            inv[t].append(i)
    pairs = []
    for i in sorted(toks):
        common: dict[str, int] = defaultdict(int)
        for t in toks[i]:
            for j in inv[t]:
                if j > i:
                    common[j] += 1
        for j, n in common.items():
            union = len(toks[i]) + len(toks[j]) - n
            if union and n / union >= threshold:
                pairs.append((i, j, n / union))
    return sorted(pairs)


def tag_links(q: dict, known: set[str]) -> list[str]:
    out = []
    for t in q.get("tags") or []:
        m = TAG_RE.match(t)
        if m:
            out += [x for x in m.group(1).split(",") if x in known]
    return out


def build_clusters(questions: list[dict], use_tags: bool = True):
    """Return (cluster_of: id -> cluster id, edge_counts: edge kind -> number of successful merges)."""
    ids = [q["id"] for q in questions]
    known = set(ids)
    uf = UnionFind(ids)
    merges = defaultdict(int)

    def link(kind, a, b):
        if uf.find(a) != uf.find(b):
            uf.union(a, b)
            merges[kind] += 1

    by_gold: dict[tuple, str] = {}
    by_ref: dict[str, str] = {}
    by_conv: dict[str, str] = {}
    for q in sorted(questions, key=lambda x: x["id"]):
        i = q["id"]
        for g in sorted(gold_articles(q)):
            link("a_shared_gold_article", i, by_gold.setdefault(g, i))
        if q.get("paraphrase_of") in known:
            link("b_paraphrase_of", i, q["paraphrase_of"])
        c = conv_group(q)
        if c:
            link("c_conversation", i, by_conv.setdefault(c, i))
        for r in (q.get("provenance") or {}).get("alqac_refs", []):
            link("e_same_alqac_original_id", i, by_ref.setdefault(r, i))
        if use_tags:
            for j in tag_links(q, known):
                link("f_alqac_same_fact_tag", i, j)
    for a, b, _ in near_duplicate_pairs(questions):
        link("d_near_duplicate_text", a, b)

    roots = sorted({uf.find(i) for i in ids})
    cid = {r: f"cl{n:04d}" for n, r in enumerate(roots, start=1)}
    return {i: cid[uf.find(i)] for i in ids}, dict(merges)
