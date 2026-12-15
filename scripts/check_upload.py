"""上传前安全自检：当前跟踪文件 + Git 历史里有没有密钥、隐私、第三方内容。

用法：python scripts/check_upload.py
退出码：0 = 通过；1 = 发现需要处理的问题。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PATTERNS = {
    "key": re.compile(r"(?<![\w-])(?:sk|app|dify)-[A-Za-z0-9_\-]{16,}"),
    "assigned_secret": re.compile(r"(?:API_KEY|SECRET|TOKEN|PASSWORD)[ \t]*=[ \t]*[A-Za-z0-9_\-]{12,}", re.I),
    "private_key": re.compile(r"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "phone_cn": re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
}
ALLOW_EMAIL = ("@example.com", "@example.org", "@local", "@users.noreply.github.com")
SENSITIVE_PATHS = ("services/sql-api/data/generated.json", "services/sql-api/data/observability.db",
                   "services/sql-api/state.db", "参考题库", ".Rhistory", "nowcoder_")


def git(*args) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True).stdout


def main() -> int:
    problems: list[str] = []
    tracked = [f for f in git("ls-files", "-z").decode("utf-8", "replace").split("\0") if f]
    for path in tracked:
        name = Path(path).name
        if name == ".env" or any(token in path for token in SENSITIVE_PATHS):
            problems.append(f"tracked sensitive path: {path}")

    for path in [".env", "services/sql-api/data/generated.json", "services/sql-api/data/observability.db",
                 "services/sql-api/state.db", "参考题库", "docs/shots/nowcoder_list.png"]:
        commits = git("log", "--all", "--oneline", "--", path).decode("utf-8", "replace").strip()
        if commits:
            problems.append(f"history still contains {path} ({len(commits.splitlines())} commits)")

    objects = git("rev-list", "--objects", "--all").decode("utf-8", "replace").splitlines()
    seen: set[str] = set()
    hits: set[tuple[str, str, str]] = set()
    for line in objects:
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            continue
        sha, path = parts
        if path in seen:
            continue
        seen.add(path)
        if path.endswith((".png", ".jpg", ".jpeg", ".gif", ".db", ".zip", ".woff", ".woff2")):
            continue
        blob = git("cat-file", "-p", sha)
        if len(blob) > 2_000_000:
            continue
        text = blob.decode("utf-8", "ignore")
        for name, pat in PATTERNS.items():
            for match in pat.finditer(text):
                value = match.group(0)
                if name == "email" and value.lower().endswith(ALLOW_EMAIL):
                    continue
                hits.add((name, path, value[:24]))
    for name, path, value in sorted(hits):
        problems.append(f"{name} in history {path}: {value}")

    # 工作区里真实 key 是否被忽略
    env = ROOT / ".env"
    in_git = bool(git("ls-files", ".env").decode().strip())
    if env.exists() and in_git:
        problems.append(".env is tracked")

    print(f"tracked files: {len(tracked)}")
    print(f"history blobs scanned: {len(seen)}")
    if problems:
        print("PROBLEMS:")
        for item in problems:
            print(" -", item)
        return 1
    print("OK: no secrets / third-party screenshots / runtime data in current tree or history")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
