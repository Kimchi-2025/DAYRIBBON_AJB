# -*- coding: utf-8 -*-
"""통합 PPT용 화면 캡처 — EC2 운영 서비스 대상."""
import asyncio, re
from pathlib import Path
from playwright.async_api import async_playwright

BASE = "https://dayribbon.duckdns.org"
ROOT = Path(r"E:/송성근(심화)/dayribbon/dayribbon")
OUT = ROOT / "docs" / "ppt_assets_v3"
OUT.mkdir(parents=True, exist_ok=True)

# seed.py에서 데모 비밀번호 추출 (화면 출력 없이 사용)
seed_src = (ROOT / "backend" / "app" / "seed.py").read_text(encoding="utf-8")
m = re.search(r'pw\s*=\s*"([^"]+)"', seed_src)
PW = m.group(1) if m else ""

PAGES = [
    ("01_login", "/login", 2500),
    ("02_dashboard", "/app/dashboard", 6000),
    ("03_analysis", "/app/analysis", 6000),
    ("04_simulation", "/app/simulation", 5000),
    ("05_reports", "/app/reports", 5000),
    ("06_data", "/app/data", 6000),
    ("07_alerts", "/app/alerts", 5000),
    ("08_audit", "/app/audit", 5000),
    ("09_ops", "/app/ops", 5000),
    ("10_news", "/app/news", 5000),
    ("11_finance", "/app/finance", 5000),
    ("12_kpi", "/app/kpi", 5000),
    ("13_decisions", "/app/decisions", 5000),
    ("14_settings", "/app/settings", 5000),
]

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        await page.goto(f"{BASE}/login", wait_until="networkidle", timeout=60000)
        await page.wait_for_timeout(2500)
        await page.screenshot(path=str(OUT / "01_login.png"))
        print("01_login ok")
        # 로그인: 원클릭 버튼 우선, 없으면 직접 입력
        btn = page.locator("button", has_text="owner@dayribbon.demo")
        if await btn.count() > 0:
            await btn.first.click()
            print("login: oneclick")
        else:
            await page.fill('input[type="email"], input[name="email"]', "owner@dayribbon.demo")
            await page.fill('input[type="password"]', PW)
            await page.click('button[type="submit"]')
            print("login: manual")
        await page.wait_for_url("**/app/**", timeout=30000)
        await page.wait_for_timeout(4000)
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
