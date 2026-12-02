"""课程正文：8 节，每节都是「原表 -> SQL -> 结果表」，自动运行，不需要用户输入。

讲解顺序参考 SQLBolt（概念短、例子小、立刻看到结果），
示例 SQL 与 20 道练习题**不重复**。
"""
from __future__ import annotations

SECTIONS = [
    {
        "key": "s1",
        "title": "第 1 节 · SELECT 基础",
        "summary": "从表里挑出你要的列。",
        "tables": ["products"],
        "body": """
**一句话**：SELECT 决定“看哪几列”，FROM 决定“从哪张表看”。

```sql
SELECT 列1, 列2 FROM 表名;
```

- 列名之间用逗号隔开；`*` 表示所有列；
- 想改列名用 `AS`：`SELECT name AS 商品名 FROM products;`
- 列太多时先只选两列，结果更清爽。

**常见坑**：顺序是 `SELECT ... FROM ...`，不能反过来。
""",
        "sql": "SELECT name, category FROM products;",
        "exercises": ["select_01"],
    },
    {
        "key": "s2",
        "title": "第 2 节 · WHERE 过滤",
        "summary": "只要满足条件的行。",
        "tables": ["orders"],
        "body": """
**一句话**：WHERE 决定“看哪些行”，写在 FROM 后面。

```sql
SELECT 列 FROM 表 WHERE 条件;
```

- 比较：`=`、`>`、`<`、`>=`、`<=`、`<>`（不等于）；
- 文本要加单引号：`WHERE category = '电子'`；
- 数字不要加引号：`WHERE amount >= 300`。

**常见坑**：条件写错不会报错，只会返回空结果——先看数据长什么样。
""",
        "sql": "SELECT id, amount FROM orders WHERE amount >= 300;",
        "exercises": ["select_02", "select_03"],
    },
    {
        "key": "s3",
        "title": "第 3 节 · IN / BETWEEN / LIKE",
        "summary": "多个候选值、区间、模糊匹配。",
        "tables": ["products"],
        "body": """
**三种常用写法**：

```sql
-- 候选值
SELECT name FROM products WHERE category IN ('办公', '家居');
-- 区间（包含两端）
SELECT name FROM orders WHERE amount BETWEEN 100 AND 300;
-- 模糊匹配：% 表示任意多个字符
SELECT name FROM users WHERE name LIKE '王%';
```

- `IN` 比一长串 `OR` 好读；
- `BETWEEN a AND b` 等于 `>= a AND <= b`；
- `LIKE '王%'` 是“以王开头”，`'%王'` 是“以王结尾”。
""",
        "sql": "SELECT name, price FROM products WHERE category IN ('办公', '家居');",
        "exercises": ["select_04"],
    },
    {
        "key": "s4",
        "title": "第 4 节 · NULL 与坑",
        "summary": "空值不是 0，也不是空字符串。",
        "tables": ["users"],
        "body": """
**一句话**：NULL 表示“不知道 / 没填”，它和 0、`''` 都不一样。

```sql
SELECT name FROM users WHERE city IS NULL;      -- 空
SELECT name FROM users WHERE city IS NOT NULL;  -- 非空
```

- **不能用** `= NULL` 判断，结果永远不成立；
- `NOT IN` 的候选里如果有 NULL，整个条件可能一行都匹配不上；
- 聚合时 `SUM` 会忽略 NULL，`COUNT(*)` 不会。

**常见坑**：`WHERE city = ''` 找不到空值，因为 NULL 不等于空字符串。
""",
        "sql": "SELECT name, COALESCE(city, '未填写') AS city FROM users;",
        "exercises": ["select_05"],
    },
    {
        "key": "s5",
        "title": "第 5 节 · ORDER BY 与 LIMIT",
        "summary": "排序、取前几名。",
        "tables": ["products"],
        "body": """
```sql
SELECT name, category, price FROM products
ORDER BY category ASC, price DESC
LIMIT 6;
```

- `DESC` 从大到小，`ASC` 从小到大（默认）；
- 多个排序字段：前一个决定主顺序，后一个只在并列时生效；
- 并列时加唯一字段（如 `id`）兜底，否则每次顺序可能不同；
- `LIMIT n` 取前 n 行，永远写在最后。

**常见坑**：只写 `ORDER BY price` 时，价格相同的行顺序是不确定的。
""",
        "sql": "SELECT name, category, price FROM products ORDER BY category ASC, price DESC LIMIT 6;",
        "exercises": ["order_01", "order_02", "order_03"],
    },
    {
        "key": "s6",
        "title": "第 6 节 · 聚合与 GROUP BY",
        "summary": "把多行压成一行：COUNT / SUM / AVG。",
        "tables": ["products"],
        "body": """
**一句话**：GROUP BY 决定“按什么分组”，聚合函数决定“每组算什么”。

```sql
SELECT category, COUNT(*) AS cnt
FROM products
GROUP BY category;
```

- `COUNT(*)` 数行数，`SUM(x)` 求和，`AVG(x)` 求平均；
- `GROUP BY` 之后的列，要么是分组列，要么是聚合结果；
- 过滤“组”要用 `HAVING`，不是 `WHERE`。

**常见坑**：`WHERE` 在分组前过滤行，`HAVING` 在分组后过滤组，顺序不能反。
""",
        "sql": "SELECT category, COUNT(*) AS cnt FROM products GROUP BY category;",
        "exercises": ["group_01", "group_02", "group_03", "group_04"],
    },
    {
        "key": "s7",
        "title": "第 7 节 · JOIN",
        "summary": "把两张表按关系拼起来。",
        "tables": ["orders", "users"],
        "body": """
**一句话**：JOIN 用“两边的共同字段”把行接起来。

```sql
SELECT o.id, u.name, o.amount
FROM orders o
JOIN users u ON u.id = o.user_id;
```

- `ON` 写连接条件，通常是“主键 = 外键”；
- `INNER JOIN` 只保留两边都匹配的行；
- `LEFT JOIN` 保留左表全部行，右表没匹配的地方是 NULL；
- 给表起别名（`users u`），写列时用 `u.name` 更清楚。

**常见坑**：想找“没有订单的用户”，用 INNER JOIN 会把人直接过滤掉，必须用 LEFT JOIN。
""",
        "sql": "SELECT o.id, u.name, o.amount FROM orders o JOIN users u ON u.id = o.user_id WHERE o.amount > 800;",
        "exercises": ["join_01", "join_02", "join_03", "join_04", "join_05"],
    },
    {
        "key": "s8",
        "title": "第 8 节 · 子查询入门",
        "summary": "把一条查询的结果，当成另一条查询的条件。",
        "tables": ["users", "orders"],
        "body": """
**一句话**：子查询就是“括号里再写一条 SELECT”。

```sql
SELECT name FROM users
WHERE id IN (SELECT user_id FROM orders WHERE amount > 500);
```

- 放在 `WHERE` 里，用括号包起来；
- 返回单值的子查询可以直接比较：`WHERE price > (SELECT AVG(price) FROM products)`；
- 返回多值的子查询配 `IN` 或 `NOT IN`；
- 子查询能解决的，JOIN 大多也能解决，先选读得懂的写法。

**常见坑**：子查询返回多行却用 `=` 比较，会报错或结果不对。
""",
        "sql": "SELECT name FROM users WHERE id IN (SELECT user_id FROM orders WHERE amount > 900);",
        "exercises": ["sub_01", "sub_02", "sub_03"],
    },
]


def get(key: str) -> dict:
    for section in SECTIONS:
        if section["key"] == key:
            return section
    return SECTIONS[0]
