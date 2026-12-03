"""面试库重构：只保留困难题（≥3 星），并把部分四星练习搬进面试（从练习中移除，避免重复）。"""
from __future__ import annotations

import json
import random
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "services" / "sql-api" / "data"
EP = DATA / "exercises.json"
IP = DATA / "interview.json"

random.seed(11)

ex = json.loads(EP.read_text(encoding="utf-8"))
iv = json.loads(IP.read_text(encoding="utf-8"))

# 1) 面试只留困难题
hard = [q for q in iv["questions"] if q.get("difficulty", 3) >= 3]
print("interview before", len(iv["questions"]), "hard only", len(hard))

# 2) 从练习里挑 12 道四星题搬进面试
four = [e for e in ex["exercises"] if e.get("difficulty", 1) == 4]
random.shuffle(four)
moved = four[:12]
moved_ids = {e["id"] for e in moved}
ex["exercises"] = [e for e in ex["exercises"] if e["id"] not in moved_ids]

for i, e in enumerate(moved, start=1):
    hard.append({
        "id": f"iv_moved_{i:02d}",
        "dataset": e.get("dataset", "shop"),
        "difficulty": 4,
        "topic": e.get("topic", "综合案例"),
        "question": e["question"],
        "reference_sql": e["reference_sql"],
    })

hard.sort(key=lambda q: (q.get("dataset", "shop"), q["id"]))
iv["questions"] = hard
IP.write_text(json.dumps(iv, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
EP.write_text(json.dumps(ex, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

from collections import Counter
print("exercises", len(ex["exercises"]), "moved", len(moved))
print("interview", len(hard), dict(Counter(q["difficulty"] for q in hard)))
