"""生成 150 道面试题：10 套数据集 × 15 题，每题都带自己的业务背景。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))
import sandbox  # noqa: E402

PATH = ROOT / "services" / "sql-api" / "data" / "interview.json"

PROFILES = {
    "shop": dict(fact="orders o", dim="users u", join="u.id = o.user_id", name="u.name", cat="u.city",
                 metric="o.amount", time="o.created_at", unit="订单", subject="用户", cat_noun="城市",
                 metric_label="订单金额", scene="电商团队复盘订单"),
    "school": dict(fact="scores s", dim="students st", join="st.id = s.student_id", name="st.name", cat="st.class",
                   metric="s.score", time="s.exam_date", unit="成绩", subject="学生", cat_noun="班级",
                   metric_label="分数", scene="教务处分析考试成绩"),
    "hr": dict(fact="employees e", dim="departments d", join="d.id = e.dept_id", name="e.name", cat="d.city",
               metric="e.salary", time="e.hire_date", unit="员工", subject="员工", cat_noun="城市",
               metric_label="薪资", scene="HR 盘点人力成本"),
    "movie": dict(fact="reviews r", dim="movies m", join="m.id = r.movie_id", name="m.title", cat="m.genre",
                  metric="r.score", time="r.created_at", unit="评论", subject="电影", cat_noun="类型",
                  metric_label="评分", scene="影视平台分析口碑"),
    "hospital": dict(fact="visits v", dim="doctors d", join="d.id = v.doctor_id", name="d.name", cat="d.title",
                     metric="v.fee", time="v.visit_date", unit="就诊", subject="医生", cat_noun="职称",
                     metric_label="挂号费", scene="医院统计门诊量"),
    "logistics": dict(fact="shipments s", dim="warehouses w", join="w.id = s.warehouse_id", name="s.order_no", cat="w.city",
                      metric="s.fee", time="s.shipped_at", unit="运单", subject="运单", cat_noun="城市",
                      metric_label="运费", scene="物流公司分析仓配"),
    "library": dict(fact="loans l", dim="books b", join="b.id = l.book_id", name="b.title", cat="b.category",
                    metric="b.price", time="l.borrow_date", unit="借阅", subject="书", cat_noun="分类",
                    metric_label="书价", scene="图书馆分析借阅"),
    "bank": dict(fact="transactions t", dim="accounts a", join="a.id = t.account_id", name="a.customer", cat="a.city",
                 metric="t.amount", time="t.created_at", unit="交易", subject="客户", cat_noun="城市",
                 metric_label="交易金额", scene="银行反洗钱与经营分析"),
    "flights": dict(fact="tickets k", dim="flights f", join="f.id = k.flight_id", name="f.route", cat="f.airline",
                    metric="k.price", time="k.booked_at", unit="机票", subject="航线", cat_noun="航空公司",
                    metric_label="票价", scene="航司分析售票"),
    "restaurant": dict(fact="order_items oi", dim="orders o", join="o.id = oi.order_id", name="o.waiter", cat="oi.category",
                       metric="(oi.price * oi.qty)", time="o.created_at", unit="菜品明细", subject="服务员", cat_noun="菜品分类",
                       metric_label="销售额", scene="餐厅分析点单"),
}


def q(dataset, difficulty, topic, text, sql):
    return {"dataset": dataset, "difficulty": difficulty, "topic": topic, "question": text, "reference_sql": sql}


def build_dataset(ds: str, p: dict) -> list[dict]:
    fact, dim, join = p["fact"], p["dim"], p["join"]
    name, cat, metric, time_ = p["name"], p["cat"], p["metric"], p["time"]
    unit, cat_noun, ml, scene = p["unit"], p["cat_noun"], p["metric_label"], p["scene"]

    src = f"{fact} JOIN {dim} ON {join}"
    avg = sandbox.run_sql(f"SELECT AVG({metric}) FROM {src}", ds)["rows"][0][0] or 0
    low, high = round(avg * 0.7), round(avg * 1.2)
    x = round(avg * 1.1)

    items = [
        q(ds, 1, "聚合", f"{scene}：统计{unit}总数。", f"SELECT COUNT(*) AS cnt FROM {fact};"),
        q(ds, 1, "聚合", f"{scene}：统计{ml}高于 {x} 的{unit}有多少条。",
          f"SELECT COUNT(*) AS cnt FROM {src} WHERE {metric} > {x};"),
        q(ds, 1, "排名", f"{scene}：查询{ml}最高的前 5 条{unit}（显示名称与{ml}）。",
          f"SELECT {name} AS name, {metric} AS metric FROM {fact} JOIN {dim} ON {join} ORDER BY metric DESC, name ASC LIMIT 5;"),
        q(ds, 2, "聚合", f"{scene}：统计每个{cat_noun}的{unit}数，按数量降序。",
          f"SELECT {cat} AS cat, COUNT(*) AS cnt FROM {fact} JOIN {dim} ON {join} GROUP BY {cat} ORDER BY cnt DESC;"),
        q(ds, 2, "聚合", f"{scene}：统计每个{cat_noun}的{ml}总和，按总额降序。",
          f"SELECT {cat} AS cat, SUM({metric}) AS total FROM {fact} JOIN {dim} ON {join} GROUP BY {cat} ORDER BY total DESC;"),
        q(ds, 2, "聚合", f"{scene}：统计每个{cat_noun}的平均{ml}（保留 1 位小数），按平均降序。",
          f"SELECT {cat} AS cat, ROUND(AVG({metric}), 1) AS avg_metric FROM {fact} JOIN {dim} ON {join} GROUP BY {cat} ORDER BY avg_metric DESC;"),
        q(ds, 2, "GROUP BY / HAVING", f"{scene}：查询{unit}数不少于 2 的{cat_noun}。",
          f"SELECT {cat} AS cat, COUNT(*) AS cnt FROM {fact} JOIN {dim} ON {join} GROUP BY {cat} HAVING COUNT(*) >= 2;"),
        q(ds, 2, "子查询", f"{scene}：统计{ml}高于整体平均值的{unit}数。",
          f"SELECT COUNT(*) AS cnt FROM {src} WHERE {metric} > (SELECT AVG({metric}) FROM {src});"),
        q(ds, 2, "聚合", f"{scene}：查询每个{cat_noun}的{ml}最大值和最小值。",
          f"SELECT {cat} AS cat, MAX({metric}) AS max_metric, MIN({metric}) AS min_metric FROM {fact} JOIN {dim} ON {join} GROUP BY {cat};"),
        q(ds, 2, "聚合", f"{scene}：一共有多少个不同的{cat_noun}？",
          f"SELECT COUNT(DISTINCT {cat}) AS cnt FROM {fact} JOIN {dim} ON {join};"),
        q(ds, 2, "日期函数", f"{scene}：按月统计{unit}数，按月份升序。",
          f"SELECT substr({time_}, 1, 7) AS ym, COUNT(*) AS cnt FROM {src} GROUP BY ym ORDER BY ym;"),
        q(ds, 3, "窗口函数", f"{scene}：把{unit}按{ml}分成 10 档，统计最高一档有多少条。",
          f"WITH r AS (SELECT {metric} AS m, NTILE(10) OVER (ORDER BY {metric} DESC) AS b FROM {src}) SELECT COUNT(*) AS cnt FROM r WHERE b = 1;"),
        q(ds, 3, "函数与 CASE", f"{scene}：按{ml}分档统计{unit}数（高 ≥{high}，中 {low}-{high - 1}，低 <{low}）。",
          f"SELECT CASE WHEN {metric} >= {high} THEN '高' WHEN {metric} >= {low} THEN '中' ELSE '低' END AS band, COUNT(*) AS cnt FROM {src} GROUP BY band ORDER BY cnt DESC;"),
        q(ds, 3, "综合案例", f"{scene}：统计各{cat_noun}的{ml}总和占全部的百分比（保留 2 位小数），按占比降序。",
          f"SELECT {cat} AS cat, ROUND(100.0 * SUM({metric}) / (SELECT SUM({metric}) FROM {src}), 2) AS pct FROM {src} GROUP BY {cat} ORDER BY pct DESC;"),
        q(ds, 3, "窗口函数", f"{scene}：查询每个{cat_noun}内{ml}最高的那个名称和金额。",
          f"WITH t AS (SELECT {cat} AS cat, {name} AS name, SUM({metric}) AS metric FROM {fact} JOIN {dim} ON {join} GROUP BY {cat}, {name}), r AS (SELECT cat, name, metric, ROW_NUMBER() OVER (PARTITION BY cat ORDER BY metric DESC, name ASC) AS rn FROM t) SELECT cat, name, metric FROM r WHERE rn = 1 ORDER BY cat;"),
    ]
    return items


def main() -> None:
    all_items = []
    for ds, profile in PROFILES.items():
        built = build_dataset(ds, profile)
        ok = 0
        for i, item in enumerate(built, start=1):
            try:
                r = sandbox.run_sql(item["reference_sql"], ds)
                r2 = sandbox.run_sql(item["reference_sql"], ds)
            except Exception as exc:  # noqa: BLE001
                print("FAIL", ds, i, exc)
                continue
            if r["row_count"] == 0 or r["rows"] != r2["rows"]:
                print("EMPTY", ds, i, item["question"][:20])
                continue
            item["id"] = f"iv_{ds}_{i:02d}"
            all_items.append(item)
            ok += 1
        print(ds, ok)

    PATH.write_text(json.dumps({"version": 2, "questions": all_items}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    from collections import Counter
    print("total", len(all_items), dict(Counter(q["difficulty"] for q in all_items)))


if __name__ == "__main__":
    main()
