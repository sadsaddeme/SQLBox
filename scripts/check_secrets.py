"""扫描仓库里被 git 跟踪的文件，发现疑似 API Key 就报错。

只扫描 git 跟踪的文件，所以 .env（已被忽略）不会被误报；
但如果有人把 key 写进代码、文档、yml，就会在这里被拦下。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"app-[A-Za-z0-9]{20,}"),
    re.compile(r"dify-[A-Za-z0-9]{20,}"),
    re.compile(r"(DEEPSEEK|OPENAI|DIFY)_API_KEY\s*=\s*[A-Za-z0-9_\-]{16,}"),
]

SKIP_SUFFIX = {".db", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".woff", ".woff2", ".ttf"}


def tracked_files() -> list[Path]:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(ROOT), "ls-files"], text=True, encoding="utf-8"
        )
        return [ROOT / line.strip() for line in out.splitlines() if line.strip()]
    except Exception:  # noqa: BLE001
        return [
            p
            for p in ROOT.rglob("*")
            if p.is_file() and ".venv" not in p.parts and ".git" not in p.parts and p.suffix not in SKIP_SUFFIX
        ]


def main() -> int:
    hits: list[str] = []
    for path in tracked_files():
        if path.suffix.lower() in SKIP_SUFFIX or not path.exists():
            continue
        if path.name == ".env" or path.name.endswith(".example"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:  # noqa: BLE001
            continue
        for pattern in PATTERNS:
            for match in pattern.finditer(text):
                hits.append(f"{path.relative_to(ROOT)}: {match.group(0)[:12]}...")

    if hits:
        print("发现疑似密钥，已阻止：")
        for hit in hits:
            print("  -", hit)
        print("\n处理：删除该内容，去平台吊销这个 key，再重新生成。")
        return 1

    print("未发现明文密钥（已扫描 git 跟踪文件）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
