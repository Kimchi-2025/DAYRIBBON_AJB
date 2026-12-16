# -*- coding: utf-8 -*-
"""dayribbon 시연 영상 v3 — 보이는 커서 + 단계별 자막 + 시간 기록(manifest)."""
import asyncio, json, re, shutil, time
from pathlib import Path
from playwright.async_api import async_playwright

BASE = "https://dayribbon.duckdns.org"
ROOT = Path(r"E:/송성근(심화)/dayribbon/dayribbon")
OUT = ROOT / "docs" / "ppt_assets_v3"
VIDTMP = OUT / "_vidtmp"
shutil.rmtree(VIDTMP, ignore_errors=True)
VIDTMP.mkdir(exist_ok=True)

seed_src = (ROOT / "backend" / "app" / "seed.py").read_text(encoding="utf-8")
m = re.search(r'pw\s*=\s*"([^"]+)"', seed_src)
PW = m.group(1) if m else ""

# 보이는 커서 + 자막 배너 주입
INJECT = """
(() => {
  const mk = () => {
    if (document.getElementById('__cur')) return;
    const c = document.createElement('div');
    c.id = '__cur';
    c.style.cssText = 'position:fixed;width:22px;height:22px;border-radius:50%;background:rgba(220,40,40,0.75);border:3px solid #fff;box-shadow:0 1px 6px rgba(0,0,0,.5);z-index:2147483647;pointer-events:none;left:-50px;top:-50px;transform:translate(-50%,-50%);transition:width .12s,height .12s;';
    document.body.appendChild(c);
    document.addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
    document.addEventListener('mousedown', () => { c.style.width = '34px'; c.style.height = '34px'; c.style.background = 'rgba(255,150,0,0.85)'; }, true);
    document.addEventListener('mouseup', () => { c.style.width = '22px'; c.style.height = '22px'; c.style.background = 'rgba(220,40,40,0.75)'; }, true);
    const b = document.createElement('div');
    b.id = '__cap';
    b.style.cssText = 'position:fixed;left:0;right:0;bottom:0;padding:14px 24px;background:rgba(15,20,40,0.88);color:#fff;font-size:26px;font-weight:700;font-family:Malgun Gothic,sans-serif;z-index:2147483646;text-align:center;letter-spacing:0.5px;display:none;';
    document.body.appendChild(b);
  };
  if (document.body) mk(); else document.addEventListener('DOMContentLoaded', mk);
})();
window.__setCap = (t) => { const b = document.getElementById('__cap'); if (b) { b.textContent = t; b.style.display = t ? 'block' : 'none'; } };
"""

# (키, 경로, 자막/나레이션, 체류 ms)
FLOW = [
    ("login", None, "① 데모 계정으로 로그인합니다", 5200),
    ("dashboard", "/app/dashboard", "② 대시보드 — 매출과 핵심 지표를 한눈에 봅니다", 9500),
    ("analysis", "/app/analysis", "③ AI가 내부·외부 데이터를 종합해 경영 진단을 써줍니다", 9500),
    ("reports", "/app/reports", "④ 월간 경영 보고서가 자동으로 만들어집니다", 8500),
    ("data", "DATA_NOV", "⑤ 실적을 등록하고 매출 차이를 바로 확인합니다", 9500),
    ("news", "/app/news", "⑥ 뉴스와 공시를 자동 수집하고 AI가 요약합니다", 9000),
    ("ops", "/app/ops", "⑦ 알림 발송과 데이터 수집기 상태를 감시합니다", 9000),
    ("audit", "/app/audit", "⑧ 모든 작업은 감사 로그에 자동으로 기록됩니다", 8500),
]

async def slow_scroll(page):
    for _ in range(3):
        await page.mouse.wheel(0, 380)
        await page.wait_for_timeout(600)
    for _ in range(3):
        await page.mouse.wheel(0, -380)
        await page.wait_for_timeout(420)

async def wander(page, x0=640, y0=360):
    # 커서를 천천히 움직여 보는 느낌 연출
    for dx, dy in [(180, 80), (-260, 120), (200, -60)]:
        await page.mouse.move(x0 + dx, y0 + dy, steps=18)
        await page.wait_for_timeout(350)

async def main():
    manifest = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(VIDTMP),
            record_video_size={"width": 1280, "height": 720},
        )
        await ctx.add_init_script(INJECT)
        page = await ctx.new_page()
        t0 = time.monotonic()
        # 로그인
        start = time.monotonic()
        await page.goto(f"{BASE}/login", wait_until="networkidle", timeout=60000)
        await page.wait_for_timeout(1800)
        await page.evaluate("(t) => window.__setCap && window.__setCap(t)", FLOW[0][2])
        btn = page.locator("button", has_text="owner@dayribbon.demo")
        if await btn.count() > 0:
            box = await btn.first.bounding_box()
            if box:
                await page.mouse.move(box["x"] + box["width"]/2, box["y"] + box["height"]/2, steps=22)
                await page.wait_for_timeout(500)
            await btn.first.click()
        else:
            em = page.locator('input[type="email"], input[name="email"]')
            await em.click()
            await em.fill("owner@dayribbon.demo")
            await page.fill('input[type="password"]', PW)
            await page.click('button[type="submit"]')
        await page.wait_for_url("**/app/**", timeout=30000)
        await page.wait_for_timeout(1500)
        manifest.append({"key": "login", "text": FLOW[0][2], "start": start - t0, "end": time.monotonic() - t0})

        for key, path, caption, dwell in FLOW[1:]:
            start = time.monotonic()
            try:
                if path == "DATA_NOV":
                    await page.goto(f"{BASE}/app/data", wait_until="networkidle", timeout=45000)
                    await page.wait_for_timeout(2200)
                    mi = page.locator('input[type="month"]')
                    if await mi.count() > 0:
                        box = await mi.first.bounding_box()
                        if box:
                            await page.mouse.move(box["x"] + box["width"]/2, box["y"] + box["height"]/2, steps=15)
                            await page.wait_for_timeout(300)
                        await mi.first.fill("2026-11")
                        await mi.first.press("Enter")
                        await page.wait_for_timeout(3500)
                else:
                    await page.goto(f"{BASE}{path}", wait_until="networkidle", timeout=45000)
                await page.evaluate("(t) => window.__setCap && window.__setCap(t)", caption)
                await page.wait_for_timeout(1200)
                await wander(page)
                await slow_scroll(page)
                # 남은 체류 시간 채우기
                elapsed = (time.monotonic() - start) * 1000
                remain = dwell - elapsed
                if remain > 0:
                    await page.wait_for_timeout(int(remain))
            except Exception as e:
                print(f"{key} skip: {str(e)[:60]}")
            finally:
                manifest.append({"key": key, "text": caption, "start": start - t0, "end": time.monotonic() - t0})
        total = time.monotonic() - t0
        await ctx.close()
        await browser.close()
    manifest.append({"key": "__total", "text": "", "start": 0, "end": total})
    (OUT / "video_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    vids = sorted(VIDTMP.glob("*.webm"), key=lambda p: p.stat().st_size, reverse=True)
    if vids:
        shutil.copy(str(vids[0]), str(OUT / "demo_video_raw.webm"))
        print("raw webm saved, total:", round(total, 1), "s")
    else:
        print("NO VIDEO")

asyncio.run(main())
print("RECORD_DONE")
