"""补：shop 累计占比题 + 12 道硬核面试题（连续/留存/漏斗/环比/行转列/中位数）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))
import sandbox  # noqa: E402

DATA = ROOT / "services" / "sql-api" / "data"
EP = DATA / "exercises.json"
IP = DATA / "interview.json"

CUM_SQL = (
    "WITH t AS (SELECT p.name AS name, SUM(oi.quantity * p.price) AS revenue FROM order_items oi "
    "JOIN products p ON p.id = oi.product_id GROUP BY p.id, p.name) "
    "SELECT name, revenue, ROUND(100.0 * SUM(revenue) OVER (ORDER BY revenue DESC, name) / "
    "(SELECT SUM(revenue) FROM t), 2) AS cum_pct FROM t ORDER BY revenue DESC, name LIMIT 5;"
)

HARD_IV = [
    ("app", 4, "综合案例", "某 App 想找出连续登录 3 天及以上的用户，返回用户 id、连续天数、该段起始日期。",
     "WITH t AS (SELECT DISTINCT user_id, event_date FROM events WHERE event_type = 'login'), g AS (SELECT user_id, event_date, date(event_date, '-' || ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY event_date) || ' day') AS grp FROM t), s AS (SELECT user_id, grp, COUNT(*) AS days, MIN(event_date) AS start_date FROM g GROUP BY user_id, grp) SELECT user_id, days, start_date FROM s WHERE days >= 3 ORDER BY days DESC, user_id;"),
    ("app", 4, "综合案例", "计算全站次日留存率：当天登录用户中，第二天仍登录的比例（保留 4 位小数）。",
     "WITH d AS (SELECT DISTINCT user_id, event_date FROM events WHERE event_type = 'login'), r AS (SELECT d.user_id, d.event_date, CASE WHEN EXISTS (SELECT 1 FROM d d2 WHERE d2.user_id = d.user_id AND d2.event_date = date(d.event_date, '+1 day')) THEN 1 ELSE 0 END AS retained FROM d) SELECT ROUND(1.0 * SUM(retained) / COUNT(*), 4) AS retention FROM r;"),
    ("app", 4, "综合案例", "计算从浏览到下单的转化率：下单用户数 ÷ 浏览用户数（保留 4 位小数）。",
     "SELECT ROUND(1.0 * (SELECT COUNT(DISTINCT user_id) FROM events WHERE event_type = 'order') / (SELECT COUNT(DISTINCT user_id) FROM events WHERE event_type = 'view'), 4) AS cvr;"),
    ("app", 3, "JOIN", "查询每个用户最近一次登录距 2024-03-20 有多少天（按用户 id 升序）。",
     "SELECT u.name, CAST(julianday('2024-03-20') - julianday(MAX(e.event_date)) AS INTEGER) AS days_since FROM app_users u JOIN events e ON e.user_id = u.id AND e.event_type = 'login' GROUP BY u.id, u.name ORDER BY u.id;"),
    ("shop", 4, "窗口函数", "统计每月 GMV 及环比增长率（百分比，保留 2 位小数）。",
     "WITH m AS (SELECT substr(created_at, 1, 7) AS ym, SUM(amount) AS gmv FROM orders GROUP BY ym) SELECT ym, gmv, ROUND(100.0 * (gmv - LAG(gmv) OVER (ORDER BY ym)) / LAG(gmv) OVER (ORDER BY ym), 2) AS mom FROM m ORDER BY ym;"),
    ("shop", 4, "窗口函数", "查询每个用户最近一次下单的订单 id 和金额。",
     "WITH t AS (SELECT o.*, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at DESC, id DESC) AS rn FROM orders o) SELECT u.name, t.id, t.amount FROM t JOIN users u ON u.id = t.user_id WHERE t.rn = 1 ORDER BY u.id;"),
    ("school", 4, "窗口函数", "查询每个班总分前 2 名的学生（班级、姓名、总分）。",
     "WITH t AS (SELECT st.class AS class, st.name AS name, SUM(s.score) AS total FROM scores s JOIN students st ON st.id = s.student_id GROUP BY st.id, st.name, st.class), r AS (SELECT class, name, total, ROW_NUMBER() OVER (PARTITION BY class ORDER BY total DESC, name ASC) AS rn FROM t) SELECT class, name, total FROM r WHERE rn <= 2 ORDER BY class, rn;"),
    ("school", 4, "函数与 CASE", "把各班成绩做行转列：一行一个班，列出「数据库」「操作系统」「数据结构」三门课平均分（保留 1 位小数）。",
     "SELECT st.class, ROUND(AVG(CASE WHEN c.name = '数据库' THEN s.score END), 1) AS db_avg, ROUND(AVG(CASE WHEN c.name = '操作系统' THEN s.score END), 1) AS os_avg, ROUND(AVG(CASE WHEN c.name = '数据结构' THEN s.score END), 1) AS ds_avg FROM scores s JOIN students st ON st.id = s.student_id JOIN courses c ON c.id = s.course_id GROUP BY st.class ORDER BY st.class;"),
    ("hr", 4, "窗口函数", "计算每个部门的薪资中位数（保留 1 位小数）。",
     "WITH t AS (SELECT dept_id, salary, ROW_NUMBER() OVER (PARTITION BY dept_id ORDER BY salary) AS rn, COUNT(*) OVER (PARTITION BY dept_id) AS cnt FROM employees) SELECT d.name, ROUND(AVG(t.salary), 1) AS median FROM t JOIN departments d ON d.id = t.dept_id WHERE t.rn IN ((t.cnt + 1) / 2, (t.cnt + 2) / 2) GROUP BY d.id, d.name ORDER BY median DESC;"),
    ("hr", 3, "综合案例", "计算每个部门薪资总额占公司总薪资的百分比（保留 2 位小数）。",
     "SELECT d.name, ROUND(100.0 * SUM(e.salary) / (SELECT SUM(salary) FROM employees), 2) AS pct FROM employees e JOIN departments d ON d.id = e.dept_id GROUP BY d.id, d.name ORDER BY pct DESC;"),
    ("bank", 4, "窗口函数", "统计每月交易额及环比增长率（百分比，保留 2 位小数）。",
     "WITH m AS (SELECT substr(created_at, 1, 7) AS ym, SUM(amount) AS total FROM transactions GROUP BY ym) SELECT ym, total, ROUND(100.0 * (total - LAG(total) OVER (ORDER BY ym)) / LAG(total) OVER (ORDER BY ym), 2) AS mom FROM m ORDER BY ym;"),
    ("restaurant", 4, "函数与 CASE", "把每日销售额做行转列：每天一行，列出「主食」「饮品」「甜点」的销售额。",
     "SELECT o.created_at, SUM(CASE WHEN oi.category = '主食' THEN oi.price * oi.qty ELSE 0 END) AS staple, SUM(CASE WHEN oi.category = '饮品' THEN oi.price * oi.qty ELSE 0 END) AS drink, SUM(CASE WHEN oi.category = '甜点' THEN oi.price * oi.qty ELSE 0 END) AS dessert FROM orders o JOIN order_items oi ON oi.order_id = o.id GROUP BY o.created_at ORDER BY o.created_at;"),
]


def main() -> None:
    # 1) 补 shop 累计占比题
    ep = json.loads(EP.read_text(encoding="utf-8"))
    if not any(e["id"] == "shop_h03" for e in ep["exercises"]):
        r = sandbox.run_sql(CUM_SQL, "shop")
        assert r["row_count"] > 0
        ep["exercises"].append({
            "id": "shop_h03", "dataset": "shop", "topic": "窗口函数", "difficulty": 4,
            "order_matters": True,
            "question": "查询销售额最高的 5 个商品及它们的累计销售占比（百分比，保留 2 位小数）。",
            "reference_sql": CUM_SQL,
            "hints": ["先算每个商品销售额。", "累计用 SUM() OVER。", "分母是全部销售额。"],
        })
        order = ["shop", "school", "hr", "movie", "hospital", "logistics", "library", "bank", "flights", "restaurant", "music", "app"]
        ep["exercises"].sort(key=lambda e: (order.index(e.get("dataset", "shop")), e["difficulty"], e["id"]))
        EP.write_text(json.dumps(ep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 2) 追加硬核面试题
    ip = json.loads(IP.read_text(encoding="utf-8"))
    existing = {q["id"] for q in ip["questions"]}
    added = 0
    for i, (ds, diff, topic, question, sql) in enumerate(HARD_IV, start=1):
        qid = f"iv_hard_{i:02d}"
        if qid in existing:
            continue
        try:
            r = sandbox.run_sql(sql, ds)
            r2 = sandbox.run_sql(sql, ds)
        except Exception as exc:  # noqa: BLE001
            print("FAIL", qid, exc)
            continue
        if r["row_count"] == 0 or r["rows"] != r2["rows"]:
            print("EMPTY", qid)
            continue
        ip["questions"].append({"id": qid, "dataset": ds, "difficulty": diff, "topic": topic,
                                "question": question, "reference_sql": sql})
        added += 1
    ip["questions"].sort(key=lambda q: (q["difficulty"], q.get("dataset", "shop"), q["id"]))
    IP.write_text(json.dumps(ip, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("added interview", added, "total", len(ip["questions"]))


if __name__ == "__main__":
    main()
