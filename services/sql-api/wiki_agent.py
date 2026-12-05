"""Wiki 检索：FTS5 召回 + IDF 加权（英文词/中文二元组），返回带 id 的片段。"""
from __future__ import annotations

import math
import re
import sqlite3
from collections import Counter

import wiki_build

DB = wiki_build.DB


def ensure() -> None:
    if not DB.exists():
        wiki_build.build()


def _terms(query: str) -> tuple[list[str], list[str]]:
    ascii_terms = re.findall(r"[A-Za-z_]{2,}", query.lower())
    zh_terms: list[str] = []
    for seg in re.findall(r"[\u4e00-\u9fff]+", query):
        if len(seg) == 1:
            continue
        zh_terms.extend(seg[i:i + 2] for i in range(len(seg) - 1))
    return ascii_terms, zh_terms


def _fts_ids(conn: sqlite3.Connection, terms: list[str]) -> set[str]:
    if not terms:
        return set()
    match = " OR ".join(f'"{t}"' for t in terms)
    try:
        return {r[0] for r in conn.execute("SELECT id FROM cards_fts WHERE cards_fts MATCH ?", (match,))}
    except sqlite3.OperationalError:
        return set()


def _idf(docs: list[str], terms: list[str]) -> dict[str, float]:
    total = len(docs) or 1
    df = Counter()
    for term in set(terms):
        df[term] = sum(1 for doc in docs if term in doc)
    return {term: math.log((total + 1) / (df[term] + 1)) + 1 for term in set(terms)}


def search(query: str, k: int = 3) -> list[dict]:
    q = (query or "").strip()
    if not q:
        return []
    ensure()
    ascii_terms, zh_terms = _terms(q)

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT id, title, topic, dataset, body FROM cards_fts").fetchall()
        fts_hits = _fts_ids(conn, ascii_terms)
    finally:
        conn.close()

    docs = [f"{r[1]} {r[4]}".lower() for r in rows]
    idf = _idf(docs, ascii_terms + zh_terms)
    max_idf = max(idf.values()) if idf else 1.0

    scored: list[tuple[float, tuple]] = []
    for (rid, title, topic, dataset, body), doc in zip(rows, docs):
        score = 0.0
        for term in ascii_terms:
            weight = idf.get(term, 1.0) / max_idf
            if term in title.lower():
                score += 3 * weight
            if term in doc:
                score += 1 * weight
        for term in zh_terms:
            weight = idf.get(term, 1.0) / max_idf
            if term in title:
                score += 2 * weight
            if term in doc:
                score += 0.6 * weight
        if rid in fts_hits:
            score += 1.0
        if score > 0:
            scored.append((score, (rid, title, topic, dataset, body)))

    scored.sort(key=lambda item: -item[0])
    return [
        {
            "id": rid,
            "title": title,
            "topic": topic,
            "dataset": dataset,
            "snippet": _snippet(body, ascii_terms, zh_terms),
            "score": round(score, 2),
        }
        for score, (rid, title, topic, dataset, body) in scored[:k]
    ]


def _snippet(body: str, ascii_terms: list[str], zh_terms: list[str], width: int = 60) -> str:
    text = body.replace("\n", " ")
    for term in ascii_terms + zh_terms:
        idx = text.lower().find(term.lower())
        if idx >= 0:
            start = max(0, idx - width)
            end = min(len(text), idx + len(term) + width)
            return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")
    return text[:120]


def stats() -> dict:
    ensure()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        total = conn.execute("SELECT COUNT(*) FROM cards_fts").fetchone()[0]
        return {"cards": total, "db": str(DB)}
    finally:
        conn.close()


def citations(hits: list[dict]) -> list[str]:
    return [f"[{h['id']}] {h['title']}" for h in hits]


def card_for_error(error_type: str) -> str | None:
    return wiki_build.ERROR_CARD_BY_TYPE.get(error_type)
