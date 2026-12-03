"""学习规划 / 复盘：不绑定具体题目，基于错题与收藏给出计划。"""
from __future__ import annotations

import json

import exercises
import llm
import user_state


def _stats(user_id: str) -> dict:
    wrong = user_state.list_wrong(user_id)
    favs = user_state.list_favorites(user_id)
    topic_count: dict[str, int] = {}
    dataset_count: dict[str, int] = {}
    for item in wrong:
        try:
            ex = exercises.get(item["exercise_id"])
        except KeyError:
            continue
        topic_count[ex.topic] = topic_count.get(ex.topic, 0) + 1
        dataset_count[ex.dataset] = dataset_count.get(ex.dataset, 0) + 1
    return {
        "wrong": len(wrong),
        "favorites": len(favs),
        "topics": sorted(topic_count.items(), key=lambda kv: -kv[1]),
        "datasets": sorted(dataset_count.items(), key=lambda kv: -kv[1]),
    }


def reply(user_id: str, message: str) -> str:
    stats = _stats(user_id)
    if stats["wrong"] == 0 and stats["favorites"] == 0:
        return (
            "你还没有错题或收藏。建议先去「练习」做 5 道题（从 SELECT/WHERE 开始），"
            "做错的题会自动进错题集，我再按你的薄弱点排计划。"
        )

    if llm.enabled():
        system = (
            "你是 SQLBox 的学习规划师。根据用户的错题/收藏统计，给出具体、可执行的学习计划。"
            "要求：结合薄弱考点，安排顺序，给出题量建议，不超过 200 字，不要编造数据。"
        )
        user = f"用户统计：{json.dumps(stats, ensure_ascii=False)}\n用户问题：{message}"
        text = llm.complete(system, user, temperature=0.5, max_tokens=500)
        if text:
            return text

    topics = "、".join(f"{t}（{n} 次）" for t, n in stats["topics"][:3]) or "暂无明显薄弱点"
    datasets = "、".join(d for d, _ in stats["datasets"][:3]) or "电商"
    plan = (
        f"你有 {stats['wrong']} 道错题、{stats['favorites']} 个收藏。\n\n"
        f"薄弱考点：{topics}。\n"
        f"建议顺序：\n"
        f"1. 先回看对应课程章节（比如窗口函数/子查询）；\n"
        f"2. 在「查缺补漏」生成 1 道综合题，限时 10 分钟；\n"
        f"3. 去「练习」把 {datasets} 库的同考点题各做 2 道；\n"
        f"4. 最后去「面试」抽 3 道困难题检验。"
    )
    if any(k in message for k in ("计划", "怎么学", "安排", "下一步")):
        return plan
    if any(k in message for k in ("复习", "复盘", "总结")):
        return plan + "\n\n复盘时重点看：错的是语法、字段、过滤、连接还是聚合。"
    return plan + "\n\n你也可以直接问：某个考点怎么练、先学哪一章。"
