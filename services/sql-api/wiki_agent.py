"""Wiki 检索：英文用 FTS5(trigram)，中文用二元组打分，返回带 id 的片段。"""
from __future__ import annotations

import re
import sqlite3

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


def search(query: str, k: int = 3) -> list[dict]:
    q = (query or "").strip()
    if not q:
        return []
    ensure()
    ascii_terms, zh_terms = _terms(q)

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT id, title, topic, dataset, body FROM cards_fts"
        ).fetchall()
    finally:
        conn.close()

    scored: list[tuple[float, tuple]] = []
    for rid, title, topic, dataset, body in rows:
        title_l, body_l = title.lower(), body.lower()
        score = 0.0
        for term in ascii_terms:
            if term in title_l:
                score += 3
            if term in body_l:
                score += 1
        for term in zh_terms:
            if term in title:
                score += 2
            if term in body:
                score += 0.6
        if score > 0:
            scored.append((score, (rid, title, topic, dataset, body)))

    scored.sort(key=lambda item: -item[0])
    hits: list[dict] = []
    for score, (rid, title, topic, dataset, body) in scored[:k]:
        hits.append({
            "id": rid,
            "title": title,
            "topic": topic,
            "dataset": dataset,
            "snippet": _snippet(body, ascii_terms, zh_terms),
            "score": round(score, 2),
        })
    return hits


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
