import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\AIp\ASQLBox")
sys.path.insert(0, str(ROOT / "services" / "sql-api"))

PATTERNS = {
    "openai_like_sk": re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    "app_or_dify": re.compile(r"(?:app|dify)-[A-Za-z0-9]{16,}"),
    "assigned_secret": re.compile(r"(?:API_KEY|SECRET|TOKEN|PASSWORD)\s*=\s*[A-Za-z0-9_\-]{12,}", re.I),
    "private_key": re.compile(r"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "phone_cn": re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
}


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True)


tracked = git("ls-files", "-z").stdout.decode("utf-8").split("\0")
print("tracked files:", len([f for f in tracked if f]))
bad_tracked = [
    f for f in tracked
    if f in {".env", "services/sql-api/state.db", "services/sql-api/data/generated.json",
             "services/sql-api/data/observability.db"}
    or f.endswith("/.env") or "参考题库" in f or f.endswith(".Rhistory")
    or f.endswith("secrets.toml")
]
print("sensitive tracked:", bad_tracked)

# 历史里出现过的敏感文件名
for path in [".env", "参考题库", "services/sql-api/data/generated.json",
             "services/sql-api/data/observability.db", "services/sql-api/state.db"]:
    out = git("log", "--all", "--oneline", "--", path).stdout.decode("utf-8", "replace").strip()
    print(f"history {path}: {len(out.splitlines())} commits")

# 扫描所有历史 blob 文本
objects = git("rev-list", "--objects", "--all").stdout.decode("utf-8", "replace").splitlines()
seen = {}
hits = []
for line in objects:
    parts = line.split(maxsplit=1)
    if len(parts) != 2:
        continue
    sha, path = parts
    if path in seen or path.startswith(".git"):
        continue
    seen[path] = sha
    if any(path.endswith(s) for s in (".png", ".jpg", ".jpeg", ".gif", ".db", ".zip", ".woff", ".woff2")):
        continue
    try:
        blob = git("cat-file", "-p", sha).stdout
    except Exception:
        continue
    if len(blob) > 2_000_000:
        continue
    text = blob.decode("utf-8", "ignore")
    for name, pat in PATTERNS.items():
        for m in pat.finditer(text):
            value = m.group(0)
            if name == "email" and value.lower().endswith(("@example.com", "@example.org", "@local")):
                continue
            if name == "assigned_secret" and value.rstrip().endswith("="):
                continue
            if name == "phone_cn":
                pass
            hits.append((name, path, value[:40]))

# 去重
uniq = sorted(set(hits))
print(f"history pattern hits: {len(uniq)}")
for name, path, value in uniq[:80]:
    print(f"  {name:16s} {path}: {value}")
