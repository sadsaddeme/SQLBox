import collections
import json
import re
from pathlib import Path

d = json.loads(Path("services/sql-api/data/exercises.json").read_text(encoding="utf-8"))["exercises"]


def shape(sql: str) -> str:
    s = re.sub(r"'[^']*'", "?", sql.lower())
    s = re.sub(r"\d+", "?", s)
    return re.sub(r"\s+", " ", s).strip()


c = collections.Counter(shape(e["reference_sql"]) for e in d)
print("total", len(d), "unique", len(c), "dup items", sum(v - 1 for v in c.values() if v > 1))
for k, v in c.most_common(5):
    print(v, k[:90])
