# 23 沙箱换 MySQL：可行性评估

> 问题：沙箱引擎能不能从 SQLite 换成 MySQL？
> 结论：**能，但不建议现在“整体切换”；推荐双引擎（SQLite 默认 + MySQL 可选），分阶段做。**

---

## 1. 现状与约束

| 项 | 现状 |
|---|---|
| 执行引擎 | Python 内置 `sqlite3`（嵌入式、零运维） |
| 数据集 | 15 个 `.db` 文件 |
| 需要重验的 SQL | 196 练习 + 61 面试 + 38 课程 ≈ **295 条** |
| 本机环境 | 无 `mysqld` / `mysql` / Docker / Podman；无 `pymysql`；D 盘剩 22 GB |
| 部署 | Streamlit Cloud + Render（免费层没有 MySQL） |

SQLite 的三个优势，正是换 MySQL 要付的代价：
**零安装、单文件、只读连接天然安全。**

---

## 2. 三条路线

| 路线 | 做法 | 工作量 | 风险 | 适合 |
|---|---|---|---|---|
| **A. 混合（现状）** | MySQL 主讲、SQLite 执行 | 0 | 示例“讲 MySQL、跑 SQLite” | 现在 |
| **B. 双引擎** | `DB_ENGINE=sqlite\|mysql`，两套实现与数据 | 3–5 天 | 中：数据/方言/部署 | 要真实 MySQL |
| **C. 转译** | `sqlglot` 把 MySQL 翻成 SQLite 执行 | 0.5–1 天 | 中高：语义偏差 | 只想“写 MySQL” |

---

## 3. 路线 B 的真实清单

### 3.1 数据

- 15 份 SQLite DDL → MySQL DDL：
  - `INTEGER PRIMARY KEY` → `INT AUTO_INCREMENT PRIMARY KEY`
  - `TEXT` 日期 → `DATE` / `DATETIME`
  - `TEXT` 金额/数量 → `INT` / `DECIMAL`
  - 外键、字符集（utf8mb4）、索引
- 种子数据迁移；日期格式从 `'2024-03-01'` 字符串变成 `DATE`，**输出格式会变**（`2024-03-01` vs `2024-03-01 00:00:00`），比较器要兼容。

### 3.2 SQL

- 295 条 SQL 逐条跑 MySQL 8 验证；
- **MySQL 8 默认 `ONLY_FULL_GROUP_BY`**：SQLite 容忍的“SELECT 非分组列”会直接报错；
- 函数差异：`julianday` / `strftime` / `iif` / `||` / `LIMIT n OFFSET k` 全部要换；
- `GROUP_CONCAT`、`IFNULL`、`DATE_FORMAT`、`DATEDIFF` 行为要逐条对。

### 3.3 沙箱

- 只读账号 + 只允许 SELECT（MySQL 没有 SQLite 的 `set_authorizer`，要靠权限 + 语句解析）；
- `MAX_EXECUTION_TIME` 超时、`LIMIT` 行数上限；
- 错误码映射（1064 语法、1054 未知列、1146 未知表…）；
- 连接池与并发。

### 3.4 部署与测试

- Render 免费层没有 MySQL → 需要 PlanetScale / Railway / Aiven 或自建；
- CI 要起 MySQL 服务；测试从“纯 Python”变成“要数据库”；
- 本机要先装 MySQL/MariaDB（便携版可免管理员，约 400 MB–1 GB）。

---

## 4. 路线 C（转译）的边界

`sqlglot` 能把 `DATEDIFF`、`DATE_FORMAT`、`IFNULL`、`CONCAT`、`LIMIT k,n` 转成 SQLite，但仍有三类问题：

1. **日期类型**：MySQL 的 `DATE` 与 SQLite 的 `TEXT` 比较/格式化结果不完全一致；
2. **整除/类型转换**：`1/2`、`CAST`、`ROUND` 的边界行为不同；
3. **报错信息**：用户看到的是 SQLite 报错，不是 MySQL 的。

适合“让用户写 MySQL 风格”，不适合“声称这是 MySQL 沙箱”。

---

## 5. 建议

**现在保留 A，等要上线/要真实 MySQL 时做 B。**

理由：

- 现在换 MySQL，收益是“示例真的在 MySQL 跑”，成本是 295 条 SQL + 15 套数据 + 部署链路；
- 产品还没验证，先把“判题可信 + 反馈有用”做实，比换引擎更值；
- 双引擎可以灰度：SQLite 默认，`DB_ENGINE=mysql` 时切 MySQL，内容按方言存两份，CI 只跑 SQLite，MySQL 作为 nightly。

### 分阶段

| 阶段 | 内容 | 验收 |
|---|---|---|
| 1 | 抽 `db_engine` 接口（connect/run/schema），SQLite 实现不变 | 现有测试全过 |
| 2 | `scripts/build_mysql.py`：DDL 转换 + 数据导入 | 15 套库行数一致 |
| 3 | `sandbox` 支持双引擎；错误码映射 | 同一题两种引擎结果一致 |
| 4 | 295 条 SQL 逐条跑 MySQL，标注差异 | 一致率 ≥ 95% |
| 5 | 部署 MySQL（托管） | 公网可用 |

---

## 6. 需要你拍板

1. 目标是“**学 MySQL 去面试**”，还是“**产品必须真跑 MySQL**”？
2. 如果是前者：保持 A，把课程/练习的 MySQL 讲法继续补全即可；
3. 如果是后者：我按 B 的阶段 1–2 开始抽接口 + 写 MySQL 导入脚本，需要你装一个 MySQL/MariaDB（或给我一个托管实例）。
