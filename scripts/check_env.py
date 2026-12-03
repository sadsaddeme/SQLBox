"""检查 .env 与 DeepSeek 连通性。用法：.venv\\Scripts\\python.exe scripts\\check_env.py"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))

ENV = ROOT / ".env"

print("=" * 54)
print("项目目录：", ROOT)

if (ROOT / ".env.txt").exists() and not ENV.exists():
    print("发现 .env.txt —— 记事本把后缀改掉了。请重命名为 .env（去掉 .txt）。")
    raise SystemExit(2)

if not ENV.exists():
    print("没有找到 .env")
    print("处理：把 .env.example 复制成 .env，填入 DEEPSEEK_API_KEY。")
    raise SystemExit(2)

raw = ENV.read_text(encoding="utf-8", errors="ignore")
match = re.search(r"^[ \t]*DEEPSEEK_API_KEY[ \t]*=[ \t]*([^\r\n]*)", raw, re.MULTILINE)
value = (match.group(1).strip() if match else "")

print("文件：存在")
if not match:
    print("没有找到 DEEPSEEK_API_KEY 这一行（名字要一模一样）。")
    raise SystemExit(2)
if not value:
    print("DEEPSEEK_API_KEY：找到了，但等号后面是空的。")
    print("处理：把 key 粘贴到等号后面，保存后重跑本脚本。")
    raise SystemExit(2)

if value[0] in "\"'":
    print("key 被引号包住了，去掉引号。")
    raise SystemExit(2)
if " " in value or "\t" in value:
    print("key 里混入了空格或制表符，重新粘贴。")
    raise SystemExit(2)
if not value.startswith("sk-"):
    print("key 不是 sk- 开头，可能复制错了。")
    raise SystemExit(2)

masked = value[:6] + "..." + value[-4:] if len(value) > 12 else "***"
print("DEEPSEEK_API_KEY：已填写", masked)

import config  # noqa: F401  加载 .env
import llm

print("模型：", llm.MODEL, "| 接口：", llm.BASE_URL)
if not llm.enabled():
    print("模块没有读到 key：确认 .env 在项目根目录、变量名没拼错，然后重启 API。")
    raise SystemExit(2)

started = time.monotonic()
reply = llm.complete("你是连通性测试助手。", "只回复两个字：正常", temperature=0.0, max_tokens=10)
elapsed = int((time.monotonic() - started) * 1000)

if reply:
    print(f"调用成功（{elapsed} ms）：{reply}")
    print("\n结论：LLM 已接通。记得重启 API（stop.bat → start.bat），再刷新页面。")
else:
    print(f"调用失败（{elapsed} ms）")
    print("常见原因：key 错误(401)、余额不足(402)、网络超时。")
    print("规则降级仍然可用，不影响判题。")
    raise SystemExit(1)
