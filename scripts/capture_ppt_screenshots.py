# -*- coding: utf-8 -*-
"""PPT용 운영 사이트 화면 캡처 — OWNER 데모 계정으로 주요 화면을 PNG로 저장."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

BASE = "https://dayribbon-web.onrender.com"
OUT = Path(r"E:/송성근(심화)/dayribbon/dayribbon/docs/ppt_assets")
OUT.mkdir(parents=True, exist_ok=True)

# 캡처 대상: (파일명, 경로, 준비 대기 ms)
PAGES = [
    ("01_login", "/login", 2500),
    ("02_dashboard", "/app/dashboard", 6000),
    ("03_analysis", "/app/analysis", 5000),
    ("04_simulation", "/app/simulation", 5000),
    ("05_reports", "/app/reports", 5000),
    ("06_internal", "/app/internal-data", 5000),
    ("07_news", "/app/news", 5000),
    ("08_settings", "/app/settings", 5000),
]

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        # 1) 로그인 화면 캡처
        await page.goto(f"{BASE}/login", wait_until="networkidle", timeout=60000)
        await page.wait_for_timeout(2500)
        await page.screenshot(path=str(OUT / "01_login.png"))
        print("01_login ok")
        # 2) 대표 원클릭 로그인
        btn = page.locator("button", has_text="owner@dayribbon.demo")
        await btn.click()
        await page.wait_for_url("**/app/**", timeout=30000)
        await page.wait_for_timeout(4000)
        # 3) 각 페이지 캡처
        for name, path, wait in PAGES[1:]:
            try:
                await page.goto(f"{BASE}{path}", wait_until="networkidle", timeout=45000)
                await page.wait_for_timeout(wait)
                await page.screenshot(path=str(OUT / f"{name}.png"), full_page=False)
                print(f"{name} ok")
            except Exception as e:
                print(f"{name} FAIL: {str(e)[:80]}")
        await browser.close()

asyncio.run(main())
print("CAPTURE_DONE")
