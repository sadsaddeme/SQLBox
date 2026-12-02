"""题库扩容生成器：练习 100 道、面试 150 道。

原则：
- 已有题目保留（精编），其余按当前数据参数化生成；
- 每道题生成后立刻执行 reference_sql，结果必须非空、两次一致；
- 不合格的候选直接丢弃，不会写进 json。
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))

import sandbox  # noqa: E402

DATA = ROOT / "services" / "sql-api" / "data"
EX_PATH = DATA / "exercises.json"
IV_PATH = DATA / "interview.json"

TOPIC_ORDER = ["SELECT / WHERE", "ORDER BY / LIMIT", "GROUP BY / HAVING", "JOIN", "子查询", "函数与 CASE"]
PREFIX = {
    "SELECT / WHERE": "select",
    "ORDER BY / LIMIT": "order",
    "GROUP BY / HAVING": "group",
    "JOIN": "join",
    "子查询": "sub",
    "函数与 CASE": "func",
}


def ok(sql: str) -> bool:
    try:
        first = sandbox.run_sql(sql)
        second = sandbox.run_sql(sql)
    except Exception:  # noqa: BLE001
        return False
    return first["row_count"] > 0 and first["rows"] == second["rows"]


# ---------------- 练习候选 ----------------

CITIES = ["北京", "上海", "深圳", "杭州"]
CATEGORIES = ["电子", "办公", "家居"]


def ex_candidates() -> list[dict]:
    out: list[dict] = []

    def add(topic, difficulty, question, sql, hints, order_matters=False):
        out.append({
            "topic": topic, "difficulty": difficulty, "question": question,
            "reference_sql": sql, "hints": hints,
            "order_matters": bool(order_matters and "order by" in sql.lower()),
        })

    # --- SELECT / WHERE ---
    for x in (50, 100, 200, 300, 500):
        add("SELECT / WHERE", 1, f"查询价格高于 {x} 的商品名称和价格。",
            f"SELECT name, price FROM products WHERE price > {x};",
            ["WHERE 用来过滤行。", f"条件写成 price > {x}。", "SELECT name, price FROM products WHERE 条件。"])
    for x in (100, 200, 300, 500):
        add("SELECT / WHERE", 1, f"查询金额不低于 {x} 的订单 id 和金额。",
            f"SELECT id, amount FROM orders WHERE amount >= {x};",
            ["过滤行用 WHERE。", f"条件是 amount >= {x}。", "SELECT id, amount FROM orders WHERE amount >= X。"])
    for lo, hi in ((50, 150), (200, 400), (400, 700)):
        add("SELECT / WHERE", 2, f"查询金额在 {lo} 到 {hi} 之间（含两端）的订单 id 和金额。",
            f"SELECT id, amount FROM orders WHERE amount BETWEEN {lo} AND {hi};",
            ["区间用 BETWEEN。", "BETWEEN 包含两端。", f"WHERE amount BETWEEN {lo} AND {hi}。"])
    for city in CITIES:
        add("SELECT / WHERE", 1, f"查询城市为「{city}」的用户姓名和注册时间。",
            f"SELECT name, created_at FROM users WHERE city = '{city}';",
            ["条件过滤用 WHERE。", f"城市列是 city，值是「{city}」。", f"WHERE city = '{city}'。"])
    for date in ("2024-02-01", "2024-04-01", "2024-05-01"):
        add("SELECT / WHERE", 2, f"查询 {date} 及以后注册的用户姓名和注册时间。",
            f"SELECT name, created_at FROM users WHERE created_at >= '{date}';",
            ["日期按字符串比较。", f"条件是 created_at >= '{date}'。", "WHERE created_at >= 'YYYY-MM-DD'。"])
    for cat in CATEGORIES:
        add("SELECT / WHERE", 1, f"查询「{cat}」类目下所有商品的名称和价格。",
            f"SELECT name, price FROM products WHERE category = '{cat}';",
            ["类目列是 category。", f"条件 category = '{cat}'。", f"WHERE category = '{cat}'。"])
    for prefix in ("王", "李", "张"):
        add("SELECT / WHERE", 2, f"查询姓名以「{prefix}」开头的用户姓名。",
            f"SELECT name FROM users WHERE name LIKE '{prefix}%';",
            ["模糊匹配用 LIKE。", "% 表示任意多个字符。", f"WHERE name LIKE '{prefix}%'。"])

    # --- ORDER BY / LIMIT ---
    for n in (3, 5, 7):
        add("ORDER BY / LIMIT", 1, f"查询价格最高的 {n} 个商品名称和价格。",
            f"SELECT name, price FROM products ORDER BY price DESC, id ASC LIMIT {n};",
            ["排序用 ORDER BY。", "从高到低是 DESC。", f"ORDER BY price DESC LIMIT {n}。"], True)
        add("ORDER BY / LIMIT", 1, f"查询价格最低的 {n} 个商品名称和价格。",
            f"SELECT name, price FROM products ORDER BY price ASC, id ASC LIMIT {n};",
            ["从低到高是 ASC。", "取前几行用 LIMIT。", f"ORDER BY price ASC LIMIT {n}。"], True)
    for n in (3, 5):
        add("ORDER BY / LIMIT", 2, f"查询金额最高的 {n} 笔订单的 id、用户 id 和金额。",
            f"SELECT id, user_id, amount FROM orders ORDER BY amount DESC, id ASC LIMIT {n};",
            ["按金额降序。", "并列时用 id 兜底。", f"ORDER BY amount DESC, id ASC LIMIT {n}。"], True)
        add("ORDER BY / LIMIT", 2, f"查询最近注册的 {n} 个用户的姓名和注册时间。",
            f"SELECT name, created_at FROM users ORDER BY created_at DESC, id ASC LIMIT {n};",
            ["最近注册=时间最大。", "降序 DESC。", f"ORDER BY created_at DESC LIMIT {n}。"], True)

    # --- GROUP BY / HAVING ---
    for n in (2, 3, 4):
        add("GROUP BY / HAVING", 2, f"统计每个城市的用户数，只保留用户数不少于 {n} 的城市。",
            f"SELECT city, COUNT(*) AS cnt FROM users GROUP BY city HAVING COUNT(*) >= {n};",
            ["按城市分组。", "过滤组用 HAVING。", f"HAVING COUNT(*) >= {n}。"], True)
    for x in (300, 500, 800):
        add("GROUP BY / HAVING", 3, f"查询订单总额超过 {x} 的用户姓名和总额。",
            f"SELECT u.name, SUM(o.amount) AS total FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name HAVING SUM(o.amount) > {x};",
            ["先连表再分组。", "过滤组用 HAVING。", f"HAVING SUM(o.amount) > {x}。"], True)
    for n in (3, 4):
        add("GROUP BY / HAVING", 3, f"查询订单数不少于 {n} 的用户姓名和订单数。",
            f"SELECT u.name, COUNT(*) AS orders FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name HAVING COUNT(*) >= {n};",
            ["按用户分组数订单。", "COUNT(*) 数订单。", f"HAVING COUNT(*) >= {n}。"], True)
    for cat in CATEGORIES:
        add("GROUP BY / HAVING", 2, f"统计「{cat}」类目下商品的最高价和最低价。",
            f"SELECT MAX(price) AS max_price, MIN(price) AS min_price FROM products WHERE category = '{cat}';",
            ["聚合函数 MAX/MIN。", f"先过滤 category = '{cat}'。", "SELECT MAX(price), MIN(price) FROM products WHERE ...。"])
    add("GROUP BY / HAVING", 2, "统计每个城市的订单总额，按总额降序。",
        "SELECT u.city, SUM(o.amount) AS total FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city ORDER BY total DESC;",
        ["连表后按城市分组。", "总额用 SUM。", "GROUP BY u.city ORDER BY total DESC。"], True)
    add("GROUP BY / HAVING", 2, "统计每个商品类目的商品数量，按数量降序。",
        "SELECT category, COUNT(*) AS cnt FROM products GROUP BY category ORDER BY cnt DESC;",
        ["按类目分组。", "数行数用 COUNT(*)。", "GROUP BY category ORDER BY cnt DESC。"], True)

    # --- JOIN ---
    for city in CITIES[:3]:
        add("JOIN", 2, f"查询「{city}」用户的订单 id、姓名和金额。",
            f"SELECT o.id, u.name, o.amount FROM orders o JOIN users u ON u.id = o.user_id WHERE u.city = '{city}';",
            ["订单和用户按 user_id 连接。", "连接条件 u.id = o.user_id。", f"JOIN users u ON ... WHERE u.city = '{city}'。"])
    for x in (200, 500):
        add("JOIN", 2, f"查询金额高于 {x} 的订单 id、用户名和金额。",
            f"SELECT o.id, u.name, o.amount FROM orders o JOIN users u ON u.id = o.user_id WHERE o.amount > {x};",
            ["先连表再过滤。", "金额列在 orders。", f"WHERE o.amount > {x}。"])
    add("JOIN", 2, "查询每个商品的销量（数量求和），按销量降序。",
        "SELECT p.name, SUM(oi.quantity) AS sold FROM products p JOIN order_items oi ON oi.product_id = p.id GROUP BY p.id, p.name ORDER BY sold DESC, p.id ASC;",
        ["商品和明细按 product_id 连接。", "销量是 SUM(quantity)。", "GROUP BY p.id, p.name。"], True)
    add("JOIN", 2, "查询每笔订单的商品种类数，按种类数降序。",
        "SELECT o.id, COUNT(*) AS kinds FROM orders o JOIN order_items oi ON oi.order_id = o.id GROUP BY o.id ORDER BY kinds DESC, o.id ASC;",
        ["订单和明细按 order_id 连接。", "数种类用 COUNT(*)。", "GROUP BY o.id。"], True)
    add("JOIN", 2, "查询每个用户买过的商品件数（数量求和），按件数降序。",
        "SELECT u.name, SUM(oi.quantity) AS qty FROM users u JOIN orders o ON o.user_id = u.id JOIN order_items oi ON oi.order_id = o.id GROUP BY u.id, u.name ORDER BY qty DESC, u.id ASC;",
        ["要连三张表。", "users→orders→order_items。", "GROUP BY u.id, u.name。"], True)
    for n in (2, 3):
        add("JOIN", 3, f"查询订单数不超过 {n} 的用户姓名和订单数（含没有订单的用户）。",
            f"SELECT u.name, COUNT(o.id) AS orders FROM users u LEFT JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name HAVING COUNT(o.id) <= {n} ORDER BY orders ASC, u.id ASC;",
            ["要保留没有订单的人，用 LEFT JOIN。", "COUNT(o.id) 不会把无订单算成 1。", f"HAVING COUNT(o.id) <= {n}。"], True)
    add("JOIN", 3, "查询从未被购买过的商品名称。",
        "SELECT p.name FROM products p LEFT JOIN order_items oi ON oi.product_id = p.id WHERE oi.product_id IS NULL ORDER BY p.id;",
        ["用 LEFT JOIN 保留所有商品。", "没卖出的商品在右表是 NULL。", "WHERE oi.product_id IS NULL。"], True)
    add("JOIN", 3, "查询购买过 3 种及以上商品的用户姓名。",
        "SELECT u.name FROM users u JOIN orders o ON o.user_id = u.id JOIN order_items oi ON oi.order_id = o.id GROUP BY u.id, u.name HAVING COUNT(*) >= 3 ORDER BY u.id;",
        ["连三张表后按用户分组。", "数明细行数。", "HAVING COUNT(*) >= 3。"], True)

    # --- 子查询 ---
    add("子查询", 2, "查询价格高于全部商品平均价格的商品名称和价格。",
        "SELECT name, price FROM products WHERE price > (SELECT AVG(price) FROM products) ORDER BY price DESC;",
        ["先算平均价。", "子查询放在 WHERE 里。", "WHERE price > (SELECT AVG(price) FROM products)。"], True)
    add("子查询", 2, "查询金额高于全部订单平均金额的订单 id 和金额。",
        "SELECT id, amount FROM orders WHERE amount > (SELECT AVG(amount) FROM orders) ORDER BY id;",
        ["先算全部订单平均金额。", "子查询返回单值。", "WHERE amount > (SELECT AVG(amount) FROM orders)。"], True)
    add("子查询", 2, "查询买过「电子」类商品的用户姓名。",
        "SELECT name FROM users WHERE id IN (SELECT o.user_id FROM orders o JOIN order_items oi ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id WHERE p.category = '电子');",
        ["先找出买过电子商品的人。", "用 IN + 子查询。", "WHERE id IN (SELECT ...)。"])
    add("子查询", 3, "查询订单总额高于所有用户平均总额的用户姓名和总额。",
        "WITH t AS (SELECT user_id, SUM(amount) AS total FROM orders GROUP BY user_id) SELECT u.name, t.total FROM t JOIN users u ON u.id = t.user_id WHERE t.total > (SELECT AVG(total) FROM t) ORDER BY t.total DESC;",
        ["先按用户算总额。", "再和平均值比。", "WHERE total > (SELECT AVG(total) FROM ...)。"], True)
    add("子查询", 3, "查询没有下过订单的用户姓名（用子查询写）。",
        "SELECT name FROM users u WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.user_id = u.id) ORDER BY u.id;",
        ["用 NOT EXISTS 判断没有记录。", "子查询里关联 u.id。", "WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.user_id = u.id)。"], True)
    add("子查询", 3, "查询金额高于该用户平均订单金额的订单 id 和金额。",
        "SELECT o.id, o.amount FROM orders o WHERE o.amount > (SELECT AVG(o2.amount) FROM orders o2 WHERE o2.user_id = o.user_id) ORDER BY o.id;",
        ["每个人一个平均值。", "子查询要引用外层的 user_id。", "WHERE o.amount > (SELECT AVG(...) WHERE o2.user_id = o.user_id)。"], True)
    add("子查询", 3, "查询商品数最多的类目。",
        "SELECT category FROM products GROUP BY category HAVING COUNT(*) = (SELECT MAX(c) FROM (SELECT COUNT(*) AS c FROM products GROUP BY category));",
        ["先按类目数商品。", "再和最大数量比。", "HAVING COUNT(*) = (SELECT MAX(c) FROM ...)。"])

    # --- 函数与 CASE ---
    for low, mid in ((100, 300), (50, 200)):
        add("函数与 CASE", 2, f"把订单按金额分档：{mid} 及以上为「大额」，{low} 到 {mid - 1} 为「中额」，其余为「小额」。返回订单 id、金额、档位。",
            f"SELECT id, amount, CASE WHEN amount >= {mid} THEN '大额' WHEN amount >= {low} THEN '中额' ELSE '小额' END AS tier FROM orders ORDER BY id LIMIT 20;",
            ["分档用 CASE WHEN。", "条件从上往下判断。", f"CASE WHEN amount >= {mid} THEN ..."], True)
    for n in (1, 2):
        add("函数与 CASE", 2, f"把商品按价格分档：{400 * n} 及以上为「高」，其余为「低」。返回名称、价格、档位。",
            f"SELECT name, price, CASE WHEN price >= {400 * n} THEN '高' ELSE '低' END AS tier FROM products ORDER BY price DESC, id ASC;",
            ["用 CASE WHEN ... ELSE ... END。", f"阈值是 {400 * n}。", f"CASE WHEN price >= {400 * n} THEN '高' ELSE '低' END。"], True)
    add("函数与 CASE", 2, "统计每月订单数，按月份升序。",
        "SELECT substr(created_at, 1, 7) AS ym, COUNT(*) AS orders FROM orders GROUP BY ym ORDER BY ym;",
        ["截取月份用 substr。", "按月份分组。", "GROUP BY substr(created_at,1,7)。"], True)
    add("函数与 CASE", 2, "统计每个城市订单总额，金额保留 2 位小数，按总额降序。",
        "SELECT u.city, ROUND(SUM(o.amount), 2) AS total FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city ORDER BY total DESC;",
        ["先连表再分组。", "ROUND(x, 2) 保留两位。", "ROUND(SUM(o.amount), 2)。"], True)
    add("函数与 CASE", 2, "查询 2024 年 4 月及以后注册的用户数。",
        "SELECT COUNT(*) AS users FROM users WHERE created_at >= '2024-04-01';",
        ["按日期过滤。", "用 COUNT(*) 数人数。", "WHERE created_at >= '2024-04-01'。"])
    add("函数与 CASE", 2, "统计每个商品类目的平均价格，按平均价降序。",
        "SELECT category, AVG(price) AS avg_price FROM products GROUP BY category ORDER BY avg_price DESC;",
        ["按类目分组。", "平均价用 AVG。", "GROUP BY category ORDER BY avg_price DESC。"], True)

    return out


# ---------------- 面试候选 ----------------

def iv_candidates() -> list[dict]:
    out: list[dict] = []

    def add(topic, difficulty, question, sql):
        out.append({"topic": topic, "difficulty": difficulty, "question": question, "reference_sql": sql})

    for city in CITIES:
        add("聚合", 2, f"统计「{city}」的订单总额和订单数。",
            f"SELECT SUM(o.amount) AS total, COUNT(*) AS orders FROM users u JOIN orders o ON o.user_id = u.id WHERE u.city = '{city}';")
        add("对比分析", 2, f"「{city}」的平均订单金额是多少？保留 2 位小数。",
            f"SELECT ROUND(AVG(o.amount), 2) AS aov FROM users u JOIN orders o ON o.user_id = u.id WHERE u.city = '{city}';")
    for n in (2, 3, 5):
        add("排名", 2, f"查询订单金额最高的前 {n} 个用户的姓名和总额。",
            f"SELECT u.name, SUM(o.amount) AS total FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name ORDER BY total DESC LIMIT {n};")
        add("排名", 2, f"查询订单数最多的前 {n} 个用户的姓名和订单数。",
            f"SELECT u.name, COUNT(*) AS orders FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name ORDER BY orders DESC LIMIT {n};")
    for n in (2, 3):
        add("窗口函数", 3, f"每个城市里订单总额排名前 {n} 的用户（城市、姓名、总额、名次）。",
            f"WITH t AS (SELECT u.city AS city, u.name AS name, SUM(o.amount) AS total FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name, u.city), r AS (SELECT city, name, total, ROW_NUMBER() OVER (PARTITION BY city ORDER BY total DESC, name ASC) AS rn FROM t) SELECT city, name, total, rn FROM r WHERE rn <= {n} ORDER BY city, rn;")
    for n in (1, 2):
        add("窗口函数", 3, f"每个商品类目里销量排名第 {n + 1} 的商品（类目、商品、销量）。",
            f"WITH s AS (SELECT p.category AS category, p.name AS name, SUM(oi.quantity) AS qty FROM products p JOIN order_items oi ON oi.product_id = p.id GROUP BY p.id, p.name, p.category), r AS (SELECT category, name, qty, ROW_NUMBER() OVER (PARTITION BY category ORDER BY qty DESC, name ASC) AS rn FROM s) SELECT category, name, qty FROM r WHERE rn = {n + 1} ORDER BY category;")
    for month in ("2024-02", "2024-03", "2024-04"):
        add("日期函数", 2, f"统计 {month} 的订单数和 GMV。",
            f"SELECT COUNT(*) AS orders, SUM(amount) AS gmv FROM orders WHERE substr(created_at, 1, 7) = '{month}';")
        add("日期函数", 2, f"统计 {month} 注册的新用户数。",
            f"SELECT COUNT(*) AS new_users FROM users WHERE substr(created_at, 1, 7) = '{month}';")
    for x in (300, 500, 800):
        add("聚合", 2, f"查询订单总额超过 {x} 的用户数。",
            f"SELECT COUNT(*) AS users FROM (SELECT user_id, SUM(amount) AS total FROM orders GROUP BY user_id HAVING SUM(amount) > {x});")
        add("对比分析", 3, f"查询订单总额超过 {x} 的用户姓名和总额，按总额降序。",
            f"SELECT u.name, SUM(o.amount) AS total FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name HAVING SUM(o.amount) > {x} ORDER BY total DESC, u.id;")
    for cat in CATEGORIES:
        add("聚合", 2, f"统计「{cat}」类目的商品数和平均价格（保留 2 位小数）。",
            f"SELECT COUNT(*) AS products, ROUND(AVG(price), 2) AS avg_price FROM products WHERE category = '{cat}';")
        add("排名", 2, f"「{cat}」类目里价格最高的商品名称和价格。",
            f"SELECT name, price FROM products WHERE category = '{cat}' ORDER BY price DESC, id ASC LIMIT 1;")
        add("窗口函数", 3, f"「{cat}」类目里销量最高的商品名称和销量。",
            f"WITH s AS (SELECT p.name AS name, SUM(oi.quantity) AS qty FROM products p JOIN order_items oi ON oi.product_id = p.id WHERE p.category = '{cat}' GROUP BY p.id, p.name) SELECT name, qty FROM s ORDER BY qty DESC, name ASC LIMIT 1;")
    for n in (1, 2, 3):
        add("窗口函数", 3, f"查询每个用户的第 {n + 1} 笔订单金额（按下单时间排序）。",
            f"WITH t AS (SELECT user_id, amount, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at, id) AS rn FROM orders) SELECT u.name, t.amount AS amount FROM users u LEFT JOIN t ON t.user_id = u.id AND t.rn = {n + 1} ORDER BY u.id;")
    for n in (2, 3):
        add("聚合", 2, f"统计下单次数不少于 {n} 次的用户数。",
            f"SELECT COUNT(*) AS users FROM (SELECT user_id FROM orders GROUP BY user_id HAVING COUNT(*) >= {n});")
    for pct in (10, 20, 30):
        add("窗口函数", 3, f"查询订单金额最高的前 {pct}% 的订单 id 和金额。",
            f"WITH r AS (SELECT id, amount, NTILE(100) OVER (ORDER BY amount DESC, id ASC) AS bucket FROM orders) SELECT id, amount FROM r WHERE bucket <= {pct} ORDER BY amount DESC, id ASC;")
    for city in CITIES[:3]:
        add("对比分析", 2, f"「{city}」的订单数占全部订单的百分比（保留 2 位小数）。",
            f"SELECT ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM orders), 2) AS pct FROM users u JOIN orders o ON o.user_id = u.id WHERE u.city = '{city}';")
    for x in (100, 200, 300):
        add("聚合", 2, f"统计金额大于 {x} 的订单数。",
            f"SELECT COUNT(*) AS orders FROM orders WHERE amount > {x};")
    add("对比分析", 3, "查询每个城市的订单总额，以及与全国平均城市总额的差额（保留 2 位小数）。",
        "WITH t AS (SELECT u.city AS city, SUM(o.amount) AS total FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city) SELECT city, total, ROUND(total - (SELECT AVG(total) FROM t), 2) AS diff FROM t ORDER BY total DESC;")
    add("子查询", 3, "查询从未购买过任何商品的用户姓名。",
        "SELECT u.name FROM users u WHERE NOT EXISTS (SELECT 1 FROM orders o JOIN order_items oi ON oi.order_id = o.id WHERE o.user_id = u.id) ORDER BY u.id;")
    add("日期函数", 2, "统计每个月的订单数，按月份升序。",
        "SELECT substr(created_at, 1, 7) AS ym, COUNT(*) AS orders FROM orders GROUP BY ym ORDER BY ym;")
    add("聚合", 2, "查询所有订单的平均金额、最高金额、最低金额（保留 2 位小数）。",
        "SELECT ROUND(AVG(amount), 2) AS avg_amount, MAX(amount) AS max_amount, MIN(amount) AS min_amount FROM orders;")
    add("排名", 2, "查询单价最高的 3 个商品名称和价格。",
        "SELECT name, price FROM products ORDER BY price DESC, id ASC LIMIT 3;")
    add("子查询", 3, "查询价格高于所属类目平均价的商品数量。",
        "SELECT COUNT(*) AS cnt FROM products p WHERE p.price > (SELECT AVG(p2.price) FROM products p2 WHERE p2.category = p.category);")

    # --- 简单题（面试热身） ---
    for x in range(100, 1000, 100):
        add("聚合", 1, f"统计金额大于 {x} 的订单数量。",
            f"SELECT COUNT(*) AS orders FROM orders WHERE amount > {x};")
    for x in range(20, 320, 20):
        add("聚合", 1, f"统计价格高于 {x} 的商品数量。",
            f"SELECT COUNT(*) AS products FROM products WHERE price > {x};")
    for n in range(1, 11):
        add("排名", 1, f"查询价格最高的 {n} 个商品名称。",
            f"SELECT name FROM products ORDER BY price DESC, id ASC LIMIT {n};")
    for city in CITIES:
        add("聚合", 1, f"统计「{city}」有多少用户。",
            f"SELECT COUNT(*) AS users FROM users WHERE city = '{city}';")
        add("聚合", 1, f"统计「{city}」用户的订单数。",
            f"SELECT COUNT(*) AS orders FROM users u JOIN orders o ON o.user_id = u.id WHERE u.city = '{city}';")
        add("聚合", 2, f"统计「{city}」用户的订单总额（保留 2 位小数）。",
            f"SELECT ROUND(SUM(o.amount), 2) AS total FROM users u JOIN orders o ON o.user_id = u.id WHERE u.city = '{city}';")
    add("聚合", 1, "统计订单总数。", "SELECT COUNT(*) AS orders FROM orders;")
    add("聚合", 1, "查询所有订单的平均金额（保留 2 位小数）。", "SELECT ROUND(AVG(amount), 2) AS avg_amount FROM orders;")
    add("聚合", 1, "查询订单金额的最大值和最小值。", "SELECT MAX(amount) AS max_amount, MIN(amount) AS min_amount FROM orders;")
    for lo in (100, 300, 500, 700):
        add("聚合", 1, f"统计金额在 {lo} 到 {lo + 200} 之间的订单数。",
            f"SELECT COUNT(*) AS orders FROM orders WHERE amount BETWEEN {lo} AND {lo + 200};")
    for cat in CATEGORIES:
        add("聚合", 1, f"统计「{cat}」类目的商品数。",
            f"SELECT COUNT(*) AS products FROM products WHERE category = '{cat}';")
    add("聚合", 1, "统计每个类目的商品数。", "SELECT category, COUNT(*) AS cnt FROM products GROUP BY category;")
    add("聚合", 1, "统计每个城市的用户数。", "SELECT city, COUNT(*) AS cnt FROM users GROUP BY city;")
    for month in ("2024-01", "2024-02", "2024-03", "2024-04", "2024-05"):
        add("日期函数", 1, f"统计 {month} 的订单数。",
            f"SELECT COUNT(*) AS orders FROM orders WHERE substr(created_at, 1, 7) = '{month}';")
    for prefix in ("王", "李", "孙"):
        add("聚合", 1, f"统计姓名以「{prefix}」开头的用户数。",
            f"SELECT COUNT(*) AS users FROM users WHERE name LIKE '{prefix}%';")

    # --- 中等：按城市排名 ---
    for n in (2, 3, 4):
        add("排名", 2, f"查询订单总额最高的前 {n} 个城市。",
            f"SELECT u.city, SUM(o.amount) AS total FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city ORDER BY total DESC LIMIT {n};")
        add("排名", 2, f"查询订单数最多的前 {n} 个城市。",
            f"SELECT u.city, COUNT(*) AS orders FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city ORDER BY orders DESC LIMIT {n};")
    for n in (2, 3):
        add("窗口函数", 3, f"查询每个城市订单数排名前 {n} 的用户（城市、姓名、订单数、名次）。",
            f"WITH t AS (SELECT u.city AS city, u.name AS name, COUNT(*) AS orders FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name, u.city), r AS (SELECT city, name, orders, ROW_NUMBER() OVER (PARTITION BY city ORDER BY orders DESC, name ASC) AS rn FROM t) SELECT city, name, orders, rn FROM r WHERE rn <= {n} ORDER BY city, rn;")
    for n in (2, 3):
        add("聚合", 2, f"统计订单明细条数不少于 {n} 的订单数。",
            f"SELECT COUNT(*) AS orders FROM (SELECT order_id FROM order_items GROUP BY order_id HAVING COUNT(*) >= {n});")
    for pct in (5, 10, 20):
        add("聚合", 2, f"统计订单金额最高的前 {pct}% 订单的平均金额（保留 2 位小数）。",
            f"WITH r AS (SELECT amount, NTILE(100) OVER (ORDER BY amount DESC, id) AS b FROM orders) SELECT ROUND(AVG(amount), 2) AS avg_amount FROM r WHERE b <= {pct};")

    return out


# ---------------- 合并 ----------------

def validate(item: dict) -> bool:
    return ok(item["reference_sql"])


def main() -> None:
    random.seed(7)

    # 练习：已有 + 新生成，补到 100
    ex_payload = json.loads(EX_PATH.read_text(encoding="utf-8"))
    exercises = ex_payload["exercises"]
    seen_sql = {e["reference_sql"].strip().lower() for e in exercises}
    counters: dict[str, int] = {}
    for e in exercises:
        prefix = e["id"].rsplit("_", 1)[0]
        counters[prefix] = max(counters.get(prefix, 0), int(e["id"].rsplit("_", 1)[1]))

    need = 100 - len(exercises)
    for item in ex_candidates():
        if need <= 0:
            break
        sql_key = item["reference_sql"].strip().lower()
        if sql_key in seen_sql or not validate(item):
            continue
        prefix = PREFIX[item["topic"]]
        counters[prefix] = counters.get(prefix, 0) + 1
        item["id"] = f"{prefix}_{counters[prefix]:02d}"
        exercises.append(item)
        seen_sql.add(sql_key)
        need -= 1

    order = {t: i for i, t in enumerate(TOPIC_ORDER)}
    exercises.sort(key=lambda e: (order.get(e["topic"], 99), e["difficulty"], e["id"]))
    ex_payload["exercises"] = exercises
    EX_PATH.write_text(json.dumps(ex_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"exercises: {len(exercises)}")

    # 面试：已有 + 新生成，补到 150
    iv_payload = json.loads(IV_PATH.read_text(encoding="utf-8"))
    questions = iv_payload["questions"]
    seen = {q["reference_sql"].strip().lower() for q in questions}
    seq = len(questions)
    need = 150 - len(questions)
    for item in iv_candidates():
        if need <= 0:
            break
        sql_key = item["reference_sql"].strip().lower()
        if sql_key in seen or not validate(item):
            continue
        seq += 1
        item["id"] = f"iv_{seq:03d}"
        questions.append(item)
        seen.add(sql_key)
        need -= 1

    diff_order = {1: 0, 2: 1, 3: 2}
    questions.sort(key=lambda q: (diff_order.get(q["difficulty"], 9), q["topic"], q["id"]))
    iv_payload["questions"] = questions
    IV_PATH.write_text(json.dumps(iv_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"interview: {len(questions)}")
    from collections import Counter
    print("difficulty:", dict(Counter(q["difficulty"] for q in questions)))


if __name__ == "__main__":
    main()
