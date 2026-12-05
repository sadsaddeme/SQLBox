r"""Wiki 卡片巡检：结构 + 与 wiki.db 一致性 + 卡片里的 SQL 能否在对应数据集跑通。

用法：
    .\.venv\Scripts\python.exe scripts\lint_wiki_cards.py
退出码：0 = 全部通过；1 = 有 FAIL（EMPTY 只告警）。
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))

import datasets  # noqa: E402

CARDS = ROOT / "wiki" / "cards.json"
DB = ROOT / "wiki" / "wiki.db"

REQUIRED = {"id", "type", "title", "topic", "dataset", "body"}
PLACEHOLDER = ("表名", "列1", "列2", "条件", "默认值", "字段", "子串", "起始位置", "分隔符")


def statements(block: str) -> list[str]:
    block = re.sub(r"--[^\n]*", "", block)
    return [s.strip() for s in block.split(";") if s.strip()]


def run(sql: str, dataset: str):
    conn = sqlite3.connect(f"file:{datasets.db_path(dataset)}?mode=ro", uri=True)
    try:
        return len(conn.execute(sql).fetchall()), ""
    except Exception as exc:  # noqa: BLE001
        return 0, f"{type(exc).__name__}: {exc}"
    finally:
        conn.close()


def main() -> int:
    cards = json.loads(CARDS.read_text(encoding="utf-8"))["cards"]
    fails: list[str] = []
    warns: list[str] = []

    ids = [c.get("id") for c in cards]
    if len(ids) != len(set(ids)):
        fails.append(f"重复 id: {sorted({i for i in ids if ids.count(i) > 1})}")
    for c in cards:
        missing = REQUIRED - set(c)
        if missing:
            fails.append(f"{c.get('id')} 缺字段 {sorted(missing)}")

    if DB.exists():
        conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        try:
            rows = {
                r[0]: r[1:]
                for r in conn.execute("SELECT id,title,topic,dataset,body FROM cards_fts")
            }
        finally:
            conn.close()
        for c in cards:
            got = rows.get(c["id"])
            if got is None:
                fails.append(f"{c['id']} 不在 wiki.db 里（需要 rebuild）")
                continue
            want = (c["title"], c["topic"], c["dataset"], c["body"])
            if tuple(got) != want:
                fails.append(f"{c['id']} 与 wiki.db 不一致（需要 rebuild）")
        for cid in set(rows) - set(ids):
            warns.append(f"wiki.db 里有卡片文件没有的 id: {cid}")
    else:
        warns.append("wiki.db 不存在")

    for c in cards:
        if c["type"] != "concept":
            continue
        dataset = c.get("dataset") or "shop"
        for block in re.findall(r"```sql\n(.*?)```", c["body"], re.S):
            for i, sql in enumerate(statements(block)):
                if any(p in sql for p in PLACEHOLDER):
                    continue
                n, err = run(sql, dataset)
                if err:
                    fails.append(f"{c['id']} 第{i+1}句报错 [{dataset}]: {err} | {sql[:70]}")
                elif n == 0:
                    warns.append(f"{c['id']} 第{i+1}句返回空 [{dataset}]: {sql[:70]}")

    for w in warns:
        print(f"WARN  {w}")
    for f in fails:
        print(f"FAIL  {f}")
    print(f"\n{len(cards)} 张卡：FAIL={len(fails)} WARN={len(warns)}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
