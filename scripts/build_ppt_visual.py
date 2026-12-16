# -*- coding: utf-8 -*-
"""dayribbon 면접용 비주얼 PPT v2 — 쉬운 말, 겹침·잘림 없는 배치, 10장."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

BASE = Path(r"E:/송성근(심화)/dayribbon/dayribbon")
OUT = BASE / "docs" / "발표자료_dayribbon_면접용_비주얼_v2.pptx"
SCRIPT_MD = BASE / "docs" / "발표대본_dayribbon_비주얼.md"
ASSETS = BASE / "docs" / "ppt_assets"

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
    """도형 + 내부 텍스트를 한 번에 — 텍스트는 도형 안에 들어가 절대 겹치지 않음."""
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


def notes(slide, num, title, script):
    slide.notes_slide.notes_text_frame.text = script
    scripts.append((num, title, script))


# ============ S1 표지 ============
s = add_slide()
bg = slide_bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SW, SH)
bg.fill.solid()
bg.fill.fore_color.rgb = NAVY
bg.line.fill.background()
bg.shadow.inherit = False
txt(s, Inches(0.9), Inches(1.2), Inches(6.5), Inches(1.0), [[("dayribbon", 50, True, WHITE)]])
txt(s, Inches(0.95), Inches(2.3), Inches(6.3), Inches(1.5),
    [[("중소기업 사장님의 회사 데이터를", 19, False, SKY)],
     [("AI가 대신 읽어주는 서비스", 25, True, WHITE)]], space_after=5)
txt(s, Inches(0.95), Inches(5.9), Inches(6.3), Inches(1.2), [
    [("지금 인터넷에서 실제로 돌아가는 서비스입니다", 13, True, SKY)],
    [("발표자 송성근 — AI 연결 · 사업자 확인 · 알림 자동화 · 서버 운영 담당", 12, False, SKY)],
], space_after=6)
img(s, "02_dashboard.png", Inches(7.5), Inches(1.5), Inches(5.4))
notes(s, 1, "표지",
      "안녕하십니까, 송성근입니다. 제가 소개할 dayribbon은 중소기업 사장님의 회사 데이터를 AI가 대신 읽어주는 서비스입니다. "
      "오른쪽에 보이는 화면은 그림이 아니라 지금 인터넷에서 실제로 돌아가고 있는 서비스의 모습입니다. 실제로 작동하는 서비스라는 점이 이 발표의 출발점입니다.")

# ============ S2 왜 만들었나 ============
s = add_slide()
header(s, "왜 만들었을까요?", 2)
card(s, Inches(0.8), Inches(1.7), Inches(5.2), Inches(4.3), PINK_BG, [
    ("중소기업 사장님의 고민", 18, True, RED),
    ("", 5, False, DARK),
    ("가게 장부는 있습니다", 15, False, DARK),
    ("그런데 이걸 분석해줄", 15, False, DARK),
    ("사람이 없습니다", 15, False, DARK),
    ("", 5, False, DARK),
    ("전문가를 뽑자니 너무 비쌉니다", 14, False, GRAY),
])
arrow(s, Inches(6.25), Inches(3.4), Inches(0.8), Inches(0.9))
card(s, Inches(7.3), Inches(1.7), Inches(5.2), Inches(4.3), GREEN_BG, [
    ("dayribbon이 해결합니다", 18, True, GREEN),
    ("", 5, False, DARK),
    ("파일만 올리면", 15, False, DARK),
    ("AI가 알아서 분석하고", 16, True, DARK),
    ("위험하면 알려주고", 16, True, DARK),
    ("보고서까지 만들어 보내줍니다", 16, True, GREEN),
])
card(s, Inches(2.4), Inches(6.4), Inches(8.5), Inches(0.75), LIGHT, [
    ("한 달 운영 비용 0원 — 작은 회사도 부담 없이 쓸 수 있습니다", 13, True, BLUE),
])
notes(s, 2, "왜 만들었나",
      "먼저 왜 만들었는지 말씀드리겠습니다. 중소기업 사장님들은 장부는 있는데, 그걸 분석해줄 사람이 없습니다. 전문가를 뽑자니 비용이 너무 많이 듭니다. "
      "dayribbon은 이 문제를 풉니다. 파일만 올리면 AI가 알아서 분석하고, 위험이 보이면 알려주고, 보고서까지 만들어서 보내줍니다. "
      "그리고 한 달 운영 비용이 0원입니다. 어떻게 그게 가능한지는 뒤에서 말씀드리겠습니다.")

# ============ S3 어떻게 돌아가나 ============
s = add_slide()
header(s, "이 서비스는 이렇게 움직입니다", 3, "다섯 단계로 끝납니다")
flow = [
    ("① 올리기", "회사 장부 파일을\n올리면 자동 검사", BLUE),
    ("② 모으기", "뉴스와 경제 소식을\n자동으로 가져옴", SKY),
    ("③ 분석하기", "AI가 잘되는 점,\n위험한 점을 찾음", NAVY),
    ("④ 알리기", "위험하면 이메일,\n보고서도 자동 발송", ORANGE),
    ("⑤ 결정하기", "마지막 판단은\n사람이 직접", GREEN),
]
x = 0.45
for i, (t, d, c) in enumerate(flow):
    lines = [(t, 15, True, WHITE)] + [(ln, 11, False, WHITE) for ln in d.split("\n")]
    card(s, Inches(x), Inches(2.1), Inches(2.25), Inches(2.1), c, lines)
    if i < 4:
        arrow(s, Inches(x + 2.28), Inches(2.85), Inches(0.35), Inches(0.6), color=RGBColor(0xC9, 0xD3, 0xE0))
    x += 2.68
card(s, Inches(1.7), Inches(5.1), Inches(9.9), Inches(1.4), LIGHT, [
    ("가장 중요한 약속 — AI는 '이렇게 해보세요'라고 제안만 합니다", 15, True, NAVY),
    ("실제 결정은 항상 사람이 내립니다", 13, False, DARK),
])
notes(s, 3, "어떻게 돌아가나",
      "서비스는 다섯 단계로 움직입니다. 첫째, 사장님이 회사 장부 파일을 올리면 자동으로 검사합니다. 둘째, 뉴스와 경제 소식을 자동으로 가져와 붙입니다. "
      "셋째, AI가 뭐가 잘되고 있는지, 뭐가 위험한지 찾아냅니다. 넷째, 위험하면 이메일로 알려주고 보고서도 자동으로 보냅니다. "
      "다섯째, 마지막 판단은 사람이 합니다. 여기에 저희의 중요한 약속이 있습니다 — AI는 제안만 할 뿐, 결정은 언제나 사람이 내립니다.")

# ============ S4 실제 화면 — 대시보드 ============
s = add_slide()
header(s, "실제 화면입니다 — 지금 돌아가는 모습", 4)
img(s, "02_dashboard.png", Inches(0.7), Inches(1.45), Inches(8.7))
card(s, Inches(9.75), Inches(1.6), Inches(3.1), Inches(4.9), LIGHT, [
    ("이 화면에서 보이는 것", 14, True, NAVY),
    ("", 4, False, DARK),
    ("✓ 매출과 이익", 12.5, False, DARK),
    ("✓ 목표를 얼마나 채웠는지", 12.5, False, DARK),
    ("✓ AI가 정리한 한 줄 요약", 12.5, False, DARK),
    ("✓ 없는 데이터는 없다고 솔직하게 표시", 12, False, DARK),
    ("", 4, False, DARK),
    ("연습용 가짜가 아니라", 11.5, False, GRAY),
    ("진짜 운영 화면입니다", 13, True, BLUE),
])
notes(s, 4, "실제 화면 — 대시보드",
      "이것이 지금 실제로 돌아가고 있는 첫 화면입니다. 매출과 이익이 숫자로 보이고, 목표를 얼마나 채웠는지 그래프로 보입니다. "
      "한 가지 자랑하고 싶은 점은, 없는 데이터는 없다고 솔직하게 보여준다는 겁니다. 있는 척 꾸미지 않습니다. "
      "그리고 이 화면은 발표용으로 만든 가짜가 아니라, 실제로 인터넷에 올라가 있는 진짜 서비스입니다.")

# ============ S5 실제 화면 — 보고서/뉴스 ============
s = add_slide()
header(s, "매달 이런 보고서가 자동으로 만들어집니다", 5)
img(s, "05_reports.png", Inches(0.6), Inches(1.5), Inches(6.1))
img(s, "07_news.png", Inches(7.0), Inches(1.5), Inches(5.8))
txt(s, Inches(0.6), Inches(5.85), Inches(6.1), Inches(1.3), [
    [("월간 보고서 — 매출 숫자, 뉴스, AI 분석이 한 장에", 12.5, True, NAVY)],
    [("매달 알아서 만들어져서 이메일로 배달됩니다", 11.5, False, GRAY)],
], align=PP_ALIGN.CENTER, space_after=3)
txt(s, Inches(7.0), Inches(5.85), Inches(5.8), Inches(1.3), [
    [("세상 뉴스도 자동으로 모읍니다", 12.5, True, NAVY)],
    [("우리 회사에 영향 줄 소식을 AI가 함께 읽습니다", 11.5, False, GRAY)],
], align=PP_ALIGN.CENTER, space_after=3)
notes(s, 5, "실제 화면 — 보고서",
      "왼쪽은 매달 자동으로 만들어지는 월간 보고서입니다. 매출 숫자와, 그 달의 뉴스, 그리고 AI가 정리한 분석이 한 장에 담깁니다. "
      "이 보고서는 매달 알아서 만들어져서 이메일로 배달됩니다. 오른쪽은 분석 재료가 되는 뉴스를 자동으로 모으는 화면입니다. "
      "사장님은 아무것도 하지 않아도 매달 이런 보고서를 받아보게 됩니다.")

# ============ S6 안쪽 구조 ============
s = add_slide()
header(s, "안에서는 이렇게 연결되어 있습니다", 6, "어려운 용어 없이 그림으로만 설명합니다")
card(s, Inches(0.9), Inches(1.6), Inches(2.7), Inches(2.1), LIGHT, [
    ("화면", 19, True, NAVY),
    ("사장님이 보는", 12, False, DARK),
    ("그래프와 버튼들", 12, False, DARK),
], line_color=BLUE)
arrow(s, Inches(3.75), Inches(2.3), Inches(0.55), Inches(0.6))
card(s, Inches(4.45), Inches(1.6), Inches(2.7), Inches(2.1), BLUE, [
    ("서버", 19, True, WHITE),
    ("일을 처리하는 심부름꾼", 11.5, False, WHITE),
    ("(부품 105개)", 11, False, RGBColor(0xD5, 0xDF, 0xF5)),
])
arrow(s, Inches(7.3), Inches(2.3), Inches(0.55), Inches(0.6))
card(s, Inches(8.0), Inches(1.6), Inches(2.7), Inches(2.1), LIGHT, [
    ("저장소", 19, True, NAVY),
    ("데이터를 안전하게", 12, False, DARK),
    ("쌓아두는 금고", 12, False, DARK),
], line_color=BLUE)
img(s, "01_login.png", Inches(11.0), Inches(1.6), Inches(2.0))
txt(s, Inches(0.9), Inches(4.15), Inches(11), Inches(0.45),
    [[("밖의 서비스 6곳과도 연결됩니다 — 열쇠(비밀번호)는 서버에만 숨겨둡니다", 14, True, NAVY)]])
apis = ["국세청\n(진짜 회사 확인)", "AI\n(분석)", "이메일\n(알림 발송)", "뉴스\n(세상 소식)", "경제지표\n(나라 숫자)", "무역통계\n(수출입)"]
x = 0.9
for a in apis:
    lines = [(ln, 10 if i else 10.5, i == 0, BLUE if i == 0 else GRAY) for i, ln in enumerate(a.split("\n"))]
    card(s, Inches(x), Inches(4.7), Inches(1.9), Inches(0.95), WHITE, lines, line_color=BLUE)
    x += 2.05
card(s, Inches(1.7), Inches(6.15), Inches(9.9), Inches(1.0), LIGHT, [
    ("새 기능을 올리면 자동 검사 244개가 먼저 돌아갑니다 — 통과해야만 실제 서비스에 반영됩니다", 12.5, True, DARK),
])
notes(s, 6, "안쪽 구조",
      "안쪽 구조를 그림으로 보여드리겠습니다. 사장님이 보는 화면, 일을 처리하는 서버, 데이터를 쌓아두는 저장소 — 이렇게 세 층입니다. "
      "그리고 밖의 서비스 여섯 곳과 연결됩니다. 국세청에는 이 회사가 진짜 회사인지 확인하고, AI에게 분석을 부탁하고, 이메일로 알림을 보냅니다. "
      "중요한 점은 비밀번호 같은 열쇠를 서버에만 숨겨둬서 밖에 새어나가지 않는다는 겁니다. "
      "그리고 새 기능을 올릴 때는 자동 검사 244개가 먼저 돌아가서, 전부 통과해야만 실제 서비스에 반영됩니다.")

# ============ S7 제가 만든 부분 ============
s = add_slide()
header(s, "팀 프로젝트 — 이 3개는 제가 직접 만들었습니다", 7)
cards_data = [
    ("AI 분석 연결", "AI가 고장 나도\n서비스는 계속 돌아감", "대신 계산하는\n예비 엔진을 만들어서", BLUE),
    ("사업자 확인", "가짜 회사 가입을 막음", "국세청에 직접 물어보고\n중복 가입도 원천 차단", GREEN),
    ("알림·보고서 자동화", "위험하면 알아서 연락", "한글 보고서를 만들어\n이메일로 자동 발송", ORANGE),
]
x = 0.75
for title, line1, line2, c in cards_data:
    card(s, Inches(x), Inches(1.6), Inches(3.9), Inches(1.3), c, [(title, 18, True, WHITE)])
    card(s, Inches(x), Inches(3.05), Inches(3.9), Inches(2.4), LIGHT, [
        (line1.split("\n")[0], 14.5, True, DARK),
        (line1.split("\n")[1] if "\n" in line1 else "", 14.5, True, DARK),
        ("", 5, False, DARK),
        (line2.split("\n")[0], 12, False, GRAY),
        (line2.split("\n")[1] if "\n" in line2 else "", 12, False, GRAY),
    ])
    x += 4.3
card(s, Inches(1.7), Inches(5.9), Inches(9.9), Inches(1.1), WHITE, [
    ("팀원들은 자료 수집·입력 화면·겉모습 디자인을 맡았습니다", 13, False, GRAY),
    ("저는 여기에 서버 운영과 고장 수리까지 담당했습니다", 13.5, True, BLUE),
], line_color=BLUE)
notes(s, 7, "제가 만든 부분",
      "팀 프로젝트라서 제가 만든 부분을 정확히 말씀드리겠습니다. 세 가지입니다. "
      "첫째, AI 분석 연결입니다. AI는 언제든 고장 날 수 있는데, 그래도 서비스가 멈추지 않도록 대신 계산해주는 예비 엔진을 만들었습니다. "
      "둘째, 사업자 확인입니다. 가입할 때 국세청에 직접 물어봐서 진짜 회사인지 확인하고, 같은 회사가 두 번 가입하는 것도 막았습니다. "
      "셋째, 알림과 보고서 자동화입니다. 위험이 보이면 알아서 연락이 가고, 한글 보고서를 만들어 이메일로 보냅니다. "
      "팀원들은 자료 수집과 입력 화면, 디자인을 맡았고 저는 거기에 서버 운영과 고장 수리까지 담당했습니다.")

# ============ S8 고장 수리 이야기 ============
s = add_slide()
header(s, "서버가 하루 종일 멈췄던 날 — 어떻게 고쳤나", 8, "이 프로젝트에서 가장 많이 배운 순간입니다")
steps = [
    ("1", "갑자기 다운", "서버가 완전히\n멈춤", RED),
    ("2", "첫 추측", "자료가 겹쳐서?\n직접 확인 → 아님", GRAY),
    ("3", "두번째 추측", "기록이 꼬여서?\n전부 대조 → 아님", GRAY),
    ("4", "진짜 원인", "저장소 변경 순서가\n틀려서 부팅 실패", ORANGE),
    ("5", "수리 완료", "순서 바로잡고 복구\n자료 손실 0건", GREEN),
]
x = 0.5
for i, (n, t, d, c) in enumerate(steps):
    sh = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.6), Inches(1.55), Inches(0.95), Inches(0.95))
    sh.fill.solid()
    sh.fill.fore_color.rgb = c
    sh.line.fill.background()
    sh.shadow.inherit = False
    tf = sh.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = n
    r.font.size = Pt(20)
    r.font.bold = True
    r.font.name = FONT
    r.font.color.rgb = WHITE
    card(s, Inches(x), Inches(2.7), Inches(2.15), Inches(1.9), LIGHT, [
        (t, 13.5, True, NAVY),
        (d.split("\n")[0], 11, False, DARK),
        (d.split("\n")[1] if "\n" in d else "", 11, False, DARK),
    ])
    if i < 4:
        arrow(s, Inches(x + 2.2), Inches(1.85), Inches(0.35), Inches(0.4), color=RGBColor(0xC9, 0xD3, 0xE0))
    x += 2.58
card(s, Inches(1.3), Inches(5.2), Inches(10.7), Inches(1.5), LIGHT, [
    ("에러 기록이 없어도 — 추측하고, 직접 확인하고, 틀리면 지우고 — 끝까지 좁히면 원인이 나옵니다", 14.5, True, NAVY),
    ("고치는 동안 고객 자료는 한 건도 지워지지 않았습니다", 12.5, False, GREEN),
])
notes(s, 8, "고장 수리 이야기",
      "이 프로젝트에서 제일 많이 배운 이야기입니다. 어느 날 서버가 완전히 멈췄는데, 무엇이 잘못됐는지 기록조차 남아있지 않았습니다. "
      "저는 어림짐작으로 고치지 않고, 추측을 세운 다음 하나씩 직접 확인했습니다. 자료가 겹쳐서 그런가 — 직접 열어봤더니 아니었습니다. "
      "기록이 꼬였나 — 전부 맞춰봤더니 아니었습니다. "
      "그렇게 좁혀가다 찾은 진짜 원인은, 저장소를 바꾸는 작업의 순서가 틀려서 서버가 켜지지 못하고 있었던 겁니다. "
      "순서를 바로잡고 다시 올렸더니 살아났고, 고객 자료는 한 건도 지워지지 않았습니다. "
      "기록이 없는 고장을 확인으로 추적해간 이 경험은 어디에 가서든 써먹을 수 있는 제 무기입니다.")

# ============ S9 숫자로 보기 ============
s = add_slide()
header(s, "숫자로 정리하면", 9)
stats = [
    ("105개", "서버 부품\n(일 처리하는 문)", BLUE),
    ("26개", "화면\n(페이지 수)", BLUE),
    ("244개", "자동 검사\n전부 통과", GREEN),
    ("0건", "팀 합칠 때 충돌\n(파일 102개)", GREEN),
    ("0원", "한 달\n운영 비용", ORANGE),
    ("6곳", "밖의 서비스와\n연결", NAVY),
]
positions = [(0.8, 1.6), (4.95, 1.6), (9.1, 1.6), (0.8, 4.1), (4.95, 4.1), (9.1, 4.1)]
for (num, label, c), (px, py) in zip(stats, positions):
    lines = [(num, 40, True, c), ("", 4, False, DARK)] + [(ln, 12.5, False, DARK) for ln in label.split("\n")]
    card(s, Inches(px), Inches(py), Inches(3.85), Inches(2.25), WHITE, lines, line_color=c)
txt(s, Inches(0.8), Inches(6.75), Inches(11.7), Inches(0.5),
    [[("0원의 비결 — 무료로 쓸 수 있는 양을 미리 계산해서, 넘치기 전에 스스로 멈추는 안전장치를 만들었습니다", 12.5, True, BLUE)]], align=PP_ALIGN.CENTER)
notes(s, 9, "숫자로 보기",
      "숫자로 정리해보겠습니다. 서버 부품 105개, 화면 26개. 자동 검사 244개 전부 통과. "
      "팀원과 파일 102개를 합칠 때 충돌 0건 — 이건 미리 규칙을 정해두었기 때문입니다. "
      "한 달 운영 비용 0원. 무료로 쓸 수 있는 양을 미리 계산해서 넘치기 전에 스스로 멈추는 안전장치를 만들었기 때문에 가능합니다. "
      "밖의 서비스 6곳과 연결되어 있습니다.")

# ============ S10 마무리 ============
s = add_slide()
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SW, SH)
bg.fill.solid()
bg.fill.fore_color.rgb = NAVY
bg.line.fill.background()
bg.shadow.inherit = False
txt(s, Inches(0.9), Inches(0.7), Inches(11.5), Inches(0.7), [[("이 프로젝트에서 배운 세 가지", 27, True, WHITE)]])
lessons = [
    ("진짜 운영은 다르다", "내 컴퓨터에서 되던 게\n인터넷에서는 안 될 수 있다"),
    ("부족함은 설계로 채운다", "공짜라서 생기는 한계도\n미리 대비하면 해결된다"),
    ("함께 일하는 법", "규칙을 먼저 정하면\n파일 102개도 충돌 없이 합쳐진다"),
]
x = 0.9
for t, d in lessons:
    lines = [(t, 16, True, WHITE), ("", 5, False, WHITE)] + [(ln, 12, False, SKY) for ln in d.split("\n")]
    card(s, Inches(x), Inches(1.9), Inches(3.85), Inches(2.2), RGBColor(0x2A, 0x3D, 0x63), lines)
    x += 4.05
txt(s, Inches(0.9), Inches(4.9), Inches(11.5), Inches(2.0), [
    [("지금 바로 보여드릴 수 있습니다", 20, True, WHITE)],
    [("dayribbon-web.onrender.com — '대표' 버튼 한 번이면 전체 기능을 보실 수 있습니다", 13.5, False, SKY)],
    [("", 6, False, WHITE)],
    [("들어주셔서 감사합니다 — 궁금한 점을 물어봐주세요", 16, True, WHITE)],
], space_after=8)
notes(s, 10, "마무리",
      "마지막으로 배운 것 세 가지입니다. 첫째, 진짜 운영은 다릅니다 — 내 컴퓨터에서 되던 게 인터넷에서는 안 될 수 있다는 걸 고장 수리를 통해 배웠습니다. "
      "둘째, 부족함은 설계로 채울 수 있습니다 — 공짜라서 생기는 한계도 미리 대비하면 해결됩니다. "
      "셋째, 함께 일하는 법입니다 — 규칙을 먼저 정해두니 파일 102개를 합쳐도 충돌이 없었습니다. "
      "이 서비스는 지금 살아있습니다. 대표 버튼 한 번이면 바로 보여드릴 수 있습니다. 들어주셔서 감사합니다.")

prs.save(str(OUT))

md = ["# dayribbon 비주얼 발표 대본 v2 (10장 · 약 12~15분)", "",
      "> 어려운 말을 빼고, 처음 듣는 사람도 이해할 수 있게 만든 버전입니다.", ""]
for num, title, script in scripts:
    md.append("## 슬라이드 %d — %s" % (num, title))
    md.append("")
    md.append(script)
    md.append("")
md += [
    "---",
    "",
    "## 물어보면 이렇게 답하세요",
    "- AI가 진짜로 돌아가나요? — 연결은 실제로 되어 있고, 시연용 데이터는 예비 엔진(규칙으로 계산)이 처리합니다. 열쇠만 넣으면 바로 진짜 AI로 바뀝니다",
    "- 팀에서 뭘 했나요? — 슬라이드 7의 세 가지 + 서버 운영과 고장 수리",
    "- 왜 하루 동안 고장을 몰랐나요? — 공짜 서비스라 감시 장치가 약했습니다. 그래서 기록 없는 상태에서 추적하는 법을 배웠습니다",
]
SCRIPT_MD.write_text("\n".join(md), encoding="utf-8")
print("VISUAL_V2_DONE")
