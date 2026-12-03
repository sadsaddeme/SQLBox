"""第 12 套数据集：App 活跃（登录/浏览/加购/下单），并补一批大厂真题同型硬题。"""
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

SCHEMA = """
DROP TABLE IF EXISTS events; DROP TABLE IF EXISTS app_users;
CREATE TABLE app_users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL, register_date TEXT NOT NULL);
CREATE TABLE events (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES app_users(id), event_type TEXT NOT NULL, event_date TEXT NOT NULL);
"""

USERS = [
    (1, "小林", "北京", "2024-02-20"), (2, "阿May", "上海", "2024-02-21"), (3, "老王", "北京", "2024-02-22"),
    (4, "小周", "深圳", "2024-02-23"), (5, "阿杰", "杭州", "2024-02-24"), (6, "小美", "上海", "2024-02-25"),
    (7, "老李", "北京", "2024-02-26"), (8, "小陈", "深圳", "2024-02-27"), (9, "小杨", "杭州", "2024-02-28"),
    (10, "小吴", "上海", "2024-02-29"), (11, "小徐", "北京", "2024-03-01"), (12, "小孙", "深圳", "2024-03-02"),
    (13, "小郭", "上海", "2024-03-03"), (14, "小何", "杭州", "2024-03-04"), (15, "小罗", "北京", "2024-03-05"),
]

LOGIN_DAYS = {
    1: [1, 2, 3, 4, 5], 2: [1, 2, 3], 3: [2, 4, 6], 4: [10, 11, 12, 13, 14],
    5: [3, 5, 7, 9], 6: [1, 2], 7: [15, 16, 17, 18], 8: [5, 6, 7],
    9: [8], 10: [9, 10], 11: [11, 12, 13], 12: [1, 3, 5, 7, 9, 11],
    13: [2, 3, 4], 14: [6, 8, 10], 15: [12],
}

_rows: list[tuple] = []
_eid = 1


def add(user_id: int, event_type: str, day: int) -> None:
    global _eid
    _rows.append((_eid, user_id, event_type, f"2024-03-{day:02d}"))
    _eid += 1


for uid, days in LOGIN_DAYS.items():
    for d in days:
        add(uid, "login", d)

for uid in range(1, 6):
    add(uid, "view", 1)
    add(uid, "cart", 2)
    add(uid, "order", 3)
for uid in range(6, 11):
    add(uid, "view", 4)
for uid in range(11, 14):
    add(uid, "view", 5)
    add(uid, "cart", 6)


def build() -> None:
    db = DATA / "app.db"
    if db.exists():
        db.unlink()
    conn = sqlite3.connect(db)
    try:
        conn.executescript(SCHEMA)
        conn.executemany("INSERT INTO app_users VALUES (?,?,?,?)", USERS)
        conn.executemany("INSERT INTO events VALUES (?,?,?,?)", _rows)
        conn.commit()
        print("app ok", len(_rows), "events")
    finally:
        conn.close()


def ex(dataset, topic, diff, q, sql, hints):
    return {"dataset": dataset, "topic": topic, "difficulty": diff, "question": q,
            "reference_sql": sql, "hints": hints, "order_matters": "order by" in sql.lower()}


APP_EX = [
    ex("app", "GROUP BY / HAVING", 3, "统计每天有多少人去重登录（DAU），按日期升序。",
       "SELECT event_date, COUNT(DISTINCT user_id) AS dau FROM events WHERE event_type = 'login' GROUP BY event_date ORDER BY event_date;",
       ["按日期分组。", "去重人数用 COUNT(DISTINCT user_id)。", "WHERE event_type = 'login'。"]),
    ex("app", "窗口函数", 4, "找出连续登录 3 天及以上的用户，返回姓名、连续天数、起始日期。",
       "WITH t AS (SELECT DISTINCT user_id, event_date FROM events WHERE event_type = 'login'), g AS (SELECT user_id, event_date, date(event_date, '-' || ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY event_date) || ' day') AS grp FROM t), s AS (SELECT user_id, grp, COUNT(*) AS days, MIN(event_date) AS start_date FROM g GROUP BY user_id, grp) SELECT u.name, s.days, s.start_date FROM s JOIN app_users u ON u.id = s.user_id WHERE s.days >= 3 ORDER BY s.days DESC, u.id;",
       ["连续问题用『日期 - 行号』分组。", "ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY event_date)。", "date(event_date, '-'||rn||' day') 得到分组键。"]),
    ex("app", "综合案例", 4, "计算每天的次日留存率（当天登录的人里，第二天还登录的比例，保留 4 位小数）。",
       "WITH d AS (SELECT DISTINCT user_id, event_date FROM events WHERE event_type = 'login'), r AS (SELECT d.event_date, d.user_id, CASE WHEN EXISTS (SELECT 1 FROM d d2 WHERE d2.user_id = d.user_id AND d2.event_date = date(d.event_date, '+1 day')) THEN 1 ELSE 0 END AS retained FROM d) SELECT event_date, COUNT(*) AS users, SUM(retained) AS retained_users, ROUND(1.0 * SUM(retained) / COUNT(*), 4) AS rate FROM r GROUP BY event_date ORDER BY event_date;",
       ["先取每天登录的去重用户。", "用 EXISTS 判断第二天是否也登录。", "按天统计比例。"]),
    ex("app", "综合案例", 3, "统计浏览、加购、下单三个环节各有多少去重用户。",
       "SELECT event_type, COUNT(DISTINCT user_id) AS users FROM events WHERE event_type IN ('view', 'cart', 'order') GROUP BY event_type ORDER BY users DESC;",
       ["三个环节用 IN 过滤。", "去重用户 COUNT(DISTINCT)。", "GROUP BY event_type。"]),
    ex("app", "JOIN", 3, "查询每个用户最近一次登录日期，按用户 id 升序。",
       "SELECT u.name, MAX(e.event_date) AS last_login FROM app_users u JOIN events e ON e.user_id = u.id AND e.event_type = 'login' GROUP BY u.id, u.name ORDER BY u.id;",
       ["登录记录在 events。", "最近一次用 MAX(date)。", "GROUP BY u.id, u.name。"]),
    ex("app", "GROUP BY / HAVING", 3, "统计每天有多少人去重下单，按日期升序。",
       "SELECT event_date, COUNT(DISTINCT user_id) AS buyers FROM events WHERE event_type = 'order' GROUP BY event_date ORDER BY event_date;",
       ["只统计下单事件。", "去重用户数。", "GROUP BY event_date。"]),
    ex("app", "JOIN", 2, "统计每个城市的登录人数（去重），按人数降序。",
       "SELECT u.city, COUNT(DISTINCT e.user_id) AS users FROM events e JOIN app_users u ON u.id = e.user_id WHERE e.event_type = 'login' GROUP BY u.city ORDER BY users DESC;",
       ["城市在 app_users。", "去重用户。", "GROUP BY u.city。"]),
    ex("app", "GROUP BY / HAVING", 3, "查询登录天数不少于 2 天的用户姓名和天数。",
       "SELECT u.name, COUNT(DISTINCT e.event_date) AS days FROM events e JOIN app_users u ON u.id = e.user_id WHERE e.event_type = 'login' GROUP BY u.id, u.name HAVING COUNT(DISTINCT e.event_date) >= 2 ORDER BY days DESC, u.id;",
       ["按用户统计不同登录日期。", "COUNT(DISTINCT event_date)。", "HAVING 过滤天数。"]),
    ex("app", "子查询", 4, "查询 2024-03-05 之后每天有多少『当天首次登录』的新用户，按日期升序。",
       "WITH f AS (SELECT user_id, MIN(event_date) AS first_date FROM events WHERE event_type = 'login' GROUP BY user_id) SELECT first_date, COUNT(*) AS new_users FROM f WHERE first_date > '2024-03-05' GROUP BY first_date ORDER BY first_date;",
       ["首次登录 = 每个用户的 MIN(date)。", "再按日期分组。", "WHERE first_date > '2024-03-05'。"]),
    ex("app", "综合案例", 4, "计算下单转化率：下单用户数 ÷ 浏览用户数（保留 4 位小数）。",
       "SELECT ROUND(1.0 * (SELECT COUNT(DISTINCT user_id) FROM events WHERE event_type = 'order') / (SELECT COUNT(DISTINCT user_id) FROM events WHERE event_type = 'view'), 4) AS cvr;",
       ["分子是下单去重用户。", "分母是浏览去重用户。", "两个标量子查询相除。"]),
    ex("app", "GROUP BY / HAVING", 3, "查询登录天数最多的前 5 个用户（姓名、天数）。",
       "SELECT u.name, COUNT(DISTINCT e.event_date) AS days FROM events e JOIN app_users u ON u.id = e.user_id WHERE e.event_type = 'login' GROUP BY u.id, u.name ORDER BY days DESC, u.id ASC LIMIT 5;",
       ["按用户数登录天数。", "降序取前 5。", "ORDER BY days DESC LIMIT 5。"]),
    ex("app", "窗口函数", 4, "查询连续登录天数最长的用户姓名和天数。",
       "WITH t AS (SELECT DISTINCT user_id, event_date FROM events WHERE event_type = 'login'), g AS (SELECT user_id, event_date, date(event_date, '-' || ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY event_date) || ' day') AS grp FROM t), s AS (SELECT user_id, COUNT(*) AS days FROM g GROUP BY user_id, grp) SELECT u.name, s.days FROM s JOIN app_users u ON u.id = s.user_id ORDER BY s.days DESC, u.id ASC LIMIT 1;",
       ["先算每段连续区间。", "取每段天数最大值。", "ORDER BY days DESC LIMIT 1。"]),
]

HARD_EX = [
    ex("shop", "窗口函数", 4, "统计每月 GMV 以及相对上月的环比增长率（百分比，保留 2 位小数）。",
       "WITH m AS (SELECT substr(created_at, 1, 7) AS ym, SUM(amount) AS gmv FROM orders GROUP BY ym) SELECT ym, gmv, ROUND(100.0 * (gmv - LAG(gmv) OVER (ORDER BY ym)) / LAG(gmv) OVER (ORDER BY ym), 2) AS mom FROM m ORDER BY ym;",
       ["先按月汇总。", "取上月用 LAG。", "环比 = (本月-上月)/上月。"]),
    ex("shop", "窗口函数", 4, "查询每个用户最近一次下单的订单 id、金额和下单时间。",
       "WITH t AS (SELECT o.*, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at DESC, id DESC) AS rn FROM orders o) SELECT u.name, t.id, t.amount, t.created_at FROM t JOIN users u ON u.id = t.user_id WHERE t.rn = 1 ORDER BY u.id;",
       ["按用户给订单倒序编号。", "取 rn = 1。", "ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at DESC)。"]),
    ex("shop", "窗口函数", 4, "查询销售额最高的 5 个商品及它们的累计销售占比（百分比，保留 2 位小数）。",
       "WITH t AS (SELECT p.name AS name, SUM(oi.quantity * p.price) AS revenue FROM order_items oi JOIN products p ON p.id = oi.product_id GROUP BY p.id, p.name) SELECT name, revenue, ROUND(100.0 * SUM(revenue) OVER (ORDER BY revenue DESC, name) / (SELECT SUM(revenue) FROM t), 2) AS cum_pct FROM t ORDER BY revenue DESC, name LIMIT 5;",
       ["先算每个商品销售额。", "累计用 SUM() OVER。", "分母是全部销售额。"]),
    ex("school", "函数与 CASE", 4, "把各班成绩做行转列：每个班一行，列出「数据库」「操作系统」「数据结构」三门课的平均分（保留 1 位小数）。",
       "SELECT st.class, ROUND(AVG(CASE WHEN c.name = '数据库' THEN s.score END), 1) AS db_avg, ROUND(AVG(CASE WHEN c.name = '操作系统' THEN s.score END), 1) AS os_avg, ROUND(AVG(CASE WHEN c.name = '数据结构' THEN s.score END), 1) AS ds_avg FROM scores s JOIN students st ON st.id = s.student_id JOIN courses c ON c.id = s.course_id GROUP BY st.class ORDER BY st.class;",
       ["行转列用 CASE WHEN + AVG。", "按班级分组。", "CASE WHEN c.name='数据库' THEN score END。"]),
    ex("school", "窗口函数", 4, "查询每个班总分前 2 名的学生（班级、姓名、总分）。",
       "WITH t AS (SELECT st.class AS class, st.name AS name, SUM(s.score) AS total FROM scores s JOIN students st ON st.id = s.student_id GROUP BY st.id, st.name, st.class), r AS (SELECT class, name, total, ROW_NUMBER() OVER (PARTITION BY class ORDER BY total DESC, name ASC) AS rn FROM t) SELECT class, name, total FROM r WHERE rn <= 2 ORDER BY class, rn;",
       ["先算每人总分。", "按班分区排名。", "ROW_NUMBER() OVER (PARTITION BY class ORDER BY total DESC)。"]),
    ex("hr", "窗口函数", 4, "计算每个部门的薪资中位数（保留 1 位小数）。",
       "WITH t AS (SELECT dept_id, salary, ROW_NUMBER() OVER (PARTITION BY dept_id ORDER BY salary) AS rn, COUNT(*) OVER (PARTITION BY dept_id) AS cnt FROM employees) SELECT d.name, ROUND(AVG(t.salary), 1) AS median FROM t JOIN departments d ON d.id = t.dept_id WHERE t.rn IN ((t.cnt + 1) / 2, (t.cnt + 2) / 2) GROUP BY d.id, d.name ORDER BY median DESC;",
       ["中位数取排序后的中间一到两个值。", "cnt 是每组人数。", "rn IN ((cnt+1)/2, (cnt+2)/2)。"]),
    ex("hr", "综合案例", 3, "计算每个部门的薪资总额占公司总薪资的百分比（保留 2 位小数），按占比降序。",
       "SELECT d.name, ROUND(100.0 * SUM(e.salary) / (SELECT SUM(salary) FROM employees), 2) AS pct FROM employees e JOIN departments d ON d.id = e.dept_id GROUP BY d.id, d.name ORDER BY pct DESC;",
       ["先按部门汇总。", "分母是公司总薪资。", "100.0 * SUM(...) / (SELECT SUM(...))。"]),
    ex("bank", "窗口函数", 4, "统计每月交易总额和环比增长率（百分比，保留 2 位小数）。",
       "WITH m AS (SELECT substr(created_at, 1, 7) AS ym, SUM(amount) AS total FROM transactions GROUP BY ym) SELECT ym, total, ROUND(100.0 * (total - LAG(total) OVER (ORDER BY ym)) / LAG(total) OVER (ORDER BY ym), 2) AS mom FROM m ORDER BY ym;",
       ["按月汇总交易额。", "LAG 取上月。", "ROUND(... , 2)。"]),
    ex("restaurant", "函数与 CASE", 4, "把每日销售额做行转列：每天一行，列出「主食」「饮品」「甜点」三个分类的销售额。",
       "SELECT o.created_at, SUM(CASE WHEN oi.category = '主食' THEN oi.price * oi.qty ELSE 0 END) AS staple, SUM(CASE WHEN oi.category = '饮品' THEN oi.price * oi.qty ELSE 0 END) AS drink, SUM(CASE WHEN oi.category = '甜点' THEN oi.price * oi.qty ELSE 0 END) AS dessert FROM orders o JOIN order_items oi ON oi.order_id = o.id GROUP BY o.created_at ORDER BY o.created_at;",
       ["行转列用 CASE + SUM。", "金额是 price*qty。", "GROUP BY 日期。"]),
    ex("music", "窗口函数", 4, "查询每个歌手播放量最高的那首歌（歌手、歌名、播放量）。",
       "WITH t AS (SELECT s.singer AS singer, s.name AS name, COUNT(*) AS plays FROM plays p JOIN songs s ON s.id = p.song_id GROUP BY s.id, s.name, s.singer), r AS (SELECT singer, name, plays, ROW_NUMBER() OVER (PARTITION BY singer ORDER BY plays DESC, name ASC) AS rn FROM t) SELECT singer, name, plays FROM r WHERE rn = 1 ORDER BY plays DESC;",
       ["先算每首歌播放量。", "按歌手分区排名。", "ROW_NUMBER() OVER (PARTITION BY singer ORDER BY plays DESC)。"]),
]


def main() -> None:
    build()
    path = DATA / "exercises.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload["exercises"]
    seen = {(e.get("dataset", "shop"), re.sub(r"\d+", "?", e["reference_sql"].lower())) for e in items}
    counters: dict[str, int] = {}
    added = 0

    for item in APP_EX + HARD_EX:
        key = (item["dataset"], re.sub(r"\d+", "?", item["reference_sql"].lower()))
        if key in seen:
            continue
        try:
            r = sandbox.run_sql(item["reference_sql"], item["dataset"])
            r2 = sandbox.run_sql(item["reference_sql"], item["dataset"])
        except Exception as exc:  # noqa: BLE001
            print("FAIL", item["dataset"], item["question"][:18], exc)
            continue
        if r["row_count"] == 0 or r["rows"] != r2["rows"]:
            print("EMPTY", item["dataset"], item["question"][:20])
            continue
        prefix = item["dataset"]
        counters[prefix] = counters.get(prefix, 0) + 1
        item["id"] = f"{prefix}_h{counters[prefix]:02d}"
        items.append(item)
        seen.add(key)
        added += 1

    order = ["shop", "school", "hr", "movie", "hospital", "logistics", "library", "bank", "flights", "restaurant", "music", "app"]
    items.sort(key=lambda e: (order.index(e.get("dataset", "shop")), e["difficulty"], e["id"]))
    payload["exercises"] = items
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("added", added, "total", len(items))


if __name__ == "__main__":
    main()
