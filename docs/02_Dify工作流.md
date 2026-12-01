# 02 Dify 工作流

## 应用类型

**Chatflow**。需要多轮状态，不用普通 Workflow。

## 开始节点变量

| 变量 | 类型 | 说明 |
|---|---|---|
| mode | select | course / practice / chat / interview |
| action | select | start / submit / next / hint |
| exercise_id | text | 当前题 |
| sql | paragraph | 用户 SQL |
| user_id | text | 匿名 ID |
| message | paragraph | 聊天内容 |

## 会话变量

| 变量 | 初始值 |
|---|---|
| current_exercise_id | join_01 |
| attempts | 0 |
| hint_level | 0 |
| last_error | 空 |
| last_match | false |
| interview_started_at | 空 |

## 节点顺序

```text
Start
→ Question Classifier
  ├─ course → Knowledge Retrieval → LLM → Answer
  ├─ practice → Practice Flow
  ├─ chat → Knowledge Retrieval + Context → LLM → Answer
  └─ interview → Interview Flow
```

## 练习流

```text
action=start
→ HTTP GET /api/exercises/{id}
→ Answer

action=submit
→ HTTP POST /api/execute
→ IF error：LLM 解释 + attempts+1
→ ELSE IF match：下一题
→ ELSE：attempts+1
  → 1 次：概念提示
  → 2 次：方向提示
  → 3 次：参考答案
```

## 面试流

```text
start → 取题 → 计时 → 提交 SQL
→ /execute + /compare
→ LLM rubric 评分
→ 追问 1—2 个问题
→ 报告
```

## 关键约束

- SQL 执行只走 HTTP API，不走 Code 节点；
- LLM 不判对错；
- Chatbot 必须带当前题/报错/提示等级；
- 提示分级：概念 → 方向 → 答案；
- 不开放通用知识问答。

## 导出

Dify 应用导出为 `dify/workflows/sqlbox-chatflow.yml`，仓库里保留，方便他人导入。
