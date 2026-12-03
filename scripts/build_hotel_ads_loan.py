"""第 13-15 套：酒店入住 / 广告投放 / 贷款逾期，各配 4 道硬题。"""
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
    "hotel": """
    DROP TABLE IF EXISTS stays;
    CREATE TABLE stays (id INTEGER PRIMARY KEY, guest TEXT NOT NULL, room_type TEXT NOT NULL, check_in TEXT NOT NULL, check_out TEXT NOT NULL, price INTEGER NOT NULL);
    """,
    "ads": """
    DROP TABLE IF EXISTS daily_stats; DROP TABLE IF EXISTS contents;
    CREATE TABLE contents (id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL);
    CREATE TABLE daily_stats (id INTEGER PRIMARY KEY, content_id INTEGER NOT NULL REFERENCES contents(id), stat_date TEXT NOT NULL, impressions INTEGER NOT NULL, clicks INTEGER NOT NULL);
    """,
    "loan": """
    DROP TABLE IF EXISTS loans;
    CREATE TABLE loans (id INTEGER PRIMARY KEY, customer TEXT NOT NULL, amount INTEGER NOT NULL, due_date TEXT NOT NULL, repay_date TEXT);
    """,
}

STAYS = [
    (1, "陈明", "大床房", "2024-05-01", "2024-05-03", 480), (2, "陈明", "大床房", "2024-05-03", "2024-05-05", 480),
    (3, "林芳", "标间", "2024-05-02", "2024-05-06", 620), (4, "王强", "标间", "2024-05-10", "2024-05-11", 300),
    (5, "赵敏", "套房", "2024-05-05", "2024-05-09", 1600), (6, "刘洋", "大床房", "2024-05-12", "2024-05-13", 240),
    (7, "周涛", "标间", "2024-05-14", "2024-05-15", 310), (8, "吴静", "套房", "2024-05-15", "2024-05-18", 1200),
    (9, "孙悦", "大床房", "2024-05-18", "2024-05-21", 720), (10, "马超", "标间", "2024-05-20", "2024-05-21", 300),
]
CONTENTS = [
    (1, "春季新品", "电商"), (2, "开学季", "教育"), (3, "健身挑战", "运动"),
    (4, "旅行vlog", "生活"), (5, "数码测评", "科技"),
]
DAILY = []
for i in range(1, 21):
    cid = (i % 5) + 1
    impressions = 800 + i * 37
    clicks = 20 + (i * 7) % 90
    DAILY.append((i, cid, f"2024-06-{(i % 20) + 1:02d}", impressions, clicks))
LOANS = [
    (1, "陈明", 50000, "2024-06-01", "2024-06-01"), (2, "林芳", 30000, "2024-06-05", "2024-06-09"),
    (3, "王强", 20000, "2024-06-10", None), (4, "赵敏", 80000, "2024-06-15", "2024-06-14"),
    (5, "刘洋", 15000, "2024-06-20", "2024-07-02"), (6, "周涛", 60000, "2024-06-25", None),
    (7, "吴静", 12000, "2024-06-28", "2024-06-28"),
]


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
    return [
        ex("hotel", "JOIN", 3, "查询每位客人的入住记录（客人、房型、入住日期、离店日期），按入住日期升序。",
           "SELECT guest, room_type, check_in, check_out FROM stays ORDER BY check_in;", ["表是 stays。", "四列都要选。", "ORDER BY check_in。"]),
        ex("hotel", "日期函数", 3, "查询住宿 3 晚及以上的记录（客人、入住、离店、晚数）。",
           "SELECT guest, check_in, check_out, CAST(julianday(check_out) - julianday(check_in) AS INTEGER) AS nights FROM stays WHERE julianday(check_out) - julianday(check_in) >= 3 ORDER BY nights DESC;", ["晚数 = 离店 - 入住。", "用 julianday 相减。", "WHERE ... >= 3。"]),
        ex("hotel", "GROUP BY / HAVING", 3, "统计每个房型的平均每晚价格（保留 2 位小数）。",
           "SELECT room_type, ROUND(AVG(price / (julianday(check_out) - julianday(check_in))), 2) AS nightly FROM stays GROUP BY room_type ORDER BY nightly DESC;", ["每晚价格 = 总价 / 晚数。", "按房型分组。", "ROUND(AVG(price / nights), 2)。"]),
        ex("hotel", "窗口函数", 4, "找出连续入住（上一段离店日 = 下一段入住日）的客人及其连续段起始日期。",
           "WITH s AS (SELECT guest, check_in, check_out, LAG(check_out) OVER (PARTITION BY guest ORDER BY check_in) AS prev_out FROM stays) SELECT guest, check_in AS start_date, check_out FROM s WHERE prev_out = check_in ORDER BY guest, start_date;", ["用 LAG 取上一段离店日。", "相等就是连续。", "LAG(check_out) OVER (PARTITION BY guest ORDER BY check_in)。"]),
        ex("ads", "JOIN", 3, "查询每条内容的曝光量和点击量。",
           "SELECT c.title, SUM(d.impressions) AS impressions, SUM(d.clicks) AS clicks FROM daily_stats d JOIN contents c ON c.id = d.content_id GROUP BY c.id, c.title ORDER BY impressions DESC;", ["按内容汇总。", "SUM(impressions)、SUM(clicks)。", "GROUP BY c.id, c.title。"]),
        ex("ads", "综合案例", 4, "计算每条内容的点击率 CTR（点击 ÷ 曝光，保留 4 位小数），按 CTR 降序。",
           "SELECT c.title, ROUND(1.0 * SUM(d.clicks) / SUM(d.impressions), 4) AS ctr FROM daily_stats d JOIN contents c ON c.id = d.content_id GROUP BY c.id, c.title ORDER BY ctr DESC;", ["CTR = 点击/曝光。", "先 SUM 再相除。", "ROUND(1.0 * SUM(clicks) / SUM(impressions), 4)。"]),
        ex("ads", "综合案例", 4, "计算每个内容分类的平均 CTR（保留 4 位小数）。",
           "SELECT c.category, ROUND(1.0 * SUM(d.clicks) / SUM(d.impressions), 4) AS ctr FROM daily_stats d JOIN contents c ON c.id = d.content_id GROUP BY c.category ORDER BY ctr DESC;", ["按分类汇总点击和曝光。", "再相除。", "GROUP BY c.category。"]),
        ex("ads", "窗口函数", 4, "查询曝光量最高的内容及其曝光量。",
           "SELECT c.title, SUM(d.impressions) AS impressions FROM daily_stats d JOIN contents c ON c.id = d.content_id GROUP BY c.id, c.title ORDER BY impressions DESC, c.id ASC LIMIT 1;", ["按内容汇总曝光。", "降序取第一。", "ORDER BY impressions DESC LIMIT 1。"]),
        ex("loan", "SELECT / WHERE", 3, "查询所有贷款的客户、金额、到期日和还款日，按金额降序。",
           "SELECT customer, amount, due_date, repay_date FROM loans ORDER BY amount DESC;", ["表是 loans。", "repay_date 可能为空。", "ORDER BY amount DESC。"]),
        ex("loan", "日期函数", 4, "查询逾期记录（还款日晚于到期日，或到期未还），返回客户、金额、逾期天数。",
           "SELECT customer, amount, CAST(julianday(COALESCE(repay_date, '2024-07-31')) - julianday(due_date) AS INTEGER) AS overdue_days FROM loans WHERE COALESCE(repay_date, '2024-07-31') > due_date ORDER BY overdue_days DESC;", ["逾期 = 还款日 > 到期日。", "未还用 COALESCE 取统计日。", "julianday 相减算天数。"]),
        ex("loan", "综合案例", 4, "计算逾期率：逾期笔数 ÷ 总笔数（保留 4 位小数）。",
           "SELECT ROUND(1.0 * SUM(CASE WHEN COALESCE(repay_date, '2024-07-31') > due_date THEN 1 ELSE 0 END) / COUNT(*), 4) AS overdue_rate FROM loans;", ["用 CASE 标记逾期。", "SUM / COUNT。", "COALESCE(repay_date, 统计日)。"]),
        ex("loan", "GROUP BY / HAVING", 3, "统计每个客户的贷款笔数和总金额，按总金额降序。",
           "SELECT customer, COUNT(*) AS cnt, SUM(amount) AS total FROM loans GROUP BY customer ORDER BY total DESC;", ["按客户分组。", "COUNT(*) 和 SUM(amount)。", "GROUP BY customer。"]),
    ]


def main() -> None:
    build("hotel", SCHEMAS["hotel"], [("INSERT INTO stays VALUES (?,?,?,?,?,?)", STAYS)])
    build("ads", SCHEMAS["ads"], [
        ("INSERT INTO contents VALUES (?,?,?)", CONTENTS),
        ("INSERT INTO daily_stats VALUES (?,?,?,?,?)", DAILY),
    ])
    build("loan", SCHEMAS["loan"], [("INSERT INTO loans VALUES (?,?,?,?,?)", LOANS)])

    path = DATA / "exercises.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload["exercises"]
    seen = {(e.get("dataset", "shop"), re.sub(r"\d+", "?", e["reference_sql"].lower())) for e in items}
    counters: dict[str, int] = {}
    added = 0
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
        counters[item["dataset"]] = counters.get(item["dataset"], 0) + 1
        item["id"] = f"{item['dataset']}_{counters[item['dataset']]:02d}"
        items.append(item)
        seen.add(key)
        added += 1

    order = ["shop", "school", "hr", "movie", "hospital", "logistics", "library", "bank", "flights", "restaurant", "music", "app", "hotel", "ads", "loan"]
    items.sort(key=lambda e: (order.index(e.get("dataset", "shop")), e["difficulty"], e["id"]))
    payload["exercises"] = items
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("added", added, "total", len(items))


if __name__ == "__main__":
    main()
