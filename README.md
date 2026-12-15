# SQLBox

**AI SQL 学习教练**：课程、练习、查缺补漏、学习规划、面试，共用一套只读 SQL 沙箱与确定性判题。

- 课程 **38 节**（MySQL 主讲，SQLite 可运行对照）
- 练习 **196 题**（15 套业务库，1–4 星）
- 面试 **61 题**（全困难，每场 3 题）
- Wiki/RAG **65 张知识卡**（带引用）
- 判题由沙箱 + 比较器完成，**模型不判对错**
- 编排在本地 FastAPI 内完成（**未使用 Dify**）

> **在线体验**：<https://sqlbox-aicoach.streamlit.app/>
>
> 部署、交接与风险说明见 [docs/25_部署步骤.md](docs/25_部署步骤.md)、[docs/26_交接文档.md](docs/26_交接文档.md)。

---

## 能做什么

| 模块 | 说明 |
|---|---|
| 课程 | 38 节，MySQL 为主讲方言；每节显示 MySQL 写法 + 本页可运行的 SQLite 版 |
| 练习 | 提交即判；3 级提示；错误分类（语法/列名/表名/聚合/超时…） |
| 查缺补漏 | 根据错题/收藏生成私有综合题（仅本人可见，每日限额）；用面试四维评分 |
| 面试 | 61 道困难题，抽 3 题、限时 30 分钟；独立保存；正确性/效率/表达/边界评分 + AI 复盘 |
| 学习规划 | 规划助手（基于错题/收藏给学习顺序与复盘建议） |
| 我的 | 收藏（可写理由）、错题集、掌握度 |
| Wiki/RAG | 概念/数据集/错误共 65 张卡；回答附 `[s10]` 引用；检索不到就明说 |
| Agent | 工具注册表 + 循环 + trace；参数中心（温度/步数/额度/缓存）；显式工作流定义 |

---

## 关键设计

1. **确定性判分**：`sandbox` 只读执行 + `comparator` 比对（列名容忍、顺序敏感/不敏感、数值容差、NULL 安全）。
2. **只读沙箱**：只允许单条 `SELECT`；超时、限行、体积限制；写操作被拦截。
3. **模型只做解释**：提示、诊断、面试评语、复盘可以调模型，模型不能改分。
4. **AI 题私有**：只出现在「查缺补漏」，按 `owner` 隔离；正式面试只用人工题库。
5. **MySQL 主讲、SQLite 执行**：方言差异单独成节；方言敏感的题在答案里给 MySQL 对照。
6. **安全与观测**：API Key、每 IP 限流、CORS 白名单、`request_id`、JSON 日志、请求/运行落库。

---

## 架构

```text
Streamlit (apps/web)
  │  HTTP + X-API-Key
  ▼
FastAPI (services/sql-api)
  ├─ security.py         API Key / 限流 / CORS
  ├─ observability.py    请求与 agent 运行落库
  ├─ coach / interview / weakness / plan   业务编排
  ├─ agent_core.py       工具循环 + trace + 工作流定义
  ├─ wiki_agent.py       FTS5 + IDF 检索（带引用）
  └─ sandbox.py          SQLite 只读沙箱
       └─ data/*.db      15 套业务库
```

---

## 快速开始（Windows）

```powershell
cd D:\AIp\ASQLBox
# 首次：安装依赖
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
# 启动 API(8000) + Web(8501)
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
```

打开 <http://127.0.0.1:8501>。页面：课程 / 练习 / 查缺补漏 / 学习规划 / 面试 / 我的。

模型是可选的：复制 `.env.example` 为 `.env`，填 `DEEPSEEK_API_KEY` 后提示与评语由模型生成；不填自动走规则。

**一键校验**

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check.ps1          # 密钥扫描 + 题库 + pytest + UI 冒烟
powershell -ExecutionPolicy Bypass -File scripts\check.ps1 -SkipUI  # 未启动服务时
.\.venv\Scripts\python.exe scripts\lint_wiki_cards.py               # 65 张卡巡检
.\.venv\Scripts\python.exe scripts\eval_wiki.py                     # 检索 hit@3
.\.venv\Scripts\python.exe scripts\check_upload.py                  # 上传前安全检查
```

---

## 目录

```text
apps/web/                Streamlit 前端（app.py / course_content.py / api_client.py）
services/sql-api/        FastAPI 后端（判题、Agent、面试、查缺补漏、安全、观测）
services/sql-api/data/   15 套 SQLite + 题库 JSON
wiki/                    cards.json + wiki.db（65 张卡 + FTS5 索引）
data/mysql_schema/       MySQL 建表参考（仅参考，不执行）
scripts/                 构建、校验、评估、冒烟
docs/                    设计、部署、交接文档
```

---

## 文档

- [交接文档](docs/26_交接文档.md) — **接手先读**
- [部署步骤](docs/25_部署步骤.md) / [逐行解释](docs/27_部署步骤逐行解释.md)
- [学习规划 Prompt 工程](docs/28_学习规划Prompt工程.md)（角色/任务/约束/规则/流程/兜底）
- [Agent 框架 v2](docs/16_Agent框架v2.md)（参数、工作流、trace）
- [MySQL 主讲说明](docs/24_MySQL主讲说明.md) / [迁移评估](docs/23_MySQL迁移评估.md)
- [Wiki 整改记录](docs/21_Wiki整改记录.md)
- [P0 安全与观测](docs/22_P0安全与观测.md)
- [自检报告](docs/17_自检报告.md)
- [概念落地方案](docs/18_概念落地方案.md)（RAG / Wiki / Tool / Loop / Harness / Hook / Workflow）

> `docs/` 里 01–14 是早期设计/计划文档，其中 Dify 相关方案最终**未采用**，仅保留设计过程；
> 当前实现以 README、`docs/16`、`docs/26` 为准。

---

## 环境变量

| 变量 | 说明 | 默认 |
|---|---|---|
| `DEEPSEEK_API_KEY` | 模型 key（可不填） | 空 |
| `LLM_BASE_URL` / `LLM_MODEL` | 模型接口 | deepseek |
| `SQLBOX_API_KEY` | API 鉴权（`X-API-Key`） | 空（关闭） |
| `SQLBOX_RATE_LIMIT` | 每 IP 每分钟次数 | 0（关闭） |
| `SQLBOX_CORS_ORIGINS` | 允许的前端域名 | localhost:8501 |
| `SQLBOX_TRUST_PROXY` | 反向代理下读 XFF | 0 |
| `SQL_API_URL` | 前端调后端地址 | 127.0.0.1:8000 |

`SQLBOX_API_KEY` 不能交给浏览器；前端通过 Streamlit Secrets 读取并在服务端转发。

---

## License

MIT
