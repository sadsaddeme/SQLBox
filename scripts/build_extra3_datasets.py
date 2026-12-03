"""第 8-10 套数据集：银行 / 航班 / 餐饮，并追加练习题。"""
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

SCHEMAS = {
    "bank": """
    DROP TABLE IF EXISTS transactions; DROP TABLE IF EXISTS accounts;
    CREATE TABLE accounts (id INTEGER PRIMARY KEY, customer TEXT NOT NULL, city TEXT NOT NULL, type TEXT NOT NULL);
    CREATE TABLE transactions (id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id), amount INTEGER NOT NULL, kind TEXT NOT NULL, created_at TEXT NOT NULL);
    """,
    "flights": """
    DROP TABLE IF EXISTS tickets; DROP TABLE IF EXISTS flights;
    CREATE TABLE flights (id INTEGER PRIMARY KEY, route TEXT NOT NULL, airline TEXT NOT NULL, price_base INTEGER NOT NULL);
    CREATE TABLE tickets (id INTEGER PRIMARY KEY, flight_id INTEGER NOT NULL REFERENCES flights(id), price INTEGER NOT NULL, booked_at TEXT NOT NULL);
    """,
    "restaurant": """
    DROP TABLE IF EXISTS order_items; DROP TABLE IF EXISTS orders;
    CREATE TABLE orders (id INTEGER PRIMARY KEY, waiter TEXT NOT NULL, amount INTEGER NOT NULL, created_at TEXT NOT NULL);
    CREATE TABLE order_items (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id), dish TEXT NOT NULL, category TEXT NOT NULL, price INTEGER NOT NULL, qty INTEGER NOT NULL);
    """,
}

ACCOUNTS = [
    (1, "陈明", "北京", "储蓄"), (2, "林芳", "上海", "信用"), (3, "王强", "深圳", "储蓄"),
    (4, "赵敏", "北京", "信用"), (5, "刘洋", "上海", "储蓄"), (6, "周涛", "深圳", "信用"),
    (7, "吴静", "北京", "储蓄"), (8, "孙悦", "上海", "信用"), (9, "马超", "深圳", "储蓄"),
    (10, "郑爽", "北京", "信用"),
]
TRANSACTIONS = [
    (i, (i % 8) + 1, 120 + (i * 137) % 1900, "消费" if i % 3 else "转账", f"2024-{(i % 6) + 1:02d}-{(i % 20) + 1:02d}")
    for i in range(1, 26)
]

FLIGHTS = [
    (1, "北京-上海", "国航", 800), (2, "北京-广州", "南航", 1200),
    (3, "上海-深圳", "东航", 900), (4, "成都-北京", "川航", 700),
    (5, "杭州-上海", "吉祥", 500), (6, "北京-深圳", "国航", 1500),
    (7, "广州-成都", "南航", 850), (8, "西安-北京", "海航", 650),
]
TICKETS = [
    (i, (i % 7) + 1, 380 + (i * 97) % 1200, f"2024-0{(i % 9) + 1}-{(i % 20) + 1:02d}")
    for i in range(1, 21)
]

ORDERS = [
    (i, ["小王", "小李", "小张"][i % 3], 60 + (i * 53) % 300, f"2024-07-{(i % 20) + 1:02d}")
    for i in range(1, 21)
]
ITEMS = []
for i in range(1, 21):
    for j, (dish, cat, price, qty) in enumerate([
        ("牛肉面", "主食", 38, 1), ("可乐", "饮品", 8, 2),
        ("提拉米苏", "甜点", 28, 1), ("炒饭", "主食", 32, 1),
    ]):
        if (i + j) % 3 != 0:
            ITEMS.append((len(ITEMS) + 1, i, dish, cat, price, qty))


def build(name: str, schema: str, inserts: list[tuple[str, list]]) -> None:
    db = DATA / f"{name}.db"
    if db.exists():
        db.unlink()
    conn = sqlite3.connect(db)
    try:
        conn.executescript(schema)
        for sql, rows in inserts:
            conn.executemany(sql, rows)
        conn.commit()
        print(name, "ok")
    finally:
        conn.close()


def ex(dataset, topic, diff, q, sql, hints):
    return {"dataset": dataset, "topic": topic, "difficulty": diff, "question": q,
            "reference_sql": sql, "hints": hints, "order_matters": "order by" in sql.lower()}


def exercises() -> list[dict]:
    out = []
    # 银行
    out += [
        ex("bank", "SELECT / WHERE", 1, "查询所有账户的客户姓名和城市。",
           "SELECT customer, city FROM accounts;", ["表是 accounts。", "两列：customer、city。", "SELECT customer, city FROM accounts;"]),
        ex("bank", "SELECT / WHERE", 2, "查询金额高于 500 的交易 id 和金额。",
           "SELECT id, amount FROM transactions WHERE amount > 500;", ["过滤用 WHERE。", "金额列 amount。", "WHERE amount > 500。"]),
        ex("bank", "GROUP BY / HAVING", 2, "统计每个城市的账户数，按数量降序。",
           "SELECT city, COUNT(*) AS cnt FROM accounts GROUP BY city ORDER BY cnt DESC;", ["按 city 分组。", "COUNT(*) 数账户。", "GROUP BY city。"]),
        ex("bank", "JOIN", 3, "查询每个账户的交易总额（客户名、总额），按总额降序。",
           "SELECT a.customer, SUM(t.amount) AS total FROM transactions t JOIN accounts a ON a.id = t.account_id GROUP BY a.id, a.customer ORDER BY total DESC;", ["交易表连账户表。", "SUM(amount)。", "GROUP BY a.id, a.customer。"]),
        ex("bank", "GROUP BY / HAVING", 3, "查询交易总额超过 2000 的客户姓名和总额。",
           "SELECT a.customer, SUM(t.amount) AS total FROM transactions t JOIN accounts a ON a.id = t.account_id GROUP BY a.id, a.customer HAVING SUM(t.amount) > 2000;", ["先按客户汇总。", "过滤组用 HAVING。", "HAVING SUM(t.amount) > 2000。"]),
        ex("bank", "ORDER BY / LIMIT", 2, "查询金额最高的 5 笔交易的 id 和金额。",
           "SELECT id, amount FROM transactions ORDER BY amount DESC, id ASC LIMIT 5;", ["按金额降序。", "并列用 id。", "ORDER BY amount DESC LIMIT 5。"]),
        ex("bank", "JOIN", 3, "统计每个城市的交易总额，按总额降序。",
           "SELECT a.city, SUM(t.amount) AS total FROM transactions t JOIN accounts a ON a.id = t.account_id GROUP BY a.city ORDER BY total DESC;", ["交易连账户取城市。", "SUM(amount)。", "GROUP BY a.city。"]),
        ex("bank", "JOIN", 3, "查询没有交易记录的客户姓名。",
           "SELECT a.customer FROM accounts a LEFT JOIN transactions t ON t.account_id = a.id WHERE t.id IS NULL ORDER BY a.id;", ["LEFT JOIN 保留所有账户。", "没交易的在右表是 NULL。", "WHERE t.id IS NULL。"]),
        ex("bank", "子查询", 3, "统计金额高于整体平均金额的交易数。",
           "SELECT COUNT(*) AS cnt FROM transactions WHERE amount > (SELECT AVG(amount) FROM transactions);", ["先算平均金额。", "用子查询。", "WHERE amount > (SELECT AVG(amount) FROM transactions)。"]),
        ex("bank", "函数与 CASE", 3, "按金额段统计交易数：大额（≥1000）、中额（500-999）、小额（<500）。",
           "SELECT CASE WHEN amount >= 1000 THEN '大额' WHEN amount >= 500 THEN '中额' ELSE '小额' END AS band, COUNT(*) AS cnt FROM transactions GROUP BY band ORDER BY cnt DESC;", ["CASE WHEN 分档。", "阈值 1000/500。", "GROUP BY band。"]),
    ]
    # 航班
    out += [
        ex("flights", "SELECT / WHERE", 1, "查询所有航线和航空公司。",
           "SELECT route, airline FROM flights;", ["表是 flights。", "两列：route、airline。", "SELECT route, airline FROM flights;"]),
        ex("flights", "SELECT / WHERE", 2, "查询票价高于 800 的机票 id 和价格。",
           "SELECT id, price FROM tickets WHERE price > 800;", ["过滤用 WHERE。", "价格列 price。", "WHERE price > 800。"]),
        ex("flights", "GROUP BY / HAVING", 2, "统计每个航空公司的机票数，按数量降序。",
           "SELECT f.airline, COUNT(*) AS cnt FROM tickets t JOIN flights f ON f.id = t.flight_id GROUP BY f.airline ORDER BY cnt DESC;", ["机票连航班。", "按航空公司分组。", "GROUP BY f.airline。"]),
        ex("flights", "GROUP BY / HAVING", 3, "查询每个航线的平均票价（保留 1 位小数），按平均票价降序。",
           "SELECT f.route, ROUND(AVG(t.price), 1) AS avg_price FROM tickets t JOIN flights f ON f.id = t.flight_id GROUP BY f.id, f.route ORDER BY avg_price DESC;", ["平均票价 AVG(price)。", "连 flights 取航线。", "GROUP BY f.id, f.route。"]),
        ex("flights", "GROUP BY / HAVING", 3, "查询平均票价高于 900 的航线。",
           "SELECT f.route, ROUND(AVG(t.price), 1) AS avg_price FROM tickets t JOIN flights f ON f.id = t.flight_id GROUP BY f.id, f.route HAVING AVG(t.price) > 900;", ["过滤组用 HAVING。", "HAVING AVG(t.price) > 900。", "先连表再分组。"]),
        ex("flights", "ORDER BY / LIMIT", 2, "查询票价最高的 5 张机票 id 和价格。",
           "SELECT id, price FROM tickets ORDER BY price DESC, id ASC LIMIT 5;", ["按价格降序。", "取前 5。", "ORDER BY price DESC LIMIT 5。"]),
        ex("flights", "JOIN", 3, "统计每个航空公司的机票总收入，按收入降序。",
           "SELECT f.airline, SUM(t.price) AS total FROM tickets t JOIN flights f ON f.id = t.flight_id GROUP BY f.airline ORDER BY total DESC;", ["收入是 SUM(price)。", "按航空公司分组。", "GROUP BY f.airline。"]),
        ex("flights", "JOIN", 3, "查询没有任何机票的航线。",
           "SELECT f.route FROM flights f LEFT JOIN tickets t ON t.flight_id = f.id WHERE t.id IS NULL ORDER BY f.id;", ["LEFT JOIN 保留所有航线。", "没机票的在右表是 NULL。", "WHERE t.id IS NULL。"]),
        ex("flights", "子查询", 3, "统计票价高于整体平均票价的机票数。",
           "SELECT COUNT(*) AS cnt FROM tickets WHERE price > (SELECT AVG(price) FROM tickets);", ["先算平均票价。", "子查询。", "WHERE price > (SELECT AVG(price) FROM tickets)。"]),
        ex("flights", "GROUP BY / HAVING", 2, "按月统计机票数，按月份升序。",
           "SELECT substr(booked_at, 1, 7) AS ym, COUNT(*) AS cnt FROM tickets GROUP BY ym ORDER BY ym;", ["截取月份。", "按月份分组。", "GROUP BY substr(booked_at,1,7)。"]),
    ]
    # 餐饮
    out += [
        ex("restaurant", "SELECT / WHERE", 1, "查询所有订单的 id 和金额。",
           "SELECT id, amount FROM orders;", ["表是 orders。", "两列：id、amount。", "SELECT id, amount FROM orders;"]),
        ex("restaurant", "SELECT / WHERE", 2, "查询金额高于 200 的订单 id 和金额。",
           "SELECT id, amount FROM orders WHERE amount > 200;", ["过滤用 WHERE。", "金额列 amount。", "WHERE amount > 200。"]),
        ex("restaurant", "GROUP BY / HAVING", 2, "统计每个服务员的订单数，按数量降序。",
           "SELECT waiter, COUNT(*) AS cnt FROM orders GROUP BY waiter ORDER BY cnt DESC;", ["按服务员分组。", "COUNT(*) 数订单。", "GROUP BY waiter。"]),
        ex("restaurant", "JOIN", 3, "统计每个菜品分类的销售额，按销售额降序。",
           "SELECT oi.category, SUM(oi.price * oi.qty) AS revenue FROM order_items oi GROUP BY oi.category ORDER BY revenue DESC;", ["销售额 = 单价 × 数量。", "SUM(price*qty)。", "GROUP BY category。"]),
        ex("restaurant", "GROUP BY / HAVING", 3, "查询销售额超过 500 的菜品分类和销售额。",
           "SELECT oi.category, SUM(oi.price * oi.qty) AS revenue FROM order_items oi GROUP BY oi.category HAVING SUM(oi.price * oi.qty) > 500;", ["先按分类汇总。", "过滤组用 HAVING。", "HAVING SUM(price*qty) > 500。"]),
        ex("restaurant", "ORDER BY / LIMIT", 2, "查询价格最高的 5 个菜品（菜名、价格）。",
           "SELECT dish, price FROM order_items ORDER BY price DESC, id ASC LIMIT 5;", ["按价格降序。", "取前 5。", "ORDER BY price DESC LIMIT 5。"]),
        ex("restaurant", "JOIN", 3, "查询每笔订单的菜品数，按菜品数降序。",
           "SELECT o.id, COUNT(*) AS kinds FROM orders o JOIN order_items oi ON oi.order_id = o.id GROUP BY o.id ORDER BY kinds DESC, o.id ASC;", ["订单连明细。", "数明细条数。", "GROUP BY o.id。"]),
        ex("restaurant", "JOIN", 3, "统计每个服务员的销售额，按销售额降序。",
           "SELECT o.waiter, SUM(oi.price * oi.qty) AS revenue FROM orders o JOIN order_items oi ON oi.order_id = o.id GROUP BY o.waiter ORDER BY revenue DESC;", ["订单连明细取服务员。", "SUM(price*qty)。", "GROUP BY o.waiter。"]),
        ex("restaurant", "GROUP BY / HAVING", 3, "查询订单金额最高的服务员。",
           "SELECT waiter FROM orders GROUP BY waiter ORDER BY SUM(amount) DESC, waiter ASC LIMIT 1;", ["按服务员汇总金额。", "排序取第一。", "ORDER BY SUM(amount) DESC LIMIT 1。"]),
        ex("restaurant", "函数与 CASE", 3, "按订单金额分档统计订单数：高（≥250）、中（150-249）、低（<150）。",
           "SELECT CASE WHEN amount >= 250 THEN '高' WHEN amount >= 150 THEN '中' ELSE '低' END AS band, COUNT(*) AS cnt FROM orders GROUP BY band ORDER BY cnt DESC;", ["CASE WHEN 分档。", "阈值 250/150。", "GROUP BY band。"]),
    ]
    return out


def main() -> None:
    build("bank", SCHEMAS["bank"], [
        ("INSERT INTO accounts VALUES (?,?,?,?)", ACCOUNTS),
        ("INSERT INTO transactions VALUES (?,?,?,?,?)", TRANSACTIONS),
    ])
    build("flights", SCHEMAS["flights"], [
        ("INSERT INTO flights VALUES (?,?,?,?)", FLIGHTS),
        ("INSERT INTO tickets VALUES (?,?,?,?)", TICKETS),
    ])
    build("restaurant", SCHEMAS["restaurant"], [
        ("INSERT INTO orders VALUES (?,?,?,?)", ORDERS),
        ("INSERT INTO order_items VALUES (?,?,?,?,?,?)", ITEMS),
    ])

    path = DATA / "exercises.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload["exercises"]
    seen = {(e.get("dataset", "shop"), re.sub(r"\d+", "?", e["reference_sql"].lower())) for e in items}
    counters: dict[str, int] = {}

    for item in exercises():
        key = (item["dataset"], re.sub(r"\d+", "?", item["reference_sql"].lower()))
        if key in seen:
            continue
        try:
            r = sandbox.run_sql(item["reference_sql"], item["dataset"])
            r2 = sandbox.run_sql(item["reference_sql"], item["dataset"])
        except Exception as exc:  # noqa: BLE001
            print("FAIL", item["dataset"], item["question"][:16], exc)
            continue
        if r["row_count"] == 0 or r["rows"] != r2["rows"]:
            print("EMPTY", item["dataset"], item["question"][:18])
            continue
        prefix = {"bank": "bnk", "flights": "flt", "restaurant": "res"}[item["dataset"]]
        counters[prefix] = counters.get(prefix, 0) + 1
        item["id"] = f"{prefix}_{counters[prefix]:02d}"
        items.append(item)
        seen.add(key)

    order = ["shop", "school", "hr", "movie", "hospital", "logistics", "library", "bank", "flights", "restaurant"]
    items.sort(key=lambda e: (order.index(e.get("dataset", "shop")), e["difficulty"], e["id"]))
    payload["exercises"] = items
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    from collections import Counter
    print("total", len(items), dict(Counter(e.get("dataset", "shop") for e in items)))


if __name__ == "__main__":
    main()
