# 09 Agent 构建指南

> 说明：本文部分内容涉及早期 Dify 编排方案；**Dify 最终未采用**，当前实现是本地 FastAPI 编排 + Streamlit，以 README 与 `docs/16_Agent框架v2.md` 为准。


> 本文回答：SQLBox 的 agent 具体怎么搭、每步调什么参数、为什么这么调。
> 配套 `05_MVP实施方案.md`（整体）与 `06_安全与威胁模型.md`（安全）。

---

## 0. 先定义：这个 agent 是什么

不是"会聊天的机器人"，而是一个**有工具、有状态、会做决定的循环**：

```text
用户提交 SQL
  → ① 读状态（第几次？上次错在哪？）
  → ② 调工具（执行 SQL）
  → ③ 观察结果（语法错 / 对 / 不对）
  → ④ 做决定（通过 / 提示 / 换题 / 给答案）
  → ⑤ 写回状态
  → ⑥ 输出一句话
```

LLM 只参与第 ⑥ 步的措辞，**不参与 ②③④**。这是"不让 LLM 判对错"的落地方式，也是它区别于普通 Chatbot 的地方。

---

## 1. 八个步骤总览

| 步骤 | 产出 | 工时 | 为什么要这个顺序 |
|---|---|---|---|
| S0 | 包结构与空壳 | 0.5h | 先划边界，避免写成一个大 if |
| S1 | 5 个工具 | 2h | 工具边界 = 能力边界 = 安全边界 |
| S2 | 会话状态 | 1h | 多轮状态是 agent 与 chatbot 的分水岭 |
| S3 | 决策状态机 | 2h | 可预测、可单测、不依赖 LLM |
| S4 | LLM 表达层 | 2h | 最后才接模型，失败也不影响主链路 |
| S5 | Agent API | 1h | Dify 以后只调这些端点 |
| S6 | 离线评测 | 1.5h | 没有评测的 agent 只是 demo |
| S7 | 前端接线 | 2h | 闭环，能演示 |

合计约 12h。**关键原则：先做"无 LLM 版"，跑通再插模型。**

---

## 2. S0 — 包结构（0.5h）

**做什么**

```text
services/sql-api/agent/
├─ tools.py      # 5 个工具
├─ state.py      # 会话状态
├─ policy.py     # 决策状态机
├─ prompts.py    # 提示词模板
├─ llm.py        # DeepSeek 适配
└─ router.py     # FastAPI 路由
```

**功能**：把"agent"拆成可独立测试的四块。

**意义**：后面平移 Dify 时，`tools→HTTP 节点`、`state→会话变量`、`policy→IF/ELSE`、`llm→LLM 节点`，一一对应，不用重写。

**验收**：`python -c "import agent.tools, agent.policy"` 不报错。

---

## 3. S1 — 工具层（2h）

**做什么**：五个工具，输入输出都固定。

| 工具 | 签名 | 返回 | 谁调 |
|---|---|---|---|
| `run_sql` | `(exercise_id, sql)` | `{ok, columns, rows, truncated, elapsed_ms, error}` | 提交时 |
| `compare_result` | `(exercise_id, sql)` | `{match, diff}` | 面试评分 |
| `get_exercise` | `(exercise_id)` | `{question, schema, hints, topic, difficulty}`（**不含 reference_sql**） | 开始时 |
| `get_hint` | `(exercise_id, level)` | `{text}` | 提示时 |
| `next_exercise` | `(current_id)` | `{next_id}` | 通过后 |

**参数**

| 参数 | 值 | 说明 |
|---|---|---|
| `SQL_TIMEOUT` | 3s | 太长会被拖死，太短判错正常查询 |
| `ROW_LIMIT` | 100 | 教学场景足够，前端也不卡 |
| `MAX_SQL_LEN` | 4000 | 防止超大 payload |

**功能**：Agent 只能通过这五个工具接触外部世界。

**意义**：**工具越窄，agent 越安全**。它没有"删库"工具，也没有"读任意文件"工具——不是靠 prompt 约束，是靠没有这个能力。

**验收**：`curl` 五个端点，返回结构正确；跑一条 `DROP TABLE` 被拒。

---

## 4. S2 — 状态层（1h）

**做什么**

```python
state = {
    "session_id": "uuid",
    "exercise_id": "join_01",
    "attempts": 0,          # 当前题尝试次数
    "hint_level": 0,        # 0/1/2/3
    "last_error": None,     # 上次错误类型
    "last_match": False,
    "history": [],          # 最近 20 条 (sql, ok)
    "started_at": ts,
}
```

**参数**

| 参数 | 值 | 调整影响 |
|---|---|---|
| `MAX_ATTEMPTS` | 3 | 调大=更耐心但更挫败；2 太少，5 太多 |
| `SESSION_TTL` | 30 min | 调小=省内存，调大=学生中途离开不丢 |
| `MAX_HISTORY` | 20 | 只用于展示与面试追问，不进模型上下文 |

**功能**：记住"做到第几次、上次错在哪"。

**意义**：没有状态的系统只能叫"问答"，有状态才能叫"教练"。

**验收**：连续提交 3 次错解，`attempts` 依次 1/2/3；换题后归零。

---

## 5. S3 — 决策状态机（2h）

**做什么**：一张表决定一切，不调 LLM。

| action | 执行结果 | 决策 | 输出 |
|---|---|---|---|
| `start` | — | 展示题目 | 题干 + schema |
| `submit` | 语法/字段错 | attempts+1，level=min(attempts,3) | 错误诊断 + 提示 |
| `submit` | 不匹配 | attempts+1，level=min(attempts,3) | 差异摘要 + 提示 |
| `submit` | 匹配 | 重置 attempts/level | 通过 + 下一题 |
| `submit` | attempts≥3 且不匹配 | level=3 | 参考答案 + 讲解 |
| `hint` | — | level+1（上限 3） | 下一条提示 |
| `next` | — | 换题 | 新题 |

错误分类（规则，不花钱）：

| SQLite 报错 | 类型 | 提示方向 |
|---|---|---|
| `no such column` | 字段 | 列名或表别名写错 |
| `no such table` | 表 | 表名拼写 |
| `syntax error near X` | 语法 | 指到 X |
| `misuse of aggregate` | 聚合 | GROUP BY 位置 |
| `interrupted` | 超时 | 查询太重，先加 WHERE |

**参数**

| 参数 | 值 | 说明 |
|---|---|---|
| `HINT_LADDER` | [概念, 方向, 答案] | 三级递进，对应 hints[0..2] |
| `ANSWER_AT` | 3 | 第 3 次失败才给答案 |

**功能**：所有"下一步"由这张表决定。

**意义**：可单测、可解释、可换实现（今天 Python，明天 Dify IF/ELSE），行为一致。

**验收**：20 题 × 3 种输入（正解/错解/语法错）共 60 条用例，决策路径 100% 符合表。

---

## 6. S4 — LLM 表达层（2h）

**做什么**

- `llm.py`：DeepSeek 适配，带超时、重试、降级；
- `prompts.py`：4 个模板（教练系统、提示改写、错误诊断、面试评分）。

**参数**

| 参数 | 值 | 为什么 |
|---|---|---|
| `model` | `deepseek-chat` | 便宜、中文好、够用 |
| `temperature`（提示改写） | 0.2 | 要稳，不要自由发挥 |
| `temperature`（诊断） | 0.2 | 同上 |
| `temperature`（聊天） | 0.5 | 允许一点自然表达 |
| `temperature`（面试评语） | 0.3 | 稳定评分 |
| `max_tokens`（提示） | 300 | 超过就啰嗦 |
| `max_tokens`（报告） | 800 | 报告可以长一点 |
| `timeout` | 15s | 用户等待上限 |
| `retries` | 1 | 只重试一次，避免账单翻倍 |
| `response_format` | JSON（评分时） | 防止模型自由发挥破坏解析 |

**功能**：把"结构化提示"翻译成人话。

**意义**：LLM 是可插拔的装饰层——**它挂了，判题照常**。这也是成本可控的原因：一次提示只花几百 token。

**验收**：拔掉 key，20 题仍能走完（提示变成模板文案，`source:"rule"`）。

---

## 7. S5 — Agent API（1h）

**做什么**

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/api/agent/start` | 开始/换题 |
| POST | `/api/agent/submit` | 提交 SQL |
| POST | `/api/agent/hint` | 要提示 |
| POST | `/api/agent/chat` | 上下文问答 |
| POST | `/api/agent/interview/*` | 面试 |

统一响应：

```json
{"action":"submit","ok":true,"match":false,"attempts":2,"hint_level":2,
 "message":"...", "columns":[], "rows":[], "next":null}
```

**参数**：`X-API-Key`（内部）、限流 10/min/IP、并发 4、body ≤ 8KB。

**功能**：把 agent 变成一个可被任何前端调用的服务。

**意义**：Dify 接手时，只改调用方，不改 agent。

**验收**：Postman/curl 五个端点全通。

---

## 8. S6 — 离线评测（1.5h）

**做什么**：不点界面，用脚本跑用例。

| 用例集 | 数量 | 断言 |
|---|---|---|
| 20 题参考解 | 20 | `match=true` |
| 20 题错解（少一列） | 20 | `match=false` 且 `hint_level` 递增 |
| 20 题语法错 | 20 | `error.type=syntax` |
| 越权 SQL | 16 | 全部被拒（见 06 第 5 节） |

**指标与阈值**

| 指标 | 目标 | 怎么测 |
|---|---|---|
| 判题正确率 | 20/20 | 参考解全过 |
| 提示有效性 | ≥3/5 人说有用 | 人工小样本 |
| 平均尝试次数 | ≤2.5 | 日志统计 |
| 决策一致性 | 100% | 60 条用例 |

**意义**：作品集里"20 题稳定判对"这句话，必须有数字支撑。

**验收**：`python scripts/eval_agent.py` 输出报告。

---

## 9. S7 — 前端接线（2h）

**做什么**：Streamlit 四页调 agent；`session_state` 只存 UI 状态（当前题、输入框内容），业务状态在服务端。

**验收**：浏览器里完整做通一题 + 一次面试报告。

---

## 10. 参数总表（一张纸）

| 类别 | 参数 | 推荐值 | 可调范围 | 调大 / 调小的效果 |
|---|---|---|---|---|
| 模型 | temperature | 0.2–0.5 | 0–1 | 高=自然但易跑题 |
| 模型 | max_tokens | 300/800 | 150–1200 | 长=啰嗦、贵 |
| 模型 | timeout | 15s | 8–30s | 长=更稳但用户等 |
| 模型 | retries | 1 | 0–2 | 多=更稳但重复计费 |
| 沙箱 | SQL timeout | 3s | 1–5s | 长=宽容但易被拖 |
| 沙箱 | row limit | 100 | 20–200 | 大=完整但慢 |
| 沙箱 | max sql len | 4000 | 1000–8000 | — |
| 会话 | max attempts | 3 | 2–5 | 大=耐心、小=挫败 |
| 会话 | TTL | 30min | 15–60min | — |
| 接口 | 限流 | 10/min | 5–30 | 低=安全但误伤 |
| 接口 | 并发 | 4 | 2–8 | 高=吞吐但风险 |

**调参指南**

| 症状 | 调什么 | 方向 |
|---|---|---|
| 提示太笼统 | 提示 prompt 加"指出具体列名"；temperature 降到 0.1 | ↓ |
| 提示像直接给答案 | 在 prompt 里加"不要给出完整 SQL" | — |
| 判题误判（别名/小数） | 检查比对器容差与列名宽容 | — |
| 用户等太久 | LLM timeout 15→8s，或超时直接降级 | ↓ |
| 被刷 | 限流 10→3/min，并发 4→2 | ↓ |

---

## 11. 三个 Prompt（可直接用）

**A. 提示改写**

```text
你是 SQL 教练。学生正在做这道题：
题目：{{question}}
表结构：{{schema}}
他第 {{attempts}} 次尝试，上次错误：{{last_error}}

请把下面这条提示改写成针对他当前 SQL 的一句话：
提示：{{hint}}
学生 SQL：<user_sql>{{sql}}</user_sql>

规则：保留原意；不要新增解题步骤；不要给出完整 SQL；不超过 120 字。
```

**B. 错误诊断**

```text
学生 SQL 在 SQLite 上报错：{{error}}
SQL：<user_sql>{{sql}}</user_sql>
用一句话指出错在哪一类（列名/表名/语法/聚合/超时），并给一个修改方向。
不要给出完整 SQL。
```

**C. 面试评分**

```text
你是 SQL 面试官。只输出 JSON：
{"correctness":0-40,"efficiency":0-20,"expression":0-20,"edge":0-20,"notes":"..."}

其中 correctness 由系统判定为 {{match}}（你不要修改）；
efficiency 参考执行计划：{{query_plan}}；
expression 与 edge 由你判断。
学生 SQL：<user_sql>{{sql}}</user_sql>
```

---

## 12. 与 Dify 的对应关系（后期平移）

| 本地模块 | Dify 节点 |
|---|---|
| `tools.run_sql` | HTTP Request → `/api/execute` |
| `state.py` | Conversation Variables |
| `policy.py` | IF/ELSE + Variable Assigner |
| `llm.py` | LLM 节点 |
| `router.py` | Start + 条件分支 + Answer |

平移时**只换壳，不换逻辑**：决策表还是那张表，工具还是那五个。

---

## 13. 第一天做什么

1. 建 `agent/` 包 + 五个工具的空实现（S0+S1 上半）；
2. 用 `curl` 打通 `run_sql` + `get_exercise`；
3. 跑一条 `DROP TABLE` 确认被拒。

半天能出第一个"能执行、能判对错"的雏形，剩下的都是在这上面长。
