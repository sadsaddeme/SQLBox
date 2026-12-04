"""查缺补漏生成题的持久化：按用户隔离 + 每日限额 + 举报隐藏。"""
from __future__ import annotations

import json
import time
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
PATH = DATA / "generated.json"
DAILY_LIMIT = 20
REPORT_THRESHOLD = 3


def save(exercise, owner: str = "") -> None:
    items = load_raw()
    items = [i for i in items if i["id"] != exercise.id]
    items.append({
        "id": exercise.id,
        "topic": exercise.topic,
        "difficulty": exercise.difficulty,
        "question": exercise.question,
        "reference_sql": exercise.reference_sql,
        "hints": exercise.hints,
        "order_matters": exercise.order_matters,
        "dataset": exercise.dataset,
        "owner": owner,
        "created_at": time.time(),
        "hidden": False,
        "reports": [],
    })
    PATH.write_text(json.dumps({"items": items[-300:]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_raw() -> list[dict]:
    if not PATH.exists():
        return []
    try:
        return json.loads(PATH.read_text(encoding="utf-8")).get("items", [])
    except Exception:  # noqa: BLE001
        return []


def _write(items: list[dict]) -> None:
    PATH.write_text(json.dumps({"items": items[-300:]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def owner_of(question_id: str) -> str:
    for item in load_raw():
        if item["id"] == question_id:
            return item.get("owner", "")
    return ""


def is_hidden(question_id: str) -> bool:
    for item in load_raw():
        if item["id"] == question_id:
            return bool(item.get("hidden"))
    return False


def count_today(owner: str) -> int:
    day = time.strftime("%Y-%m-%d")
    count = 0
    for item in load_raw():
        if item.get("owner") != owner:
            continue
        created = time.strftime("%Y-%m-%d", time.localtime(float(item.get("created_at") or 0)))
        if created == day:
            count += 1
    return count


def report(question_id: str, user_id: str, reason: str = "") -> dict:
    items = load_raw()
    for item in items:
        if item["id"] != question_id:
            continue
        reports = item.setdefault("reports", [])
        if not any(r.get("user_id") == user_id for r in reports):
            reports.append({"user_id": user_id, "reason": reason, "at": time.time()})
        item["hidden"] = len(reports) >= REPORT_THRESHOLD
        _write(items)
        return {"reports": len(reports), "hidden": item["hidden"]}
    return {"reports": 0, "hidden": False}


def load_into_registry() -> int:
    import sandbox
    from exercises import Exercise, register

    count = 0
    for item in load_raw():
        if item.get("hidden"):
            continue
        try:
            result = sandbox.run_sql(item["reference_sql"], item.get("dataset", "shop"))
        except Exception:  # noqa: BLE001
            continue
        if result["row_count"] == 0:
            continue
        register(
            Exercise(
                id=item["id"],
                topic=item.get("topic", "综合案例"),
                difficulty=int(item.get("difficulty", 4)),
                question=item["question"],
                reference_sql=item["reference_sql"],
                hints=item.get("hints") or ["先拆步骤。", "再写 SQL。", "最后检查排序。"],
                order_matters=bool(item.get("order_matters", True)),
                dataset=item.get("dataset", "shop"),
            ),
            result,
        )
        count += 1
    return count
