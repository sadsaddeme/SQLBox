"""收尾：补 2023 数据做同比，补 4 类硬题，删减电商低星冗余题。"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))
import sandbox  # noqa: E402

DATA = ROOT / "services" / "sql-api" / "data"
DB = DATA / "sqlbox.db"
SEED = DATA / "seed.sql"

# 2023 年订单，用于同比
OLD = [
    (41, 1, 300, "2023-01-10"), (42, 2, 500, "2023-01-20"), (43, 3, 200, "2023-02-05"),
    (44, 4, 700, "2023-02-18"), (45, 5, 400, "2023-03-02"), (46, 6, 150, "2023-03-15"),
    (47, 7, 600, "2023-04-08"), (48, 8, 90, "2023-04-22"), (49, 9, 250, "2023-05-06"),
    (50, 10, 800, "2023-05-19"), (51, 1, 120, "2023-01-28"), (52, 3, 450, "2023-03-30"),
]

NEW_EX = [
    {
        "id": "shop_yoy", "dataset": "shop", "topic": "窗口函数", "difficulty": 4, "order_matters": True,
        "question": "对比 2023 和 2024 年相同月份的 GMV，计算同比增长率（百分比，保留 2 位小数），按月份升序。",
        "reference_sql": (
            "WITH y AS (SELECT substr(created_at, 1, 4) AS yr, substr(created_at, 6, 2) AS mon, SUM(amount) AS gmv FROM orders GROUP BY yr, mon) "
            "SELECT mon, SUM(CASE WHEN yr = '2023' THEN gmv END) AS gmv_2023, SUM(CASE WHEN yr = '2024' THEN gmv END) AS gmv_2024, "
            "ROUND(100.0 * (SUM(CASE WHEN yr = '2024' THEN gmv END) - SUM(CASE WHEN yr = '2023' THEN gmv END)) / SUM(CASE WHEN yr = '2023' THEN gmv END), 2) AS yoy "
            "FROM y GROUP BY mon HAVING gmv_2023 IS NOT NULL AND gmv_2024 IS NOT NULL ORDER BY mon;"
        ),
        "hints": ["先按年+月汇总。", "用 CASE 把两年放到同一行。", "同比 = (今年-去年)/去年。"],
    },
    {
        "id": "app_gap", "dataset": "app", "topic": "窗口函数", "difficulty": 4, "order_matters": True,
        "question": "查询相邻两次登录间隔 3 天及以上的用户（姓名、上次登录、这次登录、间隔天数），按间隔降序。",
        "reference_sql": (
            "WITH t AS (SELECT user_id, event_date, LAG(event_date) OVER (PARTITION BY user_id ORDER BY event_date) AS prev "
            "FROM events WHERE event_type = 'login') "
            "SELECT u.name, t.prev, t.event_date, CAST(julianday(t.event_date) - julianday(t.prev) AS INTEGER) AS gap "
            "FROM t JOIN app_users u ON u.id = t.user_id "
            "WHERE t.prev IS NOT NULL AND julianday(t.event_date) - julianday(t.prev) >= 3 ORDER BY gap DESC;"
        ),
        "hints": ["用 LAG 取上一次登录。", "日期差用 julianday。", "WHERE gap >= 3。"],
    },
    {
        "id": "app_funnel", "dataset": "app", "topic": "综合案例", "difficulty": 4, "order_matters": False,
        "question": "统计浏览、加购、下单三个环节的去重用户数，以及加购率（加购/浏览）和下单率（下单/加购），比率保留 4 位小数。",
        "reference_sql": (
            "SELECT COUNT(DISTINCT CASE WHEN event_type = 'view' THEN user_id END) AS viewers, "
            "COUNT(DISTINCT CASE WHEN event_type = 'cart' THEN user_id END) AS carters, "
            "COUNT(DISTINCT CASE WHEN event_type = 'order' THEN user_id END) AS buyers, "
            "ROUND(1.0 * COUNT(DISTINCT CASE WHEN event_type = 'cart' THEN user_id END) / COUNT(DISTINCT CASE WHEN event_type = 'view' THEN user_id END), 4) AS view_to_cart, "
            "ROUND(1.0 * COUNT(DISTINCT CASE WHEN event_type = 'order' THEN user_id END) / COUNT(DISTINCT CASE WHEN event_type = 'cart' THEN user_id END), 4) AS cart_to_order "
            "FROM events;"
        ),
        "hints": ["用 CASE 把三个环节放到一行。", "COUNT(DISTINCT CASE WHEN ... THEN user_id END)。", "两个比率分别相除。"],
    },
    {
        "id": "shop_wide", "dataset": "shop", "topic": "综合案例", "difficulty": 3, "order_matters": True,
        "question": "做一张月度宽表：月份、订单数、GMV、下单用户数、客单价（保留 2 位小数）、最大单笔，按月份升序。",
        "reference_sql": (
            "SELECT substr(created_at, 1, 7) AS ym, COUNT(*) AS orders, SUM(amount) AS gmv, "
            "COUNT(DISTINCT user_id) AS buyers, ROUND(AVG(amount), 2) AS aov, MAX(amount) AS max_order "
            "FROM orders GROUP BY ym ORDER BY ym;"
        ),
        "hints": ["一行一个月。", "六个指标六个聚合。", "GROUP BY 月份。"],
    },
]


def main() -> None:
    conn = sqlite3.connect(DB)
    try:
        existing = {r[0] for r in conn.execute("SELECT id FROM orders")}
        rows = [r for r in OLD if r[0] not in existing]
        conn.executemany("INSERT INTO orders (id, user_id, amount, created_at) VALUES (?,?,?,?)", rows)
        conn.commit()
        print("orders added", len(rows))
    finally:
        conn.close()

    if rows:
        with SEED.open("a", encoding="utf-8") as fh:
            fh.write("\n-- 2023 数据（同比用）\nINSERT INTO orders (id, user_id, amount, created_at) VALUES\n")
            fh.write(",\n".join(f"  ({i}, {u}, {a}, '{d}')" for i, u, a, d in rows) + ";\n")

    path = DATA / "exercises.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload["exercises"]
    existing_ids = {e["id"] for e in items}
    added = 0
    for item in NEW_EX:
        if item["id"] in existing_ids:
            continue
        try:
            r = sandbox.run_sql(item["reference_sql"], item["dataset"])
        except Exception as exc:  # noqa: BLE001
            print("FAIL", item["id"], exc)
            continue
        if r["row_count"] == 0:
            print("EMPTY", item["id"])
            continue
        items.append(item)
        added += 1

    # 删减电商低星冗余：每个 topic 的低星题最多保留 2 道
    from collections import defaultdict

    by_topic = defaultdict(list)
    for e in items:
        if e.get("dataset") == "shop" and e.get("difficulty", 1) <= 2:
            by_topic[e["topic"]].append(e)
    drop = set()
    for topic, group in by_topic.items():
        group.sort(key=lambda e: e["id"])
        for e in group[2:]:
            drop.add(e["id"])
    items = [e for e in items if e["id"] not in drop]

    order = ["shop", "school", "hr", "movie", "hospital", "logistics", "library", "bank", "flights", "restaurant", "music", "app", "hotel", "ads", "loan"]
    items.sort(key=lambda e: (order.index(e.get("dataset", "shop")), e["difficulty"], e["id"]))
    payload["exercises"] = items
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("added", added, "dropped shop low-star", len(drop), "total", len(items))


if __name__ == "__main__":
    main()
