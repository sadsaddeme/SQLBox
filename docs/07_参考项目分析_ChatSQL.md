# 07 参考项目分析：ChatSQL

> 说明：本文部分内容涉及早期 Dify 编排方案；**Dify 最终未采用**，当前实现是本地 FastAPI 编排 + Streamlit，以 README 与 `docs/16_Agent框架v2.md` 为准。


> 参考对象：<https://github.com/ffy6511/ChatSQL>（MIT）
> 分析时间：2026-11-30，基于 `main` 分支 `341e382` 的源码。
> 结论：**可以学它的产品形态与工作流结构，不要学它的密钥管理和执行架构。**

---

## 1. 它是什么

一个 Next.js 15 的数据库课程学习平台，四个模块：SQL 练习、ER 图设计、B+ 树可视化、ChatBot。
和我们重叠的是 SQL 练习模块：Dify 生成题目 → Monaco 编辑器写 SQL → 浏览器内执行 → 与期望结果比对。

## 2. 它实际是怎么跑的

```text
用户填难度/标签/描述
   │
   ▼
浏览器 ──fetch──▶ https://api.dify.ai/v1/workflows/run   ← 直接调 Dify，key 在前端
   │
   ▼
Dify Workflow：start → 参数提取 → LLM（按难度三选一）→ Code（JSON 解析）→ 输出
   │  返回 JSON：tableStructure / tuples / expected_result / problem / hint
   ▼
IndexedDB 存题 → Monaco 编辑 → 自研 SQLQueryEngine（node-sql-parser + 手写执行器）
   │  在浏览器内存里跑 SELECT/JOIN/GROUP BY/ORDER BY，也支持 INSERT/UPDATE/DELETE/CREATE/DROP
   ▼
resultComparator：字符串化 + 排序 + 逐行比 → 对/错
```

三个关键事实：

1. **没有真数据库**。`src/services/sqlExecutor.ts`（63KB）是一个 TypeScript 手写 SQL 引擎，数据是 LLM 生成后传下来的内存元组。
2. **Dify 只产内容，不执行 SQL**。工作流里没有 HTTP 节点，只有一个 code 节点在解析 JSON。
3. **`expected_result` 是 LLM 一起生成的**，不是执行参考 SQL 算出来的。

## 3. 它"没有 SQL 安全隐患"的真实原因

不是做了防护，而是**把数据库删掉了**：

| 常规风险 | 为什么在它这里不存在 |
|---|---|
| SQL 注入 | 没有真库，用户 SQL 只被解析成 AST 在内存执行 |
| DDL/DML 破坏数据 | 内存副本，刷新即失效；`INSERT/UPDATE/DELETE` 是故意的（配合 ER/B+ 教学） |
| 拖库、越权读表 | 数据本来就发给前端了 |
| Agent 直连库 | Dify 不碰库，只生成 JSON |

这是"用架构消除攻击面"的典型。代价也明显：

- 判题可信度取决于自研引擎，和真 SQL 语义有偏差（JOIN 空值、聚合、类型、排序稳定性）；
- 答案（`expected_result`、`tuples`）必然在前端，**防作弊不可能**；
- SQL 覆盖面受引擎限制，复杂题会"跑不出来"而不是"写错了"。

## 4. 它反而存在的隐患

| # | 问题 | 证据 | 影响 |
|---|---|---|---|
| 1 | **Dify Key 进浏览器** | `.env.example` 用 `NEXT_PUBLIC_DIFY_API_KEY`；`LLMWindow.tsx:98` 用 `Bearer ${process.env.NEXT_PUBLIC_DIFY_API_KEY}` 直接 `fetch` `api.dify.ai`；`app/page.tsx` 是 `"use client"` | Next.js 会把 `NEXT_PUBLIC_*` 内联进客户端 bundle，**任何访客 F12 即可拿走 key，盗刷额度** |
| 2 | 无鉴权、无限流、无审计 | 全站无登录；Vercel 公开部署 | 被刷、被 DoS 无感知 |
| 3 | **expected 由 LLM 生成** | 工作流 prompt 里直接要求模型输出 `expected_result` | 模型算错一遍，题目就永久判错；无法复现 |
| 4 | 对比器太弱 | `resultComparator.ts`：全部转字符串比较、列名必须一致、无容差、`null` 与 `"null"` 混淆、用 JSON 字符串排序 | 别名不同判错、浮点判错、NULL 语义错 |
| 5 | 生产环境 `console.log` 打印 SQL 与结果 | `sqlExecutor.ts`、`resultComparator.ts` | 用户 SQL 进浏览器控制台 |
| 6 | 硬编码兜底 App ID | `agents.ts:267` 等 | 配置漂移，换环境出错 |
| 7 | 配置文件公开可下载 | `public/chat-sql.yml`、`public/Agent/dify/*.yml` | 编排逻辑暴露（本案无密钥，尚可接受） |
| 8 | 无 CSP / 安全响应头 | `next.config.js` 只有 `transpilePackages` | XSS 无第二道防线 |

第 1 条是硬伤。README 还教用户"填入你的 Dify API Key"，等于把错误做法固化成最佳实践。

## 5. 可以借鉴的（4 条）

1. **Dify 工作流结构**：`start → 参数提取 → 按难度分流 LLM → code 解析 JSON → 输出`。我们的练习流可以直接沿用"参数提取 + IF/ELSE 分流"的骨架。
2. **"AI 生成题 + 预制题"双来源**：它用 LLM 现场出题。我们可以做"AI 生成 → 必须过 `validate_exercises.py` 才入库"，把它的短板补上。
3. **服务端代理模式**：它的 ChatBot 走自家 `/api/chat`，DashScope key 留在服务端——**这才是正确姿势**，也正是我们对 Dify Key 的做法。
4. **编辑器体验**：Monaco + 基于 schema 的自动补全。我们 MVP 用 `st.text_area`，二期可换 Monaco 组件。

## 6. 不能借鉴的（3 条）

1. **`NEXT_PUBLIC_` 放任何密钥**。我们的 `DIFY_APP_KEY`、`SQL_API_KEY`、`DEEPSEEK_API_KEY` 一律服务端。
2. **自研 SQL 引擎**。我们的验收标准是"20 题稳定判对"，只有真引擎能给这个保证。
3. **LLM 生成 expected**。我们的 expected 从 `reference_sql` 现算，启动时校验，算不出来就不许启动。

## 7. 两者对比

| 维度 | ChatSQL | SQLBox（我们的） |
|---|---|---|
| SQL 执行 | 浏览器内存引擎 | 服务端只读 SQLite |
| Dify 角色 | 内容生成器（不碰库） | 编排器（会调执行 API） |
| Dify Key | 前端 `NEXT_PUBLIC_` | 服务端 `.env` |
| 判题依据 | LLM 生成的 expected | 执行 `reference_sql` 得到 |
| 接口鉴权 | 无 | `X-API-Key` + 限流 |
| 答案保密 | 不可能 | 服务端持有，按策略释放 |
| 攻击面 | 额度盗刷（key 泄露） | 公网 API + 沙箱逃逸 |
| 数据存储 | IndexedDB | MVP 不落库 |

**一句话**：它把风险从"数据库"转移到了"密钥"；我们把风险留在"公网接口"，所以必须用鉴权和沙箱去接住。两条路都成立，但我们的路要求更严的接口防护——这正是 `06_安全与威胁模型.md` 存在的原因。

## 8. 对方案的三个具体影响

1. **Dify 只在"内容/解释"环节出现，执行永远走我们的 API**——这条比原文档更明确，写进原 Dify 工作流设计（该方案最终未采用）。
2. **增加"AI 生成题"作为可选加分项**，但生成题必须过校验脚本（否则不进题库），复用 `validate_exercises.py`。
3. **Monaco 补全列为二期**，MVP 不做，避免把工期耗在编辑器上。

## 9. 许可

ChatSQL 为 MIT。若借鉴代码片段，保留其版权声明与 LICENSE；只借结构不复制实现，风险最低。
