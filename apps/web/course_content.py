"""课程正文：1 章 5 节，示例 SQL 都可以直接运行。"""
from __future__ import annotations

SECTIONS = [
    {
        "key": "s1",
        "title": "第 1 节 · SELECT 基础",
        "summary": "从表里挑出你要的列。",
        "body": """
**SELECT 解决什么问题**：一张表有很多列，但你只关心其中几列。

```sql
SELECT name, city FROM users;
```

- `SELECT` 后面写列名，多个列用逗号隔开；
- `FROM` 后面写表名；
- 想给列改名，用 `AS`：`SELECT name AS 姓名 FROM users;`
- 想看成千上百行会卡，先用 `LIMIT 5` 试一下。

**记一句话**：先想清楚「要哪几列、从哪张表来」，再动手写。
""",
        "example": "SELECT name, city FROM users LIMIT 5;",
        "exercises": ["select_01"],
    },
    {
        "key": "s2",
        "title": "第 2 节 · WHERE 过滤",
        "summary": "只要满足条件的行。",
        "body": """
**WHERE 解决什么问题**：表里有 40 笔订单，你只想要金额大于 100 的。

```sql
SELECT name, price FROM products WHERE price > 100;
```

常用比较：`=`、`>`、`<`、`>=`、`<=`、`<>`（不等于）。

**顺序很重要**：`WHERE` 写在 `FROM` 之后，不能写在 `SELECT` 前面。

**常见坑**：文本要加单引号，例如 `WHERE city = '北京'`。
""",
        "example": "SELECT name, price FROM products WHERE price > 100;",
        "exercises": ["select_02", "select_03"],
    },
    {
        "key": "s3",
        "title": "第 3 节 · 多条件与 IN",
        "summary": "AND / OR / IN / BETWEEN。",
        "body": """
**多个条件**：

```sql
SELECT name, city FROM users
WHERE city = '北京' AND created_at >= '2024-01-01';
```

- `AND` 两个条件都要满足；`OR` 满足一个就行；
- 同一个列有多个候选值，用 `IN` 更清楚：

```sql
SELECT name, city FROM users WHERE city IN ('北京', '上海');
```

- 区间用 `BETWEEN a AND b`（包含两端）。

**注意优先级**：`AND` 比 `OR` 先算，混用时加括号。
""",
        "example": "SELECT name, city FROM users WHERE city IN ('北京', '上海');",
        "exercises": ["select_04"],
    },
    {
        "key": "s4",
        "title": "第 4 节 · 空值与坑",
        "summary": "NULL 不是 0，也不是空字符串。",
        "body": """
**NULL 是什么**：表示「不知道 / 没填」。它和 0、`''` 都不一样。

```sql
SELECT name FROM users WHERE city IS NULL;
```

- **不能用** `= NULL` 判断，结果永远不成立；
- 判断空值用 `IS NULL`，判断非空用 `IS NOT NULL`；
- 更隐蔽的坑：`NOT IN` 的候选值里如果有 NULL，整个条件可能一行都匹配不上。

**做数据题时先问一句**：这个字段会不会有空值？
""",
        "example": "SELECT name FROM users WHERE city IS NULL;",
        "exercises": ["select_05"],
    },
    {
        "key": "s5",
        "title": "第 5 节 · ORDER BY 与 LIMIT",
        "summary": "排序、取前几名。",
        "body": """
**排序**：

```sql
SELECT name, price FROM products
ORDER BY price DESC, id ASC
LIMIT 5;
```

- `DESC` 从大到小，`ASC` 从小到大（默认）；
- 可以写多个字段：第一个决定主顺序，第二个只在并列时生效；
- 并列时一定要加一个唯一字段（比如 `id`）兜底，否则每次顺序可能不一样。

**取前 N 名**：`LIMIT 5`。它总是写在最后。
""",
        "example": "SELECT name, price FROM products ORDER BY price DESC, id ASC LIMIT 5;",
        "exercises": ["order_01", "order_02", "order_03"],
    },
]


def get(key: str) -> dict:
    for section in SECTIONS:
        if section["key"] == key:
            return section
    return SECTIONS[0]
