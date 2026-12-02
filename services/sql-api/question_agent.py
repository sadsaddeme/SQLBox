"""出题 agent：模板 + 数据事实生成 SQL 题，校验通过才入库。

规则：
1. 生成题目后立刻执行 reference_sql；
2. 结果必须非空、且连续两次一致；
3. 校验失败就换模板重试；LLM 版本失败则回退模板。

没有 LLM key 时用模板版（仍然是“按当前数据生成”，不是固定题）。
"""
from __future__ import annotations

import json
import random
import uuid

import llm
import sandbox

_generated: dict[str, dict] = {}
MAX_KEEP = 60


def _run(sql: str) -> dict | None:
    try:
        first = sandbox.run_sql(sql)
        second = sandbox.run_sql(sql)
    except Exception:  # noqa: BLE001
        return None
    if first["row_count"] == 0 or first["rows"] != second["rows"]:
        return None
    return first


def _avg_amount() -> int:
    result = sandbox.run_sql("SELECT CAST(AVG(amount) AS INTEGER) FROM orders")
    return int(result["rows"][0][0])


def _avg_price() -> int:
    result = sandbox.run_sql("SELECT CAST(AVG(price) AS INTEGER) FROM products")
    return int(result["rows"][0][0])


def _top_city() -> str:
    result = sandbox.run_sql(
        "SELECT city FROM users WHERE city IS NOT NULL GROUP BY city ORDER BY COUNT(*) DESC, city ASC LIMIT 1"
    )
    return str(result["rows"][0][0])


def _templates() -> list[dict]:
    amount = _avg_amount()
    price = _avg_price()
    city = _top_city()
    return [
        {
            "topic": "聚合",
            "difficulty": 2,
            "question": f"查询金额高于 {amount} 的订单 id 和金额，按金额降序、订单 id 升序。",
            "reference_sql": f"SELECT id, amount FROM orders WHERE amount > {amount} ORDER BY amount DESC, id ASC;",
        },
        {
            "topic": "聚合",
            "difficulty": 1,
            "question": f"查询价格高于 {price} 的商品名称和价格，按价格降序。",
            "reference_sql": f"SELECT name, price FROM products WHERE price > {price} ORDER BY price DESC, id ASC;",
        },
        {
            "topic": "JOIN",
            "difficulty": 2,
            "question": "查询订单数不少于 3 的用户姓名和订单数，按订单数降序。",
            "reference_sql": "SELECT u.name, COUNT(*) AS orders FROM users u JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name HAVING COUNT(*) >= 3 ORDER BY orders DESC, u.id ASC;",
        },
        {
            "topic": "WHERE",
            "difficulty": 1,
            "question": f"查询城市为「{city}」的用户姓名和注册时间，按注册时间升序。",
            "reference_sql": f"SELECT name, created_at FROM users WHERE city = '{city}' ORDER BY created_at;",
        },
        {
            "topic": "JOIN",
            "difficulty": 2,
            "question": "统计每个商品类目的订单明细条数，按条数降序、类目升序。",
            "reference_sql": "SELECT p.category, COUNT(*) AS cnt FROM order_items oi JOIN products p ON p.id = oi.product_id GROUP BY p.category ORDER BY cnt DESC, p.category ASC;",
        },
    ]


def _from_llm() -> dict | None:
    if not llm.enabled():
        return None
    system = (
        "你是 SQL 出题器。只输出 JSON，不要解释。"
        '格式：{"question":"中文题干","reference_sql":"SQLite 查询","topic":"JOIN|聚合|子查询|WHERE","difficulty":1}'
    )
    user = (
        f"表结构：\n{sandbox.schema_summary()}\n"
        "要求：只写 SELECT；结果非空；题目具体、可判定；不要与“查询所有用户”“价格大于100”这类常见题重复。"
    )
    raw = llm.complete(system, user, temperature=0.4, max_tokens=300)
    if not raw:
        return None
    try:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        data = json.loads(raw[start:end])
        if not data.get("question") or not data.get("reference_sql"):
            return None
        data.setdefault("topic", "综合")
        data.setdefault("difficulty", 2)
        return data
    except Exception:  # noqa: BLE001
        return None


def _store(item: dict, result: dict, source: str) -> dict:
    qid = "gen_" + uuid.uuid4().hex[:8]
    _generated[qid] = {
        "id": qid,
        "question": item["question"],
        "topic": item.get("topic", "综合"),
        "difficulty": int(item.get("difficulty", 2)),
        "reference_sql": item["reference_sql"],
        "expected": result,
        "source": source,
    }
    if len(_generated) > MAX_KEEP:
        for key in list(_generated)[: len(_generated) - MAX_KEEP]:
            _generated.pop(key, None)
    return _generated[qid]


def generate() -> dict | None:
    """返回一道新题（不含答案）；生成失败返回 None。"""
    candidates: list[dict] = []
    llm_item = _from_llm()
    if llm_item:
        candidates.append(llm_item)
    candidates.extend(_templates())
    random.shuffle(candidates)

    for item in candidates[:8]:
        result = _run(item["reference_sql"])
        if result is None:
            continue
        record = _store(item, result, "llm" if item is llm_item else "template")
        return {"id": record["id"], "question": record["question"], "topic": record["topic"], "difficulty": record["difficulty"]}
    return None


def get(question_id: str) -> dict | None:
    return _generated.get(question_id)


def expected(question_id: str) -> dict | None:
    record = _generated.get(question_id)
    return record["expected"] if record else None
