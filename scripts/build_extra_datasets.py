"""生成 school / hr 两套数据集（schema + seed + db）。"""
from __future__ import annotations

import sqlite3
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "services" / "sql-api" / "data"

SCHOOL_SCHEMA = """
DROP TABLE IF EXISTS scores;
DROP TABLE IF EXISTS courses;
DROP TABLE IF EXISTS students;

CREATE TABLE students (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  class TEXT NOT NULL,
  gender TEXT NOT NULL,
  age INTEGER NOT NULL
);

CREATE TABLE courses (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  teacher TEXT NOT NULL,
  credit INTEGER NOT NULL
);

CREATE TABLE scores (
  student_id INTEGER NOT NULL REFERENCES students(id),
  course_id INTEGER NOT NULL REFERENCES courses(id),
  score INTEGER NOT NULL,
  exam_date TEXT NOT NULL,
  PRIMARY KEY (student_id, course_id)
);

CREATE INDEX idx_scores_course ON scores(course_id);
"""

STUDENTS = [
    (1, "张伟", "1班", "男", 18), (2, "王芳", "1班", "女", 18), (3, "李娜", "1班", "女", 19),
    (4, "刘洋", "2班", "男", 19), (5, "陈晨", "2班", "女", 18), (6, "杨帆", "2班", "男", 20),
    (7, "赵敏", "3班", "女", 19), (8, "周涛", "3班", "男", 20), (9, "吴静", "3班", "女", 18),
    (10, "徐磊", "1班", "男", 19), (11, "孙悦", "2班", "女", 19), (12, "马超", "3班", "男", 20),
]
COURSES = [
    (1, "数据库", "张老师", 3), (2, "操作系统", "李老师", 4), (3, "数据结构", "王老师", 4),
    (4, "计算机网络", "赵老师", 3), (5, "高等数学", "陈老师", 5),
]
HR_SCHEMA = """
DROP TABLE IF EXISTS employees;
DROP TABLE IF EXISTS departments;

CREATE TABLE departments (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  city TEXT NOT NULL,
  budget INTEGER NOT NULL
);

CREATE TABLE employees (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  dept_id INTEGER NOT NULL REFERENCES departments(id),
  salary INTEGER NOT NULL,
  hire_date TEXT NOT NULL
);

CREATE INDEX idx_emp_dept ON employees(dept_id);
"""

DEPARTMENTS = [
    (1, "技术", "北京", 5000000), (2, "产品", "上海", 2000000),
    (3, "运营", "北京", 1500000), (4, "销售", "深圳", 3000000),
    (5, "人事", "上海", 800000),
]
EMPLOYEES = [
    (1, "李强", 1, 42000, "2019-03-11"), (2, "王敏", 1, 35000, "2020-07-01"),
    (3, "张磊", 1, 28000, "2021-09-15"), (4, "刘芳", 2, 26000, "2020-02-20"),
    (5, "陈静", 2, 22000, "2022-05-09"), (6, "杨光", 3, 18000, "2021-11-01"),
    (7, "赵雪", 3, 15000, "2023-01-10"), (8, "周鹏", 4, 30000, "2019-08-23"),
    (9, "吴婷", 4, 24000, "2022-03-14"), (10, "徐亮", 4, 19000, "2023-06-01"),
    (11, "孙丽", 1, 31000, "2022-12-05"), (12, "马超", 2, 21000, "2024-02-18"),
]


def build_school() -> None:
    db = DATA / "school.db"
    if db.exists():
        db.unlink()
    conn = sqlite3.connect(db)
    try:
        conn.executescript(SCHOOL_SCHEMA)
        conn.executemany("INSERT INTO students VALUES (?,?,?,?,?)", STUDENTS)
        conn.executemany("INSERT INTO courses VALUES (?,?,?,?)", COURSES)
        rows = []
        for sid, *_ in STUDENTS:
            if sid == 12:  # 留一个没有成绩的学生，给 LEFT JOIN / NOT EXISTS 题用
                continue
            for cid, *_ in COURSES:
                if (sid + cid) % 2 == 0 and (sid * 7 + cid * 13) % 5 != 0:
                    score = 55 + ((sid * 7 + cid * 13) % 45)
                    rows.append((sid, cid, score, f"2024-06-{(cid * 3 + 1):02d}"))
        conn.executemany("INSERT INTO scores VALUES (?,?,?,?)", rows)
        conn.commit()
        print("school:", conn.execute("SELECT COUNT(*) FROM scores").fetchone()[0], "scores")
    finally:
        conn.close()


def build_hr() -> None:
    db = DATA / "hr.db"
    if db.exists():
        db.unlink()
    conn = sqlite3.connect(db)
    try:
        conn.executescript(HR_SCHEMA)
        conn.executemany("INSERT INTO departments VALUES (?,?,?,?)", DEPARTMENTS)
        conn.executemany("INSERT INTO employees VALUES (?,?,?,?,?)", EMPLOYEES)
        conn.commit()
        print("hr:", conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0], "employees")
    finally:
        conn.close()


if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    build_school()
    build_hr()
