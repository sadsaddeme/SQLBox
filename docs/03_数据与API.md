# 03 数据与 API

## Schema

```sql
users(id, name, city, created_at)
orders(id, user_id, amount, created_at)
products(id, name, category, price)
order_items(order_id, product_id, quantity)
```

## 题库格式

```json
{
  "id": "join_01",
  "topic": "JOIN",
  "difficulty": 1,
  "question": "查询每个用户的订单总额，按金额降序。",
  "reference_sql": "SELECT ...",
  "hints": ["...", "...", "..."]
}
```

- `reference_sql` 用于生成 expected result；
- 不手写 expected rows；
- 启动时执行 reference_sql，失败则拒绝启动。

## API

### GET /api/schema

返回表结构。

### GET /api/exercises/{id}

返回题目、schema、hints，不返回 reference_sql。

### POST /api/execute

```json
{"exercise_id": "join_01", "sql": "SELECT ..."}
```

返回：

```json
{
  "ok": true,
  "columns": [],
  "rows": [],
  "expected_columns": [],
  "expected_rows": [],
  "match": false,
  "error": null
}
```

### POST /api/compare

与 execute 类似，但只返回 match + 差异摘要，适合面试评分。

## 安全

- 只读 SQLite；
- `PRAGMA query_only=ON`；
- 只允许 SELECT；
- 单语句；
- LIMIT 100；
- 3 秒超时；
- API Key 在服务端；
- 不暴露 DB 文件。
