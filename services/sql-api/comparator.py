"""结果比对：列数 + 逐行匹配；数值容差；列名宽容（按位置比）。

- order_matters=False：多重集比较（顺序无关）
- order_matters=True ：按顺序比较
"""
from __future__ import annotations

NUM_TOLERANCE = 0.005


def _canon(value):
    if value is None:
        return ("null", "")
    if isinstance(value, bool):
        return ("num", float(value))
    if isinstance(value, (int, float)):
        return ("num", float(value))
    if isinstance(value, bytes):
        return ("bytes", value.hex())
    return ("str", str(value).strip().casefold())


def _values_equal(a, b) -> bool:
    ka, va = a
    kb, vb = b
    if ka == "num" and kb == "num":
        return abs(va - vb) <= NUM_TOLERANCE
    if ka != kb:
        # 数字和字符串混用（如 1 与 "1"）也放行，减少误判
        try:
            return abs(float(va) - float(vb)) <= NUM_TOLERANCE
        except (TypeError, ValueError):
            return False
    return va == vb


def _row_equal(a, b) -> bool:
    if len(a) != len(b):
        return False
    return all(_values_equal(x, y) for x, y in zip(a, b))


def compare(ref_columns, ref_rows, act_columns, act_rows, order_matters: bool = False) -> dict:
    ref = [[_canon(v) for v in row] for row in ref_rows]
    act = [[_canon(v) for v in row] for row in act_rows]

    if len(ref_columns) != len(act_columns):
        return {
            "match": False,
            "reason": "column_count",
            "detail": f"列数不同：你返回 {len(act_columns)} 列，期望 {len(ref_columns)} 列。",
            "missing": len(ref),
            "extra": len(act),
        }

    if len(ref) != len(act):
        return {
            "match": False,
            "reason": "row_count",
            "detail": f"行数不同：你返回 {len(act)} 行，期望 {len(ref)} 行。",
            "missing": max(0, len(ref) - len(act)),
            "extra": max(0, len(act) - len(ref)),
        }

    if order_matters:
        ok = all(_row_equal(a, b) for a, b in zip(act, ref))
        return {
            "match": ok,
            "reason": "order" if not ok else "",
            "detail": "" if ok else "内容对了，但顺序不对：检查 ORDER BY 的字段和升降序。",
            "missing": 0 if ok else 1,
            "extra": 0,
        }

    unmatched = list(range(len(ref)))
    for row in act:
        for idx in unmatched:
            if _row_equal(row, ref[idx]):
                unmatched.remove(idx)
                break
    ok = not unmatched
    return {
        "match": ok,
        "reason": "value" if not ok else "",
        "detail": "" if ok else f"有 {len(unmatched)} 行对不上：检查筛选条件、连接方式和聚合结果。",
        "missing": len(unmatched),
        "extra": 0,
    }
