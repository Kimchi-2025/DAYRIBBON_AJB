# -*- coding: utf-8 -*-
"""dayribbon 팀 통합 PPT — 발표·시연·면접용, 10장, 3인 역할 분담, 시연 영상 포함."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

BASE = Path(r"E:/송성근(심화)/dayribbon/dayribbon")
OUT = BASE / "docs" / "발표자료_dayribbon_팀_통합.pptx"
SCRIPT_MD = BASE / "docs" / "발표대본_dayribbon_팀_통합.md"
ASSETS = BASE / "docs" / "ppt_assets_v3"

# 팀원 — 세 번째 팀원 이름은 확정 후 재생성
MEMBER_SONG = "송성근"
MEMBER_AHN = "안종범"
MEMBER_C = "이승호"

NAVY = RGBColor(0x1B, 0x2A, 0x4A)
BLUE = RGBColor(0x2E, 0x5E, 0xC4)
SKY = RGBColor(0x7F, 0xA8, 0xE6)
LIGHT = RGBColor(0xEE, 0xF2, 0xFA)
GRAY = RGBColor(0x55, 0x5F, 0x6E)
DARK = RGBColor(0x22, 0x28, 0x33)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREEN = RGBColor(0x3E, 0x8E, 0x5A)
RED = RGBColor(0xC0, 0x39, 0x2B)
ORANGE = RGBColor(0xE0, 0x7B, 0x39)
PINK_BG = RGBColor(0xFB, 0xEA, 0xE8)
GREEN_BG = RGBColor(0xE8, 0xF3, 0xEC)
FONT = "맑은 고딕"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
SW, SH = prs.slide_width, prs.slide_height
scripts = []


def add_slide():
    return prs.slides.add_slide(BLANK)


def card(slide, x, y, w, h, fill, lines, line_color=None):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    try:
        sh.adjustments[0] = 0.08
    except Exception:
        pass
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if line_color is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line_color
        sh.line.width = Pt(1.2)
    sh.shadow.inherit = False
    tf = sh.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.15)
    tf.margin_right = Inches(0.15)
    tf.margin_top = Inches(0.1)
    tf.margin_bottom = Inches(0.1)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, (t, sz, b, c) in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        p.space_after = Pt(4)
        r = p.add_run()
        r.text = t
        r.font.name = FONT
        r.font.size = Pt(sz)
        r.font.bold = b
        r.font.color.rgb = c
    return sh


def arrow(slide, x, y, w=Inches(0.5), h=Inches(0.5), color=ORANGE, shape_type=MSO_SHAPE.RIGHT_ARROW):
    sh = slide.shapes.add_shape(shape_type, x, y, w, h)
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def txt(slide, x, y, w, h, runs, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space_after=6):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for i, para in enumerate(runs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        for t, sz, b, c in para:
            r = p.add_run()
            r.text = t
            r.font.name = FONT
            r.font.size = Pt(sz)
            r.font.bold = b
            r.font.color.rgb = c
    return tb


def header(slide, title, num, sub=None):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SW, Inches(0.1))
    sh.fill.solid()
    sh.fill.fore_color.rgb = BLUE
    sh.line.fill.background()
    sh.shadow.inherit = False
    txt(slide, Inches(0.6), Inches(0.28), Inches(11), Inches(0.6), [[(title, 26, True, NAVY)]])
    if sub:
        txt(slide, Inches(0.62), Inches(0.9), Inches(11.5), Inches(0.4), [[(sub, 13, False, GRAY)]])
    txt(slide, SW - Inches(1.1), SH - Inches(0.48), Inches(0.85), Inches(0.3),
        [[("%d / 10" % num, 10, False, GRAY)]], align=PP_ALIGN.RIGHT)


def img(slide, name, x, y, w):
    p = ASSETS / name
    if p.exists():
        slide.shapes.add_picture(str(p), x, y, width=w)
        return True
    return False


def notes(slide, num, title, script):
    slide.notes_slide.notes_text_frame.text = script
    scripts.append((num, title, script))


# ============ S1 표지 ============
s = add_slide()
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SW, SH)
bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background(); bg.shadow.inherit = False
txt(s, Inches(0.9), Inches(1.1), Inches(11.5), Inches(1.0),
    [[("dayribbon", 54, True, WHITE)]])
txt(s, Inches(0.95), Inches(2.15), Inches(11.5), Inches(0.6),
    [[("AI 기반 중소기업 맞춤형 경영 분석 플랫폼", 22, False, SKY)]])
txt(s, Inches(0.95), Inches(3.0), Inches(11.5), Inches(0.5),
    [[("장부는 있는데 읽어줄 사람이 없는 중소기업을 위해 — 데이터를 모으고, 읽고, 알려주는 서비스", 14, False, LIGHT)]])
card(s, Inches(0.95), Inches(4.1), Inches(5.6), Inches(1.9), RGBColor(0x24, 0x36, 0x5C),
     [("팀 소개", 13, False, SKY),
      ("%s — 프로젝트 구조 · 전체 UI · 알림/감사" % MEMBER_SONG, 15, True, WHITE),
      ("%s — 데이터 수집 · AI 분석 · 시뮬레이션" % MEMBER_AHN, 15, True, WHITE),
      ("%s — 내부 데이터 관리 · 마감" % MEMBER_C, 15, True, WHITE)])
img(s, "02_dashboard.png", Inches(7.05), Inches(3.65), Inches(5.2))
txt(s, Inches(7.05), Inches(6.95), Inches(5.2), Inches(0.3),
    [[("▲ 실제 운영 중인 대시보드 화면", 10, False, SKY)]], align=PP_ALIGN.CENTER)
notes(s, 1, "표지",
      "안녕하세요, 저희 팀이 만든 dayribbon을 발표하겠습니다. "
      "dayribbon은 중소기업을 위한 AI 경영 분석 플랫폼입니다. "
      "저희는 세 명이서 만들었고, 지금 화면에 보이는 것은 실제 운영 중인 서비스의 대시보드입니다. (30초)")

# ============ S2 문제와 해결 ============
s = add_slide()
header(s, "어떤 문제를 풀었나", 2)
card(s, Inches(0.6), Inches(1.5), Inches(5.6), Inches(4.9), PINK_BG,
     [("중소기업의 현실", 18, True, RED),
      ("", 6, False, GRAY),
      ("매출·원가 자료는 쌓이는데", 15, False, DARK),
      ("분석해줄 사람이 없습니다", 15, False, DARK),
      ("", 6, False, GRAY),
      ("뉴스·환율·금리는 따로 찾아봐야 하고", 15, False, DARK),
      ("", 6, False, GRAY),
      ("누가 언제 뭘 바꿨는지 알 수 없어서", 15, False, DARK),
      ("숫자를 믿기 어렵습니다", 15, False, DARK)])
arrow(s, Inches(6.35), Inches(3.6), Inches(0.7), Inches(0.7))
card(s, Inches(7.2), Inches(1.5), Inches(5.6), Inches(4.9), GREEN_BG,
     [("dayribbon의 해결", 18, True, GREEN),
      ("", 6, False, GRAY),
      ("회사 내부 실적을 직접 등록·검증하고", 15, False, DARK),
      ("", 6, False, GRAY),
      ("뉴스·금융 데이터를 자동으로 수집하고", 15, False, DARK),
      ("", 6, False, GRAY),
      ("AI가 종합해서 읽어주고", 15, False, DARK),
      ("", 6, False, GRAY),
      ("모든 변경은 기록에 남습니다", 15, False, DARK)])
notes(s, 2, "문제와 해결",
      "중소기업의 문제는 데이터가 없는 게 아니라 읽어줄 사람이 없다는 것입니다. "
      "장부는 있는데 분석 인력이 없고, 경제 뉴스는 따로 찾아봐야 하고, 엑셀 파일을 누가 바꿨는지 알 수 없습니다. "
      "dayribbon은 이 세 가지를 한 곳에서 해결합니다. 내부 실적 관리, 외부 데이터 자동 수집, AI 분석, 그리고 변경 기록입니다. (1분 30초)")

# ============ S3 서비스 흐름 + 구조 ============
s = add_slide()
header(s, "어떻게 돌아가나 — 5단계 흐름", 3, "데이터가 들어와서 사장님 화면에 도착하기까지")
steps = [
    ("1. 입력·수집", "실적 직접 등록\nCSV·엑셀·PDF\n뉴스·금융 자동수집"),
    ("2. 검증", "저장 전에\n신규·변경·오류\n미리 확인"),
    ("3. 분석", "AI가 내부+외부\n종합 진단\n위험 시뮬레이션"),
    ("4. 알림", "위험·변동 발생 시\n이메일·카카오\n자동 발송"),
    ("5. 의사결정", "대시보드·보고서\n사람이 최종 결정\n모든 과정 기록"),
]
x = 0.45
for i, (t, body) in enumerate(steps):
    card(s, Inches(x), Inches(1.6), Inches(2.25), Inches(2.5), LIGHT,
         [(t, 16, True, BLUE), ("", 4, False, GRAY)] + [(line, 12, False, DARK) for line in body.split("\n")],
         line_color=SKY)
    if i < 4:
        arrow(s, Inches(x + 2.28), Inches(2.55), Inches(0.32), Inches(0.4), color=SKY)
    x += 2.62
card(s, Inches(0.6), Inches(4.55), Inches(12.1), Inches(2.3), LIGHT,
     [("운영 구조 — 두 곳에서 동시 운영", 15, True, NAVY),
      ("", 4, False, GRAY),
      ("화면(React)  +  서버(FastAPI·일 처리 문 105개)  +  저장소(TiDB)        외부: 뉴스·환율·금리·공시 수집기 7개", 13, False, DARK),
      ("", 4, False, GRAY),
      ("Render(기본 운영) + AWS EC2(추가 운영, HTTPS 적용) — 한쪽이 죽어도 서비스 유지, 예약 작업은 락으로 중복 방지", 12, False, GRAY)],
     line_color=SKY)
notes(s, 3, "서비스 흐름",
      "데이터의 여정은 다섯 단계입니다. 첫째, 회사 실적을 직접 입력하거나 파일로 올리고, 뉴스와 금융 데이터는 수집기 7개가 자동으로 가져옵니다. "
      "둘째, 저장 전에 뭐가 바뀌는지 미리 보여줍니다. 셋째, AI가 종합 분석합니다. 넷째, 위험이 생기면 이메일로 알립니다. "
      "다섯째, 최종 결정은 항상 사람이 하고 모든 과정이 기록됩니다. "
      "운영은 Render와 AWS EC2 두 곳에서 동시에 돌아가고, 예약 작업이 중복 실행되지 않도록 잠금 장치를 만들었습니다. (2분)")

# ============ S4 실제 화면 ============
s = add_slide()
header(s, "실제 화면 — 지금 운영 중입니다", 4, "데모가 아니라 실제 서비스 화면입니다")
img(s, "02_dashboard.png", Inches(0.5), Inches(1.5), Inches(7.3))
img(s, "03_analysis.png", Inches(8.1), Inches(1.5), Inches(4.8))
txt(s, Inches(0.5), Inches(6.2), Inches(7.3), Inches(0.3), [[("▲ 경영 대시보드 — 매출·영업이익·핵심지표를 한눈에", 11, False, GRAY)]], align=PP_ALIGN.CENTER)
txt(s, Inches(8.1), Inches(5.0), Inches(4.8), Inches(0.3), [[("▲ AI 종합 경영 분석 — 진단·근거 수치·위험/기회", 11, False, GRAY)]], align=PP_ALIGN.CENTER)
card(s, Inches(8.1), Inches(5.5), Inches(4.8), Inches(1.4), GREEN_BG,
     [("핵심: AI는 제안만 합니다", 14, True, GREEN),
      ("최종 의사결정은 항상 사람이 합니다", 12, False, DARK)])
notes(s, 4, "실제 화면",
      "이것은 조작된 화면이 아니라 지금 인터넷에 올라가 있는 실제 서비스입니다. "
      "왼쪽은 대시보드로 매출 98억, 영업이익률 7.7%처럼 핵심 숫자가 바로 보이고, 오른쪽은 AI 종합 분석입니다. "
      "AI가 이번 달 진단을 문장으로 써주고, 근거 숫자를 함께 보여줍니다. 중요한 원칙은 AI는 제안만 하고 결정은 사람이 한다는 것입니다. (1분 30초)")

# ============ S5 팀 역할 분담 ============
s = add_slide()
header(s, "팀 역할 분담 — 3명이 나눠 만들었습니다", 5)
roles = [
    (MEMBER_SONG, "프로젝트 구조 · UI · 알림", BLUE,
     ["전체 프로젝트 구조 설계", "전체 웹페이지 UI 작성", "운영 상태 관리 화면", "이메일 알림 발송 시스템", "감사 추적 로그"]),
    (MEMBER_AHN, "데이터 수집 · AI 분석", GREEN,
     ["뉴스 데이터 수집", "금융·경제 데이터 수집", "AI 경영 전략 분석", "위험 시뮬레이션"]),
    (MEMBER_C, "내부 데이터 관리", ORANGE,
     ["실적 등록·업로드 검증", "매출 기록 비교", "변경 이력·실적 복원", "최근 12개월 마감 현황"]),
]
x = 0.6
for name, area, color, items in roles:
    card(s, Inches(x), Inches(1.5), Inches(3.95), Inches(1.1), color,
         [(name, 20, True, WHITE), (area, 12, False, WHITE)])
    card(s, Inches(x), Inches(2.75), Inches(3.95), Inches(3.9), LIGHT,
         [(f"· {it}", 13, False, DARK) for it in items], line_color=color)
    x += 4.15
notes(s, 5, "역할 분담",
      "역할은 명확하게 나눴습니다. "
      + MEMBER_SONG + "는 프로젝트 전체 구조와 화면, 알림과 감사 기록을 맡았고, "
      + MEMBER_AHN + "는 외부 데이터 수집과 AI 분석, 시뮬레이션을, "
      + MEMBER_C + "는 회사 내부 데이터를 안전하게 등록하고 관리하는 부분을 맡았습니다. "
      "지금부터 각자 맡은 부분을 실제 화면과 함께 설명하겠습니다. (1분)")

# ============ S6 제3자 — 내부 데이터 관리 ============
s = add_slide()
header(s, "내부 데이터 관리 — 틀린 숫자가 안 들어오게", 6, "담당: " + MEMBER_C)
img(s, "06_data.png", Inches(0.5), Inches(1.55), Inches(6.6))
img(s, "06b_closing.png", Inches(7.3), Inches(1.55), Inches(5.6))
txt(s, Inches(0.5), Inches(5.85), Inches(6.6), Inches(0.3), [[("▲ 매출 기록 비교 — 회사 총매출과 거래처 합계가 다르면 바로 경고", 11, False, GRAY)]], align=PP_ALIGN.CENTER)
txt(s, Inches(7.3), Inches(5.35), Inches(5.6), Inches(0.3), [[("▲ 최근 12개월 마감 히트맵 — 어느 달이 비었는지 한눈에", 11, False, GRAY)]], align=PP_ALIGN.CENTER)
card(s, Inches(7.3), Inches(5.8), Inches(5.6), Inches(1.35), LIGHT,
     [("4가지 안전장치", 13, True, NAVY),
      ("저장 전 미리보기 검증 · 매출 비교 · 변경 이력/복원 · 월별 마감", 11, False, DARK)],
     line_color=SKY)
notes(s, 6, "내부 데이터 관리",
      MEMBER_C + "가 맡은 부분입니다. 회사 실적을 직접 입력하거나 CSV·엑셀·PDF로 올릴 수 있는데, 저장 전에 뭐가 새로 생기고 뭐가 바뀌는지 미리 보여줍니다. "
      "두 번째, 회사 총매출과 거래처별 매출 합계를 비교해서 왼쪽 화면처럼 차이가 나면 금액까지 알려줍니다. "
      "세 번째, 모든 변경은 이력에 남고 지운 것도 복원할 수 있습니다. "
      "네 번째, 오른쪽 히트맵은 최근 12개월의 등록 상태를 한눈에 보여줍니다. (2분)")

# ============ S7 안종범 — 수집·AI 분석 ============
s = add_slide()
header(s, "데이터 수집 + AI 분석 — 회사 밖 상황까지 읽습니다", 7, "담당: " + MEMBER_AHN)
img(s, "10_news.png", Inches(0.5), Inches(1.55), Inches(6.3))
img(s, "03_analysis.png", Inches(7.0), Inches(1.55), Inches(5.9))
txt(s, Inches(0.5), Inches(5.6), Inches(6.3), Inches(0.3), [[("▲ 뉴스·공시 자동 수집 — AI가 중요도와 요약 정리", 11, False, GRAY)]], align=PP_ALIGN.CENTER)
txt(s, Inches(7.0), Inches(5.4), Inches(5.9), Inches(0.3), [[("▲ AI 종합 경영 분석 — 내부+외부 데이터 통합 진단", 11, False, GRAY)]], align=PP_ALIGN.CENTER)
card(s, Inches(0.5), Inches(6.05), Inches(12.4), Inches(1.05), LIGHT,
     [("수집기 7개가 자동으로: 뉴스 · 공시 · 환율 · 금리 · 원자재 — AI가 내부 실적과 합쳐 종합 진단, 위험 시뮬레이션으로 시나리오 비교", 12, False, DARK)],
     line_color=SKY)
notes(s, 7, "수집·AI 분석",
      MEMBER_AHN + "이 맡은 부분입니다. 뉴스와 공시, 환율, 금리 같은 외부 데이터를 수집기 7개가 자동으로 가져옵니다. "
      "왼쪽처럼 AI가 뉴스의 중요도를 판단하고 요약해줍니다. "
      "오른쪽은 AI 종합 분석인데, 회사 내부 숫자와 밖의 상황을 합쳐서 이번 달 뭐가 문제고 뭐가 기회인지 문장으로 써줍니다. "
      "위험 시뮬레이션은 환율이 오르면, 원자재가 오르면 같은 시나리오를 미리 계산해보는 기능입니다. (2분)")

# ============ S8 송성근 — 알림·운영·감사 ============
s = add_slide()
header(s, "알림 · 운영 상태 · 감사 추적 — 서비스를 지키는 부분", 8, "담당: " + MEMBER_SONG)
img(s, "09_ops.png", Inches(0.5), Inches(1.55), Inches(6.6))
img(s, "15_notif_settings.png", Inches(7.3), Inches(1.55), Inches(5.6))
txt(s, Inches(0.5), Inches(5.85), Inches(6.6), Inches(0.3), [[("▲ 운영 상태 — 알림 발송 큐·수집기 7개·스케줄러를 한 화면에서 감시", 11, False, GRAY)]], align=PP_ALIGN.CENTER)
txt(s, Inches(7.3), Inches(5.35), Inches(5.6), Inches(0.3), [[("▲ 알림 설정 — 5가지 알림 종류, 이메일·카카오 채널 선택", 11, False, GRAY)]], align=PP_ALIGN.CENTER)
card(s, Inches(7.3), Inches(5.8), Inches(5.6), Inches(1.35), LIGHT,
     [("감사 추적 로그", 13, True, NAVY),
      ("누가·언제·무엇을 했는지 자동 기록 — 수정·삭제 불가", 11, False, DARK)],
     line_color=SKY)
notes(s, 8, "알림·운영·감사",
      MEMBER_SONG + "이 맡은 부분입니다. 알림은 위험, 중요 뉴스, 지표 변동, 분석 완료, 주간 요약 다섯 종류이고 이메일과 카카오로 보냅니다. "
      "왼쪽은 운영 상태 화면인데, 알림이 실제로 몇 건 발송됐는지, 수집기 7개가 잘 도는지 한눈에 보입니다. "
      "감사 추적 로그는 누가 언제 무엇을 했는지 시스템이 자동으로 기록하고, 관리자도 수정하거나 지울 수 없게 만들었습니다. "
      "그래서 숫자를 믿을 수 있습니다. (2분)")

# ============ S9 시연 영상 ============
s = add_slide()
header(s, "시연 영상 — 실제 서비스 조작 화면", 9, "전체 기능 15개 화면, 약 4분 30초 (음성 해설 포함)")
mp4 = ASSETS / "demo_video.mp4"
poster = ASSETS / "02_dashboard.png"
video_ok = False
if mp4.exists():
    try:
        s.shapes.add_movie(str(mp4), Inches(2.2), Inches(1.5), Inches(8.9), Inches(5.0),
                           poster_frame_image=str(poster) if poster.exists() else None,
                           mime_type="video/mp4")
        video_ok = True
    except Exception as e:
        print("movie embed fail:", str(e)[:60])
if not video_ok:
    img(s, "02_dashboard.png", Inches(2.2), Inches(1.5), Inches(8.9))
    txt(s, Inches(2.2), Inches(6.0), Inches(8.9), Inches(0.5),
        [[("(영상 파일: docs/ppt_assets_v3/demo_video.mp4 — 발표 시 별도 재생)", 13, True, RED)]], align=PP_ALIGN.CENTER)
txt(s, Inches(0.6), Inches(6.85), Inches(12.1), Inches(0.4),
    [[("영상 흐름: 로그인 → 대시보드 → 뉴스 → 금융지표 → 내부데이터 → 마감 → KPI → AI분석 → 전략회의실 → 시뮬레이션 → 의사결정 → 보고서 → 알림설정 → 감사로그 → 운영상태", 11, False, GRAY)]],
    align=PP_ALIGN.CENTER)
notes(s, 9, "시연 영상",
      "지금부터 실제 서비스를 조작하는 영상을 보여드리겠습니다. "
      "음성 해설이 포함되어 있고, 로그인부터 전체 기능 열네 개 화면을 순서대로 둘러봅니다. "
      "조작 화면 그대로 녹화한 것이라 편집 없는 실제 동작입니다. 시간이 짧으면 중간 주요 화면만 발췌해서 보여드려도 됩니다. (영상 약 4분)")

# ============ S10 마무리 ============
s = add_slide()
header(s, "마무리 — 숫자로 보는 dayribbon", 10)
nums = [
    ("105개", "서버 API", "화면 요청을 처리하는 문"),
    ("244개", "자동 검사", "배포 전 자동 테스트"),
    ("7개", "데이터 수집기", "뉴스·환율·금리 등 자동 수집"),
    ("13개", "화면", "대시보드부터 감사 로그까지"),
    ("2곳", "동시 운영", "Render + AWS EC2(HTTPS)"),
    ("0원", "운영 비용", "무료 티어·무료 플랜 활용"),
]
x, y = 0.6, 1.5
for i, (big, label, desc) in enumerate(nums):
    card(s, Inches(x), Inches(y), Inches(3.95), Inches(2.1), LIGHT,
         [(big, 30, True, BLUE), (label, 14, True, NAVY), (desc, 10, False, GRAY)],
         line_color=SKY)
    x += 4.15
    if i == 2:
        x = 0.6
        y = 3.85
card(s, Inches(0.6), Inches(6.2), Inches(12.1), Inches(0.85), NAVY,
     [("지금도 인터넷에서 돌고 있는 서비스입니다 — 질문 받겠습니다", 16, True, WHITE)])
notes(s, 10, "마무리",
      "숫자로 정리하면 서버 API 105개, 자동 테스트 244개, 수집기 7개, 화면 13개, "
      "Render와 AWS EC2 두 곳에서 동시 운영, 비용은 0원입니다. "
      "가장 크게 배운 것은 혼자였다면 못 만들었을 것을 역할을 나눠 완성했다는 것과, "
      "실제로 인터넷에 올라가 돌아가는 서비스를 만들었다는 점입니다. 질문 받겠습니다. (30초)")

prs.save(str(OUT))

# ============ 발표 대본 markdown ============
lines = ["# dayribbon 팀 통합 발표 대본 (15분)", "",
         "- 총 10장 / 15분 내외 / 시연 영상 약 1분 30초 포함", "- PPT 노트에도 동일한 대본이 들어 있습니다.", ""]
times = {1: "0:30", 2: "1:30", 3: "2:00", 4: "1:30", 5: "1:00", 6: "2:00", 7: "2:00", 8: "2:00", 9: "4:00", 10: "0:30"}
owners = {6: MEMBER_C, 7: MEMBER_AHN, 8: MEMBER_SONG}
for num, title, script in scripts:
    who = owners.get(num, "공통")
    lines.append("## 슬라이드 %d — %s (발표: %s / 목표 %s)" % (num, title, who, times.get(num, "")))
    lines.append("")
    lines.append(script)
    lines.append("")
lines.append("## 시간 배분 정리")
lines.append("")
lines.append("| 구간 | 내용 | 시간 | 발표자 |")
lines.append("|---|---|---|---|")
lines.append("| 1~4 | 소개·문제·구조·화면 | 5분 30초 | 공통(나눠서) |")
lines.append("| 5 | 역할 분담 | 1분 | 공통 |")
lines.append("| 6 | 내부 데이터 관리 | 2분 | " + MEMBER_C + " |")
lines.append("| 7 | 수집·AI 분석 | 2분 | " + MEMBER_AHN + " |")
lines.append("| 8 | 알림·운영·감사 | 2분 | " + MEMBER_SONG + " |")
lines.append("| 9 | 시연 영상 | 4분 (필요 시 발췌) | 공통 |")
lines.append("| 10 | 마무리 | 30초 | 공통 |")
lines.append("")
lines.append("**합계 약 15~17분** — 영상을 발췌 재생하면 15분 이내 / 질의응답은 별도")
lines.append("")
lines.append("## 예상 질문 대비 메모")
lines.append("")
lines.append("1. **AI는 진짜 AI인가?** — 종합 분석은 LLM을 연동했고, API 키가 없거나 실패하면 규칙 기반 분석으로 자동 전환됩니다. 화면에 어떤 엔진인지 표시됩니다.")
lines.append("2. **왜 서버가 두 곳인가?** — Render가 기본 운영이고 AWS EC2를 추가로 배포해 이중화했습니다. 예약 작업은 DB 잠금으로 한쪽만 실행됩니다.")
lines.append("3. **비용은?** — Render 무료 플랜, TiDB 무료 티어, AWS 무료 티어를 활용해 0원으로 운영 중입니다.")
lines.append("4. **감사 로그를 관리자가 지우면?** — 지울 수 없습니다. 시스템이 자동 기록하고 수정·삭제 경로를 아예 만들지 않았습니다.")
lines.append("5. **팀 협업은 어떻게?** — Git 브랜치를 나눠 작업하고, 병합 전 전체 테스트 244개를 통과해야 push하는 규칙을 지켰습니다.")
SCRIPT_MD.write_text("\n".join(lines), encoding="utf-8")
print("PPT_DONE", OUT.exists())
