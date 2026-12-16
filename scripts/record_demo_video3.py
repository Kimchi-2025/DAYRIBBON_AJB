# -*- coding: utf-8 -*-
"""dayribbon 시연 영상 v3 — 부드러운 스크롤 + 실제 조작 + 상세 설명(기능/사용법/결과)."""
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
    b.style.cssText = 'position:fixed;left:0;right:0;bottom:0;padding:13px 24px;background:rgba(15,20,40,0.88);color:#fff;font-size:24px;font-weight:700;font-family:Malgun Gothic,sans-serif;z-index:2147483646;text-align:center;display:none;';
    document.body.appendChild(b);
  };
  if (document.body) mk(); else document.addEventListener('DOMContentLoaded', mk);
})();
window.__setCap = (t) => { const b = document.getElementById('__cap'); if (b) { b.textContent = t; b.style.display = t ? 'block' : 'none'; } };
"""

SMOOTH_DOWN = """
(async () => {
  for (let i = 0; i < 5; i++) {
    (document.querySelector('main') || document.documentElement).scrollBy({ top: 130, behavior: 'smooth' });
    await new Promise(r => setTimeout(r, 520));
  }
})()
"""
SMOOTH_UP = """
(async () => {
  for (let i = 0; i < 5; i++) {
    (document.querySelector('main') || document.documentElement).scrollBy({ top: -130, behavior: 'smooth' });
    await new Promise(r => setTimeout(r, 520));
  }
})()
"""

# (키, 경로, 자막, 나레이션, 최소체류 ms) — 나레이션은 tts_first.py와 동일 순서
FLOW = [
    ("login", None,
     "1. 로그인 — 데모 회사 계정으로 접속합니다", "", 5000),
    ("dashboard", "/app/dashboard",
     "2. 대시보드 — 핵심 지표를 카드로 확인합니다", "", 11000),
    ("news", "NEWS_CLICK",
     "3. 뉴스·산업 동향 — 자동 수집, AI 요약", "", 10000),
    ("finance", "/app/finance",
     "4. 금융·경제 지표 — 환율·금리·원자재 자동 수집", "", 9000),
    ("data", "DATA_NOV",
     "5. 내부 데이터 — 저장 전 검증, 매출 차이 경고", "", 13000),
    ("closing", "CLOSING_TAB",
     "6. 월별 마감 — 12개월 등록 상태 히트맵", "", 9000),
    ("kpi", "/app/kpi",
     "7. 경영 KPI 분석 — 분야별 목표 달성률", "", 9000),
    ("analysis", "/app/analysis",
     "8. AI 경영 분석 — 내부·외부 종합 진단", "", 13000),
    ("meeting", "MEETING_TAB",
     "9. AI 경영전략 회의실 — 전략 상담을 대화로 합니다", "", 10000),
    ("simulation", "SIM_DEMO",
     "10. 위험 시뮬레이션 — 시나리오를 미리 계산합니다", "", 11000),
    ("decisions", "/app/decisions",
     "11. 의사결정·후속 조치 — 최종 결정은 사람이 합니다", "", 9000),
    ("reports", "/app/reports",
     "12. 월간 경영 보고서 — 자동 생성, PDF 저장", "", 8000),
    ("notif", "NOTIF_TAB",
     "13. 알림 설정 — 종류 선택, 이메일·카카오 발송", "", 10000),
    ("audit", "/app/audit",
     "14. 감사 추적 로그 — 모든 작업 자동 기록", "", 8000),
    ("ops", "/app/ops",
     "15. 운영 상태 — 알림·수집기 감시", "", 9000),
]

# TTS 길이 기반 구간 보정 — 음성이 끝나고 1.8초 여유를 둠 (중간 잘림 방지)
_dj = OUT / "tts_durations.json"
if _dj.exists():
    _dur = {d["key"]: d["secs"] for d in json.loads(_dj.read_text(encoding="utf-8"))}
    FLOW = [(k, p2, c, n, max(dw, int((_dur.get(k, 0) + 1.8) * 1000))) for (k, p2, c, n, dw) in FLOW]

async def cap(page, text):
    try:
        await page.evaluate("(t) => window.__setCap && window.__setCap(t)", text)
    except Exception:
        pass

async def move_to(page, box, steps=18):
    await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=steps)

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

        async def wait_leftover(start, dwell):
            elapsed = (time.monotonic() - start) * 1000
            remain = dwell - elapsed
            if remain > 0:
                await page.wait_for_timeout(int(remain))

        # 1) 로그인
        key, path, caption, narr, dwell = FLOW[0]
        start = time.monotonic()
        await page.goto(f"{BASE}/login", wait_until="networkidle", timeout=60000)
        await page.wait_for_timeout(1500)
        await cap(page, caption)
        btn = page.locator("button", has_text="owner@dayribbon.demo")
        if await btn.count() > 0:
            box = await btn.first.bounding_box()
            if box:
                await move_to(page, box, steps=22)
                await page.wait_for_timeout(500)
            await btn.first.click()
        else:
            em = page.locator('input[type="email"], input[name="email"]')
            await em.click()
            await em.fill("owner@dayribbon.demo")
            await page.fill('input[type="password"]', PW)
            await page.click('button[type="submit"]')
        await page.wait_for_url("**/app/**", timeout=30000)
        await page.wait_for_timeout(1200)
        await wait_leftover(start, dwell)
        manifest.append({"key": key, "caption": caption, "narr": narr, "start": start - t0, "end": time.monotonic() - t0})

        for key, path, caption, narr, dwell in FLOW[1:]:
            start = time.monotonic()
            try:
                if path == "DATA_NOV":
                    await page.goto(f"{BASE}/app/data", wait_until="networkidle", timeout=45000)
                    await page.wait_for_timeout(2200)
                    mi = page.locator('input[type="month"]')
                    if await mi.count() > 0:
                        box = await mi.first.bounding_box()
                        if box:
                            await move_to(page, box, steps=15)
                            await page.wait_for_timeout(350)
                        await mi.first.fill("2026-11")
                        await mi.first.press("Enter")
                        await page.wait_for_timeout(3500)
                    await cap(page, caption)
                elif path == "CLOSING_TAB":
                    # 이미 data 페이지 — 탭만 클릭
                    tab = page.locator("button, [role=tab]", has_text="월별 마감")
                    if await tab.count() > 0:
                        box = await tab.first.bounding_box()
                        if box:
                            await move_to(page, box, steps=15)
                            await page.wait_for_timeout(350)
                        await tab.first.click()
                        await page.wait_for_timeout(3000)
                    await cap(page, caption)
                elif path == "MEETING_TAB":
                    await page.goto(f"{BASE}/app/analysis", wait_until="networkidle", timeout=45000)
                    await page.wait_for_timeout(2500)
                    tab = page.locator("button, [role=tab]", has_text="AI 경영전략 회의실")
                    if await tab.count() > 0:
                        box = await tab.first.bounding_box()
                        if box:
                            await move_to(page, box, steps=15)
                            await page.wait_for_timeout(300)
                        await tab.first.click()
                        await page.wait_for_timeout(3500)
                    await cap(page, caption)
                elif path == "SIM_DEMO":
                    await page.goto(f"{BASE}/app/simulation", wait_until="networkidle", timeout=45000)
                    await page.wait_for_timeout(2500)
                    tab = page.locator("button, [role=tab]", has_text="외부환경 위험")
                    if await tab.count() > 0:
                        box = await tab.first.bounding_box()
                        if box:
                            await move_to(page, box, steps=15)
                            await page.wait_for_timeout(300)
                        await tab.first.click()
                        await page.wait_for_timeout(2500)
                    preset = page.locator("button", has_text="환율 급등 시나리오")
                    if await preset.count() > 0:
                        box = await preset.first.bounding_box()
                        if box:
                            await move_to(page, box, steps=15)
                            await page.wait_for_timeout(300)
                        await preset.first.click()
                        await page.wait_for_timeout(2500)
                    # 비어있는 외화 노출·금리 원금 가정값 입력 — 결과가 완전하게 계산되도록
                    try:
                        empty_inputs = page.locator('input[placeholder*="가정값"]')
                        fill_values = ["20000000000", "30000000000", "10000000000"]
                        for idx, val in enumerate(fill_values):
                            if await empty_inputs.count() > idx:
                                inp = empty_inputs.nth(idx)
                                box = await inp.bounding_box()
                                if box:
                                    await move_to(page, box, steps=10)
                                    await page.wait_for_timeout(200)
                                await inp.fill(val)
                                await page.wait_for_timeout(400)
                    except Exception:
                        pass
                    # "시뮬레이션 실행" 버튼 클릭 — 계산 발동
                    run_btn = page.locator("button", has_text="시뮬레이션 실행")
                    if await run_btn.count() > 0:
                        box = await run_btn.first.bounding_box()
                        if box:
                            await move_to(page, box, steps=15)
                            await page.wait_for_timeout(300)
                        await run_btn.first.click()
                        # 계산 완료 대기 후 결과가 있는 화면 상단으로 부드럽게 이동
                        await page.wait_for_timeout(3000)
                        try:
                            await page.evaluate("(document.querySelector('main') || document.documentElement).scrollTo({ top: 0, behavior: 'smooth' })")
                            await page.wait_for_timeout(2000)
                            # 결과 영역(오른쪽 패널)이 잘 보이도록 유지 — KPI 카드와 손익 변화 차트
                            await page.evaluate("(async () => { for (let i = 0; i < 2; i++) { (document.querySelector('main') || document.documentElement).scrollBy({ top: 120, behavior: 'smooth' }); await new Promise(r => setTimeout(r, 700)); } })()")
                            await page.wait_for_timeout(3000)
                        except Exception:
                            pass
                    await cap(page, caption)
                elif path == "NOTIF_TAB":
                    await page.goto(f"{BASE}/app/settings", wait_until="networkidle", timeout=45000)
                    await page.wait_for_timeout(2500)
                    tab = page.locator("button, [role=tab]", has_text="알림 설정")
                    if await tab.count() > 0:
                        box = await tab.first.bounding_box()
                        if box:
                            await move_to(page, box, steps=15)
                            await page.wait_for_timeout(300)
                        await tab.first.click()
                        await page.wait_for_timeout(3000)
                    await cap(page, caption)
                elif path == "NEWS_CLICK":
                    await page.goto(f"{BASE}/app/news", wait_until="networkidle", timeout=45000)
                    await page.wait_for_timeout(2500)
                    await cap(page, caption)
                    items = page.locator("li, article, [class*=card], [class*=item]").filter(has_text="2026")
                    try:
                        if await items.count() > 0:
                            item = items.first
                            box = await item.bounding_box()
                            if box:
                                await move_to(page, box, steps=15)
                                await page.wait_for_timeout(350)
                            await item.click()
                            await page.wait_for_timeout(2500)
                    except Exception:
                        pass
                else:
                    await page.goto(f"{BASE}{path}", wait_until="networkidle", timeout=45000)
                    await page.wait_for_timeout(1000)
                    await cap(page, caption)
                await page.wait_for_timeout(1000)
                try:
                    await page.evaluate(SMOOTH_DOWN)
                except Exception:
                    pass
                await page.wait_for_timeout(400)
                try:
                    await page.evaluate(SMOOTH_UP)
                except Exception:
                    pass
                await wait_leftover(start, dwell)
            except Exception as e:
                print(f"{key} skip: {str(e)[:60]}")
            finally:
                manifest.append({"key": key, "caption": caption, "narr": narr, "start": start - t0, "end": time.monotonic() - t0})
        total = time.monotonic() - t0
        await ctx.close()
        await browser.close()
    manifest.append({"key": "__total", "caption": "", "narr": "", "start": 0, "end": total})
    (OUT / "video_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    vids = sorted(VIDTMP.glob("*.webm"), key=lambda p: p.stat().st_size, reverse=True)
    if vids:
        shutil.copy(str(vids[0]), str(OUT / "demo_video_raw.webm"))
        print("raw webm saved, total:", round(total, 1), "s")
    else:
        print("NO VIDEO")

asyncio.run(main())
print("RECORD_DONE")
