# SQLBox

**Open-source AI SQL coach with a safe sandbox.**
一个开源的 SQL 学习 Agent：课程、练习、上下文 Chatbot、面试题库，四个模块共用一套 SQL 执行与评测能力。

> 状态：设计阶段（尚未开始编码）
> 前端：Streamlit（MVP）→ 后续可迁移 Next.js
> 编排：Dify Chatflow
> 执行：FastAPI + SQLite（只读沙箱）
> License：MIT

---

## 它解决什么问题

SQL 初学者和求职者常见的问题不是“没有题”，而是：

- 写完不知道对不对；
- 错了不知道错在语法、字段、过滤还是 JOIN；
- 看答案会了，下次还是不会；
- 面试时不会在压力下写 SQL、说不清思路。

SQLBox 的核心不是“再做一个题库”，而是：

```text
出题 → 用户写 SQL → 执行 → 比对结果
→ 诊断错因 → 分级提示 → 下一题
→ 错题进入面试报告
```

---

## 四个模块

| 模块 | 范围 | 作用 |
|---|---|---|
| 基础课程 | 37 节：SELECT → 过滤 → 排序 → 聚合 → JOIN → 子查询 → 窗口 → CTE → 连续/CTR/逾期 | 拉新与知识体系 |
| 练习题目 | 15 套业务库 + 226 题（1–4 星，含连续/留存/漏斗/环比/行转列/中位数） | 核心留存 |
| 辅助 Chatbot | 内嵌课程/练习，只回答当前内容 | 降低挫败 |
| 面试题库 | 61 题，**只抽困难题**（3–4 星，与练习不重复），每场 3 题 + rubric 报告 | 差异化与作品集亮点 |

四个模块不是四个独立功能，而是同一条学习闭环：

```text
学课程 → 做练习 → 卡住问 Chatbot
→ 错题进入报告 → 面试模式抽题
→ 报告告诉你回哪一章
```

---

## 架构

```text
Streamlit
  │
  ├── 课程 / 练习 / Chatbot / 面试
  │
  ▼
Dify Chatflow（编排、提示、评分、会话状态）
  │
  ├── Knowledge Retrieval（课程文档）
  ├── HTTP Request → SQL API
  ├── LLM（诊断 / 提示 / 评分）
  ├── IF/ELSE（对错 / 提示等级）
  └── Conversation Variables（当前题 / 尝试次数 / 提示等级）
  │
  ▼
FastAPI SQL Sandbox
  ├── /schema
  ├── /exercise/{id}
  ├── /execute
  └── /compare
  │
  ▼
SQLite（只读、限行、超时）
```

**关键原则：**

- 只允许 `SELECT`，禁止 DDL/DML；
- 对错由数据库执行结果判定，**不让 LLM 判对错**；
- LLM 只负责解释错因、给提示、评分表达；
- 不连生产库，不把数据库文件给前端。

---

## 技术栈

- 前端：Streamlit + `st.text_area` / `st.dataframe`
- 编排：Dify Chatflow
- SQL API：FastAPI + SQLite + pandas
- 数据：`schema.sql`、`seed.sql`、`exercises.json`
- 部署：Streamlit Community Cloud + Render/Railway + Dify Cloud
- 开源：MIT

---

## 仓库结构（计划）

```text
sqlbox/
├─ apps/
│  └─ web/                 # Streamlit
├─ services/
│  └─ sql-api/             # FastAPI + SQLite
│     ├─ main.py
│     ├─ sandbox.py
│     └─ data/
│        ├─ schema.sql
│        ├─ seed.sql
│        └─ exercises.json
├─ dify/
│  └─ workflows/
│     └── sqlbox-chatflow.yml
├─ docs/
│  ├─ SQLBOX_项目交接.md
│  ├─ 01_产品定义.md
│  ├─ 02_Dify工作流.md
│  ├─ 03_数据与API.md
│  └─ 04_14天开发计划.md
├─ .env.example
├─ docker-compose.yml
├─ LICENSE
└─ README.md
```

---

## 快速开始（本地，Windows）

> 不需要 Docker。需要 Python 3.12+。

```powershell
# 1. 建环境（只需一次）
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 2. 建数据库（schema + seed -> sqlbox.db）
.\.venv\Scripts\python.exe scripts\gen_seed.py
.\.venv\Scripts\python.exe scripts\build_db.py

# 3. 一键启动（API:8000 + Web:8501）
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
```

打开 <http://127.0.0.1:8501>。四个页面：课程 / 练习 / 聊天 / 面试。

> **以后每次开机**：双击根目录 `start.bat` 启动，双击 `stop.bat` 停止。
> 服务是普通进程，**重启电脑后需要重新启动一次**，这是正常的；如果提示端口被占用，先跑 `stop.bat`。

**自检命令**

```powershell
.\.venv\Scripts\python.exe scripts\validate_exercises.py   # 20/20
.\.venv\Scripts\python.exe -m pytest services\sql-api\tests -q
.\.venv\Scripts\python.exe scripts\ui_smoke.py             # 截图到 docs/shots/
```

**可选**：把 `.env.example` 复制成 `.env`，填 `DEEPSEEK_API_KEY` 后，提示与评语由模型生成；不填也能跑（走规则模板）。

Dify 侧（后期）：导入 `dify/workflows/sqlbox-chatflow.yml`，配置模型与 API Key。

---

## 文档

- [项目交接（新对话先读）](docs/SQLBOX_项目交接.md)
- [产品定义](docs/01_产品定义.md)
- [Dify 工作流](docs/02_Dify工作流.md)
- [数据与 API](docs/03_数据与API.md)
- [14 天开发计划](docs/04_14天开发计划.md)
- [MVP 实施方案](docs/05_MVP实施方案.md)
- [安全与威胁模型](docs/06_安全与威胁模型.md)
- [Agent 构建指南](docs/09_Agent构建指南.md)
- [界面与交互设计](docs/11_界面与交互设计.md)
- [新对话启动词](新对话启动词.md)

---

## 名字说明

`SQLBox` 作为展示名可用，但并非唯一：

- GitHub 已有 `kristapsdz/sqlbox`（C 库）；
- Kannel 有 SQLBox 模块；
- PyPI 有 `sqlbox` 包。

因此建议：

- 产品名：**SQLBox**
- GitHub 仓库：**sqlbox-ai** 或 **sqlbox-agent**
- 不要在命名上纠结，先做出可运行版本。

---

## License

MIT

