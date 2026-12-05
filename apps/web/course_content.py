"""课程正文：37 节，每节都是「原表 -> SQL -> 结果表」，自动运行，不需要用户输入。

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

**常见坑**：值或类型不对，通常返回空结果；列名、表名写错会直接报错——先看数据长什么样。
""",
        "sql": "SELECT id, amount FROM orders WHERE amount >= 300 ORDER BY amount DESC;",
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
SELECT id, amount FROM orders WHERE amount BETWEEN 100 AND 300;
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
- 数据量大时 `DISTINCT` 有开销，能先过滤就先过滤。

**常见坑**：`SELECT DISTINCT(category)` 语法上能跑（括号只是把表达式括起来），但 `DISTINCT` 是修饰语、不是函数，别依赖这种写法。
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
- 例：每个类目（分类）有多少商品 → 按 `category` 分组数行，就是上面这句。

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
        "sql": "SELECT o.id, u.name, o.amount FROM orders o JOIN users u ON u.id = o.user_id WHERE u.city = '北京' ORDER BY o.id;",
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

**常见坑**：子查询返回多行却用 `=` 比较，SQLite 不报错，只默默取第一行——结果看着有数，其实错了，比报错更难发现。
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
- 常用：加减乘除、字符串拼接（SQLite 用 `||`，MySQL 用 `CONCAT(a,b)`，PostgreSQL 也用 `||`）。

**常见坑**：中文别名建议加引号（`AS "价格"`），避免和保留字或特殊字符冲突；不加通常也能跑。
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
ORDER BY price DESC, id ASC
LIMIT 3 OFFSET 3;
```

- `LIMIT n` 取 n 行，`OFFSET k` 跳过前 k 行；
- 分页公式：第 p 页、每页 n 条 → `LIMIT n OFFSET (p-1)*n`；
- **方言**：MySQL 支持 `LIMIT k, n`，SQL Server 用 `OFFSET k ROWS FETCH NEXT n ROWS ONLY`。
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
        "sql": "SELECT city FROM users WHERE city = '北京' UNION SELECT city FROM users WHERE city = '上海' ORDER BY city;",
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
- `||` 拼接：`SELECT name || '（' || city || '）' FROM users;`（MySQL 用 `CONCAT(name,'（',city,'）')`）；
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
- **方言**：`julianday` / `strftime` 是 SQLite 的；MySQL 用 `DATEDIFF(a,b)`、`DATE_FORMAT`，PostgreSQL 用 `a::date - b::date`、`to_char`。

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
ORDER BY rn
LIMIT 5;
```

- `OVER (...)` 里写“按什么排/分组”；
- `ROW_NUMBER()` 连续编号，`RANK()` 并列同名次；
- `PARTITION BY` 相当于“分组内排名”；
- 和 `GROUP BY` 不同：窗口函数**保留每一行**。

**常见坑**：`ROW_NUMBER` 遇到并列不会同名次，要并列用 `RANK`/`DENSE_RANK`。
""",
        "sql": "SELECT id, amount, ROW_NUMBER() OVER (ORDER BY amount DESC, id ASC) AS rn FROM orders ORDER BY rn LIMIT 5;",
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
       COUNT(*) AS order_cnt,
       ROUND(AVG(o.amount), 2) AS aov
FROM users u
JOIN orders o ON o.user_id = u.id
GROUP BY u.city
ORDER BY order_cnt DESC, aov DESC;
```

这一节没有新语法，考的是**拆解问题的顺序**：

1. 结果每行代表什么？（城市）
2. 需要哪些指标？（订单数、客单价）
3. 要连哪张表？（users + orders）
4. 怎么排序？（订单数降序）

面试题大多是这个套路：**先定义粒度，再选指标，最后排序**。
""",
        "sql": "SELECT u.city, COUNT(*) AS order_cnt, ROUND(AVG(o.amount), 2) AS aov FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.city ORDER BY order_cnt DESC, aov DESC;",
        "exercises": ["join_01", "group_04"],
    },
    {
        "key": "s25",
        "title": "第 25 节 · 常用内置函数总览",
        "summary": "字符串、数值、日期，各有常用函数。",
        "tables": ["products"],
        "body": """
**三类最常用**：

| 类别 | 函数 | 用途 |
|---|---|---|
| 字符串 | `length`、`substr`、`upper`、`replace` | 长度、截取、大小写、替换 |
| 数值 | `abs`、`round`、`cast` | 绝对值、四舍五入、类型转换 |
| 日期 | `date`、`strftime`、`julianday` | 取日期、格式化、算天数差 |

```sql
SELECT name, upper(name), length(name), round(price * 1.1, 1)
FROM products;
```

**注意**：SQLite 和 MySQL 的函数不完全一样：没有 `DATE_FORMAT`（用 `strftime`），没有 `IF`（用 `iif` 或 `CASE`）；`IFNULL` 和 `COALESCE` 都有。
""",
        "sql": "SELECT name, upper(name) AS name_up, length(name) AS len, round(price * 1.1, 1) AS price_up FROM products LIMIT 5;",
        "exercises": ["func_08"],
    },
    {
        "key": "s26",
        "title": "第 26 节 · 字符串函数进阶",
        "summary": "拼接、替换、聚合拼接。",
        "tables": ["users"],
        "body": """
```sql
SELECT city, group_concat(name, '、') AS names
FROM users
GROUP BY city;
```

- `group_concat(列, 分隔符)`：把一组值拼成一个字符串；
- `replace(字段, 旧, 新)`：替换子串；
- `instr(字段, 子串)`：返回位置，找不到返回 0；
- `||` 也能拼接：`name || '（' || city || '）'`。

**业务里常见**：把明细拼成一行给人看、把城市名统一成英文。
""",
        "sql": "SELECT city, group_concat(name, '、') AS names FROM users GROUP BY city;",
        "exercises": ["func_02"],
    },
    {
        "key": "s27",
        "title": "第 27 节 · 日期函数进阶",
        "summary": "格式化、取月初、算天数差。",
        "tables": ["orders"],
        "body": """
```sql
SELECT id,
       strftime('%Y-%m', created_at) AS ym,
       strftime('%d', created_at)   AS day
FROM orders;
```

- `strftime('%Y-%m', 日期)` 格式化；
- `date(日期, 'start of month')` 取当月 1 号；
- `julianday(a) - julianday(b)` 得到相差天数；
- 按周/月汇总时，先格式化成对应粒度再 `GROUP BY`。

**业务里常见**：日报、月报、留存计算，都从“把时间切成桶”开始。
""",
        "sql": "SELECT id, strftime('%Y-%m', created_at) AS ym, strftime('%d', created_at) AS day FROM orders ORDER BY id LIMIT 5;",
        "exercises": ["func_05"],
    },
    {
        "key": "s28",
        "title": "第 28 节 · 窗口函数进阶",
        "summary": "LAG / LEAD / 累计 / 分区。",
        "tables": ["orders"],
        "body": """
```sql
SELECT id, amount,
       LAG(amount) OVER (ORDER BY id) AS prev,
       amount - LAG(amount) OVER (ORDER BY id) AS delta
FROM orders;
```

- `LAG` 取上一行，`LEAD` 取下一行；
- `SUM(...) OVER (ORDER BY ...)` 做累计；
- `PARTITION BY` 表示“在每个分组内算”；
- 窗口函数不折叠行，适合做同比、环比、累计占比。

**业务里常见**：环比增长率、累计 GMV、用户第 N 笔订单。
""",
        "sql": "SELECT id, amount, LAG(amount) OVER (ORDER BY id) AS prev, amount - LAG(amount) OVER (ORDER BY id) AS delta FROM orders ORDER BY id LIMIT 8;",
        "exercises": ["win_12"],
    },
    {
        "key": "s29",
        "title": "第 29 节 · 业务指标：GMV / 客单价 / 复购率",
        "summary": "面试和工作中最常被问的三个指标。",
        "tables": ["orders"],
        "body": """
**三个指标的定义**

- **GMV**：订单金额总和 `SUM(amount)`；
- **客单价 AOV**：GMV ÷ 订单数 `AVG(amount)`；
- **复购率**：下单 ≥2 次的用户 ÷ 下单用户数。

```sql
SELECT COUNT(*) AS orders, SUM(amount) AS gmv, ROUND(AVG(amount), 2) AS aov
FROM orders;
```

复购率要先按用户聚合，再在外层算比例：

```sql
SELECT ROUND(1.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4)
FROM (SELECT user_id, COUNT(*) AS cnt FROM orders GROUP BY user_id);
```

**坑**：复购率的分母是“下单用户”，不是“全部注册用户”。
""",
        "sql": "WITH t AS (SELECT user_id, COUNT(*) AS cnt FROM orders GROUP BY user_id) SELECT (SELECT SUM(amount) FROM orders) AS gmv, (SELECT ROUND(AVG(amount), 2) FROM orders) AS aov, ROUND(1.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS repeat_rate FROM t;",
        "exercises": ["mix_11"],
    },
    {
        "key": "s30",
        "title": "第 30 节 · 业务指标：留存与占比",
        "summary": "次日留存怎么算，占比怎么算。",
        "tables": ["orders"],
        "body": """
**复购的标准写法**（以“首单后 30 天内再次下单”为例）：

```sql
WITH first AS (
  SELECT user_id, MIN(created_at) AS first_at FROM orders GROUP BY user_id
)
SELECT COUNT(DISTINCT f.user_id) AS buyers,
       COUNT(DISTINCT CASE WHEN julianday(o.created_at) - julianday(f.first_at)
                                BETWEEN 1 AND 30 THEN f.user_id END) AS repeat_30d
FROM first f JOIN orders o ON o.user_id = f.user_id
WHERE o.created_at > f.first_at;
```

- 分母是**首单用户数**，不是订单行数；
- 分子是**同一批用户里 30 天内又下过单的人**（去重）；
- 复购率 = `repeat_30d * 1.0 / buyers`。

**次日留存的通用套路**：

1. 定义“活跃日”（这里是下单日）；
2. 自连接：同一用户、日期差 = 1；
3. 留存率 = 次日仍活跃的用户数 ÷ 当日活跃用户数。

**占比**：`某部分 / 总量`，注意分母是去重后的用户还是订单。

**方言**：`julianday` 是 SQLite 的；MySQL 用 `DATEDIFF(o.created_at, f.first_at)`，PostgreSQL 直接 `o.created_at::date - f.first_at::date`。

**说明**：全库 52 笔订单分布在 52 个不同日期，没有连续两天；2024 年起基本每 3 天一笔，2023 段间隔 8–18 天。所以演示用“30 日复购”，套路与次日留存相同。
""",
        "sql": "WITH first AS (SELECT user_id, MIN(created_at) AS first_at FROM orders GROUP BY user_id) SELECT COUNT(DISTINCT f.user_id) AS buyers, COUNT(DISTINCT CASE WHEN julianday(o.created_at) - julianday(f.first_at) BETWEEN 1 AND 30 THEN f.user_id END) AS repeat_30d FROM first f JOIN orders o ON o.user_id = f.user_id WHERE o.created_at > f.first_at;",
        "exercises": ["win_11"],
    },
    {
        "key": "s31",
        "title": "第 31 节 · 用户分层（简化 RFM）",
        "summary": "用三个维度给用户分组。",
        "tables": ["users", "orders"],
        "body": """
**RFM 简化版**

- **R**（Recency）：最近一次下单距今多少天；
- **F**（Frequency）：下单次数；
- **M**（Monetary）：累计金额。

```sql
SELECT u.name,
       COUNT(*) AS freq,
       SUM(o.amount) AS monetary,
       CAST(julianday('2024-06-01') - julianday(MAX(o.created_at)) AS INTEGER) AS recency
FROM users u JOIN orders o ON o.user_id = u.id
GROUP BY u.id, u.name
ORDER BY monetary DESC;
```

> **统计日**：这里固定为 `2024-06-01`（数据集截止日）。换数据时改成 `date('now')` 或你的统计日，否则 recency 会失真。

拿到三个指标后，可以用 `CASE WHEN` 打分、分群（高价值 / 沉睡 / 流失预警）。

**业务里常见**：运营分层、精准触达；面试常问“怎么用 SQL 做用户分层”。

**方言**：`julianday` → MySQL `DATEDIFF('2024-06-01', MAX(o.created_at))`；PostgreSQL 用日期直接相减。
""",
        "sql": "SELECT u.name, COUNT(*) AS freq, SUM(o.amount) AS monetary, CAST(julianday('2024-06-01') - julianday(MAX(o.created_at)) AS INTEGER) AS recency_days FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name ORDER BY monetary DESC LIMIT 5;",
        "exercises": ["mix_02"],
    },
    {
        "key": "s32",
        "title": "第 32 节 · 综合案例：月度经营日报",
        "summary": "把函数、分组、去重计数拼成一张报表。",
        "tables": ["orders"],
        "body": """
**目标**：一个月一行，包含订单数、GMV、下单用户数。

```sql
SELECT substr(created_at, 1, 7) AS ym,
       COUNT(*) AS orders,
       SUM(amount) AS gmv,
       COUNT(DISTINCT user_id) AS buyers
FROM orders
GROUP BY ym
ORDER BY ym;
```

拆解顺序（面试答题也用这个顺序）：

1. **粒度**：一行代表什么？→ 月份；
2. **指标**：订单数、GMV、买家数；
3. **去重**：买家数必须 `COUNT(DISTINCT user_id)`；
4. **排序**：按月升序。

会了这一套，把“月份”换成“城市/类目/渠道”，就是另一张报表。
""",
        "sql": "SELECT substr(created_at, 1, 7) AS ym, COUNT(*) AS orders, SUM(amount) AS gmv, COUNT(DISTINCT user_id) AS buyers FROM orders GROUP BY ym ORDER BY ym;",
        "exercises": ["mix_01"],
    },
    {
        "key": "s33",
        "title": "第 33 节 · 换一套数据：学生成绩分析",
        "summary": "同样的 SQL，换到学校业务库。",
        "dataset": "school",
        "tables": ["students", "scores"],
        "body": """
**换库不换思路**：表名和字段变了，写法完全一样。

```sql
SELECT st.class,
       ROUND(AVG(s.score), 1) AS avg_score
FROM students st
JOIN scores s ON s.student_id = st.id
GROUP BY st.class
ORDER BY avg_score DESC;
```

- 学生表：`students(id, name, class, gender, age)`；
- 成绩表：`scores(student_id, course_id, score, exam_date)`；
- 课程表：`courses(id, name, teacher, credit)`。

**练习重点**：先看清“一行代表什么”，再选分组字段。

**想一想**：如果要按课程而不是班级统计，SQL 要改哪几个词？
""",
        "sql": "SELECT st.class, ROUND(AVG(s.score), 1) AS avg_score FROM students st JOIN scores s ON s.student_id = st.id GROUP BY st.class ORDER BY avg_score DESC;",
        "exercises": ["sch_05", "sch_06"],
    },
    {
        "key": "s34",
        "title": "第 34 节 · 换一套数据：部门薪资分析",
        "summary": "HR 场景下的分组、占比与排名。",
        "dataset": "hr",
        "tables": ["departments", "employees"],
        "body": """
```sql
SELECT d.name,
       COUNT(*) AS headcount,
       ROUND(AVG(e.salary), 0) AS avg_salary
FROM employees e
JOIN departments d ON d.id = e.dept_id
GROUP BY d.id, d.name
ORDER BY avg_salary DESC;
```

- 部门表：`departments(id, name, city, budget)`；
- 员工表：`employees(id, name, dept_id, salary, hire_date)`。

**常见追问**：哪个部门人均最高？某部门里谁高于本部门平均？哪个城市薪资总额最高？

这些在练习里都有对应题（`hr_*`），换库练一遍，比背语法有用。
""",
        "sql": "SELECT d.name, COUNT(*) AS headcount, ROUND(AVG(e.salary), 0) AS avg_salary FROM employees e JOIN departments d ON d.id = e.dept_id GROUP BY d.id, d.name ORDER BY avg_salary DESC;",
        "exercises": ["hr_04", "hr_05"],
    },
    {
        "key": "s35",
        "title": "第 35 节 · 连续问题：LAG 找上一段",
        "summary": "连续登录、连续入住、连续下单，都是同一套写法。",
        "dataset": "hotel",
        "tables": ["stays"],
        "body": """
**连续问题的本质**：把每一行和"上一行"比。

```sql
SELECT guest, check_in, check_out,
       LAG(check_out) OVER (PARTITION BY guest ORDER BY check_in) AS prev_out
FROM stays;
```

- `LAG(列)` 取同一分组里的上一行；
- 上一段离店日 = 这一段入住日 → 两段是连续的；
- 连续登录则用"日期 - 行号"分组（gaps and islands）。

**常见坑**：忘了 `PARTITION BY`，会把不同人的记录串起来。
""",
        "sql": "SELECT guest, check_in, check_out, LAG(check_out) OVER (PARTITION BY guest ORDER BY check_in) AS prev_out FROM stays;",
        "exercises": ["hotel_04"],
    },
    {
        "key": "s36",
        "title": "第 36 节 · 转化率与 CTR",
        "summary": "两个数相除，注意分子分母的口径。",
        "dataset": "ads",
        "tables": ["daily_stats", "contents"],
        "body": """
**CTR = 点击 ÷ 曝光**，先聚合再相除：

```sql
SELECT stat_date,
       ROUND(1.0 * SUM(clicks) / SUM(impressions), 4) AS ctr
FROM daily_stats
GROUP BY stat_date
ORDER BY stat_date;
```

- `1.0 *` 是为了避免整数除法（SQLite 里 `1/2 = 0`）；
- 漏斗转化率同理：下一环节人数 ÷ 上一环节人数；
- 口径要写清楚：按人去重，还是按次数。

**常见坑**：先算每条的 CTR 再平均，和"总点击 ÷ 总曝光"结果不一样。
""",
        "sql": "SELECT stat_date, ROUND(1.0 * SUM(clicks) / SUM(impressions), 4) AS ctr FROM daily_stats GROUP BY stat_date ORDER BY stat_date;",
        "exercises": ["ads_06", "ads_07"],
    },
    {
        "key": "s37",
        "title": "第 37 节 · 逾期与账期",
        "summary": "用日期差判断逾期，用 CASE 算逾期率。",
        "dataset": "loan",
        "tables": ["loans"],
        "body": """
**逾期 = 实际还款日 > 到期日**；没还的用统计日代替：

```sql
SELECT customer, amount,
       CAST(julianday(COALESCE(repay_date, '2024-07-31')) - julianday(due_date) AS INTEGER) AS overdue_days
FROM loans
WHERE COALESCE(repay_date, '2024-07-31') > due_date;
```

- `COALESCE(repay_date, 统计日)` 处理"还没还"；
- 逾期率 = 逾期笔数 ÷ 总笔数；
- 账期分析还能算：平均逾期天数、逾期金额分布。

逾期率（实测 7 笔里逾期 4 笔 = 0.5714）：

```sql
SELECT ROUND(1.0 * SUM(CASE WHEN COALESCE(repay_date, '2024-07-31') > due_date
                            THEN 1 ELSE 0 END) / COUNT(*), 4) AS overdue_rate
FROM loans;
```

**方言**：`julianday` → MySQL `DATEDIFF(COALESCE(repay_date,'2024-07-31'), due_date)`；PostgreSQL 用日期相减。

**常见坑**：直接比较字符串日期，格式不一致时会算错。
""",
        "sql": "SELECT customer, amount, due_date, repay_date, CAST(julianday(COALESCE(repay_date, '2024-07-31')) - julianday(due_date) AS INTEGER) AS overdue_days FROM loans WHERE COALESCE(repay_date, '2024-07-31') > due_date ORDER BY overdue_days DESC;",
        "exercises": ["loan_10", "loan_11"],
    },
    {
        "key": "s38",
        "title": "第 38 节 · 方言差异：SQLite / MySQL / PostgreSQL",
        "summary": "同一件事，三种库怎么写。",
        "dataset": "shop",
        "tables": ["orders"],
        "body": """
本课程**以 MySQL 为主讲方言**；沙箱是 SQLite，所以每节同时给出“MySQL 写法”和“本页可运行（SQLite）”两版。换库时按下面这张表替换函数，**逻辑不变**。

| 需求 | MySQL（主讲） | SQLite（本沙箱） | PostgreSQL |
|---|---|---|---|
| 日期差（天） | `DATEDIFF(a, b)` | `julianday(a) - julianday(b)` | `a::date - b::date` |
| 日期格式化 | `DATE_FORMAT(d, '%Y-%m')` | `strftime('%Y-%m', d)` | `to_char(d, 'YYYY-MM')` |
| 条件取值 | `IF(c, a, b)` / `CASE` | `iif(c, a, b)` / `CASE` | `CASE` |
| 字符串拼接 | `CONCAT(a, b)` | `a || b` | `a || b` |
| 分页 | `LIMIT k, n` | `LIMIT n OFFSET k` | `LIMIT n OFFSET k` |
| 空值 | `IFNULL` / `COALESCE` | `IFNULL` / `COALESCE` | `COALESCE` |

```sql
-- SQLite 写法，本页可直接运行（MySQL 版见页面 ② 的上半部分）
SELECT id,
       julianday('2024-02-01') - julianday(created_at) AS days_before
FROM orders
ORDER BY id
LIMIT 5;
```

- 只换函数名，不要换逻辑；
- 写 SQL 前先问一句“目标库是什么”，尤其是日期和分页；
- 本沙箱只支持 SQLite，其他方言只作对照，不能在这里运行。
""",
        "sql": "SELECT id, julianday('2024-02-01') - julianday(created_at) AS days_before FROM orders ORDER BY id LIMIT 5;",
        "exercises": ["func_05"],
    },
]



# MySQL 主讲写法：页面展示用，执行仍走 SQLite 沙箱
MYSQL_OVERRIDES = {
    "s13": "SELECT name, price, price * 2 AS double_price FROM products LIMIT 5;",
    "s15": "SELECT name, price FROM products ORDER BY price DESC, id ASC LIMIT 3, 3;",
    "s20": "SELECT name, CONCAT(name, '（', city, '）') AS label FROM users LIMIT 5;",
    "s21": "SELECT id, created_at, DATEDIFF(created_at, '2024-01-01') AS days_since FROM orders ORDER BY id LIMIT 5;",
    "s25": "SELECT name, UPPER(name) AS name_up, CHAR_LENGTH(name) AS len, ROUND(price * 1.1, 1) AS price_up FROM products LIMIT 5;",
    "s30": (
        "WITH first AS (SELECT user_id, MIN(created_at) AS first_at FROM orders GROUP BY user_id) "
        "SELECT COUNT(DISTINCT f.user_id) AS buyers, "
        "COUNT(DISTINCT CASE WHEN DATEDIFF(o.created_at, f.first_at) BETWEEN 1 AND 30 THEN f.user_id END) AS repeat_30d "
        "FROM first f JOIN orders o ON o.user_id = f.user_id WHERE o.created_at > f.first_at;"
    ),
    "s31": (
        "SELECT u.name, COUNT(*) AS freq, SUM(o.amount) AS monetary, "
        "DATEDIFF('2024-06-01', MAX(o.created_at)) AS recency_days "
        "FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name ORDER BY monetary DESC LIMIT 5;"
    ),
    "s37": (
        "SELECT customer, amount, DATEDIFF(COALESCE(repay_date, '2024-07-31'), due_date) AS overdue_days "
        "FROM loans WHERE COALESCE(repay_date, '2024-07-31') > due_date ORDER BY overdue_days DESC;"
    ),
    "s38": "SELECT id, DATEDIFF('2024-02-01', created_at) AS days_before FROM orders ORDER BY id LIMIT 5;",
}

for _section in SECTIONS:
    if _section["key"] in MYSQL_OVERRIDES:
        _section["mysql"] = MYSQL_OVERRIDES[_section["key"]]


def get(key: str) -> dict:
    for section in SECTIONS:
        if section["key"] == key:
            return section
    return SECTIONS[0]
