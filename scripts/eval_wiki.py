"""Wiki 检索评估：hit@3 + 引用 id。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))

import wiki_agent  # noqa: E402

CASES = [
    ("LEFT JOIN 为什么多行", "s10"),
    ("窗口函数怎么做排名", "s22"),
    ("GROUP BY 和 HAVING 的区别", "s8"),
    ("NULL 怎么比较", "s5"),
    ("DISTINCT 去重", "s4"),
    ("日期函数怎么算天数", "s21"),
    ("电商库有哪些表", "ds_shop"),
    ("贷款逾期怎么算", "ds_loan"),
    ("语法错误怎么办", "err_syntax"),
    ("只允许一条语句", "err_multi"),
    ("每个类目有多少商品", "s7"),
    ("只读 不能修改数据", "err_permission"),
]


def main() -> int:
    hits = 0
    for query, expected in CASES:
        results = wiki_agent.search(query, 3)
        ids = [h["id"] for h in results]
        ok = expected in ids
        hits += 1 if ok else 0
        print(f"{'PASS' if ok else 'MISS'} | {query} -> {ids} (期望 {expected})")
    rate = hits / len(CASES)
    print(f"\nhit@3 = {hits}/{len(CASES)} = {rate:.0%}")
    return 0 if rate >= 0.8 else 1


if __name__ == "__main__":
    raise SystemExit(main())
