# 24 MySQL 主讲（方案 A）说明

> 已定：**不换执行引擎**。MySQL 主讲、SQLite 执行，其他方言只作对照。
> 迁移到真 MySQL 的评估见 [23_MySQL迁移评估.md](23_MySQL迁移评估.md)。

## 1. 现在的规则

| 层 | 方言 |
|---|---|
| 课程讲解 | **MySQL 为主**（第 38 节有对照表） |
| 课程示例 | 每节显示 MySQL 写法 + SQLite 可运行版 |
| 练习/面试/判题 | **SQLite**（沙箱唯一执行引擎） |
| MySQL 建表 | `data/mysql_schema/*.sql`，仅参考，不执行 |

## 2. 本轮补了什么

- **第 38 节「方言差异」**：MySQL / SQLite / PostgreSQL 对照表（日期、格式化、条件、拼接、分页、空值）；
- **9 个方言敏感章节**：每节多一个 `mysql` 字段，页面显示“MySQL（主讲）+ SQLite（本页可运行）”；
- **6 道方言敏感练习**：补 `mysql_sql`，参考答案里显示 MySQL 对照：
  `app_gap / app_h02 / app_h12 / hotel_02 / hotel_03 / loan_02`；
- **15 份 MySQL 建表参考**：`data/mysql_schema/{dataset}.sql`；
- **方言扫描脚本**：`scripts/check_dialect.py`。

## 3. 扫描结果（295 条 SQL）

```text
julianday: 11 条（练习 4 + 面试 1 + 课程 6）
strftime: 1 条（课程 s27）
iif: 0
||: 3 条（练习 2 + 面试 1）
LIMIT ... OFFSET: 1 条（课程 s15）
已提供 MySQL 对照的练习：6 条
```

> 其余 190 道练习在 MySQL 8 下语法兼容（窗口函数、CTE、LIMIT 都支持）；
> 方言敏感的主要是日期函数。

## 4. 怎么用

```powershell
# 重新生成 MySQL 建表参考
.\.venv\Scripts\python.exe scripts\build_mysql_schema.py

# 看还有多少 SQLite 专有写法
.\.venv\Scripts\python.exe scripts\check_dialect.py
```

## 5. 还没做（真 MySQL 才需要）

- 把面试题的 `julianday` 也补 MySQL 对照；
- 用 MySQL 8 实测 295 条 SQL（尤其 `ONLY_FULL_GROUP_BY`）；
- 双引擎抽象（`DB_ENGINE`）——见 23 号文档的阶段 1–5。

## 6. 讲法

> “我们以 MySQL 为主讲，但沙箱是 SQLite：所有示例都能在页面里真跑、能自动校验。
> 方言差异单独成节，方言敏感的题在答案里给 MySQL 对照。
> 真要跑 MySQL，我们评估过迁移成本，做了双引擎方案，但没在验证期提前付这个成本。”
