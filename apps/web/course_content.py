"""课程正文：12 节，每节都是「原表 -> SQL -> 结果表」，自动运行，不需要用户输入。

讲解顺序参考 SQLBolt（概念短、例子小、立刻看到结果），
示例 SQL 与 36 道练习题**不重复**。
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
```sql
-- 候选值
SELECT name FROM products WHERE category IN ('办公', '家居');
-- 区间（包含两端）
SELECT name FROM orders WHERE amount BETWEEN 100 AND 300;
-- 模糊匹配
SELECT name FROM users WHERE name LIKE '王%';
```

- `IN` 比一长串 `OR` 好读；
- `BETWEEN a AND b` 等于 `>= a AND <= b`；
- `LIKE '王%'` 是“以王开头”，`'%王'` 是“以王结尾”。
""",
        "sql": "SELECT name, price FROM products WHERE category IN ('办公', '家居');",
        "exercises": ["select_04", "select_06", "select_07"],
    },
    {
        "key": "s4",
        "title": "第 4 节 · DISTINCT 去重",
        "summary": "一行里重复的值，只留一个。",
        "tables": ["products"],
        "body": """
**一句话**：`DISTINCT` 紧跟在 `SELECT` 后面，对结果行去重。

```sql
SELECT DISTINCT category FROM products;
```

- 只对“整行”去重：`SELECT DISTINCT category, price` 是两个字段的组合去重；
- 想知道“有哪些类目”，就用它；
- 数据量大时 `DISTINCT` 有开销，能先过滤就先生过。

**常见坑**：`DISTINCT` 不是函数，不能写成 `DISTINCT(category)`。
""",
        "sql": "SELECT DISTINCT category FROM products;",
        "exercises": ["select_04"],
    },
    {
        "key": "s5",
        "title": "第 5 节 · NULL 与坑",
        "summary": "空值不是 0，也不是空字符串。",
        "tables": ["users"],
        "body": """
**一句话**：NULL 表示“不知道 / 没填”，它和 0、`''` 都不一样。

```sql
SELECT name FROM users WHERE city IS NULL;
SELECT name, COALESCE(city, '未填写') AS city FROM users;
```

- **不能用** `= NULL` 判断，结果永远不成立；
- `COALESCE(x, 默认值)` 把 NULL 换成一个可读的值；
- `NOT IN` 的候选里如果有 NULL，可能一行都匹配不上。

**常见坑**：`WHERE city = ''` 找不到空值，因为 NULL 不等于空字符串。
""",
        "sql": "SELECT name, COALESCE(city, '未填写') AS city FROM users;",
        "exercises": ["select_05"],
    },
    {
        "key": "s6",
        "title": "第 6 节 · ORDER BY 与 LIMIT",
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
        "exercises": ["order_01", "order_02", "order_03", "order_04"],
    },
    {
        "key": "s7",
        "title": "第 7 节 · 聚合与 GROUP BY",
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
- 分组后想再排序，`ORDER BY` 写在 `GROUP BY` 后面。

**常见坑**：`SELECT` 里出现非分组、非聚合的列，结果会不确定。
""",
        "sql": "SELECT category, COUNT(*) AS cnt FROM products GROUP BY category;",
        "exercises": ["group_01", "group_02", "group_05", "group_06"],
    },
    {
        "key": "s8",
        "title": "第 8 节 · HAVING",
        "summary": "分组之后再过滤。",
        "tables": ["products"],
        "body": """
**一句话**：`WHERE` 过滤行，`HAVING` 过滤组。

```sql
SELECT category, COUNT(*) AS cnt
FROM products
GROUP BY category
HAVING COUNT(*) >= 4;
```

- 顺序：`FROM → WHERE → GROUP BY → HAVING → ORDER BY`；
- `HAVING` 里可以直接用聚合函数；
- 能在 `WHERE` 过滤的，不要拖到 `HAVING`（性能更好）。

**常见坑**：把聚合条件写进 `WHERE`，会报 “misuse of aggregate”。
""",
        "sql": "SELECT category, COUNT(*) AS cnt FROM products GROUP BY category HAVING COUNT(*) >= 4;",
        "exercises": ["group_03", "group_04", "group_07"],
    },
    {
        "key": "s9",
        "title": "第 9 节 · JOIN 内连接",
        "summary": "把两张表按关系拼起来。",
        "tables": ["orders", "users"],
        "body": """
**一句话**：JOIN 用“两边的共同字段”把行接起来。

```sql
SELECT o.id, u.name, o.amount
FROM orders o
JOIN users u ON u.id = o.user_id
WHERE u.city = '北京';
```

- `ON` 写连接条件，通常是“主键 = 外键”；
- `INNER JOIN` 只保留两边都匹配的行（`JOIN` 默认就是它）；
- 给表起别名（`users u`），写列时用 `u.name` 更清楚；
- 连接后可以继续 `WHERE`、`GROUP BY`。

**常见坑**：忘了写 `ON`，会变成笛卡尔积（行数爆炸）。
""",
        "sql": "SELECT o.id, u.name, o.amount FROM orders o JOIN users u ON u.id = o.user_id WHERE u.city = '北京';",
        "exercises": ["join_01", "join_02", "join_06"],
    },
    {
        "key": "s10",
        "title": "第 10 节 · LEFT JOIN",
        "summary": "保留左表全部行，右表没匹配的填 NULL。",
        "tables": ["users", "orders"],
        "body": """
**一句话**：想找“没有对应记录”的行，用 LEFT JOIN。

```sql
SELECT u.city, COUNT(o.id) AS orders
FROM users u
LEFT JOIN orders o ON o.user_id = u.id
GROUP BY u.city;
```

- 左表（users）每一行都保留；
- 右表没匹配到时是 NULL，所以 `COUNT(o.id)` 会是 0（`COUNT(*)` 不会）；
- 筛“没匹配的”用 `WHERE o.id IS NULL`。

**常见坑**：把右表的过滤条件写在 `WHERE` 里，会把 NULL 行又过滤掉，等于变回 INNER JOIN。
""",
        "sql": "SELECT u.city, COUNT(o.id) AS orders FROM users u LEFT JOIN orders o ON o.user_id = u.id GROUP BY u.city;",
        "exercises": ["join_03", "join_04", "join_08"],
    },
    {
        "key": "s11",
        "title": "第 11 节 · 子查询入门",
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
        "exercises": ["sub_01", "sub_02", "sub_03", "sub_04", "sub_05"],
    },
    {
        "key": "s12",
        "title": "第 12 节 · CASE WHEN 与常用函数",
        "summary": "在 SQL 里写 if/else，做分档和格式化。",
        "tables": ["orders"],
        "body": """
**一句话**：`CASE WHEN ... THEN ... ELSE ... END` 相当于 SQL 里的 if/else。

```sql
SELECT id, amount,
       CASE WHEN amount >= 500 THEN '大额'
            WHEN amount >= 200 THEN '中额'
            ELSE '小额' END AS bucket
FROM orders
ORDER BY id
LIMIT 10;
```

- 条件从上往下判断，命中就停，所以大的写前面；
- 常配合 `GROUP BY` 做分桶统计；
- 常用函数：`ROUND(x, n)`、`substr(s, 1, 7)` 取月份、`COALESCE(x, 默认值)`。

**常见坑**：忘了写 `END`，或者把 `ELSE` 写在 `WHEN` 前面。
""",
        "sql": "SELECT id, amount, CASE WHEN amount >= 500 THEN '大额' WHEN amount >= 200 THEN '中额' ELSE '小额' END AS bucket FROM orders ORDER BY id LIMIT 10;",
        "exercises": ["func_01", "func_02", "func_03", "func_04", "func_05"],
    },
    {
        "key": "s13",
        "title": "第 13 节 · 别名与计算列",
        "summary": "SELECT 里可以直接算，再起个名字。",
        "tables": ["products"],
        "body": """
**一句话**：SELECT 后面不只放列名，也可以放算式。

```sql
SELECT name, price, price * 2 AS double_price FROM products;
```

- `AS` 起别名，结果表的列名更可读；
- 计算列不落库，只是查询时算出来；
- 常用：加减乘除、字符串拼接（SQLite 用 `||`）。

**常见坑**：别名的中文要加引号（`AS "价格"`），不然可能报错。
""",
        "sql": "SELECT name, price, price * 2 AS double_price FROM products LIMIT 5;",
        "exercises": ["select_01"],
    },
    {
        "key": "s14",
        "title": "第 14 节 · AND / OR / NOT",
        "summary": "组合条件，注意优先级。",
        "tables": ["orders", "users"],
        "body": """
```sql
SELECT name, city FROM users
WHERE city = '北京' AND created_at >= '2024-01-01';

SELECT id, amount FROM orders
WHERE amount < 100 OR amount > 800;
```

- `AND` 两个都要满足，`OR` 满足一个即可；
- `NOT` 取反：`WHERE NOT city = '北京'`；
- **优先级**：`AND` 比 `OR` 高，混用时用括号写清楚。

**常见坑**：`a OR b AND c` 实际是 `a OR (b AND c)`，不是 `(a OR b) AND c`。
""",
        "sql": "SELECT name, city FROM users WHERE city = '北京' AND created_at >= '2024-01-01';",
        "exercises": ["select_04", "select_06"],
    },
    {
        "key": "s15",
        "title": "第 15 节 · LIMIT 与 OFFSET 分页",
        "summary": "取一段，而不是从头取。",
        "tables": ["products"],
        "body": """
```sql
SELECT name, price FROM products
ORDER BY price DESC
LIMIT 3 OFFSET 3;
```

- `LIMIT n` 取 n 行，`OFFSET k` 跳过前 k 行；
- 分页公式：第 p 页、每页 n 条 → `LIMIT n OFFSET (p-1)*n`；
- 没有 `ORDER BY` 时，`OFFSET` 的结果不稳定。

**常见坑**：先排序再分页，否则翻页会出现重复或漏行。
""",
        "sql": "SELECT name, price FROM products ORDER BY price DESC, id ASC LIMIT 3 OFFSET 3;",
        "exercises": ["order_01", "order_04"],
    },
    {
        "key": "s16",
        "title": "第 16 节 · 聚合函数",
        "summary": "COUNT / SUM / AVG / MAX / MIN。",
        "tables": ["orders"],
        "body": """
```sql
SELECT COUNT(*) AS cnt, SUM(amount) AS total,
       AVG(amount) AS avg_amount, MAX(amount) AS max_amount,
       MIN(amount) AS min_amount
FROM orders;
```

- 聚合把多行压成一行；
- `COUNT(*)` 数行，`COUNT(列)` 忽略 NULL；
- `SUM`/`AVG` 也忽略 NULL；
- 想分组算，就配 `GROUP BY`。

**常见坑**：`SELECT name, COUNT(*)` 而不分组，name 的值是不确定的。
""",
        "sql": "SELECT COUNT(*) AS cnt, SUM(amount) AS total, AVG(amount) AS avg_amount, MAX(amount) AS max_amount, MIN(amount) AS min_amount FROM orders;",
        "exercises": ["group_06", "func_04"],
    },
    {
        "key": "s17",
        "title": "第 17 节 · 多表 JOIN",
        "summary": "三张表串起来。",
        "tables": ["orders", "order_items", "products"],
        "body": """
```sql
SELECT o.id, p.name, oi.quantity
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
JOIN products p ON p.id = oi.product_id
WHERE o.amount > 500
ORDER BY o.id;
```

- 每多一张表，就多一个 `JOIN ... ON ...`；
- 连接顺序按关系走：订单 → 明细 → 商品；
- 表多时别名必不可少，否则列名会撞。

**常见坑**：漏掉一个连接条件，行数会成倍膨胀。
""",
        "sql": "SELECT o.id, p.name, oi.quantity FROM orders o JOIN order_items oi ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id WHERE o.amount > 500 ORDER BY o.id LIMIT 10;",
        "exercises": ["join_02", "join_07"],
    },
    {
        "key": "s18",
        "title": "第 18 节 · EXISTS / NOT EXISTS",
        "summary": "只判断“有没有”，不关心具体行。",
        "tables": ["users", "orders"],
        "body": """
```sql
SELECT name FROM users u
WHERE EXISTS (
  SELECT 1 FROM orders o
  WHERE o.user_id = u.id AND o.amount > 900
);
```

- `EXISTS` 只关心子查询有没有结果，不返回数据；
- `NOT EXISTS` 常用来找“没有对应记录”的行；
- 比 `IN` 更适合大表和带关联条件的场景。

**常见坑**：`NOT IN` 遇到 NULL 会“全军覆没”，`NOT EXISTS` 不会。
""",
        "sql": "SELECT name FROM users u WHERE EXISTS (SELECT 1 FROM orders o WHERE o.user_id = u.id AND o.amount > 900) ORDER BY u.id;",
        "exercises": ["join_08", "sub_03"],
    },
    {
        "key": "s19",
        "title": "第 19 节 · UNION / UNION ALL",
        "summary": "把两个结果上下拼起来。",
        "tables": ["users"],
        "body": """
```sql
SELECT city FROM users WHERE city = '北京'
UNION
SELECT city FROM users WHERE city = '上海';
```

- `UNION` 会去重，`UNION ALL` 保留重复（更快）；
- 两边的列数、类型要一致；
- 只写一个 `ORDER BY`，放在最后。

**常见坑**：以为 `UNION` 是左右拼接——左右拼是 `JOIN`。
""",
        "sql": "SELECT city FROM users WHERE city = '北京' UNION SELECT city FROM users WHERE city = '上海';",
        "exercises": ["select_04"],
    },
    {
        "key": "s20",
        "title": "第 20 节 · 字符串函数",
        "summary": "截取、长度、拼接。",
        "tables": ["users", "products"],
        "body": """
```sql
SELECT name, length(name) AS len, substr(name, 1, 1) AS first_char
FROM users;
```

- `substr(s, 起始位置, 长度)`：位置从 1 开始；
- `length(s)` 返回字符数；
- `||` 拼接：`SELECT name || '（' || city || '）' FROM users;`；
- `LIKE` 做模糊匹配，`%` 任意多个字符。

**常见坑**：`substr` 的位置从 1 开始，不是 0。
""",
        "sql": "SELECT name, length(name) AS len, substr(name, 1, 1) AS first_char FROM users LIMIT 5;",
        "exercises": ["func_02"],
    },
    {
        "key": "s21",
        "title": "第 21 节 · 日期函数",
        "summary": "算间隔、取月份。",
        "tables": ["orders"],
        "body": """
```sql
SELECT id, created_at,
       julianday(created_at) - julianday('2024-01-01') AS days_since
FROM orders
ORDER BY id
LIMIT 5;
```

- `substr(created_at,1,7)` 取 `YYYY-MM`；
- `julianday(a) - julianday(b)` 得到相差天数；
- 日期是字符串时，可以直接用 `>=`、`<` 比较。

**常见坑**：日期格式不统一（`2024/1/5` 与 `2024-01-05`）会导致比较出错。
""",
        "sql": "SELECT id, created_at, julianday(created_at) - julianday('2024-01-01') AS days_since FROM orders ORDER BY id LIMIT 5;",
        "exercises": ["func_05"],
    },
    {
        "key": "s22",
        "title": "第 22 节 · 窗口函数入门",
        "summary": "不折叠行，也能排名和累计。",
        "tables": ["orders"],
        "body": """
```sql
SELECT id, amount,
       ROW_NUMBER() OVER (ORDER BY amount DESC, id ASC) AS rn
FROM orders
LIMIT 5;
```

- `OVER (...)` 里写“按什么排/分组”；
- `ROW_NUMBER()` 连续编号，`RANK()` 并列同名次；
- `PARTITION BY` 相当于“分组内排名”；
- 和 `GROUP BY` 不同：窗口函数**保留每一行**。

**常见坑**：`ROW_NUMBER` 遇到并列不会同名次，要并列用 `RANK`/`DENSE_RANK`。
""",
        "sql": "SELECT id, amount, ROW_NUMBER() OVER (ORDER BY amount DESC, id ASC) AS rn FROM orders LIMIT 5;",
        "exercises": ["order_01"],
    },
    {
        "key": "s23",
        "title": "第 23 节 · CTE（WITH）",
        "summary": "把一段查询起个名字，后面接着用。",
        "tables": ["users", "orders"],
        "body": """
```sql
WITH t AS (
  SELECT user_id, SUM(amount) AS total
  FROM orders GROUP BY user_id
)
SELECT u.name, t.total
FROM t JOIN users u ON u.id = t.user_id
ORDER BY t.total DESC
LIMIT 5;
```

- `WITH 名字 AS (...)` 定义一个临时结果集；
- 可以定义多个，用逗号隔开；
- 复杂查询用 CTE 拆开，比嵌套子查询好读。

**常见坑**：CTE 只在当前这条语句里有效，不是真的建了张表。
""",
        "sql": "WITH t AS (SELECT user_id, SUM(amount) AS total FROM orders GROUP BY user_id) SELECT u.name, t.total FROM t JOIN users u ON u.id = t.user_id ORDER BY t.total DESC LIMIT 5;",
        "exercises": ["group_02", "sub_02"],
    },
    {
        "key": "s24",
        "title": "第 24 节 · 综合案例",
        "summary": "把前面学的串起来：分组 + 多指标 + 排序。",
        "tables": ["users", "orders"],
        "body": """
```sql
SELECT u.city,
       COUNT(*) AS orders,
       ROUND(AVG(o.amount), 2) AS aov
FROM users u
JOIN orders o ON o.user_id = u.id
GROUP BY u.city
ORDER BY orders DESC, aov DESC;
```

这一节没有新语法，考的是**拆解问题的顺序**：

1. 结果每行代表什么？（城市）
2. 需要哪些指标？（订单数、客单价）
3. 要连哪张表？（users + orders）
4. 怎么排序？（订单数降序）

面试题大多是这个套路：**先定义粒度，再选指标，最后排序**。
""",
        "sql": "SELECT u.city, COUNT(*) AS orders, ROUND(AVG(o.amount), 2) AS aov FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city ORDER BY orders DESC, aov DESC;",
        "exercises": ["join_01", "group_04"],
    },
]


def get(key: str) -> dict:
    for section in SECTIONS:
        if section["key"] == key:
            return section
    return SECTIONS[0]
