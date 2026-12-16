# -*- coding: utf-8 -*-
"""재캡처 — 11월 데이터 기준 내부데이터·마감·이력 + 알림 설정 탭."""
import asyncio, re
from pathlib import Path
from playwright.async_api import async_playwright

BASE = "https://dayribbon.duckdns.org"
ROOT = Path(r"E:/송성근(심화)/dayribbon/dayribbon")
OUT = ROOT / "docs" / "ppt_assets_v3"
seed_src = (ROOT / "backend" / "app" / "seed.py").read_text(encoding="utf-8")
m = re.search(r'pw\s*=\s*"([^"]+)"', seed_src)
PW = m.group(1) if m else ""

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        await page.goto(f"{BASE}/login", wait_until="networkidle", timeout=60000)
        await page.wait_for_timeout(2000)
        btn = page.locator("button", has_text="owner@dayribbon.demo")
        if await btn.count() > 0:
            await btn.first.click()
        else:
            await page.fill('input[type="email"], input[name="email"]', "owner@dayribbon.demo")
            await page.fill('input[type="password"]', PW)
            await page.click('button[type="submit"]')
        await page.wait_for_url("**/app/**", timeout=30000)
        await page.wait_for_timeout(4000)

        # 1) 내부 데이터 관리 — 기준 월을 2026-11로 변경
        await page.goto(f"{BASE}/app/data", wait_until="networkidle", timeout=45000)
        await page.wait_for_timeout(4000)
        month_input = page.locator('input[type="month"]')
        if await month_input.count() > 0:
            await month_input.first.fill("2026-11")
            await month_input.first.press("Enter")
            await page.wait_for_timeout(4500)
        await page.screenshot(path=str(OUT / "06_data.png"))
        print("06_data(11월) ok")

        # 2) 월별 마감 탭 (히트맵)
        tab = page.locator("button, [role=tab]", has_text="월별 마감")
        if await tab.count() > 0:
            await tab.first.click()
            await page.wait_for_timeout(3500)
            await page.screenshot(path=str(OUT / "06b_closing.png"))
            print("06b_closing ok")
        else:
            print("06b FAIL: tab not found")

        # 3) 이력 탭 (변경 이력)
        tab = page.locator("button, [role=tab]", has_text="이력")
        if await tab.count() > 0:
            await tab.first.click()
            await page.wait_for_timeout(3500)
            await page.screenshot(path=str(OUT / "06c_history.png"))
            print("06c_history ok")
        else:
            print("06c FAIL: tab not found")

        # 4) 기업 설정 → 알림 설정 탭
        await page.goto(f"{BASE}/app/settings", wait_until="networkidle", timeout=45000)
        await page.wait_for_timeout(3000)
        tab = page.locator("button, [role=tab]", has_text="알림 설정")
        if await tab.count() > 0:
            await tab.first.click()
            await page.wait_for_timeout(3000)
            await page.screenshot(path=str(OUT / "15_notif_settings.png"))
            print("15_notif_settings ok")
        else:
            print("15 FAIL: tab not found")
        await browser.close()

asyncio.run(main())
print("RECAPTURE_DONE")
