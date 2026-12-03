"""第 11 套数据集：音乐播放（参考牛客题的『用户-歌曲-播放日志』结构，数据与题目全部原创）。"""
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
DROP TABLE IF EXISTS plays; DROP TABLE IF EXISTS songs; DROP TABLE IF EXISTS listeners;
CREATE TABLE listeners (id INTEGER PRIMARY KEY, name TEXT NOT NULL, age INTEGER NOT NULL, city TEXT NOT NULL);
CREATE TABLE songs (id INTEGER PRIMARY KEY, name TEXT NOT NULL, singer TEXT NOT NULL, category TEXT NOT NULL);
CREATE TABLE plays (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES listeners(id), song_id INTEGER NOT NULL REFERENCES songs(id), play_date TEXT NOT NULL);
"""

LISTENERS = [
    (1, "小林", 22, "北京"), (2, "阿May", 19, "上海"), (3, "老王", 28, "北京"),
    (4, "小周", 24, "深圳"), (5, "阿杰", 17, "杭州"), (6, "小美", 21, "上海"),
    (7, "老李", 31, "北京"), (8, "小陈", 25, "深圳"), (9, "小杨", 20, "杭州"),
    (10, "小吴", 26, "上海"), (11, "小徐", 23, "北京"), (12, "小孙", 29, "深圳"),
]
SONGS = [
    (1, "夜色温柔", "林一", "流行"), (2, "南方以南", "陈二", "民谣"),
    (3, "节奏机器", "张三", "电子"), (4, "旧日来信", "林一", "流行"),
    (5, "山间风", "陈二", "民谣"), (6, "电流城市", "张三", "电子"),
    (7, "夏日海", "李四", "流行"), (8, "无人电台", "李四", "摇滚"),
    (9, "夜行列车", "王五", "摇滚"), (10, "静默频道", "王五", "电子"),
]
PLAYS = []
for i in range(1, 61):
    PLAYS.append((i, (i % 12) + 1, (i % 10) + 1, f"2024-0{(i % 3) + 1}-{(i % 27) + 1:02d}"))
# 保证第 10 首歌从未被播放
PLAYS = [row for row in PLAYS if row[2] != 10]


def build() -> None:
    db = DATA / "music.db"
    if db.exists():
        db.unlink()
    conn = sqlite3.connect(db)
    try:
        conn.executescript(SCHEMA)
        conn.executemany("INSERT INTO listeners VALUES (?,?,?,?)", LISTENERS)
        conn.executemany("INSERT INTO songs VALUES (?,?,?,?)", SONGS)
        conn.executemany("INSERT INTO plays VALUES (?,?,?,?)", PLAYS)
        conn.commit()
        print("music ok", len(PLAYS), "plays")
    finally:
        conn.close()


def ex(topic, diff, q, sql, hints):
    return {"dataset": "music", "topic": topic, "difficulty": diff, "question": q,
            "reference_sql": sql, "hints": hints, "order_matters": "order by" in sql.lower()}


def exercises() -> list[dict]:
    return [
        ex("SELECT / WHERE", 1, "查询所有歌曲的名称和歌手。",
           "SELECT name, singer FROM songs;", ["表是 songs。", "两列：name、singer。", "SELECT name, singer FROM songs;"]),
        ex("SELECT / WHERE", 1, "查询所有听众的姓名和年龄。",
           "SELECT name, age FROM listeners;", ["表是 listeners。", "两列：name、age。", "SELECT name, age FROM listeners;"]),
        ex("GROUP BY / HAVING", 2, "查询播放次数最多的 5 首歌（歌名、次数）。",
           "SELECT s.name, COUNT(*) AS cnt FROM plays p JOIN songs s ON s.id = p.song_id GROUP BY s.id, s.name ORDER BY cnt DESC, s.id ASC LIMIT 5;", ["播放表连歌曲表。", "按歌分组计数。", "GROUP BY s.id, s.name ORDER BY cnt DESC LIMIT 5。"]),
        ex("JOIN", 2, "统计每个听众的播放次数（姓名、次数），按次数降序。",
           "SELECT l.name, COUNT(*) AS cnt FROM plays p JOIN listeners l ON l.id = p.user_id GROUP BY l.id, l.name ORDER BY cnt DESC, l.id ASC;", ["播放表连听众表。", "按听众分组。", "GROUP BY l.id, l.name。"]),
        ex("JOIN", 3, "统计 18 到 25 岁听众的播放次数。",
           "SELECT COUNT(*) AS cnt FROM plays p JOIN listeners l ON l.id = p.user_id WHERE l.age BETWEEN 18 AND 25;", ["年龄在 listeners 表。", "用 BETWEEN 过滤。", "WHERE l.age BETWEEN 18 AND 25。"]),
        ex("日期函数", 2, "按月统计播放量，按月份升序。",
           "SELECT substr(play_date, 1, 7) AS ym, COUNT(*) AS cnt FROM plays GROUP BY ym ORDER BY ym;", ["截取月份用 substr。", "按月份分组。", "GROUP BY substr(play_date,1,7)。"]),
        ex("窗口函数", 4, "查询每个月播放量最高的歌曲（月份、歌名、次数）。",
           "WITH t AS (SELECT substr(play_date, 1, 7) AS ym, s.name AS name, COUNT(*) AS cnt FROM plays p JOIN songs s ON s.id = p.song_id GROUP BY ym, s.id, s.name), r AS (SELECT ym, name, cnt, ROW_NUMBER() OVER (PARTITION BY ym ORDER BY cnt DESC, name ASC) AS rn FROM t) SELECT ym, name, cnt FROM r WHERE rn = 1 ORDER BY ym;", ["先按月、按歌计数。", "再按月分区排名。", "ROW_NUMBER() OVER (PARTITION BY ym ORDER BY cnt DESC)。"]),
        ex("GROUP BY / HAVING", 2, "统计每个歌手的播放量（歌手、次数），按次数降序。",
           "SELECT s.singer, COUNT(*) AS cnt FROM plays p JOIN songs s ON s.id = p.song_id GROUP BY s.singer ORDER BY cnt DESC;", ["按歌手分组。", "COUNT(*) 数播放。", "GROUP BY s.singer。"]),
        ex("JOIN", 3, "查询从未被播放过的歌曲名称。",
           "SELECT s.name FROM songs s LEFT JOIN plays p ON p.song_id = s.id WHERE p.id IS NULL ORDER BY s.id;", ["LEFT JOIN 保留所有歌。", "没播放的在右表是 NULL。", "WHERE p.id IS NULL。"]),
        ex("JOIN", 3, "统计每个城市的播放量，按播放量降序。",
           "SELECT l.city, COUNT(*) AS cnt FROM plays p JOIN listeners l ON l.id = p.user_id GROUP BY l.city ORDER BY cnt DESC;", ["城市在 listeners 表。", "按城市分组。", "GROUP BY l.city。"]),
    ]


def main() -> None:
    build()
    path = DATA / "exercises.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload["exercises"]
    seen = {(e.get("dataset", "shop"), re.sub(r"\d+", "?", e["reference_sql"].lower())) for e in items}
    added = 0
    for i, item in enumerate(exercises(), start=1):
        key = ("music", re.sub(r"\d+", "?", item["reference_sql"].lower()))
        if key in seen:
            continue
        try:
            r = sandbox.run_sql(item["reference_sql"], "music")
            r2 = sandbox.run_sql(item["reference_sql"], "music")
        except Exception as exc:  # noqa: BLE001
            print("FAIL", i, exc)
            continue
        if r["row_count"] == 0 or r["rows"] != r2["rows"]:
            print("EMPTY", i, item["question"][:18])
            continue
        item["id"] = f"mus_{i:02d}"
        items.append(item)
        added += 1

    order = ["shop", "school", "hr", "movie", "hospital", "logistics", "library", "bank", "flights", "restaurant", "music"]
    items.sort(key=lambda e: (order.index(e.get("dataset", "shop")), e["difficulty"], e["id"]))
    payload["exercises"] = items
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("added", added, "total", len(items))


if __name__ == "__main__":
    main()
