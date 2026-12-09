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
        await page.goto(f"{BASE}/app/analysis", wait_until="networkidle", timeout=45000)
        await page.wait_for_timeout(2000)
        gen = page.locator("button", has_text="AI 심층 경영 분석 생성")
        if await gen.count():
            await gen.click()
            # 분석 생성 대기 (최대 90초) — 결과 나타나면 종료
            for _ in range(18):
                await page.wait_for_timeout(5000)
                body = await page.inner_text("body")
                if "저장된 분석 결과가 없습니다" not in body and "생성 중" not in body and len(body) > 1500:
                    break
            await page.wait_for_timeout(2000)
        await page.screenshot(path=str(OUT / "03_analysis.png"), full_page=False)
        print("03_analysis recaptured-v2")
        await browser.close()

asyncio.run(main())
print("DONE2")
