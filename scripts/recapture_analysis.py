# -*- coding: utf-8 -*-
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

BASE = "https://dayribbon-web.onrender.com"
OUT = Path(r"E:/송성근(심화)/dayribbon/dayribbon/docs/ppt_assets")

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        await page.goto(f"{BASE}/login", wait_until="networkidle", timeout=60000)
        await page.locator("button", has_text="owner@dayribbon.demo").click()
        await page.wait_for_url("**/app/**", timeout=30000)
        # AI 분석 페이지 — 분석 결과가 있는 날짜로 조회
        await page.goto(f"{BASE}/app/analysis", wait_until="networkidle", timeout=45000)
        await page.wait_for_timeout(2000)
        for date in ("2026-12-08", "2026-12-09", "2026-12-02"):
            inp = page.locator("input[type='date']").first
            if await inp.count():
                await inp.fill(date)
                btn = page.locator("button", has_text="결과 조회")
                if await btn.count():
                    await btn.click()
                    await page.wait_for_timeout(5000)
                body = await page.inner_text("body")
                if "저장된 분석 결과가 없습니다" not in body:
                    print("analysis data found for", date)
                    break
        await page.screenshot(path=str(OUT / "03_analysis.png"))
        print("03_analysis recaptured")
        # 시뮬레이션 화면 재확인
        await page.goto(f"{BASE}/app/simulation", wait_until="networkidle", timeout=45000)
        await page.wait_for_timeout(4000)
        await page.screenshot(path=str(OUT / "04_simulation.png"))
        print("04_simulation recaptured")
        await browser.close()

asyncio.run(main())
print("RECAPTURE_DONE")
