"""追加 school / hr 两套数据集的练习题，并给旧题补 dataset 字段。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))
import sandbox  # noqa: E402

PATH = ROOT / "services" / "sql-api" / "data" / "exercises.json"


def shape(sql: str) -> str:
    s = re.sub(r"'[^']*'", "?", sql.lower())
    s = re.sub(r"\d+", "?", s)
    return re.sub(r"\s+", " ", s).strip()


SCHOOL = [
    ("SELECT / WHERE", 1, "查询所有学生的姓名和班级。",
     "SELECT name, class FROM students;",
     ["要哪两列就写哪两列。", "表名是 students。", "SELECT name, class FROM students;"]),
    ("SELECT / WHERE", 1, "查询年龄大于 19 的学生姓名和年龄。",
     "SELECT name, age FROM students WHERE age > 19;",
     ["过滤行用 WHERE。", "年龄列是 age。", "WHERE age > 19。"]),
    ("SELECT / WHERE", 2, "查询「数据库」这门课的成绩：学号和分数，按分数降序。",
     "SELECT student_id, score FROM scores WHERE course_id = 1 ORDER BY score DESC;",
     ["课程 id 是 1（数据库）。", "排序用 ORDER BY DESC。", "WHERE course_id = 1 ORDER BY score DESC。"]),
    ("SELECT / WHERE", 2, "查询所有不及格（低于 60 分）的成绩：学号、课程 id、分数。",
     "SELECT student_id, course_id, score FROM scores WHERE score < 60;",
     ["不及格就是 score < 60。", "三列都要选。", "WHERE score < 60。"]),
    ("GROUP BY / HAVING", 2, "统计每个班级的学生人数，按人数降序。",
     "SELECT class, COUNT(*) AS cnt FROM students GROUP BY class ORDER BY cnt DESC;",
     ["按班级分组。", "数人数用 COUNT(*)。", "GROUP BY class ORDER BY cnt DESC。"]),
    ("GROUP BY / HAVING", 3, "查询每门课程的平均分，按平均分降序（显示课程名）。",
     "SELECT c.name, ROUND(AVG(s.score), 1) AS avg_score FROM scores s JOIN courses c ON c.id = s.course_id GROUP BY c.id, c.name ORDER BY avg_score DESC;",
     ["成绩表里只有课程 id，要连 courses 取名字。", "平均分用 AVG(score)。", "GROUP BY c.id, c.name ORDER BY avg_score DESC。"]),
    ("GROUP BY / HAVING", 3, "查询平均分高于 80 的课程名称和平均分。",
     "SELECT c.name, ROUND(AVG(s.score), 1) AS avg_score FROM scores s JOIN courses c ON c.id = s.course_id GROUP BY c.id, c.name HAVING AVG(s.score) > 80;",
     ["过滤组用 HAVING。", "先连表再分组。", "HAVING AVG(s.score) > 80。"]),
    ("GROUP BY / HAVING", 2, "查询每个学生的总分，按总分降序（显示姓名）。",
     "SELECT st.name, SUM(s.score) AS total FROM scores s JOIN students st ON st.id = s.student_id GROUP BY st.id, st.name ORDER BY total DESC, st.id ASC;",
     ["按学生分组求和。", "要连 students 取姓名。", "GROUP BY st.id, st.name ORDER BY total DESC。"]),
    ("ORDER BY / LIMIT", 2, "查询分数最高的 5 条成绩：学号、课程 id、分数。",
     "SELECT student_id, course_id, score FROM scores ORDER BY score DESC, student_id ASC LIMIT 5;",
     ["按分数降序。", "取前 5 行用 LIMIT。", "ORDER BY score DESC LIMIT 5。"]),
    ("JOIN", 2, "查询「张伟」各科的成绩：课程名和分数。",
     "SELECT c.name, s.score FROM scores s JOIN students st ON st.id = s.student_id JOIN courses c ON c.id = s.course_id WHERE st.name = '张伟';",
     ["要连三张表：成绩、学生、课程。", "先按姓名筛学生。", "WHERE st.name = '张伟'。"]),
    ("JOIN", 3, "查询没有成绩记录的学生姓名。",
     "SELECT st.name FROM students st LEFT JOIN scores s ON s.student_id = st.id WHERE s.student_id IS NULL ORDER BY st.id;",
     ["用 LEFT JOIN 保留所有学生。", "没成绩的学生在右表是 NULL。", "WHERE s.student_id IS NULL。"]),
    ("GROUP BY / HAVING", 3, "查询每门课程的最高分和最低分（显示课程名）。",
     "SELECT c.name, MAX(s.score) AS max_score, MIN(s.score) AS min_score FROM scores s JOIN courses c ON c.id = s.course_id GROUP BY c.id, c.name;",
     ["最高分 MAX、最低分 MIN。", "要连课程表取名字。", "GROUP BY c.id, c.name。"]),
    ("子查询", 3, "查询每个学生高于自己平均分的成绩：学号、课程 id、分数。",
     "SELECT s.student_id, s.course_id, s.score FROM scores s WHERE s.score > (SELECT AVG(s2.score) FROM scores s2 WHERE s2.student_id = s.student_id) ORDER BY s.student_id, s.course_id;",
     ["每人一个平均分，子查询要关联外层。", "相关子查询。", "WHERE score > (SELECT AVG(...) WHERE student_id = s.student_id)。"]),
    ("子查询", 3, "查询学生人数最多的班级。",
     "SELECT class FROM students GROUP BY class HAVING COUNT(*) = (SELECT MAX(c) FROM (SELECT COUNT(*) AS c FROM students GROUP BY class));",
     ["先按班级数人。", "再和最大人数比。", "HAVING COUNT(*) = (SELECT MAX(c) FROM ...)。"]),
    ("函数与 CASE", 3, "按分数段统计成绩条数：优秀（≥90）、良好（80-89）、及格（60-79）、不及格（<60），按条数降序。",
     "SELECT CASE WHEN score >= 90 THEN '优秀' WHEN score >= 80 THEN '良好' WHEN score >= 60 THEN '及格' ELSE '不及格' END AS band, COUNT(*) AS cnt FROM scores GROUP BY band ORDER BY cnt DESC;",
     ["CASE WHEN 分档。", "条件从上往下，大的先写。", "GROUP BY band ORDER BY cnt DESC。"]),
]

HR = [
    ("SELECT / WHERE", 1, "查询所有员工的姓名和薪资。",
     "SELECT name, salary FROM employees;",
     ["两列：name、salary。", "表是 employees。", "SELECT name, salary FROM employees;"]),
    ("SELECT / WHERE", 1, "查询薪资高于 20000 的员工的姓名和薪资。",
     "SELECT name, salary FROM employees WHERE salary > 20000 ORDER BY salary DESC;",
     ["过滤用 WHERE。", "薪资列是 salary。", "WHERE salary > 20000。"]),
    ("SELECT / WHERE", 2, "查询 2023 年及以后入职的员工姓名和入职时间。",
     "SELECT name, hire_date FROM employees WHERE hire_date >= '2023-01-01';",
     ["日期按字符串比较。", "条件是 hire_date >= '2023-01-01'。", "WHERE hire_date >= '2023-01-01'。"]),
    ("GROUP BY / HAVING", 2, "统计每个部门的员工人数（显示部门名），按人数降序。",
     "SELECT d.name, COUNT(*) AS cnt FROM employees e JOIN departments d ON d.id = e.dept_id GROUP BY d.id, d.name ORDER BY cnt DESC;",
     ["按部门分组。", "要连 departments 取部门名。", "GROUP BY d.id, d.name ORDER BY cnt DESC。"]),
    ("GROUP BY / HAVING", 3, "查询每个部门的平均薪资（显示部门名），按平均薪资降序。",
     "SELECT d.name, ROUND(AVG(e.salary), 0) AS avg_salary FROM employees e JOIN departments d ON d.id = e.dept_id GROUP BY d.id, d.name ORDER BY avg_salary DESC;",
     ["平均薪资 AVG(salary)。", "连部门表取名字。", "GROUP BY d.id, d.name。"]),
    ("GROUP BY / HAVING", 3, "查询平均薪资高于 25000 的部门名称和平均薪资。",
     "SELECT d.name, ROUND(AVG(e.salary), 0) AS avg_salary FROM employees e JOIN departments d ON d.id = e.dept_id GROUP BY d.id, d.name HAVING AVG(e.salary) > 25000;",
     ["过滤组用 HAVING。", "HAVING 里直接写 AVG。", "HAVING AVG(e.salary) > 25000。"]),
    ("ORDER BY / LIMIT", 2, "查询薪资最高的 3 个员工的姓名和薪资。",
     "SELECT name, salary FROM employees ORDER BY salary DESC, id ASC LIMIT 3;",
     ["按薪资降序。", "并列时用 id 兜底。", "ORDER BY salary DESC LIMIT 3。"]),
    ("JOIN", 2, "查询每个员工的姓名、部门名称和城市。",
     "SELECT e.name, d.name AS dept, d.city FROM employees e JOIN departments d ON d.id = e.dept_id ORDER BY e.id;",
     ["员工表和部门表按 dept_id 连。", "连接条件 d.id = e.dept_id。", "JOIN departments d ON d.id = e.dept_id。"]),
    ("JOIN", 2, "查询「技术」部所有员工的姓名和薪资，按薪资降序。",
     "SELECT e.name, e.salary FROM employees e JOIN departments d ON d.id = e.dept_id WHERE d.name = '技术' ORDER BY e.salary DESC;",
     ["先连表再按部门名过滤。", "WHERE d.name = '技术'。", "ORDER BY e.salary DESC。"]),
    ("JOIN", 3, "查询没有员工的部门名称。",
     "SELECT d.name FROM departments d LEFT JOIN employees e ON e.dept_id = d.id WHERE e.id IS NULL ORDER BY d.id;",
     ["用 LEFT JOIN 保留所有部门。", "没员工的部门在右表是 NULL。", "WHERE e.id IS NULL。"]),
    ("GROUP BY / HAVING", 2, "查询每个部门的最高薪资（显示部门名），按最高薪资降序。",
     "SELECT d.name, MAX(e.salary) AS max_salary FROM employees e JOIN departments d ON d.id = e.dept_id GROUP BY d.id, d.name ORDER BY max_salary DESC;",
     ["最高薪资 MAX(salary)。", "按部门分组。", "GROUP BY d.id, d.name ORDER BY max_salary DESC。"]),
    ("子查询", 3, "查询薪资高于本部门平均薪资的员工姓名和薪资。",
     "SELECT e.name, e.salary FROM employees e WHERE e.salary > (SELECT AVG(e2.salary) FROM employees e2 WHERE e2.dept_id = e.dept_id) ORDER BY e.id;",
     ["每个部门一个平均值。", "子查询关联 e.dept_id。", "WHERE salary > (SELECT AVG(...) WHERE dept_id = e.dept_id)。"]),
    ("JOIN", 3, "查询每个城市的总薪资，按总薪资降序。",
     "SELECT d.city, SUM(e.salary) AS total FROM employees e JOIN departments d ON d.id = e.dept_id GROUP BY d.city ORDER BY total DESC;",
     ["城市在部门表。", "按城市分组求和。", "GROUP BY d.city ORDER BY total DESC。"]),
    ("子查询", 3, "查询员工人数最多的城市。",
     "SELECT d.city FROM employees e JOIN departments d ON d.id = e.dept_id GROUP BY d.city HAVING COUNT(*) = (SELECT MAX(c) FROM (SELECT COUNT(*) AS c FROM employees e2 JOIN departments d2 ON d2.id = e2.dept_id GROUP BY d2.city));",
     ["先按城市数人。", "再和最大人数比。", "HAVING COUNT(*) = (SELECT MAX(c) FROM ...)。"]),
    ("函数与 CASE", 3, "按薪资段统计人数：高（≥25000）、中（15000-24999）、低（<15000），按人数降序。",
     "SELECT CASE WHEN salary >= 25000 THEN '高' WHEN salary >= 15000 THEN '中' ELSE '低' END AS band, COUNT(*) AS cnt FROM employees GROUP BY band ORDER BY cnt DESC;",
     ["CASE WHEN 分档。", "阈值是 25000 和 15000。", "GROUP BY band ORDER BY cnt DESC。"]),
]


def main() -> None:
    payload = json.loads(PATH.read_text(encoding="utf-8"))
    items = payload["exercises"]
    for item in items:
        item.setdefault("dataset", "shop")

    seen = {(e.get("dataset", "shop"), shape(e["reference_sql"])) for e in items}
    counters: dict[str, int] = {}

    for dataset, prefix, pool in (("school", "sch", SCHOOL), ("hr", "hr", HR)):
        for topic, diff, question, sql, hints in pool:
            key = (dataset, shape(sql))
            if key in seen:
                continue
            try:
                r = sandbox.run_sql(sql, dataset)
                r2 = sandbox.run_sql(sql, dataset)
            except Exception as exc:  # noqa: BLE001
                print("FAIL", dataset, question[:20], exc)
                continue
            if r["row_count"] == 0 or r["rows"] != r2["rows"]:
                print("EMPTY/UNSTABLE", dataset, question[:24])
                continue
            counters[prefix] = counters.get(prefix, 0) + 1
            items.append({
                "id": f"{prefix}_{counters[prefix]:02d}",
                "dataset": dataset,
                "topic": topic,
                "difficulty": diff,
                "order_matters": "order by" in sql.lower(),
                "question": question,
                "reference_sql": sql,
                "hints": hints,
            })
            seen.add(key)

    order = ["shop", "school", "hr"]
    topic_order = ["SELECT / WHERE", "ORDER BY / LIMIT", "GROUP BY / HAVING", "JOIN", "子查询", "函数与 CASE", "窗口函数", "CTE 与集合", "综合案例"]
    items.sort(key=lambda e: (order.index(e.get("dataset", "shop")), topic_order.index(e["topic"]) if e["topic"] in topic_order else 99, e["difficulty"], e["id"]))
    payload["exercises"] = items
    PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    from collections import Counter
    print("total", len(items), dict(Counter(e.get("dataset", "shop") for e in items)))


if __name__ == "__main__":
    main()
