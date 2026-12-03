"""检查 .env 与 DeepSeek 连通性。用法：.venv\\Scripts\\python.exe scripts\\check_env.py"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))

import config  # noqa: F401  加载 .env
import llm

print("=" * 50)
print("配置文件 .env：", "存在" if (ROOT / ".env").exists() else "不存在（请复制 .env.example）")
print("模型：", llm.MODEL)
print("接口：", llm.BASE_URL)

if not llm.enabled():
    print("DEEPSEEK_API_KEY：未设置")
    print("\n下一步：在 D:\\AIp\\ASQLBox\\.env 里填入 key，然后重跑本脚本。")
    raise SystemExit(2)

masked = llm.API_KEY[:6] + "..." + llm.API_KEY[-4:] if len(llm.API_KEY) > 12 else "***"
print("DEEPSEEK_API_KEY：已设置", masked)

started = time.monotonic()
reply = llm.complete("你是连通性测试助手。", "只回复两个字：正常", temperature=0.0, max_tokens=10)
elapsed = int((time.monotonic() - started) * 1000)

if reply:
    print(f"调用成功（{elapsed} ms）：{reply}")
    print("\n结论：LLM 已接通，可以去做 P1 的六个接入点验证。")
else:
    print(f"调用失败（{elapsed} ms）")
    print("常见原因：key 错误(401)、余额不足(402)、网络超时。规则降级仍可用，不影响判题。")
    raise SystemExit(1)
