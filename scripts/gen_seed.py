"""生成 data/seed.sql（确定性数据，不随机）。

运行：python scripts/gen_seed.py
数据设计约束见 docs/05_MVP实施方案.md 第 4 节。
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "services" / "sql-api" / "data" / "seed.sql"

# --- 用户：12 人，4 个城市 + 2 个空城市，2 人无订单（id 11、12） -----------------
USERS = [
    (1, "张三", "北京", "2023-06-01"),
    (2, "李四", "上海", "2023-07-15"),
    (3, "王五", "北京", "2023-08-20"),
    (4, "赵六", "深圳", "2023-09-05"),
    (5, "钱七", None, "2023-10-11"),
    (6, "孙八", "杭州", "2023-11-02"),
    (7, "周九", "上海", "2023-12-18"),
    (8, "吴十", "北京", "2024-01-09"),
    (9, "郑一", "深圳", "2024-01-25"),
    (10, "王二", None, "2024-02-03"),
    (11, "冯三", "杭州", "2024-02-14"),
    (12, "陈四", "上海", "2024-02-28"),
]

# --- 商品：10 个，3 个类目；8/9/10 从未售出 -------------------------------------
PRODUCTS = [
    (1, "机械键盘", "电子", 299),
    (2, "无线鼠标", "电子", 129),
    (3, "显示器", "电子", 899),
    (4, "笔记本", "办公", 35),
    (5, "钢笔", "办公", 88),
    (6, "台灯", "家居", 159),
    (7, "文件夹", "办公", 12),
    (8, "抱枕", "家居", 59),
    (9, "地毯", "家居", 249),
    (10, "相框", "家居", 45),
]

# --- 订单：40 笔，10 个用户有单；金额有并列（500 两笔、300 四笔） -----------------
AMOUNTS = {
    1: [300, 120, 80, 60],            # 560
    2: [500, 200, 50],                # 750
    3: [200, 150, 100, 90, 60],       # 600
    4: [980, 20],                     # 1000
    5: [300, 250, 100],               # 650
    6: [120, 110, 100, 90],           # 420
    7: [300, 200, 150, 100, 50],      # 800
    8: [60, 40, 30],                  # 130
    9: [90, 80, 70, 60, 50, 40],      # 390
    10: [500, 400, 300, 200, 100],    # 1500
}

START = dt.date(2024, 1, 5)


def build_orders() -> list[tuple[int, int, int, str]]:
    rows: list[tuple[int, int, int, str]] = []
    oid = 1
    for uid, amounts in AMOUNTS.items():
        for amt in amounts:
            created = START + dt.timedelta(days=3 * (oid - 1))
            rows.append((oid, uid, amt, created.isoformat()))
            oid += 1
    assert oid - 1 == 40, oid
    return rows


def build_items(orders: list[tuple[int, int, int, str]]) -> list[tuple[int, int, int]]:
    """每单 2 个商品，只从 1..7 里选，保证 8/9/10 永不出售。"""
    rows: list[tuple[int, int, int]] = []
    for oid, _, _, _ in orders:
        p1 = (oid % 7) + 1
        p2 = ((oid * 3 + 1) % 7) + 1
        if p2 == p1:
            p2 = (p1 % 7) + 1
        rows.append((oid, p1, (oid % 4) + 1))
        rows.append((oid, p2, ((oid * 2) % 3) + 1))
    return rows


def sql_str(v) -> str:
    if v is None:
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"


def main() -> None:
    orders = build_orders()
    items = build_items(orders)

    lines: list[str] = [
        "-- 本文件由 scripts/gen_seed.py 生成，请勿手改。",
        "-- 数据约束：2 个无订单用户、3 个未售商品、2 笔同额订单、2 个空城市。",
        "",
        "DELETE FROM order_items;",
        "DELETE FROM orders;",
        "DELETE FROM products;",
        "DELETE FROM users;",
        "",
    ]
    lines.append("INSERT INTO users (id, name, city, created_at) VALUES")
    lines.append(",\n".join(f"  ({i}, {sql_str(n)}, {sql_str(c)}, {sql_str(d)})" for i, n, c, d in USERS) + ";")
    lines.append("")
    lines.append("INSERT INTO products (id, name, category, price) VALUES")
    lines.append(",\n".join(f"  ({i}, {sql_str(n)}, {sql_str(c)}, {p})" for i, n, c, p in PRODUCTS) + ";")
    lines.append("")
    lines.append("INSERT INTO orders (id, user_id, amount, created_at) VALUES")
    lines.append(",\n".join(f"  ({i}, {u}, {a}, {sql_str(d)})" for i, u, a, d in orders) + ";")
    lines.append("")
    lines.append("INSERT INTO order_items (order_id, product_id, quantity) VALUES")
    lines.append(",\n".join(f"  ({o}, {p}, {q})" for o, p, q in items) + ";")
    lines.append("")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT}  users={len(USERS)} products={len(PRODUCTS)} orders={len(orders)} items={len(items)}")


if __name__ == "__main__":
    main()
