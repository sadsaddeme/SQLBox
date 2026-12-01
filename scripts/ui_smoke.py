"""用 Playwright（复用本机 Chrome）跑一遍界面并截图。

运行：python scripts/ui_smoke.py
截图输出到 docs/shots/。
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "shots"
URL = "http://127.0.0.1:8501"
errors: list[str] = []

RIGHT_JOIN_03 = (
    "SELECT u.name FROM users u LEFT JOIN orders o ON o.user_id = u.id "
    "WHERE o.id IS NULL ORDER BY u.id"
)


def wait(page, ms: int = 2500) -> None:
    page.wait_for_timeout(ms)


def shot(page, name: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / name), full_page=False)
    print(f"  saved {name}")


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"console.error: {m.text}") if m.type == "error" else None)

        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("text=SQLBox", timeout=60000)
        wait(page, 3000)
        if page.locator("text=Traceback").count():
            errors.append("页面上出现 Traceback")
        shot(page, "01-course.png")

        # ---- 练习：切到 join_03，先交一个错答案 ----
        page.locator('label:has-text("练习")').first.click()
        wait(page, 2500)
        shot(page, "02-practice.png")

        page.goto(f"{URL}/?ex=join_03", wait_until="domcontentloaded")
        page.wait_for_selector("text=没有下过任何订单", timeout=60000)
        wait(page, 2500)

        page.locator("textarea").first.fill("SELECT 1")
        page.get_by_role("button", name="提交").first.click()
        wait(page, 3000)
        shot(page, "03-practice-wrong.png")

        page.get_by_role("button", name="要提示").first.click()
        wait(page, 2500)
        shot(page, "04-practice-hint.png")

        page.locator("textarea").first.fill(RIGHT_JOIN_03)
        page.get_by_role("button", name="提交").first.click()
        wait(page, 3000)
        shot(page, "05-practice-pass.png")

        # ---- 聊天 ----
        page.locator('label:has-text("聊天")').first.click()
        wait(page, 2500)
        box = page.locator("textarea").last
        box.fill("为什么这里要 LEFT JOIN？")
        box.press("Enter")
        wait(page, 3000)
        shot(page, "06-chat.png")

        # ---- 面试 ----
        page.locator('label:has-text("面试")').first.click()
        wait(page, 2500)
        page.get_by_role("button", name="开始面试").first.click()
        wait(page, 3000)
        shot(page, "07-interview.png")

        page.locator("textarea").last.fill(
            "SELECT u.name, SUM(o.amount) AS total FROM users u JOIN orders o ON o.user_id = u.id "
            "GROUP BY u.id, u.name HAVING SUM(o.amount) > 500 ORDER BY total DESC, u.id ASC"
        )
        page.get_by_role("button", name="提交并评分").first.click()
        wait(page, 3500)
        shot(page, "08-interview-report.png")

        browser.close()

    print("\nerrors:" if errors else "\nno console/page errors")
    for e in errors[:20]:
        print("  -", e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
