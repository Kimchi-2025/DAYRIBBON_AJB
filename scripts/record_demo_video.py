# -*- coding: utf-8 -*-
"""dayribbon 시연 영상 녹화 v2 — 데이터가 보이는 흐름으로 보정."""
import asyncio, re, shutil, subprocess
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

FLOW = [
    ("/app/dashboard", 6500, True),
    ("/app/analysis", 7000, True),
    ("/app/news", 6000, True),
    ("/app/reports", 5500, True),
    ("DATA_NOV", 6500, True),   # 내부데이터 — 11월로 변경 후 체류
    ("/app/ops", 6000, True),
    ("/app/audit", 5500, True),
]

async def slow_scroll(page):
    for _ in range(3):
        await page.mouse.wheel(0, 420)
        await page.wait_for_timeout(650)
    for _ in range(3):
        await page.mouse.wheel(0, -420)
        await page.wait_for_timeout(450)

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(VIDTMP),
            record_video_size={"width": 1280, "height": 720},
        )
        page = await ctx.new_page()
        await page.goto(f"{BASE}/login", wait_until="networkidle", timeout=60000)
        await page.wait_for_timeout(2500)
        btn = page.locator("button", has_text="owner@dayribbon.demo")
        if await btn.count() > 0:
            await btn.first.click()
        else:
            await page.fill('input[type="email"], input[name="email"]', "owner@dayribbon.demo")
            await page.fill('input[type="password"]', PW)
            await page.click('button[type="submit"]')
        await page.wait_for_url("**/app/**", timeout=30000)
        await page.wait_for_timeout(4500)
        for path, dwell, scroll in FLOW:
            try:
                if path == "DATA_NOV":
                    await page.goto(f"{BASE}/app/data", wait_until="networkidle", timeout=45000)
                    await page.wait_for_timeout(3000)
                    mi = page.locator('input[type="month"]')
                    if await mi.count() > 0:
                        await mi.first.fill("2026-11")
                        await mi.first.press("Enter")
                        await page.wait_for_timeout(4000)
                else:
                    await page.goto(f"{BASE}{path}", wait_until="networkidle", timeout=45000)
                    await page.wait_for_timeout(dwell)
                if scroll:
                    await slow_scroll(page)
            except Exception as e:
                print(f"{path} skip: {str(e)[:60]}")
        await ctx.close()
        await browser.close()
    vids = sorted(VIDTMP.glob("*.webm"), key=lambda p: p.stat().st_size, reverse=True)
    if vids:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        dst = OUT / "demo_video.mp4"
        subprocess.run([ff, "-y", "-i", str(vids[0]), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", str(dst)], capture_output=True)
        print("mp4:", dst.exists(), dst.stat().st_size // 1024 if dst.exists() else 0, "KB")
    else:
        print("NO VIDEO")

asyncio.run(main())
print("VIDEO_DONE")
