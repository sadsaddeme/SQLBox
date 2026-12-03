"""多数据集注册表。

每个数据集 = 一个独立 SQLite 文件 + 一套 schema/seed。
练习和课程都可以指定数据集，沙箱按数据集打开对应只读库。
"""
from __future__ import annotations

from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"

DATASETS: dict[str, dict] = {
    "shop": {
        "label": "电商订单",
        "db": "sqlbox.db",
        "schema": "schema.sql",
        "seed": "seed.sql",
        "tables": ["users", "orders", "products", "order_items"],
    },
    "school": {
        "label": "学生成绩",
        "db": "school.db",
        "schema": "schema_school.sql",
        "seed": "seed_school.sql",
        "tables": ["students", "courses", "scores"],
    },
    "hr": {
        "label": "部门薪资",
        "db": "hr.db",
        "schema": "schema_hr.sql",
        "seed": "seed_hr.sql",
        "tables": ["departments", "employees"],
    },
    "movie": {
        "label": "影视评论",
        "db": "movie.db",
        "schema": "schema_movie.sql",
        "seed": "seed_movie.sql",
        "tables": ["movies", "reviews"],
    },
    "hospital": {
        "label": "医院门诊",
        "db": "hospital.db",
        "schema": "schema_hospital.sql",
        "seed": "seed_hospital.sql",
        "tables": ["clinics", "doctors", "visits"],
    },
    "logistics": {
        "label": "物流运单",
        "db": "logistics.db",
        "schema": "schema_logistics.sql",
        "seed": "seed_logistics.sql",
        "tables": ["warehouses", "shipments"],
    },
    "library": {
        "label": "图书借阅",
        "db": "library.db",
        "schema": "schema_library.sql",
        "seed": "seed_library.sql",
        "tables": ["books", "loans"],
    },
    "bank": {
        "label": "银行交易",
        "db": "bank.db",
        "schema": "schema_bank.sql",
        "seed": "seed_bank.sql",
        "tables": ["accounts", "transactions"],
    },
    "flights": {
        "label": "航班机票",
        "db": "flights.db",
        "schema": "schema_flights.sql",
        "seed": "seed_flights.sql",
        "tables": ["flights", "tickets"],
    },
    "restaurant": {
        "label": "餐饮点单",
        "db": "restaurant.db",
        "schema": "schema_restaurant.sql",
        "seed": "seed_restaurant.sql",
        "tables": ["orders", "order_items"],
    },
    "music": {
        "label": "音乐播放",
        "db": "music.db",
        "schema": "schema_music.sql",
        "seed": "seed_music.sql",
        "tables": ["listeners", "songs", "plays"],
    },
    "app": {
        "label": "App 活跃",
        "db": "app.db",
        "schema": "schema_app.sql",
        "seed": "seed_app.sql",
        "tables": ["app_users", "events"],
    },
    "hotel": {
        "label": "酒店入住",
        "db": "hotel.db",
        "schema": "schema_hotel.sql",
        "seed": "seed_hotel.sql",
        "tables": ["stays"],
    },
    "ads": {
        "label": "广告投放",
        "db": "ads.db",
        "schema": "schema_ads.sql",
        "seed": "seed_ads.sql",
        "tables": ["contents", "daily_stats"],
    },
    "loan": {
        "label": "贷款逾期",
        "db": "loan.db",
        "schema": "schema_loan.sql",
        "seed": "seed_loan.sql",
        "tables": ["loans"],
    },
}

DEFAULT = "shop"


def label(dataset: str) -> str:
    return DATASETS.get(dataset, DATASETS[DEFAULT])["label"]


def db_path(dataset: str) -> Path:
    return DATA_DIR / DATASETS.get(dataset, DATASETS[DEFAULT])["db"]


def tables(dataset: str) -> list[str]:
    return DATASETS.get(dataset, DATASETS[DEFAULT])["tables"]
