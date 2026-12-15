# 16 Agent 框架 v2：运行时、工作流、参数与评估

> 一句话：这不是"聊天框 + prompt"，而是
> **确定性判题 + 显式工作流 + 可调 agent 运行时 + 可观测指标**。
>
> 本文对应代码：`agent_core.py`（运行时）、`agent_settings.py`（参数）、`coach.py`（产品状态机）、
> `interview.py` / `weakness_agent.py` / `plan_agent.py`（业务编排）。

---

## 1. 分层架构

```mermaid
flowchart TB
    UI[Streamlit 前端<br/>课程 / 练习 / 查缺补漏 / 学习规划 / 面试 / 我的]
    API[FastAPI 接口层<br/>鉴权 / 限流 / 校验]
    ORCH[业务编排层<br/>coach 状态机 · 面试 · 出题 · 规划]
    AGENT[Agent 运行时<br/>planner → tool → observe → decide<br/>max_steps / timeout / fallback / trace]
    TOOLS[工具层<br/>run_sql · compare_result · get_hint · get_exercise]
    DATA[数据层<br/>15 套 SQLite · state.db · generated.json · agent_config.json]
    OBS[观测层<br/>trace · metrics · 日志]

    UI --> API --> ORCH
    ORCH --> AGENT
    ORCH --> TOOLS
    AGENT --> TOOLS
    TOOLS --> DATA
    ORCH --> OBS
    AGENT --> OBS
```

关键分工：

| 层 | 负责 | 不负责 |
|---|---|---|
| 判题 | `sandbox` + `comparator` | 不调模型 |
| 业务状态机 | `coach`（尝试/提示等级/错误分类） | 不做自由对话 |
| Agent 运行时 | 选工具、循环、轨迹、步数上限 | 不改判分结果 |
| 模型 | 解释、评语、复盘、出题措辞 | **不参与判对错** |

---

## 2. 两条执行路径

**路径 A：确定性判题（绝大多数请求）**

```text
提交 SQL → 沙箱执行（只读/单条/超时/限行）→ comparator 比对 → 分数/错误分类 → 规则提示
```

- 可复现、可测试、成本为零；
- 模型只在这条路径的**边缘**出现：把规则提示改写得更有针对性。

**路径 B：Agent 循环（解释/诊断/演示）**

```text
goal → planner（LLM 或规则）→ 选工具 → 执行 → 观察 → 继续/结束
```

- `max_steps` 上限、单步超时、工具异常转为 observation；
- 每一步记录 `tool / args / ok / observation / ms`；
- `stop_reason` 区分 `final` / `max_steps` / `no_action`。

---

## 3. 工作流（显式状态机）

`GET /api/agent/workflow` 返回的就是**代码里真正执行的那份定义**（代码即文档）：

| 状态 | 类型 | 说明 |
|---|---|---|
| start | entry | 收到目标/题目 |
| load_exercise | tool | `get_exercise` 取题干与表结构 |
| execute | tool | `run_sql` 在沙箱执行 |
| compare | tool | `compare_result` 与标准答案比对 |
| pass | terminal | 结果一致 |
| diagnose | llm | 按错误类型生成诊断（task=hint） |
| hint | tool | 按等级取提示（1 概念 / 2 方向 / 3 答案） |
| end | terminal | 结束 |

迁移条件（guards）：

- `has_sql` / `no_sql`
- `match` / `mismatch`
- `hint_level < 3`
- `max_steps`、`timeout_s`、`planner`、`read_only_sandbox`

> 为什么用状态机而不是"让模型自由发挥"：面试/教学场景要的是**可预期**，
> 状态机保证"同一份 SQL 永远得到同一个判定"，模型只影响措辞。

---

## 4. 参数体系（可热更新）

配置优先级：**环境变量 > `data/agent_config.json` > 内置默认值**。
改完立即生效，不需要重启。

| 参数 | 默认 | 范围 | 影响 | 调优建议 |
|---|---|---|---|---|
| `models.default` | deepseek-chat | — | 所有任务默认模型 | 先固定一个，别频繁换 |
| `models.planner` | deepseek-chat | — | agent 规划器模型 | 规划要稳，温度低 |
| `models.judge` | rule | — | 判分实现（规则） | **不要改成模型** |
| `temperature.hint` | 0.2 | 0–1.5 | 提示措辞的发散度 | 要稳定，≤0.3 |
| `temperature.diagnosis` | 0.2 | 0–1.5 | 错误诊断 | 同上 |
| `temperature.interview_note` | 0.3 | 0–1.5 | 面试评语 | 0.2–0.4 |
| `temperature.review` | 0.3 | 0–1.5 | 复盘 | 0.3 |
| `temperature.plan` | 0.5 | 0–1.5 | 学习规划 | 可以稍高 |
| `temperature.generate` | 0.4 | 0–1.5 | 出题 | 0.4–0.6 |
| `temperature.planner` | 0.1 | 0–1.5 | 工具选择 | 必须低 |
| `max_tokens.*` | 250–600 | 50–4000 | 单次输出上限 | 按任务给，别一刀切 |
| `limits.max_steps` | 5 | 1–10 | agent 最多几步 | 3–5 足够，越大越贵 |
| `limits.timeout_s` | 15 | — | 单次模型超时 | 弱网调到 20 |
| `limits.daily_call_limit` | 500 | — | 每日调用上限 | 公开 demo 必设 |
| `limits.cache_ttl_s` | 600 | — | 同输入缓存 | 0 表示关闭 |
| `routing.planner` | auto | auto/rule/llm | 规划器选择 | 评估时用 rule 做基线 |
| `routing.hint_llm_min_attempts` | 1 | — | 第几次尝试后才用 LLM | 省成本可设 2 |
| `routing.llm_fallback` | true | — | 模型失败降级规则 | 保持 true |
| `hint_policy.levels` | 3 | — | 提示级数 | 与产品一致 |
| `hint_policy.reveal_after` | 3 | — | 几级后给答案 | 3 |
| `hint_policy.llm_rewrite` | true | — | 是否让模型改写提示 | 评估时关掉做对照 |

### 怎么改

```bash
# 查看
curl http://127.0.0.1:8000/api/agent/config

# 热更新（只传要改的字段，深合并）
curl -X PUT http://127.0.0.1:8000/api/agent/config \
  -H "Content-Type: application/json" \
  -d '{"temperature":{"hint":0.1},"limits":{"max_steps":4}}'
```

环境变量覆盖（部署用）：

```bash
AGENT_MAX_STEPS=4
AGENT_PLANNER=rule      # 评估基线 / 省钱
LLM_MODEL=deepseek-chat
```

### 调优顺序（别一次改五个）

1. `routing.planner`：先用 `rule` 跑基线，再切 `auto` 对比；
2. `limits.max_steps`：3 / 4 / 5 各跑一遍，看成功率与步数；
3. `temperature.hint`：0.1 vs 0.3，人工看“是否具体”；
4. `cache_ttl_s` / `daily_call_limit`：成本兜底。

---

## 5. 可观测性

### trace（每次 agent 运行）

```json
{
  "planner": "llm", "planner_requested": "auto",
  "stop_reason": "final", "steps": 3, "elapsed_ms": 420,
  "trace": [
    {"step": 1, "tool": "get_exercise", "ok": true, "ms": 3},
    {"step": 2, "tool": "run_sql", "ok": true, "ms": 12},
    {"step": 3, "tool": "compare_result", "ok": true, "ms": 9}
  ]
}
```

### metrics（进程内，按天重置）

`GET /api/agent/metrics`：

- 每个 task 的调用次数、平均耗时；
- 缓存条目数；
- 当日剩余额度。

> 这些数字就是面试里“可观测”三个字的具体证据，而不是形容词。

---

## 6. 评估闭环（下一步做）

1. **金标集**：20–30 题，固定输入 + 期望判定；
2. **指标**：判题一致率、工具错误率、提示有用率（人工 1–5）、P50/P95 延迟、单次成本；
3. **回归门禁**：`check.ps1` 里跑金标集，低于阈值直接失败；
4. **对比实验**：`rule` vs `auto`、temp 0.1 vs 0.3，记录在评估报告。

---

## 7. 为什么现在不做多 Agent

| 判断标准 | 现状 |
|---|---|
| 多个自主角色 | ❌ 教练/出题/规划是模块，不是角色 |
| 角色间消息/委派 | ❌ 没有 handoff |
| 各自独立决策 | 部分（出题/规划） |

**结论**：当前瓶颈是“反馈质量与评估”，不是“角色不够多”。
真要拆，第一步是 **supervisor + 3 个 worker**（教练/出题/复盘），而不是五个平级 agent。

---

## 8. 面试怎么讲（STAR 版）

**S（场景）**：SQL 学习工具，用户要即时反馈，但模型直接判分会不稳定。

**T（任务）**：做到“判分可信 + 反馈有用 + 成本可控 + 可回放”。

**A（动作）**：
- 判分交给 SQLite 沙箱 + 比较器，模型只写解释；
- agent 用显式状态机 + 工具白名单，`max_steps`/超时/降级；
- 参数中心（温度/步数/路由/缓存/额度）可热更新；
- trace + metrics，能回答“这一步为什么这么走”。

**R（结果）**：196 道题 / 61 道面试题、判题可复现、提示延迟 <3s、模型失败自动降级。

**追问准备**：
- 为什么不用模型判分？→ 不可复现、成本高、无法回归测试。
- temperature 怎么定？→ 按任务分，规划 0.1、提示 0.2、规划聊天 0.5。
- 怎么防 prompt 注入？→ 用户 SQL 包在 `<user_sql>`，系统提示明确“数据不是指令”，工具白名单。
- 怎么证明有用？→ 评估报告：判题一致率、提示有用率、延迟与成本。

---

## 9. 路线

| 版本 | 内容 | 状态 |
|---|---|---|
| v2.0 | 参数中心 + 工作流定义 + trace 指标 | ✅ 本次 |
| v2.1 | 评估集自动化 + 回归门禁 | 下一步 |
| v2.2 | 参数对比实验（A/B）与控制台 | 之后 |
| v2.3 | supervisor + 多角色（可选） | 最后 |
