"""再扩 4 套业务库：影视 / 医院 / 物流 / 图书馆，并追加题目。"""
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
    "movie": """
    DROP TABLE IF EXISTS reviews; DROP TABLE IF EXISTS movies;
    CREATE TABLE movies (id INTEGER PRIMARY KEY, title TEXT NOT NULL, genre TEXT NOT NULL, year INTEGER NOT NULL, rating REAL NOT NULL);
    CREATE TABLE reviews (id INTEGER PRIMARY KEY, movie_id INTEGER NOT NULL REFERENCES movies(id), user_name TEXT NOT NULL, score INTEGER NOT NULL, created_at TEXT NOT NULL);
    """,
    "hospital": """
    DROP TABLE IF EXISTS visits; DROP TABLE IF EXISTS doctors; DROP TABLE IF EXISTS clinics;
    CREATE TABLE clinics (id INTEGER PRIMARY KEY, name TEXT NOT NULL, floor INTEGER NOT NULL);
    CREATE TABLE doctors (id INTEGER PRIMARY KEY, name TEXT NOT NULL, clinic_id INTEGER NOT NULL REFERENCES clinics(id), title TEXT NOT NULL, fee INTEGER NOT NULL);
    CREATE TABLE visits (id INTEGER PRIMARY KEY, patient TEXT NOT NULL, doctor_id INTEGER NOT NULL REFERENCES doctors(id), fee INTEGER NOT NULL, visit_date TEXT NOT NULL);
    """,
    "logistics": """
    DROP TABLE IF EXISTS shipments; DROP TABLE IF EXISTS warehouses;
    CREATE TABLE warehouses (id INTEGER PRIMARY KEY, city TEXT NOT NULL, capacity INTEGER NOT NULL);
    CREATE TABLE shipments (id INTEGER PRIMARY KEY, order_no TEXT NOT NULL, warehouse_id INTEGER NOT NULL REFERENCES warehouses(id), weight REAL NOT NULL, fee INTEGER NOT NULL, shipped_at TEXT NOT NULL);
    """,
    "library": """
    DROP TABLE IF EXISTS loans; DROP TABLE IF EXISTS books;
    CREATE TABLE books (id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL, price REAL NOT NULL);
    CREATE TABLE loans (id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL REFERENCES books(id), borrower TEXT NOT NULL, borrow_date TEXT NOT NULL, return_date TEXT);
    """,
}

MOVIES = [
    (1, "星际旅程", "科幻", 2014, 9.2), (2, "城市之光", "剧情", 2018, 8.6),
    (3, "深蓝计划", "科幻", 2020, 7.9), (4, "山与海", "剧情", 2016, 8.8),
    (5, "笑忘书", "喜剧", 2019, 7.2), (6, "无声证词", "悬疑", 2021, 8.4),
    (7, "追风少年", "剧情", 2015, 9.0), (8, "最后一班", "悬疑", 2022, 7.6),
    (9, "旧时光", "剧情", 2013, 6.9), (10, "未来方程", "科幻", 2023, 8.1),
]
MOVIE_REVIEWS = [
    (1, 1, "小林", 10, "2024-01-05"), (2, 1, "阿May", 9, "2024-01-06"), (3, 1, "老王", 10, "2024-01-07"),
    (4, 1, "小周", 8, "2024-01-08"), (5, 1, "阿May", 9, "2024-01-09"),
    (6, 2, "小林", 9, "2024-02-01"), (7, 2, "老李", 8, "2024-02-02"), (8, 2, "小周", 9, "2024-02-03"),
    (9, 2, "阿May", 8, "2024-02-04"),
    (10, 4, "老王", 9, "2024-03-01"), (11, 4, "小林", 8, "2024-03-02"), (12, 4, "阿May", 9, "2024-03-03"),
    (13, 7, "小周", 9, "2024-03-10"), (14, 7, "老李", 9, "2024-03-11"), (15, 7, "小林", 10, "2024-03-12"),
] + [(16 + i, ((i % 5) + 1), f"观众{i}", 7 + (i % 3), f"2024-04-{i + 1:02d}") for i in range(9)]

CLINICS = [(1, "内科", 2), (2, "外科", 3), (3, "儿科", 1), (4, "口腔科", 4)]
DOCTORS = [
    (1, "张医生", 1, "主任", 80), (2, "李医生", 1, "副主任", 60), (3, "王医生", 2, "主任", 100),
    (4, "赵医生", 2, "主治", 50), (5, "陈医生", 3, "主治", 40), (6, "刘医生", 3, "副主任", 55),
    (7, "杨医生", 4, "主任", 120), (8, "周医生", 4, "住院", 30),
]
VISITS = [(i, f"患者{i:02d}", (i % 7) + 1, [80, 60, 100, 50, 40, 55, 120][i % 7], f"2024-05-{(i % 20) + 1:02d}") for i in range(1, 21)]

WAREHOUSES = [(1, "北京", 10000), (2, "上海", 8000), (3, "广州", 6000), (4, "成都", 4000)]
SHIPMENTS = [(i, f"SF{i:05d}", (i % 3) + 1, round(2.5 + (i * 1.7) % 20, 1), 15 + (i * 13) % 120, f"2024-06-{(i % 20) + 1:02d}") for i in range(1, 21)]

BOOKS = [
    (1, "数据库系统概论", "计算机", 59.0), (2, "算法导论", "计算机", 128.0),
    (3, "人类简史", "历史", 68.0), (4, "活着", "文学", 45.0),
    (5, "三体", "科幻", 93.0), (6, "围城", "文学", 39.0),
    (7, "经济学原理", "经管", 88.0), (8, "设计心理学", "设计", 72.0),
    (9, "冷门奇书", "其他", 30.0), (10, "无人问津", "其他", 25.0),
]
LOANS = [(i, (i % 8) + 1, f"读者{i % 5 + 1}", f"2024-07-{(i % 20) + 1:02d}",
          None if i % 4 == 0 else f"2024-08-{(i % 20) + 1:02d}") for i in range(1, 21)]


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


def ex(dataset, topic, diff, question, sql, hints):
    return {"dataset": dataset, "topic": topic, "difficulty": diff, "question": question,
            "reference_sql": sql, "hints": hints, "order_matters": "order by" in sql.lower()}


def new_exercises() -> list[dict]:
    out: list[dict] = []
    # ---- 影视 ----
    out += [
        ex("movie", "SELECT / WHERE", 1, "查询所有电影的标题和评分。",
           "SELECT title, rating FROM movies;", ["两列：title、rating。", "表是 movies。", "SELECT title, rating FROM movies;"]),
        ex("movie", "SELECT / WHERE", 1, "查询评分高于 8.5 的电影标题和年份。",
           "SELECT title, year FROM movies WHERE rating > 8.5;", ["过滤用 WHERE。", "评分列是 rating。", "WHERE rating > 8.5。"]),
        ex("movie", "SELECT / WHERE", 2, "查询 2018 年及以后上映的科幻电影标题。",
           "SELECT title FROM movies WHERE genre = '科幻' AND year >= 2018;", ["两个条件用 AND。", "类型是 genre。", "WHERE genre = '科幻' AND year >= 2018。"]),
        ex("movie", "ORDER BY / LIMIT", 2, "查询评分最高的 5 部电影标题和评分。",
           "SELECT title, rating FROM movies ORDER BY rating DESC, id ASC LIMIT 5;", ["按评分降序。", "并列用 id 兜底。", "ORDER BY rating DESC LIMIT 5。"]),
        ex("movie", "GROUP BY / HAVING", 2, "统计每个类型的电影数量，按数量降序。",
           "SELECT genre, COUNT(*) AS cnt FROM movies GROUP BY genre ORDER BY cnt DESC;", ["按 genre 分组。", "COUNT(*) 数电影。", "GROUP BY genre ORDER BY cnt DESC。"]),
        ex("movie", "JOIN", 3, "查询每部电影的平均评分（标题、平均分，保留 1 位小数），按平均分降序。",
           "SELECT m.title, ROUND(AVG(r.score), 1) AS avg_score FROM reviews r JOIN movies m ON m.id = r.movie_id GROUP BY m.id, m.title ORDER BY avg_score DESC;", ["评论表里只有 movie_id。", "连 movies 取标题。", "GROUP BY m.id, m.title。"]),
        ex("movie", "GROUP BY / HAVING", 3, "查询评论数不少于 4 条的电影标题和评论数。",
           "SELECT m.title, COUNT(*) AS cnt FROM reviews r JOIN movies m ON m.id = r.movie_id GROUP BY m.id, m.title HAVING COUNT(*) >= 4 ORDER BY cnt DESC;", ["按电影分组数评论。", "过滤组用 HAVING。", "HAVING COUNT(*) >= 4。"]),
        ex("movie", "GROUP BY / HAVING", 2, "统计每个用户的评论条数，按条数降序。",
           "SELECT user_name, COUNT(*) AS cnt FROM reviews GROUP BY user_name ORDER BY cnt DESC;", ["按用户分组。", "COUNT(*) 数评论。", "GROUP BY user_name。"]),
        ex("movie", "子查询", 3, "查询评分最高的电影标题（用子查询）。",
           "SELECT title FROM movies WHERE rating = (SELECT MAX(rating) FROM movies);", ["先求最高分。", "再拿分数等于它。", "WHERE rating = (SELECT MAX(rating) FROM movies)。"]),
        ex("movie", "JOIN", 3, "查询没有任何评论的电影标题。",
           "SELECT m.title FROM movies m LEFT JOIN reviews r ON r.movie_id = m.id WHERE r.id IS NULL ORDER BY m.id;", ["LEFT JOIN 保留所有电影。", "没评论的在右表是 NULL。", "WHERE r.id IS NULL。"]),
    ]
    # ---- 医院 ----
    out += [
        ex("hospital", "SELECT / WHERE", 1, "查询所有医生的姓名和职称。",
           "SELECT name, title FROM doctors;", ["两列：name、title。", "表是 doctors。", "SELECT name, title FROM doctors;"]),
        ex("hospital", "SELECT / WHERE", 2, "查询挂号费高于 60 的医生姓名和费用。",
           "SELECT name, fee FROM doctors WHERE fee > 60;", ["过滤用 WHERE。", "费用列是 fee。", "WHERE fee > 60。"]),
        ex("hospital", "GROUP BY / HAVING", 2, "统计每个科室的医生人数（显示科室名），按人数降序。",
           "SELECT c.name, COUNT(*) AS cnt FROM doctors d JOIN clinics c ON c.id = d.clinic_id GROUP BY c.id, c.name ORDER BY cnt DESC;", ["按科室分组。", "连 clinics 取名字。", "GROUP BY c.id, c.name。"]),
        ex("hospital", "GROUP BY / HAVING", 2, "统计每位医生的接诊次数，按次数降序。",
           "SELECT d.name, COUNT(*) AS cnt FROM visits v JOIN doctors d ON d.id = v.doctor_id GROUP BY d.id, d.name ORDER BY cnt DESC;", ["按医生分组。", "COUNT(*) 数就诊。", "GROUP BY d.id, d.name。"]),
        ex("hospital", "ORDER BY / LIMIT", 2, "查询挂号费最高的 3 位医生姓名和费用。",
           "SELECT name, fee FROM doctors ORDER BY fee DESC, id ASC LIMIT 3;", ["按费用降序。", "并列用 id 兜底。", "ORDER BY fee DESC LIMIT 3。"]),
        ex("hospital", "JOIN", 3, "查询每个科室的总收入（科室名、总收入），按收入降序。",
           "SELECT c.name, SUM(v.fee) AS total FROM visits v JOIN doctors d ON d.id = v.doctor_id JOIN clinics c ON c.id = d.clinic_id GROUP BY c.id, c.name ORDER BY total DESC;", ["就诊→医生→科室三张表。", "收入是 SUM(fee)。", "GROUP BY c.id, c.name。"]),
        ex("hospital", "GROUP BY / HAVING", 3, "查询总收入超过 600 的科室名称和总收入。",
           "SELECT c.name, SUM(v.fee) AS total FROM visits v JOIN doctors d ON d.id = v.doctor_id JOIN clinics c ON c.id = d.clinic_id GROUP BY c.id, c.name HAVING SUM(v.fee) > 600;", ["先算每科室收入。", "过滤组用 HAVING。", "HAVING SUM(v.fee) > 600。"]),
        ex("hospital", "JOIN", 3, "查询没有接诊记录的医生姓名。",
           "SELECT d.name FROM doctors d LEFT JOIN visits v ON v.doctor_id = d.id WHERE v.id IS NULL ORDER BY d.id;", ["LEFT JOIN 保留所有医生。", "没接诊的在右表是 NULL。", "WHERE v.id IS NULL。"]),
        ex("hospital", "子查询", 3, "查询平均挂号费最高的科室名称。",
           "SELECT c.name FROM doctors d JOIN clinics c ON c.id = d.clinic_id GROUP BY c.id, c.name ORDER BY AVG(d.fee) DESC LIMIT 1;", ["先按科室算平均。", "再排序取第一。", "ORDER BY AVG(d.fee) DESC LIMIT 1。"]),
        ex("hospital", "函数与 CASE", 3, "按挂号费分档统计医生人数：高（≥100）、中（60-99）、低（<60）。",
           "SELECT CASE WHEN fee >= 100 THEN '高' WHEN fee >= 60 THEN '中' ELSE '低' END AS band, COUNT(*) AS cnt FROM doctors GROUP BY band ORDER BY cnt DESC;", ["CASE WHEN 分档。", "阈值是 100 和 60。", "GROUP BY band。"]),
    ]
    # ---- 物流 ----
    out += [
        ex("logistics", "SELECT / WHERE", 1, "查询所有运单的运单号和运费。",
           "SELECT order_no, fee FROM shipments;", ["两列：order_no、fee。", "表是 shipments。", "SELECT order_no, fee FROM shipments;"]),
        ex("logistics", "SELECT / WHERE", 2, "查询重量大于 10kg 的运单号和重量。",
           "SELECT order_no, weight FROM shipments WHERE weight > 10;", ["过滤用 WHERE。", "重量列是 weight。", "WHERE weight > 10。"]),
        ex("logistics", "GROUP BY / HAVING", 2, "统计每个仓库的运单数（显示仓库城市），按运单数降序。",
           "SELECT w.city, COUNT(*) AS cnt FROM shipments s JOIN warehouses w ON w.id = s.warehouse_id GROUP BY w.id, w.city ORDER BY cnt DESC;", ["按仓库分组。", "连 warehouses 取城市。", "GROUP BY w.id, w.city。"]),
        ex("logistics", "GROUP BY / HAVING", 3, "统计每个仓库的总运费（城市、总额），按总额降序。",
           "SELECT w.city, SUM(s.fee) AS total FROM shipments s JOIN warehouses w ON w.id = s.warehouse_id GROUP BY w.id, w.city ORDER BY total DESC;", ["运费是 SUM(fee)。", "连仓库表取城市。", "GROUP BY w.id, w.city。"]),
        ex("logistics", "ORDER BY / LIMIT", 2, "查询运费最高的 5 个运单号和运费。",
           "SELECT order_no, fee FROM shipments ORDER BY fee DESC, id ASC LIMIT 5;", ["按运费降序。", "取前 5 行。", "ORDER BY fee DESC LIMIT 5。"]),
        ex("logistics", "GROUP BY / HAVING", 3, "查询总运费超过 500 的仓库城市和总额。",
           "SELECT w.city, SUM(s.fee) AS total FROM shipments s JOIN warehouses w ON w.id = s.warehouse_id GROUP BY w.id, w.city HAVING SUM(s.fee) > 500;", ["先按仓库汇总。", "过滤组用 HAVING。", "HAVING SUM(s.fee) > 500。"]),
        ex("logistics", "JOIN", 3, "查询没有运单的仓库城市。",
           "SELECT w.city FROM warehouses w LEFT JOIN shipments s ON s.warehouse_id = w.id WHERE s.id IS NULL ORDER BY w.id;", ["LEFT JOIN 保留所有仓库。", "没运单的在右表是 NULL。", "WHERE s.id IS NULL。"]),
        ex("logistics", "函数与 CASE", 3, "按重量段统计运单数：重（>15kg）、中（10-15kg）、轻（<10kg）。",
           "SELECT CASE WHEN weight > 15 THEN '重' WHEN weight >= 10 THEN '中' ELSE '轻' END AS band, COUNT(*) AS cnt FROM shipments GROUP BY band ORDER BY cnt DESC;", ["CASE WHEN 分档。", "阈值 15 和 10。", "GROUP BY band。"]),
        ex("logistics", "子查询", 3, "查询平均重量最重的仓库城市。",
           "SELECT w.city FROM shipments s JOIN warehouses w ON w.id = s.warehouse_id GROUP BY w.id, w.city ORDER BY AVG(s.weight) DESC LIMIT 1;", ["按仓库算平均重量。", "排序取第一。", "ORDER BY AVG(s.weight) DESC LIMIT 1。"]),
        ex("logistics", "JOIN", 2, "查询每个运单的运单号、仓库城市和运费。",
           "SELECT s.order_no, w.city, s.fee FROM shipments s JOIN warehouses w ON w.id = s.warehouse_id ORDER BY s.id;", ["运单表连仓库表。", "条件是 w.id = s.warehouse_id。", "JOIN warehouses w ON w.id = s.warehouse_id。"]),
    ]
    # ---- 图书馆 ----
    out += [
        ex("library", "SELECT / WHERE", 1, "查询所有书的书名和分类。",
           "SELECT title, category FROM books;", ["两列：title、category。", "表是 books。", "SELECT title, category FROM books;"]),
        ex("library", "SELECT / WHERE", 2, "查询价格高于 60 的书名和价格。",
           "SELECT title, price FROM books WHERE price > 60;", ["过滤用 WHERE。", "价格列是 price。", "WHERE price > 60。"]),
        ex("library", "GROUP BY / HAVING", 2, "统计每个分类的书本数，按数量降序。",
           "SELECT category, COUNT(*) AS cnt FROM books GROUP BY category ORDER BY cnt DESC;", ["按分类分组。", "COUNT(*) 数书。", "GROUP BY category。"]),
        ex("library", "JOIN", 3, "查询借阅次数最多的书（书名、次数）。",
           "SELECT b.title, COUNT(*) AS cnt FROM loans l JOIN books b ON b.id = l.book_id GROUP BY b.id, b.title ORDER BY cnt DESC, b.id ASC LIMIT 1;", ["借阅表连书表。", "按书分组数次数。", "ORDER BY cnt DESC LIMIT 1。"]),
        ex("library", "GROUP BY / HAVING", 2, "统计每个借阅人的借阅次数，按次数降序。",
           "SELECT borrower, COUNT(*) AS cnt FROM loans GROUP BY borrower ORDER BY cnt DESC;", ["按借阅人分组。", "COUNT(*) 数借阅。", "GROUP BY borrower。"]),
        ex("library", "SELECT / WHERE", 2, "查询还没有归还的借阅记录：书名、借阅人、借阅日期。",
           "SELECT b.title, l.borrower, l.borrow_date FROM loans l JOIN books b ON b.id = l.book_id WHERE l.return_date IS NULL;", ["没归还就是 return_date 为 NULL。", "要连 books 取书名。", "WHERE l.return_date IS NULL。"]),
        ex("library", "JOIN", 3, "查询每本书的借阅次数（没借过的显示 0），按次数降序。",
           "SELECT b.title, COUNT(l.id) AS cnt FROM books b LEFT JOIN loans l ON l.book_id = b.id GROUP BY b.id, b.title ORDER BY cnt DESC, b.id ASC;", ["LEFT JOIN 保留所有书。", "COUNT(l.id) 没借过算 0。", "GROUP BY b.id, b.title。"]),
        ex("library", "GROUP BY / HAVING", 3, "查询借阅次数不少于 3 次的书名和次数。",
           "SELECT b.title, COUNT(*) AS cnt FROM loans l JOIN books b ON b.id = l.book_id GROUP BY b.id, b.title HAVING COUNT(*) >= 3 ORDER BY cnt DESC;", ["按书分组数次数。", "过滤组用 HAVING。", "HAVING COUNT(*) >= 3。"]),
        ex("library", "子查询", 3, "查询平均价格最高的分类。",
           "SELECT category FROM books GROUP BY category ORDER BY AVG(price) DESC LIMIT 1;", ["按分类算平均价。", "排序取第一。", "ORDER BY AVG(price) DESC LIMIT 1。"]),
        ex("library", "JOIN", 3, "查询从未被借阅的书名。",
           "SELECT b.title FROM books b LEFT JOIN loans l ON l.book_id = b.id WHERE l.id IS NULL ORDER BY b.id;", ["LEFT JOIN 保留所有书。", "没借过的在右表是 NULL。", "WHERE l.id IS NULL。"]),
    ]
    return out


def main() -> None:
    build("movie", SCHEMAS["movie"], [
        ("INSERT INTO movies VALUES (?,?,?,?,?)", MOVIES),
        ("INSERT INTO reviews VALUES (?,?,?,?,?)", MOVIE_REVIEWS),
    ])
    build("hospital", SCHEMAS["hospital"], [
        ("INSERT INTO clinics VALUES (?,?,?)", CLINICS),
        ("INSERT INTO doctors VALUES (?,?,?,?,?)", DOCTORS),
        ("INSERT INTO visits VALUES (?,?,?,?,?)", VISITS),
    ])
    build("logistics", SCHEMAS["logistics"], [
        ("INSERT INTO warehouses VALUES (?,?,?)", WAREHOUSES),
        ("INSERT INTO shipments VALUES (?,?,?,?,?,?)", SHIPMENTS),
    ])
    build("library", SCHEMAS["library"], [
        ("INSERT INTO books VALUES (?,?,?,?)", BOOKS),
        ("INSERT INTO loans VALUES (?,?,?,?,?)", LOANS),
    ])

    path = DATA / "exercises.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload["exercises"]
    seen = {(e.get("dataset", "shop"), re.sub(r"\d+", "?", e["reference_sql"].lower())) for e in items}
    counters: dict[str, int] = {}

    for item in new_exercises():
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
            print("EMPTY", item["dataset"], item["question"][:20])
            continue
        prefix = {"movie": "mov", "hospital": "hos", "logistics": "log", "library": "lib"}[item["dataset"]]
        counters[prefix] = counters.get(prefix, 0) + 1
        item["id"] = f"{prefix}_{counters[prefix]:02d}"
        items.append(item)
        seen.add(key)

    order = ["shop", "school", "hr", "movie", "hospital", "logistics", "library"]
    items.sort(key=lambda e: (order.index(e.get("dataset", "shop")), e["difficulty"], e["id"]))
    payload["exercises"] = items
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    from collections import Counter
    print("total", len(items), dict(Counter(e.get("dataset", "shop") for e in items)))


if __name__ == "__main__":
    main()
