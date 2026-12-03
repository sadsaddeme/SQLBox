"""去重 + 扩容：删掉同结构重复题，补窗口/CTE/综合三类（含四星题）到 100 道。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))
import sandbox  # noqa: E402

PATH = ROOT / "services" / "sql-api" / "data" / "exercises.json"
ORDER = [
    "SELECT / WHERE", "ORDER BY / LIMIT", "GROUP BY / HAVING", "JOIN", "子查询",
    "函数与 CASE", "窗口函数", "CTE 与集合", "综合案例",
]
PREFIX = {"窗口函数": "win", "CTE 与集合": "cte", "综合案例": "mix"}


def shape(sql: str) -> str:
    s = re.sub(r"'[^']*'", "?", sql.lower())
    s = re.sub(r"\d+", "?", s)
    return re.sub(r"\s+", " ", s).strip()


def ok(sql: str) -> bool:
    try:
        a = sandbox.run_sql(sql)
        b = sandbox.run_sql(sql)
    except Exception:  # noqa: BLE001
        return False
    return a["row_count"] > 0 and a["rows"] == b["rows"]


def ex(q, sql, hints, topic, diff, order=False):
    return {"question": q, "reference_sql": sql, "hints": hints, "topic": topic,
            "difficulty": diff, "order_matters": order and "order by" in sql.lower()}


NEW = [
    # ---- 窗口函数 ----
    ex("查询每个城市订单额排名前 2 的用户（城市、姓名、总额、名次）。",
       "WITH t AS (SELECT u.city AS city, u.name AS name, SUM(o.amount) AS total FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name, u.city), r AS (SELECT city, name, total, ROW_NUMBER() OVER (PARTITION BY city ORDER BY total DESC, name ASC) AS rn FROM t) SELECT city, name, total, rn FROM r WHERE rn <= 2 ORDER BY city, rn;",
       ["分组内排名用 ROW_NUMBER + PARTITION BY。", "先算每人总额，再排名。", "ROW_NUMBER() OVER (PARTITION BY city ORDER BY total DESC)。"],
       "窗口函数", 4, True),
    ex("查询每个用户的第 2 笔订单金额（没有的显示空）。",
       "WITH t AS (SELECT user_id, amount, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at, id) AS rn FROM orders) SELECT u.name, t.amount FROM users u LEFT JOIN t ON t.user_id = u.id AND t.rn = 2 ORDER BY u.id;",
       ["按下单时间给每人编号。", "取 rn = 2。", "ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at, id)。"],
       "窗口函数", 4, True),
    ex("按金额从高到低，计算每笔订单的累计金额占总额的百分比（保留 2 位小数）。",
       "SELECT id, amount, ROUND(100.0 * SUM(amount) OVER (ORDER BY amount DESC, id) / (SELECT SUM(amount) FROM orders), 2) AS cum_pct FROM orders ORDER BY amount DESC, id;",
       ["累计用 SUM(...) OVER (ORDER BY ...)。", "分母是全部金额。", "SUM(amount) OVER (ORDER BY amount DESC, id)。"],
       "窗口函数", 4, True),
    ex("给各城市的订单数排名（并列同名次），返回城市、订单数、名次。",
       "SELECT u.city, COUNT(*) AS orders, RANK() OVER (ORDER BY COUNT(*) DESC) AS rnk FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city ORDER BY rnk, u.city;",
       ["并列名次用 RANK。", "先按城市数订单。", "RANK() OVER (ORDER BY COUNT(*) DESC)。"],
       "窗口函数", 3, True),
    ex("查询每个商品类目里销量最高的商品（类目、商品、销量）。",
       "WITH s AS (SELECT p.category AS category, p.name AS name, SUM(oi.quantity) AS qty FROM products p JOIN order_items oi ON oi.product_id = p.id GROUP BY p.id, p.name, p.category), r AS (SELECT category, name, qty, ROW_NUMBER() OVER (PARTITION BY category ORDER BY qty DESC, name ASC) AS rn FROM s) SELECT category, name, qty FROM r WHERE rn = 1 ORDER BY category;",
       ["类目内按销量排序。", "用 ROW_NUMBER 取第 1。", "PARTITION BY category ORDER BY qty DESC。"],
       "窗口函数", 4, True),
    ex("查询每个用户的首单金额，按用户 id 升序。",
       "WITH t AS (SELECT user_id, amount, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at, id) AS rn FROM orders) SELECT u.name, t.amount FROM users u JOIN t ON t.user_id = u.id AND t.rn = 1 ORDER BY u.id;",
       ["首单就是每人第 1 笔。", "用 ROW_NUMBER 编号。", "t.rn = 1。"],
       "窗口函数", 3, True),
    ex("按月统计 GMV 和环比增长率（百分比，保留 2 位小数）。",
       "WITH m AS (SELECT substr(created_at, 1, 7) AS ym, SUM(amount) AS gmv FROM orders GROUP BY ym) SELECT ym, gmv, ROUND(100.0 * (gmv - LAG(gmv) OVER (ORDER BY ym)) / LAG(gmv) OVER (ORDER BY ym), 2) AS mom FROM m ORDER BY ym;",
       ["取上一行用 LAG。", "环比 = (本月-上月)/上月。", "LAG(gmv) OVER (ORDER BY ym)。"],
       "窗口函数", 4, True),
    ex("把订单按金额分成 10 档，查询金额最高那一档的订单 id 和金额。",
       "WITH r AS (SELECT id, amount, NTILE(10) OVER (ORDER BY amount DESC, id) AS b FROM orders) SELECT id, amount FROM r WHERE b = 1 ORDER BY amount DESC, id;",
       ["分档用 NTILE(10)。", "第 1 档就是最高档。", "NTILE(10) OVER (ORDER BY amount DESC)。"],
       "窗口函数", 3, True),
    ex("查询每个用户的订单金额与所在城市平均订单金额的差额（保留 2 位小数）。",
       "SELECT o.id, o.amount, ROUND(o.amount - AVG(o.amount) OVER (PARTITION BY u.city), 2) AS diff FROM orders o JOIN users u ON u.id = o.user_id ORDER BY o.id;",
       ["窗口聚合可以按城市分区。", "AVG(...) OVER (PARTITION BY city)。", "o.amount - AVG(o.amount) OVER (PARTITION BY u.city)。"],
       "窗口函数", 4, True),
    ex("查询每个类目销售额排名前 2 的商品（类目、商品、销售额）。",
       "WITH s AS (SELECT p.category AS category, p.name AS name, SUM(oi.quantity * p.price) AS revenue FROM products p JOIN order_items oi ON oi.product_id = p.id GROUP BY p.id, p.name, p.category), r AS (SELECT category, name, revenue, ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue DESC, name ASC) AS rn FROM s) SELECT category, name, revenue FROM r WHERE rn <= 2 ORDER BY category, rn;",
       ["销售额 = 数量 × 单价。", "类目内排名。", "ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue DESC)。"],
       "窗口函数", 4, True),
    ex("查询每个用户相邻两笔订单的间隔天数，按用户 id 排序。",
       "WITH t AS (SELECT user_id, created_at, LAG(created_at) OVER (PARTITION BY user_id ORDER BY created_at, id) AS prev FROM orders) SELECT u.name, t.created_at, CAST(julianday(t.created_at) - julianday(t.prev) AS INTEGER) AS gap FROM t JOIN users u ON u.id = t.user_id WHERE t.prev IS NOT NULL ORDER BY u.id, t.created_at;",
       ["取上一笔时间用 LAG。", "日期差用 julianday 相减。", "LAG(created_at) OVER (PARTITION BY user_id ORDER BY created_at)。"],
       "窗口函数", 4, True),
    ex("按订单 id 升序，计算累计订单数。",
       "SELECT id, COUNT(*) OVER (ORDER BY id) AS running_count FROM orders ORDER BY id;",
       ["累计计数用 COUNT(*) OVER。", "按 id 排序。", "COUNT(*) OVER (ORDER BY id)。"],
       "窗口函数", 2, True),

    # ---- CTE 与集合 ----
    ex("用 CTE 先算每个用户的订单总额，再取总额最高的前 3 名。",
       "WITH t AS (SELECT user_id, SUM(amount) AS total FROM orders GROUP BY user_id) SELECT u.name, t.total FROM t JOIN users u ON u.id = t.user_id ORDER BY t.total DESC, u.id ASC LIMIT 3;",
       ["WITH 名字 AS (...) 定义临时结果。", "先聚合再排序。", "WITH t AS (SELECT user_id, SUM(amount) total ...) SELECT ...。"],
       "CTE 与集合", 3, True),
    ex("用 CTE 计算每个用户的订单总额和排名，查询排名前 5 的用户。",
       "WITH t AS (SELECT user_id, SUM(amount) AS total FROM orders GROUP BY user_id) SELECT u.name, t.total, RANK() OVER (ORDER BY t.total DESC) AS rnk FROM t JOIN users u ON u.id = t.user_id ORDER BY rnk, u.id LIMIT 5;",
       ["CTE 里先汇总。", "排名用 RANK。", "RANK() OVER (ORDER BY total DESC)。"],
       "CTE 与集合", 4, True),
    ex("用 UNION 合并北京和上海的用户城市（去重）。",
       "SELECT city FROM users WHERE city = '北京' UNION SELECT city FROM users WHERE city = '上海';",
       ["两个查询列数要一致。", "UNION 会去重。", "SELECT city ... UNION SELECT city ...。"],
       "CTE 与集合", 2, True),
    ex("用 UNION ALL 统计北京和上海各自有多少用户（保留两行）。",
       "SELECT '北京' AS city, COUNT(*) AS cnt FROM users WHERE city = '北京' UNION ALL SELECT '上海', COUNT(*) FROM users WHERE city = '上海';",
       ["UNION ALL 不去重。", "列数一致即可。", "SELECT '北京', COUNT(*) ... UNION ALL SELECT '上海', COUNT(*)。"],
       "CTE 与集合", 3, True),
    ex("用 CTE 统计每月 GMV，再筛出 GMV 大于 1000 的月份。",
       "WITH m AS (SELECT substr(created_at, 1, 7) AS ym, SUM(amount) AS gmv FROM orders GROUP BY ym) SELECT ym, gmv FROM m WHERE gmv > 1000 ORDER BY ym;",
       ["CTE 里先按月汇总。", "外层再过滤。", "WITH m AS (...) SELECT * FROM m WHERE gmv > 1000。"],
       "CTE 与集合", 3, True),
    ex("用 CTE 统计复购用户（下单 ≥2 次）的姓名和订单数。",
       "WITH t AS (SELECT user_id, COUNT(*) AS cnt FROM orders GROUP BY user_id HAVING COUNT(*) >= 2) SELECT u.name, t.cnt FROM t JOIN users u ON u.id = t.user_id ORDER BY t.cnt DESC, u.id;",
       ["CTE 里先按用户数订单。", "HAVING 过滤 ≥2。", "WITH t AS (SELECT ... HAVING COUNT(*) >= 2)。"],
       "CTE 与集合", 3, True),
    ex("用 CTE 计算每个城市的客单价并按客单价降序。",
       "WITH t AS (SELECT u.city AS city, AVG(o.amount) AS aov FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city) SELECT city, ROUND(aov, 2) FROM t ORDER BY aov DESC;",
       ["CTE 里算平均。", "外层只做格式化与排序。", "ROUND(aov, 2)。"],
       "CTE 与集合", 3, True),
    ex("用 UNION 合并价格高于 500 和低于 50 的商品名称。",
       "SELECT name FROM products WHERE price > 500 UNION SELECT name FROM products WHERE price < 50;",
       ["两个条件的列要一样。", "UNION 去重。", "SELECT name ... UNION SELECT name ...。"],
       "CTE 与集合", 2, True),
    ex("用 CTE 串三步：用户总额 → 关联用户 → 只要总额超过 800 的。",
       "WITH t AS (SELECT user_id, SUM(amount) AS total FROM orders GROUP BY user_id) SELECT u.name, t.total FROM t JOIN users u ON u.id = t.user_id WHERE t.total > 800 ORDER BY t.total DESC;",
       ["先把总额算成 CTE。", "再和 users 连接。", "WHERE t.total > 800。"],
       "CTE 与集合", 3, True),
    ex("用 CTE 计算各城市订单数占全部订单的百分比（保留 2 位小数）。",
       "WITH t AS (SELECT u.city AS city, COUNT(*) AS cnt FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city) SELECT city, ROUND(100.0 * cnt / (SELECT SUM(cnt) FROM t), 2) AS pct FROM t ORDER BY pct DESC;",
       ["先按城市数订单。", "总量是 CTE 的 SUM。", "100.0 * cnt / (SELECT SUM(cnt) FROM t)。"],
       "CTE 与集合", 4, True),

    # ---- 综合案例 ----
    ex("做一份城市经营日报：城市、订单数、GMV、客单价（保留 2 位小数），按 GMV 降序。",
       "SELECT u.city, COUNT(*) AS orders, SUM(o.amount) AS gmv, ROUND(AVG(o.amount), 2) AS aov FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city ORDER BY gmv DESC;",
       ["一行一个城市。", "三个指标：COUNT / SUM / AVG。", "GROUP BY u.city ORDER BY gmv DESC。"],
       "综合案例", 3, True),
    ex("按订单总额把用户分成「高价值（>1000）/中价值（500-1000）/普通」三层，统计每层人数。",
       "WITH t AS (SELECT user_id, SUM(amount) AS total FROM orders GROUP BY user_id) SELECT CASE WHEN total > 1000 THEN '高价值' WHEN total >= 500 THEN '中价值' ELSE '普通' END AS tier, COUNT(*) AS users FROM t GROUP BY tier ORDER BY users DESC;",
       ["先算每人总额。", "CASE 分三层。", "GROUP BY tier。"],
       "综合案例", 4, True),
    ex("计算每个商品类目的销售额占全部销售额的百分比（保留 2 位小数）。",
       "SELECT p.category, ROUND(100.0 * SUM(oi.quantity * p.price) / (SELECT SUM(oi2.quantity * p2.price) FROM order_items oi2 JOIN products p2 ON p2.id = oi2.product_id), 2) AS pct FROM order_items oi JOIN products p ON p.id = oi.product_id GROUP BY p.category ORDER BY pct DESC;",
       ["销售额 = 数量×单价。", "分母是全部销售额。", "100.0 * SUM(...) / (SELECT SUM(...))。"],
       "综合案例", 4, True),
    ex("查询价格高于所在类目平均价的商品（名称、类目、价格）。",
       "SELECT p.name, p.category, p.price FROM products p WHERE p.price > (SELECT AVG(p2.price) FROM products p2 WHERE p2.category = p.category) ORDER BY p.category, p.price DESC;",
       ["按类目算平均，所以子查询要关联外层。", "相关子查询。", "WHERE p.price > (SELECT AVG(...) WHERE p2.category = p.category)。"],
       "综合案例", 4, True),
    ex("计算每个城市的复购率（下单 ≥2 次的用户占比，保留 4 位小数）。",
       "WITH t AS (SELECT u.city AS city, u.id AS uid, COUNT(o.id) AS cnt FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city, u.id) SELECT city, ROUND(1.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS repeat_rate FROM t GROUP BY city ORDER BY repeat_rate DESC;",
       ["先算每个用户在每个城市的订单数。", "再按城市统计占比。", "SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*)。"],
       "综合案例", 4, True),
    ex("统计用户首单所在月份，按月汇总人数。",
       "WITH t AS (SELECT user_id, MIN(created_at) AS first_at FROM orders GROUP BY user_id) SELECT substr(first_at, 1, 7) AS ym, COUNT(*) AS users FROM t GROUP BY ym ORDER BY ym;",
       ["首单时间用 MIN。", "再截取月份分组。", "GROUP BY substr(first_at, 1, 7)。"],
       "综合案例", 3, True),
    ex("查询每个类目的销售额，以及该类目占全部销售额的比例（保留 2 位小数），按销售额降序。",
       "WITH s AS (SELECT p.category AS category, SUM(oi.quantity * p.price) AS revenue FROM products p JOIN order_items oi ON oi.product_id = p.id GROUP BY p.category) SELECT category, revenue, ROUND(100.0 * revenue / (SELECT SUM(revenue) FROM s), 2) AS pct FROM s ORDER BY revenue DESC;",
       ["先算类目销售额。", "总量是 CTE 的 SUM。", "100.0 * revenue / (SELECT SUM(revenue) FROM s)。"],
       "综合案例", 4, True),
    ex("统计各城市订单数占比（保留 2 位小数），按占比降序。",
       "SELECT u.city, COUNT(*) AS orders, ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM orders), 2) AS pct FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city ORDER BY pct DESC;",
       ["先按城市数订单。", "分母是总订单数。", "100.0 * COUNT(*) / (SELECT COUNT(*) FROM orders)。"],
       "综合案例", 3, True),
    ex("查询每个用户的订单总额，以及比全站平均用户总额高/低多少（保留 2 位小数），按差额降序。",
       "WITH t AS (SELECT user_id, SUM(amount) AS total FROM orders GROUP BY user_id) SELECT u.name, t.total, ROUND(t.total - (SELECT AVG(total) FROM t), 2) AS diff FROM t JOIN users u ON u.id = t.user_id ORDER BY diff DESC, u.id;",
       ["先算每人总额。", "平均值来自 CTE。", "t.total - (SELECT AVG(total) FROM t)。"],
       "综合案例", 4, True),
    ex("按月统计新用户数和订单数（两列一起返回），按月升序。",
       "WITH u AS (SELECT substr(created_at, 1, 7) AS ym, COUNT(*) AS new_users FROM users GROUP BY ym), o AS (SELECT substr(created_at, 1, 7) AS ym, COUNT(*) AS orders FROM orders GROUP BY ym) SELECT u.ym, u.new_users, o.orders FROM u LEFT JOIN o ON o.ym = u.ym ORDER BY u.ym;",
       ["用户和订单各做一个 CTE。", "按月份 LEFT JOIN。", "LEFT JOIN o ON o.ym = u.ym。"],
       "综合案例", 4, True),
    ex("查询每个商品的销量，以及它在所属类目内的销量排名。",
       "WITH s AS (SELECT p.category AS category, p.name AS name, COALESCE(SUM(oi.quantity), 0) AS qty FROM products p LEFT JOIN order_items oi ON oi.product_id = p.id GROUP BY p.id, p.name, p.category) SELECT category, name, qty, RANK() OVER (PARTITION BY category ORDER BY qty DESC) AS rnk FROM s ORDER BY category, rnk;",
       ["先用 LEFT JOIN 把没卖出的算 0。", "再按类目排名。", "RANK() OVER (PARTITION BY category ORDER BY qty DESC)。"],
       "综合案例", 4, True),
    ex("一行返回全站核心指标：订单数、GMV、客单价（保留 2 位小数）、最高单笔金额。",
       "SELECT COUNT(*) AS orders, SUM(amount) AS gmv, ROUND(AVG(amount), 2) AS aov, MAX(amount) AS max_order FROM orders;",
       ["不需要分组，聚合会压成一行。", "四个指标四个聚合函数。", "COUNT / SUM / ROUND(AVG) / MAX。"],
       "综合案例", 2, True),
]


def main() -> None:
    payload = json.loads(PATH.read_text(encoding="utf-8"))
    items = payload["exercises"]

    seen: set[str] = set()
    kept: list[dict] = []
    for item in items:
        key = shape(item["reference_sql"])
        if key in seen:
            continue
        seen.add(key)
        kept.append(item)
    removed = len(items) - len(kept)

    counters = {}
    for item in kept:
        prefix = item["id"].rsplit("_", 1)[0]
        try:
            counters[prefix] = max(counters.get(prefix, 0), int(item["id"].rsplit("_", 1)[1]))
        except ValueError:
            counters[prefix] = counters.get(prefix, 0)

    added = 0
    for item in NEW:
        if len(kept) >= 100:
            break
        key = shape(item["reference_sql"])
        if key in seen or not ok(item["reference_sql"]):
            continue
        prefix = PREFIX[item["topic"]]
        counters[prefix] = counters.get(prefix, 0) + 1
        item["id"] = f"{prefix}_{counters[prefix]:02d}"
        kept.append(item)
        seen.add(key)
        added += 1

    order = {t: i for i, t in enumerate(ORDER)}
    kept.sort(key=lambda e: (order.get(e["topic"], 99), e["difficulty"], e["id"]))
    payload["exercises"] = kept
    PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"removed {removed} duplicates, added {added}, total {len(kept)}")
    from collections import Counter
    print("topics:", dict(Counter(e["topic"] for e in kept)))
    print("difficulty:", dict(Counter(e["difficulty"] for e in kept)))


if __name__ == "__main__":
    main()
