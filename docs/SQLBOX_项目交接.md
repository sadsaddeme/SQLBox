# SQLBox 项目交接

> 说明：本文部分内容涉及早期 Dify 编排方案；**Dify 最终未采用**，当前实现是本地 FastAPI 编排 + Streamlit，以 README 与 `docs/16_Agent框架v2.md` 为准。


> 给新对话/新协作者的第一份文件。
> 读完这份，就应该知道：做什么、不做什么、怎么搭、先做哪一步。

## 1. 一句话

SQLBox 是一个**开源的 AI SQL 学习 Agent**：课程 + 练习 + 上下文 Chatbot + 面试题库，核心是“执行 SQL、比对结果、诊断错因、给分级提示”，而不是再做一个通用问答。

- 产品名：SQLBox
- GitHub 仓库建议：`sqlbox-ai` 或 `sqlbox-agent`
- License：MIT
- 目标：开源作品集 + 真实用户 + 可展示的 Agent 工作流
- 不追求盈利

## 2. 为什么做这个

现有的 SQL 学习产品大多是：

- 题库 + 标准答案；
- 视频课程；
- 通用 AI 聊天。

它们没有解决：

- 用户写完不知道对不对；
- 错了不知道错在哪一类；
- 看答案会了，下次还是不会；
- 面试时不会在压力下写 SQL、说不清思路。

SQLBox 的差异是**练习闭环**：

```text
出题 → 用户写 SQL → 执行 → 和标准结果比对
→ 诊断：语法/字段/过滤/JOIN/聚合
→ 分级提示 → 用户改 → 通过 → 下一题
→ 错题进入报告 → 面试模式抽题
```

## 3. 四个模块与 MVP 范围

| 模块 | MVP | 非目标 |
|---|---|---|
| 基础课程 | 1 章 5 节：SELECT/WHERE/ORDER BY | 不做视频、不做全课程 |
| 练习题目 | 1 个 schema + 20 题 | 不做 ER 图、B+ 树、多数据库 |
| 辅助 Chatbot | 只回答当前课程/题目/报错 | 不做通用 AI 助手 |
| 面试题库 | 10 题 + 计时 + rubric 报告 | 不做完整面试平台 |

四个模块要串成一条闭环，不是四个独立页面。

## 4. 这是不是 Agent

定义：

> 能感知状态、调用工具、观察结果、做决策、维护多轮状态的系统。

SQLBox 的 Agent 部分：

- 工具：`run_sql`、`compare_result`、`get_schema`、`get_hint`、`next_exercise`；
- 状态：当前题、尝试次数、提示等级、上次错误；
- 决策：根据结果决定“通过/提示/换题/给参考答案”；
- 评估：SQL 结果由数据库判定，不由 LLM 判定。

课程和题库是内容层；Chatbot 如果只做 RAG，不算完整 Agent；练习和面试才是 Agent 核心。

对外表述：

> “AI SQL 学习平台，核心是 SQL 教练 Agent 和面试教练 Agent；课程/题库是支撑模块。”

不要说“多智能体系统”，除非真的做了多个 Agent 协作。

## 5. 技术选型（已定）

| 层 | 选择 | 原因 |
|---|---|---|
| 前端 | **Streamlit** | 2 周能上线，Python 熟悉，先验证 |
| 编排 | **Dify Chatflow** | 工作流/变量/知识库/HTTP 节点，作品集需要 |
| SQL 执行 | **FastAPI + SQLite** | 只读、限行、超时、结果比对 |
| 数据 | SQLite + JSON | 简单、可复现、开源友好 |
| 部署 | Streamlit Cloud + Render/Railway + Dify Cloud | 免费/低成本 |
| 后续 | Next.js | 有人用后再换 UI，不动 Dify/API |

已否决：

- 一开始做 Next.js（太慢）；
- Dify Code 节点直接跑任意 SQL（不安全）；
- Agent 直接连数据库（不可控）；
- 让 LLM 判 SQL 对错（不可靠）；
- 先做 ER 图/B+ 树/多数据库（范围太大）。

## 6. 总体架构

```text
Streamlit
  │  (courses / practice / chat / interview)
  ▼
Dify Chatflow
  ├─ Start: mode, action, exercise_id, sql, user_id, message
  ├─ Question Classifier / IF
  ├─ Knowledge Retrieval（课程）
  ├─ HTTP Request → FastAPI
  ├─ LLM（诊断/提示/评分）
  ├─ IF/ELSE（对错/提示等级）
  ├─ Conversation Variables
  └─ Answer
  │
  ▼
FastAPI SQL Sandbox
  ├─ GET /api/schema
  ├─ GET /api/exercises/{id}
  ├─ POST /api/execute
  └─ POST /api/compare
  │
  ▼
SQLite（只读、LIMIT、timeout）
```

## 7. Dify Chatflow 设计

### 7.1 开始节点变量

| 变量 | 类型 | 说明 |
|---|---|---|
| `mode` | select | course / practice / chat / interview |
| `action` | select | start / submit / next / hint |
| `exercise_id` | text | 当前题 |
| `sql` | paragraph | 用户 SQL |
| `user_id` | text | 匿名 ID |
| `message` | paragraph | 聊天内容 |

### 7.2 会话变量

| 变量 | 初始值 | 用途 |
|---|---|---|
| `current_exercise_id` | `join_01` | 当前题 |
| `attempts` | 0 | 尝试次数 |
| `hint_level` | 0 | 0/1/2/3 |
| `last_error` | 空 | 上次错误 |
| `last_match` | false | 上次是否通过 |
| `interview_started_at` | 空 | 面试计时 |

### 7.3 路由

```text
Start
→ Question Classifier
  ├─ course → Knowledge Retrieval → LLM → Answer
  ├─ practice → Practice Flow
  ├─ chat → Knowledge Retrieval + Current Exercise Context → LLM → Answer
  └─ interview → Interview Flow
```

### 7.4 练习流

```text
action=start
→ HTTP GET /api/exercises/{exercise_id}
→ Answer：题目 + schema + 输入提示

action=submit
→ HTTP POST /api/execute {exercise_id, sql}
→ IF error:
    → LLM 解释语法/字段错误
    → attempts += 1
    → Answer：提示
→ ELSE IF match:
    → attempts=0, hint_level=0
    → HTTP GET next exercise
    → Answer：通过 + 下一题
→ ELSE:
    → attempts += 1
    → IF attempts == 1: 概念提示
    → IF attempts == 2: 方向提示
    → IF attempts >= 3: 参考答案 + 解释
    → Answer
```

### 7.5 Chatbot 流

输入必须带：

- 当前课程/题目；
- 用户 SQL；
- 报错；
- 已给提示等级。

Prompt 规则：

```text
你是 SQL 教练，不直接给答案。
先判断用户卡在：概念/语法/逻辑/结果。
一次只给一个提示，让学生自己改。
连续两次失败才给参考答案。
```

### 7.6 面试流

```text
action=start
→ 从题库取 1 题
→ 前端计时
→ 用户提交 SQL
→ /api/execute + /api/compare
→ LLM 按 rubric 评分：
   正确性 40 / 效率 20 / 表达 20 / 边界 20
→ 追问 1—2 个问题
→ 生成报告
```

### 7.7 HTTP 节点配置

| 节点 | 方法 | URL | Body |
|---|---|---|---|
| 取题 | GET | `/api/exercises/{id}` | — |
| 执行 | POST | `/api/execute` | `{exercise_id, sql}` |
| 比对 | POST | `/api/compare` | `{exercise_id, sql}` |

Dify 侧用 `HTTP Request`，不要用 Code 节点执行 SQL。

## 8. SQL Sandbox API

### 8.1 数据库

```sql
users(id, name, city, created_at)
orders(id, user_id, amount, created_at)
products(id, name, category, price)
order_items(order_id, product_id, quantity)
```

### 8.2 接口返回

```json
{
  "ok": true,
  "columns": ["name", "total"],
  "rows": [["张三", 120]],
  "expected_columns": ["name", "total"],
  "expected_rows": [["张三", 120]],
  "match": false,
  "error": null
}
```

### 8.3 安全规则

- 只允许 `SELECT`；
- 禁止多语句、DDL、DML；
- `PRAGMA query_only=ON`；
- `LIMIT 100`；
- 3 秒超时；
- 不连生产库；
- 不把 DB 文件给前端；
- API Key 只在服务端。

### 8.4 对错判定

```python
expected = execute(reference_sql)
actual = execute(user_sql)
match = columns_equal and rows_equal(actual, expected)
```

比较时排序、去空格、数值容差；LLM 不参与判定。

## 9. 题目格式

`exercises.json`：

```json
{
  "id": "join_01",
  "topic": "JOIN",
  "difficulty": 1,
  "question": "查询每个用户的订单总额，按金额降序。",
  "reference_sql": "SELECT u.name, SUM(o.amount) ...",
  "hints": [
    "先想清楚要保留哪张表的哪些列。",
    "orders 需要按 user_id 和 users 连接。",
    "聚合后要用 GROUP BY。"
  ]
}
```

**不要手写 expected result**：启动时执行 `reference_sql` 生成，避免题目和答案不一致。

## 10. 20 题范围

| 知识点 | 题数 |
|---|---|
| SELECT / WHERE | 5 |
| ORDER BY / LIMIT | 3 |
| GROUP BY / HAVING | 4 |
| JOIN | 5 |
| 子查询 | 3 |

难度：1 基础、2 中等、3 面试。

## 11. 14 天计划

| 天 | 任务 | 产出 |
|---|---|---|
| 1—2 | schema + seed + 20 题 | `schema.sql`、`seed.sql`、`exercises.json` |
| 3—4 | FastAPI 沙箱 | `/execute`、`/compare`、pytest |
| 5—6 | Dify 练习流 | 5 题跑通 |
| 7 | 课程知识库 + Chatbot | 1 章 5 节 |
| 8—9 | 面试流 | 10 题 + 报告 |
| 10—11 | Streamlit 四页 | 课程/练习/聊天/面试 |
| 12 | 部署 | Streamlit + API + Dify |
| 13 | 5 个用户测试 | 反馈记录 |
| 14 | 开源发布 | README、截图、架构图、License |

## 12. 评估

| 指标 | 目标 |
|---|---|
| SQL 判题正确率 | 20 题 ≥16 题 |
| 提示有效性 | 5 人中 ≥3 人说有用 |
| 完成率 | 5 人中 ≥3 人完成 5 题 |
| 面试报告 | 3 人拿到报告 |
| 安全 | 0 次非 SELECT 被执行 |

README 和简历只写真实数据，不编用户/收入。

## 13. 开源发布

- MIT License；
- README：截图、架构图、快速开始、Dify 导入、评估；
- 不含 API Key、用户数据、版权课程；
- 题目自己写，不复制 ChatSQL/商业题库；
- 发 GitHub / 小红书 / 知乎，收集 issue。

## 14. 不要做

- 不要做通用聊天；
- 不要做 ER 图/B+ 树；
- 不要做多数据库；
- 不要让 LLM 判对错；
- 不要让 Agent 直连数据库；
- 不要一开始做 Next.js；
- 不要等完美再发布。

## 15. 新对话第一步

1. 读 `README.md`、本文件、`03_数据与API.md`；
2. 先确认 20 题 schema 和题目；
3. 写 FastAPI `/execute` + `/compare`；
4. 再搭 Dify 练习流；
5. 前端最后做。

**默认第一个任务：生成 20 道题的 `schema.sql` + `seed.sql` + `exercises.json` 初稿，并写一个 pytest 验证 reference_sql 可执行、结果非空。**
