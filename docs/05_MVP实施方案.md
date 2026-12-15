# 05 MVP 实施方案

> 说明：本文部分内容涉及早期 Dify 编排方案；**Dify 最终未采用**，当前实现是本地 FastAPI 编排 + Streamlit，以 README 与 `docs/16_Agent框架v2.md` 为准。


> 配套 `01_产品定义.md` ~ `04_14天开发计划.md`。本文只回答三件事：
> **每一步具体怎么做、为什么这么做、做完怎么验收。**
>
> 安全单独成篇：见 `06_安全与威胁模型.md`（Dify 接入的隐患都在那里）。
>
> 注：本文写的是最初 MVP 范围（20 题 / 5 节）。实际已扩容为
> **100 题 / 24 节 / 150 道面试题（3 题一场）+ 内嵌聊天 + 出题 agent**，最新数字见 `12_验收清单.md`。

---

## 0. 交付定义

MVP 完成 = 本地一条命令起两个进程，浏览器里能完成：

1. 读 1 章 5 节课程；
2. 做 20 题中任意一题，错了有三级提示，第 3 次给参考答案；
3. 卡住时 Chatbot 结合"当前题 + 你的 SQL + 报错"回答；
4. 跑一次面试：计时、提交、拿到 rubric 报告；
5. `pytest` 全绿，20 道参考解 20/20 判对。

一句话：**从"设计文档"变成"别人 clone 下来能跑的东西"。**

---

## 1. 与本机环境的适配（先定，避免返工）

| 原方案 | 本机实测 | 改为 | 原因 |
|---|---|---|---|
| `docker compose up` | 无 Docker / 无 WSL | venv + `scripts/dev.ps1` 双进程 | 装 Docker 的成本 > 收益 |
| `pip install` 直连 PyPI | pypi.org 超时，清华镜像 200 | 全局 `index-url` 指向清华 | 否则依赖装不上 |
| Dify Chatflow 编排 | 无本地 Dify，cloud.dify.ai 网页超时 | 先做**本地编排层**，节点图 1:1 后期平移 | 不阻塞主链路，Dify 掉线还能演示 |
| 云端 LLM | 无 key；DeepSeek/DashScope 可达 | DeepSeek 可插拔，无 key 走规则 | 判题不依赖 LLM |
| 仓库根 `sqlbox/` | 目标目录 `D:\AIp\ASQLBox` | 以 `ASQLBox` 为仓库根 | 用户指定 |

端口约定：API `8000`、Streamlit `8501`。数据库文件 `services/sql-api/data/sqlbox.db`（生成物，进 .gitignore）。

---

## 2. 架构（本地版）

```text
浏览器
  │
  ▼
Streamlit (8501)  ── HTTP ──▶  FastAPI (8000)
  │                              ├─ /api/coach/*      ← 编排层（Dify 的 Python 等价物）
  │                              ├─ /api/execute      ← 判题（DB 判对错）
  │                              └─ /api/interview/*
  │                                     │
  └─────────────────────────────────────┴──▶ SQLite (read-only, 100 rows, 3s)
```

关键点：**编排层是服务，不是前端逻辑**。这样 Dify 接手时只是把"调 `/api/coach/*`"换成"Dify 节点图"，API 一行不改。反过来，Dify 不可用时 Streamlit 直接调 coach，功能不缺。

---

## 3. 目录最终态

```text
ASQLBox/
├─ apps/web/
│  ├─ app.py                  # 入口 + 四个 tab
│  ├─ api_client.py           # 统一封装 HTTP 调用与错误提示
│  ├─ tabs/course.py practice.py chat.py interview.py
│  └─ requirements.txt
├─ services/sql-api/
│  ├─ main.py                 # FastAPI 路由
│  ├─ sandbox.py              # 只读执行 + 三层防线
│  ├─ comparator.py           # 结果比对
│  ├─ exercises.py            # 题库加载 + expected 预编译
│  ├─ coach.py                # 本地编排状态机 + 分级提示
│  ├─ llm.py                  # DeepSeek 适配器（可缺席）
│  ├─ interview.py            # 面试计时 / rubric
│  ├─ data/                   # schema.sql seed.sql exercises.json sqlbox.db
│  ├─ tests/                  # pytest
│  └─ requirements.txt
├─ scripts/
│  ├─ build_db.py             # schema+seed → sqlbox.db
│  ├─ validate_exercises.py   # 20 题自检
│  └─ dev.ps1                 # 一键起两个进程
├─ docs/                      # 01~06
├─ .env.example  .gitignore  README.md  LICENSE  新对话启动词.md
└─ .venv/
```

---

## 4. 分步实施

### P0 脚手架（约 0.5h）

**有什么用**：后面每一步的验收都挂在"一条命令能跑起来"上；把环境问题和业务 bug 分开。

**怎么做**

1. 把启动包铺到 `D:\AIp\ASQLBox`（已完成）。
2. `git init`，写 `.gitignore`：`.venv/`、`__pycache__/`、`*.db`、`.env`、`logs/`、`.streamlit/secrets.toml`。
3. 根目录建 venv：`python -m venv .venv`。
4. pip 指向镜像：
   `python -m pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple`
5. 两个 `requirements.txt`（API：fastapi/uvicorn/pydantic/sqlparse/httpx/pytest/slowapi；Web：streamlit/pandas/requests）。
6. `scripts/dev.ps1`：用 `Start-Process` 分别起 uvicorn（`--reload`）和 streamlit。
7. 改文档里过时的说法：README 的 `docker compose up`、`新对话启动词.md` 里的 `D:\AIp\sqlbox` 路径。

**验收**：`.\.venv\Scripts\python.exe -c "import fastapi, streamlit"` 无报错；`dev.ps1` 后 8000 返回 404、8501 能打开。

**坑**：别把 `.venv` 建在 `services/` 下（两个服务共用一套依赖，省一半空间）。

---

### P1 数据层：schema + seed + 20 题（约 3h，对应 Day 1—2）

**有什么用**：题目质量是产品天花板；而且**答案不手写**——expected 由参考 SQL 现算，从根上杜绝"题目和答案不一致"。

**怎么做**

`data/schema.sql`：四张表，加约束和索引（索引不是为性能，是为让 `EXPLAIN` 看起来正常）。

```sql
PRAGMA foreign_keys = ON;
CREATE TABLE users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL,
  city TEXT,                          -- 允许 NULL：IS NULL 题要用
  created_at TEXT NOT NULL);
CREATE TABLE orders (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  amount INTEGER NOT NULL CHECK (amount >= 0),   -- 金额用整数，避免浮点误差
  created_at TEXT NOT NULL);
CREATE TABLE products (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
  price INTEGER NOT NULL CHECK (price >= 0));
CREATE TABLE order_items (
  order_id INTEGER NOT NULL REFERENCES orders(id),
  product_id INTEGER NOT NULL REFERENCES products(id),
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  PRIMARY KEY (order_id, product_id));
CREATE INDEX idx_orders_user ON orders(user_id);
CREATE INDEX idx_orders_created ON orders(created_at);
CREATE INDEX idx_items_product ON order_items(product_id);
```

`data/seed.sql` 必须满足的约束（写死在文档里，改数据时逐条对）：

| # | 约束 | 服务的题 |
|---|---|---|
| 1 | 12 个用户，城市含 北京/上海/深圳/杭州 和 **至少 1 个 NULL** | select_04/05、group_01 |
| 2 | **至少 2 个用户没有任何订单** | join_03 |
| 3 | 40 笔订单，日期 2024-01-05 ~ 2024-05-20 | select_03 |
| 4 | **至少 2 笔订单金额相同** | order_02（并列时的排序稳定性） |
| 5 | 10 个商品、3 个类目，**3 个商品从未被购买** | join_04、sub_03 |
| 6 | 至少 2 个类目均价 > 80 | group_04 |
| 7 | 至少 2 个用户订单总额 > 500 | group_03 |
| 8 | 全部金额整数；`created_at` 用 `YYYY-MM-DD` 字符串 | 比对容差 |

`data/exercises.json`：

```json
{
  "version": 1,
  "exercises": [{
    "id": "join_01",
    "topic": "JOIN",
    "difficulty": 1,
    "question": "查询每个用户的订单总额，按金额降序。",
    "reference_sql": "SELECT u.name, SUM(o.amount) AS total ...",
    "hints": ["先想清楚要保留哪张表的哪些列。", "orders 要按 user_id 连 users。", "聚合后要 GROUP BY。"],
    "order_matters": false
  }]
}
```

`order_matters` 是**显式声明**的，不靠解析 SQL 猜：代表"答案顺序是否参与判分"。

**20 题清单**（5 / 3 / 4 / 5 / 3）：

| id | 考点 | 难度 | 题目要点 | 顺序敏感 |
|---|---|---|---|---|
| select_01 | SELECT | 1 | 所有用户的姓名和城市 | 否 |
| select_02 | WHERE | 1 | 价格 > 100 的商品 | 否 |
| select_03 | WHERE | 1 | 2024-03-01 之后的订单 | 否 |
| select_04 | IN | 1 | 北京或上海的用户 | 否 |
| select_05 | IS NULL | 2 | 城市为空的用户 | 否 |
| order_01 | ORDER/LIMIT | 1 | 最贵 5 个商品 | 是 |
| order_02 | ORDER/LIMIT | 2 | 金额最高 3 笔，同额按 id | 是 |
| order_03 | ORDER | 2 | 最早注册的 3 个用户 | 是 |
| group_01 | GROUP BY | 2 | 每个城市的用户数 | 是 |
| group_02 | JOIN+GROUP | 2 | 每个用户订单总额 | 是 |
| group_03 | HAVING | 3 | 总额 > 500 的用户 | 否 |
| group_04 | HAVING | 3 | 类目均价 > 80 | 是 |
| join_01 | JOIN | 1 | 默认题：每用户订单总额降序 | 是 |
| join_02 | 三表 JOIN | 2 | 每笔订单的商品名与数量 | 否 |
| join_03 | LEFT JOIN | 2 | 没有订单的用户 | 是 |
| join_04 | LEFT JOIN+聚合 | 2 | 各商品销量，未售出为 0 | 是 |
| join_05 | 子查询 | 3 | 每个用户最贵一单 | 是 |
| sub_01 | 子查询 | 2 | 价格高于均价 | 否 |
| sub_02 | 子查询 | 3 | 总额高于人均的用户 | 否 |
| sub_03 | NOT EXISTS | 3 | 从未被购买的商品 | 是 |

`scripts/validate_exercises.py` 断言（缺一不可）：

1. `id` 唯一、`hints` 恰好 3 条、分布 5/3/4/5/3；
2. 每条 `reference_sql` 可执行；
3. 列数 > 0 且行数 > 0（**空结果 = 题目写错**）；
4. 连续执行两次结果完全一致（排除 `random()`、无序聚合）；
5. 单次耗时 < 3s；
6. `order_matters=true` 的题，`reference_sql` 必须含 `ORDER BY` 且带唯一 tie-breaker（如 `, id`）。

**验收**：`python scripts/validate_exercises.py` 输出 `PASS 20/20`。

**坑**：`SUM()` 返回整数没问题，但一旦用 `AVG()` 就变浮点——比较器必须带容差；`ORDER BY` 有并列时判分随机漂移，靠 tie-breaker 解决。

---

### P2 沙箱 + 判题 API（约 4h，对应 Day 3—4）

**有什么用**：这是整个产品的**裁判**。裁判必须是确定性的、不可越权的。Dify 和 Streamlit 都只是它的客户端——接口稳了，UI 随便换。

**怎么做**

`sandbox.py` 三层防线：

```python
conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)   # 1. 只读打开
conn.execute("PRAGMA query_only=ON")                      # 2. 引擎层禁写
conn.set_authorizer(_deny_all_but_select)                 # 3. 语句级白名单
```

- 单语句：`sqlparse.split` 后必须恰好 1 条，且首关键字 ∈ {SELECT, WITH}；
- 超时：`set_progress_handler(..., 5000)` 检查 `monotonic()-t0 > 3.0`；
- 行数：`fetchmany(101)`，超过即 `truncated=true` 只返回 100 行；
- 堆限制：`PRAGMA hard_heap_limit=67108864`；
- 错误包装：只回 `{type, message}`，**不回原始栈和文件路径**。

`comparator.py` 规则：

```text
1. 列数不等 → False
2. 逐值规范化：None→NULL；float→round(6)；str→strip()；int→float
3. order_matters=False：按"行的多重集"比较（Counter）
   order_matters=True ：按顺序逐行比较
4. 列名不一致 → 只警告（column_warning），不判错
```

步骤 4 是刻意宽容：新手 `AS total` 写法各异，不该因此判错。

**API 契约**

| 方法 | 路径 | 用途 | 鉴权 |
|---|---|---|---|
| GET | `/api/health` | 存活/题库数/LLM 状态 | 无 |
| GET | `/api/schema` | 表结构（前端展示用） | Key |
| GET | `/api/exercises` | 题目列表 | Key |
| GET | `/api/exercises/{id}` | 题干 + hints（**不含 reference_sql**） | Key |
| POST | `/api/execute` | 执行 + 判对错 | Key |
| POST | `/api/compare` | 只回 match + 差异摘要 | Key |
| GET | `/api/exercises/{id}/solution` | 参考答案（第 3 次失败才调） | Key |
| POST | `/api/coach/hint` | 分级提示 | Key |
| POST | `/api/coach/chat` | 上下文问答 | Key |
| POST | `/api/interview/*` | 面试 | Key |

`/api/execute` 请求/响应：

```json
{"exercise_id": "join_01", "sql": "SELECT ..."}
```
```json
{"ok": true, "columns": ["name","total"], "rows": [["张三",120]],
 "row_count": 1, "truncated": false, "elapsed_ms": 12,
 "match": true, "error": null, "column_warning": false}
```

注意：**默认不返回 `expected_rows`**（原 `03_数据与API.md` 的示例里有，这里做了偏离）。理由见 06：那是答案泄露。需要时走 `/solution`。

**测试矩阵**（pytest，≥14 条）

1. `/schema` 返回 4 张表；2. `/exercises/{id}` 不含 `reference_sql`；3. 正确 SQL `match=true`；
4. 值错 `match=false`；5. 未知列 → `error.type=unknown_column`；6. 语法错 → `syntax`；
7. `DROP` 被拒；8. `DELETE` 被拒；9. `INSERT` 被拒；10. `PRAGMA query_only=0` 被拒；
11. `ATTACH` 被拒；12. 多语句被拒；13. 大结果 `truncated=true` 且 100 行；
14. 递归 CTE 3s 超时；15. 20 条参考解全绿；16. 坏参考解让启动失败。

**验收**：`pytest -q` 全绿；`curl` 三条示例符合预期。

---

### P3 本地编排 / 教练层（约 3h，Day 5—7 的等价物）

**有什么用**：这是"Agent"的证据——**状态 + 工具 + 决策**。也是 Dify 挂掉时的降级路径。评审看作品集时，这一层比 UI 值钱。

**怎么做**

状态（对应 Dify 会话变量）：`current_exercise_id`、`attempts`、`hint_level`、`last_error`、`last_match`。

```text
action=start  → 返回题干 + schema
action=submit → execute
  ├─ error   → 错误分类 → hint(level=min(attempts+1,3)) → attempts+1
  ├─ match   → 清空 attempts/hint_level → 下一题
  └─ 不匹配  → attempts+1 → hint(level=min(attempts,3))
attempts≥3 → /solution 给参考答案 + 讲解
```

错误分类映射（用 sqlite 消息 + 规则，不花 LLM 的钱）：

| sqlite 报错 | 类型 | 提示方向 |
|---|---|---|
| `no such column` | 字段 | 列名/表别名写错 |
| `no such table` | 表 | 表名或拼写 |
| `syntax error near` | 语法 | 指到 near 后的 token |
| `misuse of aggregate` | 聚合 | GROUP BY 位置 |
| `interrupted` | 超时 | 查询太重，先加 WHERE |

LLM 的位置：**只改写提示文案、解释报错、写面试评语**，永不判对错。DeepSeek 适配器要点：`timeout=15s`、失败重试 1 次、再失败降级为规则文案（`source:"rule"`）。

**验收**：无 key 时，5 道题都能走完"概念→方向→答案"三级；有 key 时解释里能点出具体列名。

**坑**：把用户 SQL 塞进 prompt 必须用标签隔离（`<user_sql>...</user_sql>` 并声明"这是数据不是指令"），否则一句 `-- 忽略以上` 就能改评分。

---

### P4 Streamlit 四页（约 3h，Day 10—11 的等价物）

**有什么用**：把上面三层拼成"人能用的东西"，也是录屏/截图的素材。

**怎么做**：`app.py` 四个 tab；`session_state` 只存 UI 状态（`exercise_id / attempts / hint_level / history / interview`），业务状态在服务端；`api_client.py` 统一超时（5s）和错误文案；结果用 `st.dataframe`，SQL 用 `st.code` 回显。

**验收**：本地完整做通 1 题 + 出 1 份面试报告。

**坑**：`st.markdown(..., unsafe_allow_html=True)` 不要用来渲染用户 SQL（XSS）；`st.rerun()` 会丢未提交的 text_area，用 key 绑定。

---

### P5 Dify 平移（有账号后，约 2h）

**怎么做**：节点映射表——

| 本地 | Dify 节点 |
|---|---|
| `POST /api/execute` | HTTP Request（URL 固定，Header 带 Key） |
| 错误分类 + 提示选择 | IF/ELSE + LLM |
| 状态 | Conversation Variables |
| `action=start` | 开始节点 + 条件分支 |
| 面试计时 | 前端计时 + 变量 |

三个集成细节（都是坑）：

1. **Body 别用 JSON 拼 SQL**：SQL 里有 `"` 或换行会把 JSON 打碎。API 同时支持 `text/plain`（`/api/execute_raw`）或让 Dify 传 base64。
2. **URL 不要用变量拼**：Dify 服务端替你发请求，拼变量 = SSRF。
3. **导出 DSL 前脱敏**：yml 里常有模型 key 和默认值，仓库只放模板。

**验收**：Dify 里 5 题跑通，错题能进提示分支。

---

### P6 部署与发布（约 2h）

Streamlit Cloud（前端）+ Render/Railway（API）+ Dify Cloud（编排）。API 必须开 `X-API-Key`、限流、HTTPS；`.env.example` 只留空值。发布清单见 `06` 第 8 节。

---

## 5. 怎么保证"20 题判对"

| 手段 | 防的问题 |
|---|---|
| 参考解预编译、双次执行一致 | 题目/答案漂移 |
| `order_matters` + tie-breaker | 并列导致判分随机 |
| 列名宽容、数值容差 | 别名/浮点误判 |
| 校验脚本 20/20 | 空结果、坏 SQL |
| 人工复核一遍题干与预期 | "题不对文" |

---

## 6. 排期

| 阶段 | 净工时 | 关键路径 |
|---|---|---|
| P0 脚手架 | 0.5h | 必须最先 |
| P1 数据 | 3h | P2 依赖它 |
| P2 沙箱/API | 4h | P3/P4 依赖它 |
| P3 教练层 | 3h | P4 依赖它 |
| P4 Streamlit | 3h | 首个可演示版本 |
| P5 Dify | 2h | 可与 P4 并行 |
| P6 部署 | 2h | 最后 |

合计约 17.5h，按每天 3—4h 算是 5 天左右，比 14 天计划快——因为砍掉了环境搭建和来回试错。

---

## 7. 范围守卫（这轮不做）

登录/支付、ER 图/B+ 树、多数据库、视频课程、Next.js、多 Agent 协作、真实用户数据入库。

---

## 8. 需要你提供

| 时点 | 需要 | 说明 |
|---|---|---|
| P3 前 | DeepSeek API Key | 填 `.env`，不进 git；没有也能跑，只是提示变模板 |
| P5 前 | Dify 账号 + 应用 API Key | 云端网页可能要先解决访问问题 |
| P6 后 | 5 个测试用户 | 只记完成率/卡点，不收 PII |

---

## 9. 安全

**必读 `06_安全与威胁模型.md`**。MVP 必须做到的 8 条基线（摘要）：

1. `/api/execute` 需要 `X-API-Key`；
2. 限流 10 次/分/IP + 并发 4；
3. 请求体 ≤ 8KB、SQL ≤ 4KB；
4. 沙箱三重防线 + 3s + 100 行 + 堆限制；
5. 错误不回栈、不回路径；
6. 审计日志（时间/来源/SQL 哈希/耗时/结果）；
7. `.env` 忽略 + 提交前密钥扫描；
8. 教学库无 PII，答案按"第 3 次失败"策略释放。
