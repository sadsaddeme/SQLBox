"""查缺补漏：把错题集 + 收藏集的考点综合起来，用已有数据集现场造一道综合题。"""
from __future__ import annotations

import random
import uuid

import exercises
import sandbox
from exercises import Exercise

PROFILES = {
    "shop": dict(src="orders o JOIN users u ON u.id = o.user_id", cat="u.city", name="u.name", metric="o.amount", unit="订单"),
    "school": dict(src="scores s JOIN students st ON st.id = s.student_id", cat="st.class", name="st.name", metric="s.score", unit="成绩"),
    "hr": dict(src="employees e JOIN departments d ON d.id = e.dept_id", cat="d.name", name="e.name", metric="e.salary", unit="员工"),
    "bank": dict(src="transactions t JOIN accounts a ON a.id = t.account_id", cat="a.city", name="a.customer", metric="t.amount", unit="交易"),
    "music": dict(src="plays p JOIN songs s ON s.id = p.song_id", cat="s.singer", name="s.name", metric="1", unit="播放"),
    "restaurant": dict(src="order_items oi JOIN orders o ON o.id = oi.order_id", cat="oi.category", name="o.waiter", metric="(oi.price * oi.qty)", unit="菜品"),
}

_TOPICS = {
    "JOIN": "多表连接",
    "GROUP BY / HAVING": "分组聚合",
    "窗口函数": "窗口函数",
    "子查询": "子查询",
    "综合案例": "综合指标",
}


def _build(dataset: str, p: dict) -> tuple[str, str, str]:
    """返回 (题干, SQL, 考点说明)。"""
    src, cat, name, metric, unit = p["src"], p["cat"], p["name"], p["metric"], p["unit"]
    avg = sandbox.run_sql(f"SELECT AVG(total) FROM (SELECT {cat} AS c, SUM({metric}) AS total FROM {src} GROUP BY {cat})", dataset)["rows"][0][0] or 0
    threshold = round(avg * 0.9)

    kind = random.choice(["top2", "rank"])

    if kind == "top2":
        sql = (
            f"WITH t AS (SELECT {cat} AS cat, {name} AS name, SUM({metric}) AS total FROM {src} GROUP BY {cat}, {name}), "
            f"r AS (SELECT cat, name, total, ROW_NUMBER() OVER (PARTITION BY cat ORDER BY total DESC, name ASC) AS rn FROM t) "
            f"SELECT cat, name, total FROM r WHERE rn <= 2 AND total > {threshold} ORDER BY cat, rn;"
        )
        q = (
            f"【综合题】以{unit}为口径：先按维度汇总，再取每个维度下{unit}金额最高的前 2 名，"
            f"并只保留总额超过 {threshold} 的组，输出维度、名称、总额。"
        )
        topics = "分组聚合 + 窗口函数"
    elif kind == "above_avg":
        sql = (
            f"SELECT {name} AS name, {metric} AS metric FROM {src} "
            f"WHERE {metric} > (SELECT AVG({metric}) FROM {src} WHERE {cat} = {cat}) "
            f"ORDER BY metric DESC LIMIT 10;"
        )
        q = (
            f"【综合题】找出{unit}金额高于其所属维度平均值的记录，输出名称和金额，按金额降序取前 10 条。"
        )
        topics = "子查询 + 过滤"
    else:
        sql = (
            f"WITH t AS (SELECT {cat} AS cat, SUM({metric}) AS total FROM {src} GROUP BY {cat}) "
            f"SELECT cat, total, RANK() OVER (ORDER BY total DESC) AS rnk FROM t ORDER BY rnk, cat;"
        )
        q = (
            f"【综合题】按维度汇总{unit}金额，并给出每个维度的排名（并列同名次），输出维度、总额、名次。"
        )
        topics = "分组聚合 + 窗口排名"

    return q, sql, topics


def generate(user_id: str) -> dict | None:
    import user_state

    wrong = user_state.list_wrong(user_id)
    favs = user_state.list_favorites(user_id)

    targets = []
    for item in wrong:
        try:
            targets.append(exercises.get(item["exercise_id"]))
        except KeyError:
            pass
    for eid in favs:
        try:
            targets.append(exercises.get(eid))
        except KeyError:
            pass

    if targets:
        datasets = [t.dataset for t in targets if t.dataset in PROFILES]
        dataset = max(set(datasets), key=datasets.count) if datasets else "shop"
        weak_topics = sorted({t.topic for t in targets})
        reason = f"根据你的错题/收藏（{', '.join(t.id for t in targets[:3])}）综合：{', '.join(weak_topics[:3])}"
    else:
        dataset = "shop"
        reason = "还没有错题/收藏，先用电商库出一道综合题"

    profile = PROFILES.get(dataset, PROFILES["shop"])
    for _ in range(4):
        question, sql, topics = _build(dataset, profile)
        try:
            result = sandbox.run_sql(sql, dataset)
            result2 = sandbox.run_sql(sql, dataset)
        except Exception:  # noqa: BLE001
            continue
        if result["row_count"] == 0 or result["rows"] != result2["rows"]:
            continue
        ex = Exercise(
            id="weak_" + uuid.uuid4().hex[:8],
            topic="综合案例",
            difficulty=4,
            question=question,
            reference_sql=sql,
            hints=[
                "先想清楚：这题要几个步骤？",
                "第一步先按维度/分组做聚合，第二步再排序或比较。",
                "注意窗口函数的分区和排序字段。",
            ],
            order_matters=True,
            dataset=dataset,
        )
        exercises.register(ex, result)
        import generated_store

        generated_store.save(ex, owner=user_id)
        return {
            "id": ex.id,
            "question": question,
            "topic": topics,
            "difficulty": 4,
            "dataset": dataset,
            "schema": sandbox.schema_summary(dataset),
            "reason": reason,
        }
    return None
