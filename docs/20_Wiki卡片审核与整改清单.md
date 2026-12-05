# 20 Wiki 卡片审核与整改清单

> **状态更新（2026-12-05）**：本清单的 5 条 P0 已全部整改，P1 修了 8 条，错误卡扩到 12 张；
> 复核与整改记录见 [21_Wiki整改记录.md](21_Wiki整改记录.md)。本文保留为审核基线。

> 交接对象：接手 Wiki / RAG 模块的人（或下一轮改卡的人）。
> 读完这份，应能回答四件事：**卡片从哪来、哪里错了、先改哪、怎么验收**。
> 审核基线：`commit 1b9adec`（2026-12-05），`wiki/cards.json` 58 张卡 / `wiki/wiki.db` 58 行。
> 状态：**只完成审核，未改动仓库内任何文件**。下面所有"建议改法"都是待执行项。

---

## 0. TL;DR

| 结论 | 数量 | 说明 |
|---|---|---|
| 健康项 | 6 | 编码、字段、id、生成器同步、索引同步、15 张数据集卡 schema、37 条课程 SQL 全部通过 |
| **P0 会教错** | **5** | 1 条 SQL 直接报错；4 条说法与 SQLite 实测不符；其中 s30 指标口径错 |
| P1 表述/示例 | 11 | 示例演示不出要点、口经过期、卡片与运行示例不一致、typo |
| P2 结构/规范 | 6 | 模板不统一、错误卡太薄且少覆盖、缺元数据、内容重复 |
| P3 消费链路 | 4 | 正文基本不进模型、FTS5 未启用、检索 2 处 miss |

**一句话**：卡片骨架和数据都对，问题集中在**"讲解句"**——最典型的是 s3 引用不存在的列、s30 把订单数当买家数、s25/s4/s11 三句对 SQLite 的断言是错的。

---

## 1. 审核对象与范围

| 文件 | 作用 | 规模 |
|---|---|---|
| `wiki/cards.json` | 知识卡本体（JSON），本次审核对象 | 58 张 / 34 KB |
| `wiki/wiki.db` | 从 cards.json 生成的 FTS5 索引 | 58 行 |
| `services/sql-api/wiki_build.py` | 生成器（概念卡/数据集卡/错误卡三段拼装） | 117 行 |
| `apps/web/course_content.py` | 37 节课程正文 = 概念卡的**源头** | 911 行 |
| `services/sql-api/wiki_agent.py` | 检索（Python 打分） | 95 行 |

**审了**：全部 58 张卡的正文与结构、卡片里每条 `sql` 代码块、卡片与生成器/索引的一致性、检索命中率。
**没审**：`exercises.json`（81 题）、`interview.json`、UI 渲染细节、LLM 提示词质量。

**审核方法**（便于复核，不是拍脑袋）：

1. 把 cards.json 与"重新生成一遍的结果"逐字 diff；
2. 把每张概念卡的 `sql` 代码块按 `;` 拆句，在对应数据集上**真跑一遍**；
3. 对 5 条有争议的 SQLite 断言逐条实测（3.45.3）；
4. 用 36 条真实问法探检索（项目自带 `eval_wiki.py` 只有 10 条）。

---

## 2. 必读前提：cards.json 是构建产物

```text
apps/web/course_content.py  ─┐
services/sql-api/datasets.py ─┼─► wiki_build.build() ─► wiki/cards.json
真实库 schema (data/*.db)   ─┤                        └─► wiki/wiki.db
wiki_build.ERROR_CARDS      ─┘
```

**改卡片 = 改源头 + rebuild**，不要手改 cards.json。

```powershell
cd D:\AIp\ASQLBox
.\.venv\Scripts\python.exe services\sql-api\wiki_build.py   # 重写 cards.json + wiki.db
.\.venv\Scripts\python.exe scripts\eval_wiki.py            # 检索回归
```

三个坑：

1. **手改会被覆盖**。`build()` 直接 `write_text` 整个 cards.json（`wiki_build.py:96`），并 `unlink` 重建 wiki.db（`:98`）。`docs/19:33` 已提醒过。
2. **删 wiki.db 会静默 rebuild**。`wiki_agent.ensure()`（`wiki_agent.py:12`）在索引缺失时自动调 `build()`——会顺手覆盖手改的 cards.json。
3. **15 张数据集卡完全自动生成**（schema 现读现写），改它们没有意义，改库才有意义。

改哪个文件，对照表：

| 想改什么 | 改哪 |
|---|---|
| 37 节讲解句 / 示例 SQL | `apps/web/course_content.py` 的 `SECTIONS[].body` |
| 错误卡 | `services/sql-api/wiki_build.py` 的 `ERROR_CARDS` |
| 数据集卡 schema | 改库（`data/*.db`），卡片自动跟着变 |
| 新增字段（tags/审核人） | `wiki_build.build()` + `CREATE VIRTUAL TABLE` + 插入语句三处一起改 |

---

## 3. 结论：健康项（不用动）

1. **编码/格式**：UTF-8 无 BOM、JSON 合法、CRLF（Python 写出，正常）。
2. **字段/id**：58 张字段齐全，id 无重复，`s1…s37` 连续，`topic` 与 `title` 的"·"后半段一致。
3. **与生成器同步**：cards.json 与重新生成的结果**逐字一致**（无手改残留）。
4. **与索引同步**：wiki.db 58 行与 cards.json **逐字一致**，无陈旧索引。
5. **数据集卡准确**：15 张 `ds_*` 与 `PRAGMA table_info` 现读 schema **逐字一致**。
6. **课程 SQL 可跑**：37 节 `section["sql"]` 全部跑通，行数合理（3–20 行）。

> 也就是说：**底层数据没问题，问题全在讲解文字**。这是好消息——不用重建库。

---

## 4. 问题总览

| ID | 级别 | 位置 | 问题一句话 |
|---|---|---|---|
| P0-1 | 🔴 | `cards.json:25` / `course_content.py:61` | BETWEEN 示例查 `orders.name`，该列不存在，直接报错 |
| P0-2 | 🔴 | `cards.json:241` / `course_content.py:688-699` | 留存卡把订单数当买家数，且描述与 SQL 不符 |
| P0-3 | 🔴 | `cards.json:201` / `course_content.py:580` | "SQLite 没有 IFNULL" 是错的（两处都错） |
| P0-4 | 🔴 | `cards.json:33` | "不能写 `DISTINCT(category)`" 是错的，实测合法 |
| P0-5 | 🔴 | `cards.json:89` | "多行子查询用 `=` 会报错"——SQLite 不报错，静默取首行 |
| P1-1 | 🟡 | `cards.json:17` | "条件写错不会报错"太绝对（列名错就报错） |
| P1-2 | 🟡 | `cards.json:105` | "中文别名不加引号会报错"——实测正常 |
| P1-3 | 🟡 | `cards.json:297` | 摘要承诺"用 CASE 算逾期率"，示例里没有 CASE |
| P1-4 | 🟡 | `cards.json:81` | LEFT JOIN 示例数据里永远看不到 0，核心要点演示不出来 |
| P1-5 | 🟡 | `cards.json:233` | 复购率示例恒为 100%，示范失效 |
| P1-6 | 🟡 | `cards.json:241` | "每 3 天才有一笔订单"不准确（2023 段间隔 8–18 天，还断档 7 个月） |
| P1-7 | 🟡 | `cards.json:177` | 外层 `LIMIT 5` 无 `ORDER BY`，rn 顺序靠执行计划 |
| P1-8 | 🟡 | `cards.json:249` | recency 写死 `'2024-06-01'`，与"距今"矛盾 |
| P1-9 | 🟡 | `cards.json:121` | 卡片示例缺 id 兜底，课程实际示例有，两者不一致 |
| P1-10 | 🟡 | `cards.json:193` | 别名 `orders` 与表名同名，易歧义 |
| P1-11 | 🟡 | `cards.json:33` | typo「先生过」→「先过滤」 |
| P2-1 | ⚪ | 全局 | 12 张无「常见坑」、26 张无「一句话」，模板不统一 |
| P2-2 | ⚪ | `cards.json:420-466` | 错误卡只有一句修法，无现象/原因；只覆盖 6/12 类 |
| P2-3 | ⚪ | 无 | 沙箱 error type 与错误卡 id 无映射，报错时引用不到卡 |
| P2-4 | ⚪ | 15 张 `ds_*` | 数据集卡只有 schema，没有"口径/陷阱" |
| P2-5 | ⚪ | 全局 | 无 `tags/reviewed_by/updated_at`，人审不可追溯 |
| P2-6 | ⚪ | s7/s16、s20/s26、s21/s27、s22/s28 | 进阶卡复述入门卡，内容重复 |
| P3-1 | ⚪ | `coach.py:291` | 正文不进模型上下文，只拼 `[id] 标题` |
| P3-2 | ⚪ | `wiki_agent.py:27` | FTS5 建了但不用，全表 58 行 Python 打分 |
| P3-3 | ⚪ | `wiki_agent.py:43` | 打分无 IDF，"数据"这类高频词压掉"只读" |
| P3-4 | ⚪ | `course_content.py:1` | docstring 写"12 节"，实际 37 节 |

---

## 5. P0 详情（必须改）

### P0-1 s3 的 BETWEEN 示例引用不存在的列

- **位置**：`cards.json:25`，源头 `apps/web/course_content.py:61`
- **现状**：

```sql
SELECT name FROM orders WHERE amount BETWEEN 100 AND 300;
```

- **证据**：`orders` 实际列 `(id, user_id, amount, created_at)`，实测报

```text
OperationalError: no such column: name
```

- **影响**：`apps/web/app.py:162` 直接 `st.markdown(section["body"])`，**第 3 节课程页面上就显示这句错的**；知识卡也会被检索带出。
- **建议改法**（实测都返 24 行，任选）：

```sql
-- A. 最省事
SELECT id, amount FROM orders WHERE amount BETWEEN 100 AND 300;

-- B. 保留"name"的教学意图
SELECT u.name, o.amount
FROM orders o JOIN users u ON u.id = o.user_id
WHERE o.amount BETWEEN 100 AND 300;
```

- **验收**：`lint_wiki_cards.py` 的 FAIL 归零。

---

### P0-2 s30 留存卡：口径错 + 描述与 SQL 不符（最严重）

- **位置**：`cards.json:241`，源头 `course_content.py:688-699`
- **三个问题叠加**：

**(a) `COUNT(*) AS buyers` 数的是"首单之后的订单行"，不是买家。**

| 口径 | 值 |
|---|---|
| 卡片输出 `buyers` | **42** ❌ |
| 真实买家数 | **10** ✅ |
| 卡片 `repeat_30d` | 1（数的是订单） |
| 真实 30 天内复购**用户** | 1 |

**(b) 正文与 SQL 打架**：正文写"次日留存的通用套路：2. 自连接：同一用户、日期差 = 1"，但示例 SQL 是 JOIN 首单 CTE、按 1–30 天区间——既没自连接，也没有"差 = 1"。

**(c) 名不副实**：这是"30 日复购"，不是"次日留存"，卡片标题却是"留存与占比"。

- **影响**：复购率/留存是面试最高频指标，口径错会被直接学走并放大。
- **建议改法 A（最小改动，实测返回 `(10, 1)`）**：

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

- **建议改法 B（改成名实相符的次日留存，实测可跑，`next_day` 全 0——正好印证卡片末尾的说明）**：

```sql
WITH act AS (SELECT DISTINCT user_id, date(created_at) AS d FROM orders)
SELECT a.d AS day,
       COUNT(DISTINCT a.user_id) AS active,
       COUNT(DISTINCT b.user_id) AS next_day
FROM act a LEFT JOIN act b
  ON b.user_id = a.user_id AND julianday(b.d) - julianday(a.d) = 1
GROUP BY a.d ORDER BY a.d;
```

- **验收**：无论选 A/B，正文第 2 步描述必须与 SQL 一一对应；输出里 buyers 应为 10 而不是 42。

---

### P0-3 s25 说"SQLite 没有 IFNULL"——两个事实都错

- **位置**：`cards.json:201`，源头 `course_content.py:580`
- **现状**："SQLite 的函数和 MySQL 不完全一样（比如没有 `IFNULL`，用 `COALESCE`）"
- **证据**：

```text
SELECT ifnull(NULL,'x')  ->  'x'          -- SQLite 有
MySQL 也有 IFNULL()                        -- 反例也错
```

- **建议改法**：换成真实的方言差异，不要编造。实测可用的对照：

```text
SQLite 没有 MySQL 的 DATE_FORMAT / IF；
取日期格式化用 strftime，条件取值用 iif。
-- 实测：DATE_FORMAT -> no such function；iif 可用
```

- **验收**：卡片里出现的每个"SQLite 没有 X"，都要能给出 `no such function: X` 的实测。

---

### P0-4 s4 说"不能写成 `DISTINCT(category)`"——实际合法

- **位置**：`cards.json:33`
- **证据**：

```text
SELECT DISTINCT(category) FROM products;  ->  3 行（电子/办公/家居），不报错
```

- **建议改法**："语法上能跑，因为括号只是把表达式括起来；但 `DISTINCT` 是修饰语不是函数，别依赖这种写法。"
- **附带**：同卡 typo「能先过滤就**先生过**」→「就先**过滤**」（`course_content.py:87` 同源）。

---

### P0-5 s11 说"多行子查询用 `=` 会报错"——SQLite 不报错，更危险

- **位置**：`cards.json:89`
- **证据**：

```text
SELECT name, (SELECT amount FROM orders) AS a FROM users;
-> 每行都是 300，不报错（SQLite 静默取第一行）
```

- **建议改法**："SQLite 不报错，只默默取第一行——结果看着有数，其实错了，比报错更难发现。"
- **理由**：这个反直觉现象比原句有教学价值，别浪费。

---

## 6. P1 详情（建议改）

| ID | 位置 | 现状 | 建议 |
|---|---|---|---|
| P1-1 | `cards.json:17` | "条件写错不会报错，只会返回空结果" | 改为"值/类型不对返回空；列名表名写错会报错" |
| P1-2 | `cards.json:105` | "中文别名不加引号可能报错" | 实测 `AS 价格` 正常 → 改为"建议加引号，避免撞保留字" |
| P1-3 | `cards.json:297` | 摘要说"用 CASE 算逾期率"，示例无 CASE | 补：`ROUND(1.0*SUM(CASE WHEN COALESCE(repay_date,'2024-07-31')>due_date THEN 1 ELSE 0 END)/COUNT(*),4)`（实测 7 笔 / 逾期 4 / 0.5714） |
| P1-4 | `cards.json:81` | LEFT JOIN 示例 `COUNT(o.id)` 只有 5/10/17，**永不为 0** | 核心是"0 vs NULL"，需换有"完全没下单用户"的样本，或加一句说明 |
| P1-5 | `cards.json:233` | 复购率示例恒为 **1.0**（10 个用户都 ≥3 单） | 换数据或换举例口径，别让唯一数字是 100% |
| P1-6 | `cards.json:241` | "每 3 天才有一笔订单" | 实际 2024 段才是 3 天一笔；2023 段 8–18 天，且 `2023-05-19→2024-01-05` 断档 7 个月。改为"2024 年起每 3 天一笔，全库无连续两天" |
| P1-7 | `cards.json:177` | `LIMIT 5` 无外层 `ORDER BY`，rn 恰为 1–5 依赖执行计划 | 补 `ORDER BY rn`，否则换库/换计划就乱序 |
| P1-8 | `cards.json:249` | `julianday('2024-06-01')` 写死，正文说"距今" | 改 `date('now')`，或明确写"统计日 = 2024-06-01" |
| P1-9 | `cards.json:121` | 卡片示例 `ORDER BY price DESC` 无 id 兜底；课程实际执行 `ORDER BY price DESC, id ASC` | 统一成带 id 的写法 |
| P1-10 | `cards.json:193` | `COUNT(*) AS orders` 与表名 `orders` 同名 | 改 `order_cnt`，避免依赖 SQLite 的解析顺序 |
| P1-11 | `cards.json:33` | typo「先生过」 | 「先过滤」 |

> 说明：P1-9 的成因是"卡片正文"与"`section["sql"]`"两处示例各写一遍，容易漂移。彻底解法是**正文示例直接引用 `section["sql"]`**，但这要改生成器，成本较高，先手工对齐即可。

---

## 7. P2 结构与规范

| ID | 问题 | 建议 |
|---|---|---|
| P2-1 | 12 张概念卡无「常见坑」（s3、s24–s34），26 张无「一句话」；`docs/18:317` 定义的模板是「定义/例子/常见坑」 | 统一模板；至少让"错误/坑"成为每张卡的固定段，RAG 拼接更稳定 |
| P2-2 | 6 张错误卡各 22–42 字，**只有修法**，无"现象/原因/修法"三段 | 按 `docs/18:319` 补三段 |
| P2-3 | 沙箱 `_classify` 实际产出约 12 类错误，卡片只有 6 类，且 id 体系不一致（`unknown_column` vs `err_column`） | 补 `unknown_function / aggregate / too_large / too_long / empty / runtime`；建 `error_type → card_id` 映射，报错时直接挂卡 |
| P2-4 | 15 张数据集卡只有 DDL，没有"口径/陷阱"（`docs/18:318` 要求） | 每套库补 1–2 条：主键/外键、时间字段格式、NULL 分布、易错点 |
| P2-5 | 无 `tags / reviewed_by / updated_at`（`docs/18:101` 要求），"人审后才能进 RAG"无落地痕迹 | 加三字段；注意要连 `wiki_build.build()` 和 FTS 建表一起改 |
| P2-6 | s7↔s16、s20↔s26、s21↔s27、s22↔s28 明显重复 | 进阶卡只讲增量，或直接合并 |

**顺带两个小问题**：s35/s36/s37 用 ASCII `"…"`，其余 34 张用中文引号；s24 叫"综合案例"但后面还有 s25–s37（真综合在 s32），建议把 s24 定位成"阶段小结"。

---

## 8. P3 消费链路（不改卡片，但影响 wikillm 效果）

| ID | 现象 | 影响/建议 |
|---|---|---|
| P3-1 | `coach.py:291` 的 `_citations` 只把 `[s10] 第 10 节 · LEFT JOIN` 拼进回答；`search_wiki` 工具只回 60 字 snippet | **卡片正文基本不进模型上下文**。所以 P0 里"用户直接看得到"的 s3 优先级最高；想让正文进 prompt 要改 `_citations` |
| P3-2 | `wiki.db` 建了 trigram FTS5，但 `search()` 是 `SELECT ... FROM cards_fts` 全表取出 + Python 打分，从不用 `MATCH` | 索引是死重。`docs/19` §2.2「英文走 FTS5」与实现不符。要么启用 `MATCH`，要么改文档 |
| P3-3 | 打分无 IDF；15 张数据集卡都含"数据口径" | 实测 36 条问法 **34/36**，2 个 miss：<br>· "每个类目有多少商品" → 期望 s7，实际 s1/s4/s17<br>· "只读 不能修改数据" → 期望 err_permission，实际 s33/s34/ds_shop（被"换一套**数据**"压掉）<br>建议：`数据/查询/表` 降权或停用；卡片 `topic` 补用户真实说法 |
| P3-4 | `course_content.py:1` docstring 写"课程正文：12 节"，实际 37 节 | 它是卡片源头，易误导维护者 |

---

## 9. 整改计划与验收

### 9.1 建议顺序

- [ ] **阶段 1（半天）**：只改 `course_content.py` 的 5 条 P0（s3 那行、s25 那句、s4 那句、s11 那句、s30 整段）+ P1-11 typo
- [ ] **阶段 2（1 小时）**：rebuild → 跑 lint + eval_wiki → 第 3 节页面手测
- [ ] **阶段 3（半天）**：P1 剩余 10 条逐条对齐（多数是改一句话）
- [ ] **阶段 4（1–2 天）**：P2 结构与覆盖（错误卡三段式 + 6 类补全 + 映射、数据集卡口径、审核元数据）
- [ ] **阶段 5（可选）**：P3 检索改进（IDF/停用词/启用 FTS5）

### 9.2 验收标准（硬指标）

| 检查 | 命令 | 通过线 |
|---|---|---|
| JSON 合法 | `.\.venv\Scripts\python.exe -m json.tool wiki\cards.json > $null` | 不报错 |
| 卡片巡检 | `.\.venv\Scripts\python.exe scripts\lint_wiki_cards.py` | `FAIL=0`（WARN 允许） |
| 检索回归 | `.\.venv\Scripts\python.exe scripts\eval_wiki.py` | hit@3 ≥ 0.8（当前 10/10） |
| 改动范围 | `git diff --stat` | 只含预期文件，cards.json/wiki.db 是 rebuild 产物 |

### 9.3 回归风险

1. **P0-2 改 SQL 会改变课程页"运行结果"**——第 30 节结果会从 `42 | 1` 变成 `10 | 1`，属预期。
2. **改 `course_content.py` 会同时改课程页**（同一个 body）——这是好事（单一真相），但要连带回归 UI。
3. **加字段必须三处同改**（`build()`、`CREATE VIRTUAL TABLE`、INSERT），漏一处 rebuild 直接报错。
4. **`wiki.db` 是二进制产物**，进 git 会让每次 rebuild 都产生 diff；如无必要建议 `git rm --cached`（当前还没做，属遗留风险）。

---

## 10. 附录

### A. 已验证事实速查（免得重跑）

| 事实 | 值 |
|---|---|
| SQLite 版本 | 3.45.3（`sqlite3.sqlite_version`） |
| Python | 3.12.9（`.venv`） |
| 卡片数 | 58 = 37 概念 + 15 数据集 + 6 错误 |
| orders | 52 行，`2023-01-10 ~ 2024-05-01`，52 个不同日期，**无连续两天** |
| users | 12 行，`city IS NULL` 有 2 行；`name LIKE '王%'` 有 2 行；`LIKE '%王'` 有 0 行 |
| 无订单用户 | 2 个（city 为 NULL，但 NULL 城市组仍有 10 单 → s10 看不到 0） |
| products 类目 | 家居 4 / 电子 3 / 办公 3（HAVING ≥4 只有家居） |
| orders 金额 | ≥500 有 7 单，200–499 有 15 单，>900 有 1 单 |
| 每用户订单数 | 3–7 单（10 个下单用户全部 ≥3 → 复购率恒 1.0） |
| loans | 7 笔，2 笔未还，逾期 4 笔（统计日 2024-07-31） |
| `1/2` | `0`；`1.0*1/2` = 0.5（s36 说法成立） |
| 无 ON 的 JOIN | `users`×`orders` = 624 行（s9 说法成立） |
| `DISTINCT(category)` | 合法，3 行 |
| `ifnull(NULL,'x')` | `x`（存在） |
| `DATE_FORMAT` | `no such function` |
| 多行标量子查询 | 不报错，取首行 300 |
| 中文别名 `AS 价格` | 正常，列名即"价格" |
| `misuse of aggregate` | 真实报错文案是 `misuse of aggregate: COUNT()` |

### B. 巡检脚本（建议落到 `scripts/lint_wiki_cards.py`）

> 我没有替你放进仓库（本次只交付文档）。直接复制保存即可，在仓库根目录运行。

````python
"""Wiki 卡片巡检：结构 + 与 wiki.db 一致性 + 卡片里的 SQL 能否在对应数据集跑通。

用法：
    .\\.venv\\Scripts\\python.exe scripts\\lint_wiki_cards.py
退出码：0 = 全部通过；1 = 有 FAIL（EMPTY 只告警）。
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = next((p for p in [Path.cwd(), *Path(__file__).resolve().parents]
             if (p / "wiki" / "cards.json").exists()), Path(__file__).resolve().parents[1])
sys.path.insert(0, str(ROOT / "services" / "sql-api"))

import datasets  # noqa: E402

CARDS = ROOT / "wiki" / "cards.json"
DB = ROOT / "wiki" / "wiki.db"

REQUIRED = {"id", "type", "title", "topic", "dataset", "body"}
# 卡片正文里的通用占位写法，不参与执行
PLACEHOLDER = ("表名", "列1", "列2", "条件", "默认值", "字段", "子串", "起始位置", "分隔符")


def statements(block: str) -> list[str]:
    block = re.sub(r"--[^\n]*", "", block)
    return [s.strip() for s in block.split(";") if s.strip()]


def run(sql: str, dataset: str):
    conn = sqlite3.connect(f"file:{datasets.db_path(dataset)}?mode=ro", uri=True)
    try:
        return len(conn.execute(sql).fetchall()), ""
    except Exception as exc:  # noqa: BLE001
        return 0, f"{type(exc).__name__}: {exc}"
    finally:
        conn.close()


def main() -> int:
    cards = json.loads(CARDS.read_text(encoding="utf-8"))["cards"]
    fails: list[str] = []
    warns: list[str] = []

    ids = [c.get("id") for c in cards]
    if len(ids) != len(set(ids)):
        fails.append(f"重复 id: {sorted({i for i in ids if ids.count(i) > 1})}")
    for c in cards:
        missing = REQUIRED - set(c)
        if missing:
            fails.append(f"{c.get('id')} 缺字段 {sorted(missing)}")

    # wiki.db 与 cards.json 是否同步
    if DB.exists():
        conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        try:
            rows = {r[0]: r[1:] for r in conn.execute(
                "SELECT id,title,topic,dataset,body FROM cards_fts")}
        finally:
            conn.close()
        for c in cards:
            got = rows.get(c["id"])
            if got is None:
                fails.append(f"{c['id']} 不在 wiki.db 里（需要 rebuild）")
                continue
            want = (c["title"], c["topic"], c["dataset"], c["body"])
            if tuple(got) != want:
                fails.append(f"{c['id']} 与 wiki.db 不一致（需要 rebuild）")
        for cid in set(rows) - set(ids):
            warns.append(f"wiki.db 里有卡片文件没有的 id: {cid}")
    else:
        warns.append("wiki.db 不存在")

    # 卡片正文里的 SQL
    for c in cards:
        if c["type"] != "concept":
            continue
        dataset = c.get("dataset") or "shop"
        for block in re.findall(r"```sql\n(.*?)```", c["body"], re.S):
            for i, sql in enumerate(statements(block)):
                if any(p in sql for p in PLACEHOLDER):
                    continue
                n, err = run(sql, dataset)
                if err:
                    fails.append(f"{c['id']} 第{i+1}句报错 [{dataset}]: {err} | {sql[:70]}")
                elif n == 0:
                    warns.append(f"{c['id']} 第{i+1}句返回空 [{dataset}]: {sql[:70]}")

    for w in warns:
        print(f"WARN  {w}")
    for f in fails:
        print(f"FAIL  {f}")
    print(f"\n{len(cards)} 张卡：FAIL={len(fails)} WARN={len(warns)}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
````

**当前基线输出**（未修之前，应恰好是这 1 条 FAIL）：

```text
FAIL  s3 第2句报错 [shop]: OperationalError: no such column: name |
      SELECT name FROM orders WHERE amount BETWEEN 100 AND 300
58 张卡：FAIL=1 WARN=0
```

### C. 本次做过 / 没做

**做过**：全量卡片与生成器、索引、真实库三方逐字对照；58 张卡的全部 SQL 代码块实跑；5 条争议断言实测；36 条问法检索探针；产出可直接落地的改法（均已实跑验证）。

**没做**：没改仓库任何文件（`git status` 为空）；没审题库存量 81 题；没跑端到端 UI；没评估 LLM 输出质量；P3 检索改进只给方向未给实现。

### D. 术语

- **概念卡**：`s1…s37`，来自课程正文，讲语法。
- **数据集卡**：`ds_*`，来自真实库 schema，讲"有哪些表和字段"。
- **错误卡**：`err_*`，讲报错了怎么办。
- **rebuild**：`python services/sql-api/wiki_build.py`，重写 cards.json + wiki.db。

---

*文档版本：v1（2026-12-05）｜基于 commit 1b9adec｜审核人：AI 助手*
