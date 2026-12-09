# -*- coding: utf-8 -*-
"""dayribbon 면접·발표용 PPT 생성 — 15장 + 발표 대본(노트)."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

OUT = Path(r"E:/송성근(심화)/dayribbon/dayribbon/docs/발표자료_dayribbon_면접용.pptx")
ASSETS = Path(r"E:/송성근(심화)/dayribbon/dayribbon/docs/ppt_assets")

NAVY = RGBColor(0x1B, 0x2A, 0x4A)
BLUE = RGBColor(0x2E, 0x5E, 0xC4)
LIGHT = RGBColor(0xEE, 0xF2, 0xFA)
GRAY = RGBColor(0x55, 0x5F, 0x6E)
DARK = RGBColor(0x22, 0x28, 0x33)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ACCENT = RGBColor(0x3E, 0x8E, 0x5A)
RED = RGBColor(0xC0, 0x39, 0x2B)
FONT = "맑은 고딕"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
SW, SH = prs.slide_width, prs.slide_height


def add_slide():
    return prs.slides.add_slide(BLANK)


def box(slide, x, y, w, h, fill=None, line=False):
    from pptx.enum.shapes import MSO_SHAPE
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    sh.adjustments[0] = 0.06
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if not line:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = BLUE
        sh.line.width = Pt(1)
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
    bar = slide.shapes.add_shape(1, 0, 0, SW, Inches(0.12))
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()
    bar.shadow.inherit = False
    txt(slide, Inches(0.6), Inches(0.3), Inches(11), Inches(0.7), [[(title, 28, True, NAVY)]])
    if sub:
        txt(slide, Inches(0.62), Inches(0.95), Inches(11), Inches(0.4), [[(sub, 13, False, GRAY)]])
    txt(slide, SW - Inches(1.2), SH - Inches(0.5), Inches(0.9), Inches(0.35),
        [[("%d / 15" % num, 11, False, GRAY)]], align=PP_ALIGN.RIGHT)


def bullets(slide, x, y, w, h, items, size=15, gap=8):
    paras = []
    for lv, t, pre in items:
        indent = "    " * lv
        if pre:
            paras.append([(indent + "• ", size, False, BLUE), (pre, size, True, DARK), (t, size, False, DARK)])
        else:
            paras.append([(indent + "• " + t, size, False, DARK)])
    txt(slide, x, y, w, h, paras, space_after=gap)


def notes(slide, script):
    slide.notes_slide.notes_text_frame.text = script


def add_img(slide, name, x, y, w=None, h=None):
    p = ASSETS / name
    if not p.exists():
        box(slide, x, y, w or Inches(5), h or Inches(3), fill=LIGHT)
        txt(slide, x, y + Inches(1.2), w or Inches(5), Inches(0.4),
            [[("(화면 캡처: %s)" % name, 12, False, GRAY)]], align=PP_ALIGN.CENTER)
        return
    if w and h:
        slide.shapes.add_picture(str(p), x, y, w, h)
    elif w:
        slide.shapes.add_picture(str(p), x, y, width=w)
    else:
        slide.shapes.add_picture(str(p), x, y, height=h)


# ================= S1 표지 =================
s = add_slide()
bg = s.shapes.add_shape(1, 0, 0, SW, SH)
bg.fill.solid()
bg.fill.fore_color.rgb = NAVY
bg.line.fill.background()
bg.shadow.inherit = False
txt(s, Inches(1.0), Inches(2.0), Inches(11.3), Inches(1.2), [[("dayribbon", 54, True, WHITE)]])
txt(s, Inches(1.05), Inches(3.1), Inches(11), Inches(0.6),
    [[("AI 기반 중소기업 맞춤형 BI — 데이터로 읽는 경영의 리본", 20, False, RGBColor(0xBF, 0xD1, 0xF2))]])
txt(s, Inches(1.05), Inches(4.1), Inches(11), Inches(1.6), [
    [("팀 프로젝트 · 실제 운영 배포 서비스", 15, True, WHITE)],
    [("발표자: 송성근  |  담당: AI 분석 엔진 · 인증 · 보고서 자동화 · 운영 배포", 14, False, RGBColor(0xBF, 0xD1, 0xF2))],
    [("https://dayribbon-web.onrender.com", 13, False, RGBColor(0x9E, 0xB6, 0xE8))],
], space_after=10)
notes(s, "안녕하십니까. AI 기반 중소기업 맞춤형 BI 서비스, dayribbon 프로젝트를 발표할 송성근입니다. "
         "dayribbon은 데이터 분석 인력이 없는 중소기업도 내부 재무 데이터와 외부 경제 데이터를 결합해 AI 경영 분석을 받을 수 있게 만든 서비스입니다. "
         "단순히 코드만 작성한 것이 아니라, 실제로 클라우드에 배포해 지금도 운영되고 있는 서비스이며 화면에 보이는 주소로 직접 접속하실 수 있습니다. "
         "저는 이 프로젝트에서 AI 분석 엔진 연동, 사업자 인증, 보고서 자동화, 그리고 운영 배포를 담당했습니다.")

# ================= S2 프로젝트 개요 =================
s = add_slide()
header(s, "프로젝트 개요", 2)
bullets(s, Inches(0.6), Inches(1.2), Inches(6.4), Inches(5.6), [
    (0, "중소기업은 데이터 분석 전문 인력·비용 부족으로 데이터 기반 경영이 어려움", "문제 인식 — "),
    (0, "재무 데이터를 올리면 외부 경제·산업 데이터와 자동 결합해 AI가 분석·알림·보고서까지 제공", "해결 — "),
    (1, "성장 가능성 / 사업 방향성 / 위험 요소 3축 분석", ""),
    (1, "위험 감지 시 이메일 자동 알림 + 월간 PDF 보고서", ""),
    (0, "팀 프로젝트 — 역할 분담 후 기능별 개발, Git으로 통합", "진행 방식 — "),
    (0, "기획·분석 11/23~24 → 설계 11/25~27 → 구현 11/30~12/9 → 배포 12/10~17", "기간 — "),
    (0, "단순 시연용이 아닌 Render 클라우드에 실제 배포·운영", "결과 — "),
], size=15, gap=10)
box(s, Inches(7.4), Inches(1.3), Inches(5.3), Inches(5.4), fill=LIGHT)
txt(s, Inches(7.7), Inches(1.55), Inches(4.7), Inches(4.9), [
    [("핵심 수치", 17, True, NAVY)],
    [("백엔드 API 105개 엔드포인트", 14, False, DARK)],
    [("프론트엔드 화면 26개 페이지", 14, False, DARK)],
    [("DB 테이블 27개 · Alembic 마이그레이션", 14, False, DARK)],
    [("자동화 테스트 244건 전체 통과", 14, True, ACCENT)],
    [("외부 연동 API 6종", 14, False, DARK)],
    [("(국세청·Gemini·Resend·GDELT·ECOS·FRED)", 12, False, GRAY)],
    [("GitHub 브랜치 3개 운영 + CI", 14, False, DARK)],
], space_after=10)
notes(s, "dayribbon은 중소기업의 데이터 분석 접근성 문제를 해결하기 위해 기획했습니다. "
         "중소기업은 데이터를 갖고 있어도 분석할 사람이 없습니다. 그래서 재무 데이터만 올리면 외부 경제 데이터와 자동으로 결합하고, "
         "AI가 성장 가능성·사업 방향성·위험 요소를 분석해서 위험이 감지되면 이메일로 알리고 월간 보고서까지 만들어주는 서비스를 만들었습니다. "
         "기획부터 배포까지 약 4주, 팀 프로젝트로 진행했고 API 105개, 화면 26개, 테스트 244건 규모입니다. "
         "무엇보다 실제 클라우드에 배포해 운영 중이라는 점이 이 프로젝트의 가장 큰 특징입니다.")

# ================= S3 서비스 소개 =================
s = add_slide()
header(s, "서비스 전체 흐름", 3, "데이터 입력부터 경영 의사결정까지 — 하나의 파이프라인")
steps = [
    ("1. 데이터 입력", "재무·제품·거래처 데이터 직접 입력 또는 CSV 업로드 (자동 검증)"),
    ("2. 외부 데이터 결합", "뉴스(GDELT)·경제지표(ECOS/FRED)·관세·통계 자동 수집"),
    ("3. AI 경영 분석", "Gemini AI — 성장성·방향성·위험 3축 분석 + 근거 수치 제시"),
    ("4. 자동 알림·보고서", "위험 감지 시 이메일 알림, 월간 한글 PDF 보고서 자동 발송"),
    ("5. 의사결정 지원", "시나리오 시뮬레이션 → 분석 검토 → 사람이 최종 승인"),
]
y = 1.45
for i, (t, d) in enumerate(steps):
    box(s, Inches(0.7), Inches(y), Inches(11.9), Inches(1.0), fill=LIGHT if i % 2 == 0 else WHITE)
    txt(s, Inches(1.0), Inches(y + 0.08), Inches(3.2), Inches(0.5), [[(t, 16, True, BLUE)]])
    txt(s, Inches(4.2), Inches(y + 0.13), Inches(8.2), Inches(0.8), [[(d, 13.5, False, DARK)]])
    y += 1.12
txt(s, Inches(0.7), Inches(6.95), Inches(11.9), Inches(0.4),
    [[("※ AI는 제안만 하고 최종 의사결정은 항상 사람이 수행 — 설계 원칙으로 명문화", 12, True, ACCENT)]])
notes(s, "서비스 흐름을 말씀드리면, 사용자가 재무 데이터를 입력하거나 CSV로 올리면 자동 검증을 거쳐 저장됩니다. "
         "동시에 뉴스와 경제지표 같은 외부 데이터가 자동 수집되고, Gemini AI가 내부·외부 데이터를 함께 분석해 성장성·방향성·위험 요소를 수치 근거와 함께 제시합니다. "
         "위험이 감지되면 이메일로 즉시 알리고, 매달 한글 PDF 보고서가 자동 발송됩니다. "
         "마지막으로 중요한 설계 원칙 하나 — AI는 어디까지나 제안만 하고, 최종 의사결정은 반드시 사람이 하도록 시스템을 설계했습니다. "
         "분석 결과는 검토·승인 워크플로우를 거쳐야 확정됩니다.")

# ================= S4 아키텍처 =================
s = add_slide()
header(s, "시스템 아키텍처", 4)
box(s, Inches(0.7), Inches(1.3), Inches(3.6), Inches(1.5), fill=LIGHT)
txt(s, Inches(0.85), Inches(1.45), Inches(3.3), Inches(1.2), [
    [("Frontend", 16, True, NAVY)],
    [("React 18 + Vite", 12.5, False, DARK)],
    [("Tailwind v4 · Recharts", 12.5, False, DARK)],
    [("Render 정적 사이트", 11.5, False, GRAY)],
])
box(s, Inches(4.85), Inches(1.3), Inches(3.6), Inches(1.5), fill=BLUE)
txt(s, Inches(5.0), Inches(1.45), Inches(3.3), Inches(1.2), [
    [("Backend", 16, True, WHITE)],
    [("FastAPI + SQLAlchemy", 12.5, False, WHITE)],
    [("Alembic 마이그레이션", 12.5, False, WHITE)],
    [("Render Docker 컨테이너", 11.5, False, RGBColor(0xD5, 0xDF, 0xF5))],
])
box(s, Inches(9.0), Inches(1.3), Inches(3.6), Inches(1.5), fill=LIGHT)
txt(s, Inches(9.15), Inches(1.45), Inches(3.3), Inches(1.2), [
    [("Database", 16, True, NAVY)],
    [("TiDB (MySQL 호환)", 12.5, False, DARK)],
    [("테이블 27개", 12.5, False, DARK)],
    [("기업별 데이터 격리", 11.5, False, GRAY)],
])
txt(s, Inches(0.7), Inches(2.95), Inches(12), Inches(0.4),
    [[("HTTPS / JWT 인증  ───────────────►          SQL  ───────────────►", 12, False, GRAY)]])
txt(s, Inches(0.7), Inches(3.5), Inches(12), Inches(0.45),
    [[("외부 연동 API 6종 — 백엔드에서 서버 키로만 호출 (키 비노출)", 15, True, NAVY)]])
apis = [("국세청", "사업자 진위확인"), ("Gemini", "AI 경영 분석"), ("Resend", "이메일 발송"),
        ("GDELT", "글로벌 뉴스"), ("ECOS·FRED", "경제지표"), ("관세청·KOSIS", "무역·통계")]
x = 0.7
for name, desc in apis:
    box(s, Inches(x), Inches(4.05), Inches(1.95), Inches(1.05), fill=WHITE, line=True)
    txt(s, Inches(x + 0.12), Inches(4.15), Inches(1.75), Inches(0.9), [
        [(name, 13, True, BLUE)], [(desc, 10.5, False, GRAY)],
    ], space_after=2)
    x += 2.02
bullets(s, Inches(0.7), Inches(5.4), Inches(12), Inches(1.9), [
    (0, "APIRouter로 기능 분리(23개 라우터) — 팀원별 독립 개발 후 통합이 가능한 구조", "설계 포인트 — "),
    (0, "배포 시작 명령에 Alembic 마이그레이션 자동 적용 → 스키마 버전이 항상 코드와 일치", ""),
    (0, "CI(GitHub Actions)에서 테스트 244건 자동 실행 — 실패하면 병합 불가", ""),
], size=13.5, gap=7)
notes(s, "아키텍처는 React 프론트엔드, FastAPI 백엔드, TiDB 데이터베이스의 3계층이고 모두 Render 클라우드에서 운영됩니다. "
         "외부 API 6종을 연동하는데, 모든 API 키는 서버에만 두고 프론트엔드에는 노출되지 않습니다. "
         "설계에서 신경 쓴 부분은 세 가지입니다. 첫째, 라우터를 기능별로 분리해 팀원 각자가 독립적으로 개발하고 통합할 수 있게 했습니다. "
         "둘째, 배포 시 데이터베이스 마이그레이션이 자동 적용되도록 해서 스키마 불일치를 방지했고 — 이 부분은 뒤에서 말씀드릴 장애 해결 경험과 연결됩니다. "
         "셋째, GitHub Actions로 테스트 244건이 자동 실행되고 실패하면 병합되지 않습니다.")

# ================= S5 기술 스택 =================
s = add_slide()
header(s, "기술 스택과 선정 이유", 5, "유명해서가 아니라, 문제에 맞아서 선택했습니다")
rows = [
    ("FastAPI", "백엔드", "비동기 처리 + 자동 API 문서 — 외부 API 병렬 호출에 유리"),
    ("React 18 + Vite", "프론트엔드", "빠른 개발 피드백, 컴포넌트 재사용으로 팀 분업 용이"),
    ("SQLAlchemy+Alembic", "ORM/마이그레이션", "SQLite→TiDB 전환 대비 DB 추상화, 스키마 버전 관리"),
    ("TiDB Cloud", "데이터베이스", "MySQL 호환 분산 DB — 무료 티어로 실운영 가능"),
    ("Gemini API", "AI 분석", "무료 한도 내 한국어 분석 품질 우수, 사용량 관리 필수 설계"),
    ("Resend", "이메일", "API 기반 발송 — SMTP 설정 없이 Render에서 즉시 동작"),
    ("Render", "배포", "Blueprint 한 파일로 백엔드·프론트·환경변수를 코드로 관리"),
]
tbl_shape = s.shapes.add_table(len(rows) + 1, 3, Inches(0.7), Inches(1.5), Inches(11.9), Inches(5.3))
tbl = tbl_shape.table
tbl.columns[0].width = Inches(2.7)
tbl.columns[1].width = Inches(1.9)
tbl.columns[2].width = Inches(7.3)
for j, h in enumerate(["기술", "용도", "선정 이유"]):
    c = tbl.cell(0, j)
    c.text = h
    for p in c.text_frame.paragraphs:
        for r in p.runs:
            r.font.bold = True
            r.font.size = Pt(13)
            r.font.name = FONT
for i, (a, b_, c_) in enumerate(rows, start=1):
    for j, v in enumerate([a, b_, c_]):
        c = tbl.cell(i, j)
        c.text = v
        for p in c.text_frame.paragraphs:
            for r in p.runs:
                r.font.size = Pt(11.5)
                r.font.name = FONT
                if j == 0:
                    r.font.bold = True
notes(s, "기술 스택은 각각 이유가 있습니다. FastAPI는 외부 API를 병렬로 호출해야 해서 비동기가 강점이었고, "
         "ORM과 Alembic을 쓴 건 개발은 SQLite로 하되 운영은 TiDB로 전환하는 계획 때문이었습니다. 실제로 이 설계 덕분에 DB 전환이 코드 수정 없이 이뤄졌습니다. "
         "Gemini는 무료 한도가 있지만 사용량 관리를 직접 설계하면 충분히 운영 가능하다고 판단했고, 이 판단은 비용 0원으로 AI 기능을 운영하는 결과로 이어졌습니다. "
         "즉 유명한 기술이 아니라 문제에 맞는 기술을 골랐다는 점을 강조하고 싶습니다.")

# ================= S6 역할 분담 =================
s = add_slide()
header(s, "역할 분담 — 팀 프로젝트에서의 제 몫", 6, "본인 담당과 팀원 담당의 명확한 구분")
box(s, Inches(0.7), Inches(1.45), Inches(5.9), Inches(5.5), fill=BLUE)
txt(s, Inches(1.0), Inches(1.65), Inches(5.3), Inches(5.1), [
    [("본인 — 송성근", 18, True, WHITE)],
    [("AI 연동·인증·자동화·운영", 13, False, RGBColor(0xD5, 0xDF, 0xF5))],
    [("", 6, False, WHITE)],
    [("• Gemini AI 경영 분석 엔진 연동", 13.5, False, WHITE)],
    [("   토큰 사용량 관리·규칙 기반 폴백 설계", 12, False, RGBColor(0xD5, 0xDF, 0xF5))],
    [("• 국세청 사업자 진위확인 연동", 13.5, False, WHITE)],
    [("   중복 가입 차단·미승인 기업 접근 제한", 12, False, RGBColor(0xD5, 0xDF, 0xF5))],
    [("• Resend 이메일 + 한글 PDF 보고서", 13.5, False, WHITE)],
    [("   위험 알림·월간 보고서 자동 발송", 12, False, RGBColor(0xD5, 0xDF, 0xF5))],
    [("• 운영 배포·인프라 (Render/TiDB)", 13.5, False, WHITE)],
    [("   장애 원인 분석·복구, 마이그레이션 관리", 12, False, RGBColor(0xD5, 0xDF, 0xF5))],
], space_after=7)
box(s, Inches(6.85), Inches(1.45), Inches(5.8), Inches(5.5), fill=LIGHT)
txt(s, Inches(7.15), Inches(1.65), Inches(5.2), Inches(5.1), [
    [("팀원들", 18, True, NAVY)],
    [("데이터 수집·입력·프론트엔드", 13, False, GRAY)],
    [("", 6, False, DARK)],
    [("• 외부 데이터 수집기", 13.5, False, DARK)],
    [("   GDELT·ECOS·FRED·관세청·KOSIS", 12, False, GRAY)],
    [("• 내부 데이터 관리", 13.5, False, DARK)],
    [("   업로드·검증·직접 입력 화면", 12, False, GRAY)],
    [("• 전략 시뮬레이션·경영 분석 로직", 13.5, False, DARK)],
    [("   시나리오 영향 분석·의사결정 연동", 12, False, GRAY)],
    [("• 프론트엔드 UI·디자인", 13.5, False, DARK)],
    [("   대시보드 차트·화면 구성", 12, False, GRAY)],
], space_after=7)
notes(s, "팀 프로젝트에서 역할 분담은 명확했습니다. 저는 서버 쪽 핵심 연동 — Gemini AI 분석 엔진, 국세청 사업자 인증, 이메일·PDF 보고서 자동화, 그리고 운영 배포 전반을 담당했습니다. "
         "팀원들은 외부 데이터 수집기, 내부 데이터 입력·검증, 시뮬레이션 로직, 프론트엔드 디자인을 맡았습니다. "
         "이 슬라이드 이후로 나오는 기술 이야기는 모두 제가 직접 설계하고 구현한 부분입니다. "
         "다만 통합은 함께 했고, 브랜치 충돌 없이 100개가 넘는 파일을 병합한 협업 경험은 뒤에서 따로 말씀드리겠습니다.")

# ================= S7 본인1 Gemini =================
s = add_slide()
header(s, "담당 기능 ① — Gemini AI 경영 분석 엔진", 7)
bullets(s, Inches(0.6), Inches(1.25), Inches(6.6), Inches(5.7), [
    (0, "내부 재무 지표 + 외부 뉴스·경제 데이터를 프롬프트로 구성해 Gemini에 분석 요청", "구현 — "),
    (1, "성장 가능성 / 사업 방향성 / 위험 요소 3축 + 수치 근거 응답 구조화", ""),
    (0, "실제 기업 기밀정보는 전송하지 않음 — 지표·비율 위주로 최소화", "데이터 보호 — "),
    (0, "무료 API의 한계를 시스템 설계로 해결", "핵심 설계 — "),
    (1, "호출마다 토큰 사용량을 DB(LlmCall)에 기록·추적", ""),
    (1, "월간 토큰 예산 — 한도 도달 시 자동 차단", ""),
    (1, "429/5xx 시 지수 백오프 재시도 + 타임아웃 상한", ""),
    (1, "AI 실패 시 규칙 기반 분석으로 자동 전환 — 서비스 중단 없음", ""),
    (0, "프롬프트 인젝션 방어 — 외부 뉴스 속 악의적 지시문 차단", "보안 — "),
], size=14, gap=9)
box(s, Inches(7.5), Inches(1.35), Inches(5.1), Inches(5.5), fill=LIGHT)
txt(s, Inches(7.8), Inches(1.6), Inches(4.5), Inches(5.0), [
    [("왜 이 설계인가", 16, True, NAVY)],
    [("무료 AI API는 언제든 실패·한도 초과할 수 있다", 12.5, False, DARK)],
    [("→ AI는 '핵심'이지만 '단일 장애점'이 되면 안 된다", 12.5, True, DARK)],
    [("", 5, False, DARK)],
    [("그래서 AI가 실패하면:", 12.5, False, DARK)],
    [("규칙 기반 분석이 즉시 대체 동작", 12.5, True, ACCENT)],
    [("사용자는 서비스 중단을 모름", 12.5, False, DARK)],
    [("", 5, False, DARK)],
    [("면접 포인트", 14, True, BLUE)],
    [("'AI 연동'이 아니라 'AI를 운영 가능하게 만드는 엔지니어링'을 했습니다", 12.5, False, DARK)],
], space_after=8)
notes(s, "첫 번째 담당 기능은 Gemini AI 분석 엔진입니다. 내부 재무 데이터와 외부 뉴스를 결합해 성장성·방향성·위험을 분석합니다. "
         "여기서 제가 가장 신경 쓴 것은 AI 연동 자체가 아니라 운영 가능성입니다. 무료 AI API는 한도도 있고 언제든 실패할 수 있습니다. "
         "그래서 모든 호출의 토큰 사용량을 데이터베이스에 기록하고, 월간 예산을 넘으면 자동 차단하며, 실패 시에는 규칙 기반 분석으로 자동 전환되도록 설계했습니다. "
         "즉 AI가 죽어도 서비스는 죽지 않습니다. 외부 뉴스 텍스트에 악의적 지시가 들어있는 프롬프트 인젝션 공격도 차단합니다. "
         "이 부분은 면접에서 AI를 써봤다가 아니라 AI를 운영했습니다로 어필하는 포인트입니다.")

# ================= S8 본인2 국세청 =================
s = add_slide()
header(s, "담당 기능 ② — 국세청 사업자 진위확인 연동", 8)
bullets(s, Inches(0.6), Inches(1.25), Inches(6.6), Inches(5.7), [
    (0, "가입 기업이 실제 사업자인지 국세청 API로 검증", "목적 — "),
    (0, "상태조회 + 진위확인 2단계 검증", "구현 — "),
    (1, "사업자번호·대표자명·개업일자 3요소 일치 여부 확인", ""),
    (1, "실패 사유를 사용자에게 안내, 재인증 흐름 제공", ""),
    (0, "DB UNIQUE 제약으로 사업자번호 중복 등록 원천 차단", "무결성 — "),
    (1, "애플리케이션 검사만으론 부족 — 동시 요청 경쟁 조건까지 방어", ""),
    (0, "미승인 기업은 API 접근 자체가 차단 (UI 숨김이 아님)", "보안 — "),
    (0, "기존 운영 데이터는 legacy_granted로 승인 보존", "운영 배려 — "),
], size=14, gap=9)
box(s, Inches(7.5), Inches(1.35), Inches(5.1), Inches(5.5), fill=LIGHT)
txt(s, Inches(7.8), Inches(1.6), Inches(4.5), Inches(5.0), [
    [("설계 원칙", 16, True, NAVY)],
    [('"가짜 승인은 없다"', 15, True, DARK)],
    [("", 5, False, DARK)],
    [("검증 없이 승인 상태만 바꾸는", 12.5, False, DARK)],
    [("관리자 기능은 만들지 않음", 12.5, False, DARK)],
    [("", 5, False, DARK)],
    [("차단은 화면이 아니라 서버에서 —", 12.5, False, DARK)],
    [("미승인 기업의 API 호출은", 12.5, False, DARK)],
    [("프론트를 우회해도 403", 12.5, True, DARK)],
    [("", 5, False, DARK)],
    [("실제 공공기관 API를 운영 환경에", 12.5, True, BLUE)],
    [("연동한 실전 경험", 12.5, True, BLUE)],
], space_after=8)
notes(s, "두 번째는 국세청 사업자 진위확인입니다. 실제 사업자만 가입하도록 국세청 API로 사업자번호·대표자명·개업일자 3가지를 검증합니다. "
         "중요한 설계 결정이 두 가지 있습니다. 첫째, 중복 방지를 애플리케이션 검사에만 맡기지 않고 데이터베이스 UNIQUE 제약으로 원천 차단했습니다. "
         "동시에 두 요청이 들어오는 경쟁 조건까지 방어하려면 DB 제약이 유일한 답이기 때문입니다. "
         "둘째, 미승인 기업 차단을 화면에서 숨기는 게 아니라 서버에서 API 접근 자체를 막았습니다. "
         "화면은 언제든 우회할 수 있으니까요. 실제 공공기관 API를 운영 환경에 연동하고 검증까지 마친 실전 경험이라고 말씀드릴 수 있습니다.")

# ================= S9 본인3 Resend/PDF =================
s = add_slide()
header(s, "담당 기능 ③ — 이메일 알림 · 한글 PDF 보고서 자동화", 9)
bullets(s, Inches(0.6), Inches(1.25), Inches(6.6), Inches(5.7), [
    (0, "위험 분석 결과 감지 → 담당자에게 이메일 자동 발송", "알림 — "),
    (0, "한글 폰트 임베딩이 핵심인 PDF 보고서 생성", "보고서 — "),
    (1, "월간 경영 요약 + AI 분석 결과 반영", ""),
    (1, "PDF 첨부 이메일 발송 — Resend API", ""),
    (0, "스케줄러 기반 자동 실행 + 중복 발송 방지", "자동화 — "),
    (1, "동일 보고서 재발송 차단 — 발송 기록으로 검증하는 멱등 설계", ""),
    (0, "발송 이력 전체 DB 기록 — 감사 추적 가능", "추적 — "),
], size=14, gap=10)
box(s, Inches(7.5), Inches(1.35), Inches(5.1), Inches(5.5), fill=LIGHT)
txt(s, Inches(7.8), Inches(1.6), Inches(4.5), Inches(5.0), [
    [("숨은 기술 포인트", 16, True, NAVY)],
    [("", 5, False, DARK)],
    [("한글 PDF — 폰트 미포함 시", 12.5, False, DARK)],
    [("한글이 깨지는 문제를 폰트 임베딩으로 해결", 12.5, True, DARK)],
    [("", 5, False, DARK)],
    [("중복 발송 방지 — 스케줄러가", 12.5, False, DARK)],
    [("두 번 실행돼도 같은 보고서는", 12.5, False, DARK)],
    [("한 번만 발송되는 멱등 설계", 12.5, True, DARK)],
    [("", 5, False, DARK)],
    [("발송 이력 32건 DB 기록 확인 —", 12.5, False, ACCENT)],
    [("실제 운영에서 동작 검증됨", 12.5, True, ACCENT)],
], space_after=8)
notes(s, "세 번째는 알림·보고서 자동화입니다. AI가 위험을 감지하면 담당자에게 자동으로 이메일이 가고, 매달 한글 PDF 보고서가 첨부 발송됩니다. "
         "숨은 기술 포인트가 두 개 있습니다. 첫째, 한글 PDF는 폰트를 임베딩하지 않으면 글자가 다 깨지는데 이를 직접 해결했습니다. "
         "둘째, 중복 발송 방지입니다. 스케줄러가 실수로 두 번 실행되어도 같은 보고서는 한 번만 발송되는 멱등 설계를 적용했고, 발송 이력은 전부 DB에 기록해 감사 추적이 가능합니다. "
         "실제 운영 데이터베이스에서 발송 이력 32건을 확인했습니다.")

# ================= S10 문제 해결 =================
s = add_slide()
header(s, "문제 해결 — 24시간 운영 다운 추적기", 10, "이 프로젝트에서 가장 성장한 순간입니다")
steps = [
    ("증상", "백엔드 완전 무응답 — health check조차 응답 없음, 서비스 전면 중단 24시간", GRAY),
    ("가설 1", "중복 사업자번호가 마이그레이션 중단시켰을 것 → 운영 DB 직접 조회: 중복 0건, 기각", GRAY),
    ("가설 2", "Alembic 버전 테이블 불일치 → 마이그레이션 체인 전체와 운영 스키마 대조: 정상, 기각", GRAY),
    ("근본 원인", "마이그레이션이 NOT NULL 컬럼에 NULL 값을 먼저 쓰고 nullable 변경은 나중에 실행 — 순서 오류로 배포 때마다 실패, 서버 부팅 불가", RED),
    ("해결", "마이그레이션 실행 순서 수정 → 운영 TiDB에 직접 적용 검증 → 재배포, health 200 복구 · 데이터 손실 0건", ACCENT),
]
y = 1.35
for t, d, c in steps:
    box(s, Inches(0.7), Inches(y), Inches(11.9), Inches(0.95), fill=WHITE, line=True)
    txt(s, Inches(1.0), Inches(y + 0.1), Inches(2.1), Inches(0.6), [[(t, 15, True, c if c != GRAY else NAVY)]])
    txt(s, Inches(3.1), Inches(y + 0.12), Inches(9.3), Inches(0.75), [[(d, 12.5, False, DARK)]])
    y += 1.08
txt(s, Inches(0.7), Inches(6.85), Inches(11.9), Inches(0.5),
    [[("교훈 — 로그가 없어도 가설을 세우고 검증으로 좁혀가면 원인에 도달한다 / 운영 데이터는 단 한 건도 손실되지 않았습니다", 13, True, BLUE)]])
notes(s, "이 프로젝트에서 가장 어려웠고 가장 성장한 경험입니다. 어느 날 운영 서버가 완전히 다운됐습니다. 로그조차 확인이 어려운 상황이었습니다. "
         "저는 가설을 세우고 하나씩 검증했습니다. 첫 번째 가설, 중복 데이터가 마이그레이션을 막았을 것 — 운영 DB를 직접 조회해 기각했습니다. "
         "두 번째 가설, 버전 관리 테이블 불일치 — 스키마 전체를 대조해 기각했습니다. "
         "마침내 찾은 근본 원인은, 데이터베이스 마이그레이션 스크립트가 아직 NULL을 허용하지 않는 컬럼에 NULL 값을 먼저 쓰고, NULL 허용 변경을 나중에 실행하는 순서 오류였습니다. "
         "배포할 때마다 마이그레이션이 실패해 서버가 아예 시작되지 않았던 겁니다. "
         "순서를 수정하고 운영 DB에 직접 적용해 검증한 뒤 재배포해 복구했고, 사용자 데이터는 한 건도 손실되지 않았습니다. "
         "로그 없는 장애를 가설과 검증으로 추적한 경험은 어디서든 통할 거라 생각합니다.")

# ================= S11 팀 협업 =================
s = add_slide()
header(s, "팀 협업 — Git으로 증명하는 협업 프로세스", 11)
bullets(s, Inches(0.6), Inches(1.25), Inches(6.6), Inches(5.7), [
    (0, "final-pj(개인) / develop(팀 통합) / main(배포) 3단 브랜치", "브랜치 전략 — "),
    (0, "팀 협업 Git 규칙 9개를 문서화해 모든 도구에 공통 적용", "규칙 문서화 — "),
    (1, "작업 전 fetch 필수 / push 전 테스트 통과 필수 / force push 금지", ""),
    (0, "팀원 대규모 병합 — 102개 파일 변경, 충돌 0건", "통합 실적 — "),
    (1, "양쪽 기능 모두 보존하는 병합 원칙으로 수행", ""),
    (0, "테스트 244건 통과 후에만 push — 깨진 코드 공유 없음", "품질 게이트 — "),
    (0, "병합 후 테스트가 238→244건으로 증가 — 팀원 기능 포함 회귀 검증", ""),
], size=14, gap=10)
box(s, Inches(7.5), Inches(1.35), Inches(5.1), Inches(5.5), fill=LIGHT)
txt(s, Inches(7.8), Inches(1.6), Inches(4.5), Inches(5.0), [
    [("협업에서 배운 것", 16, True, NAVY)],
    [("", 5, False, DARK)],
    [("갈등은 코드 충돌이 아니라", 12.5, False, DARK)],
    [("규칙이 없을 때 생긴다", 12.5, True, DARK)],
    [("", 5, False, DARK)],
    [("규칙을 먼저 합의하고 문서로 남기면", 12.5, False, DARK)],
    [("병합은 두렵지 않다", 12.5, False, DARK)],
    [("", 5, False, DARK)],
    [("102개 파일 무충돌 병합은", 12.5, False, BLUE)],
    [("운이 아니라 프로세스의 결과", 12.5, True, BLUE)],
], space_after=8)
notes(s, "협업 이야기입니다. 저희는 개인 브랜치, 팀 통합 브랜치, 배포 브랜치 3단계로 운영했고, 협업 규칙 9개를 문서화했습니다. "
         "작업 전 최신화, push 전 테스트 통과, force push 금지 같은 규칙들입니다. "
         "결과가 말해줍니다 — 팀원의 대규모 작업 102개 파일을 병합했을 때 충돌이 0건이었습니다. 이건 운이 아니라 브랜치 분리와 규칙의 결과입니다. "
         "병합 후 테스트가 244건으로 늘어난 것도 팀원이 작성한 테스트까지 함께 돌아간다는 뜻이고, 저는 깨진 코드는 절대 공유 브랜치에 올리지 않는 원칙을 지켰습니다. "
         "협업은 기술이 아니라 프로세스라는 걸 배웠습니다.")

# ================= S12 화면1 =================
s = add_slide()
header(s, "실제 화면 ① — 로그인 · 대시보드", 12, "지금 운영 중인 서비스의 실제 화면입니다")
add_img(s, "01_login.png", Inches(0.6), Inches(1.5), w=Inches(5.9))
add_img(s, "02_dashboard.png", Inches(6.8), Inches(1.5), w=Inches(5.9))
txt(s, Inches(0.6), Inches(5.95), Inches(5.9), Inches(0.8),
    [[("로그인 — 권한별 데모 원클릭 로그인 (발표용)", 12, False, GRAY)]], align=PP_ALIGN.CENTER)
txt(s, Inches(6.8), Inches(5.95), Inches(5.9), Inches(0.8),
    [[("경영 대시보드 — 핵심 지표·차트 시각화", 12, False, GRAY)]], align=PP_ALIGN.CENTER)
notes(s, "여기서부터는 실제 운영 화면입니다. 왼쪽은 로그인 화면으로, 면접에서 바로 시연할 수 있도록 권한별 원클릭 로그인을 만들어뒀습니다. "
         "오른쪽은 대시보드로 재무 지표와 차트가 시각화됩니다. "
         "시연을 원하시면 지금 바로 접속해서 보여드릴 수 있습니다 — 실제 배포된 서비스이기 때문입니다.")

# ================= S13 화면2 =================
s = add_slide()
header(s, "실제 화면 ② — 보고서 · 데이터 관리 · 뉴스", 13)
add_img(s, "05_reports.png", Inches(0.45), Inches(1.5), w=Inches(4.1))
add_img(s, "06_internal.png", Inches(4.7), Inches(1.5), w=Inches(4.1))
add_img(s, "07_news.png", Inches(8.95), Inches(1.5), w=Inches(4.1))
txt(s, Inches(0.45), Inches(6.0), Inches(4.1), Inches(0.7),
    [[("월간 보고서 — AI 분석 결과 반영", 12, False, GRAY)]], align=PP_ALIGN.CENTER)
txt(s, Inches(4.7), Inches(6.0), Inches(4.1), Inches(0.7),
    [[("내부 데이터 관리", 12, False, GRAY)]], align=PP_ALIGN.CENTER)
txt(s, Inches(8.95), Inches(6.0), Inches(4.1), Inches(0.7),
    [[("외부 뉴스·산업 동향 수집", 12, False, GRAY)]], align=PP_ALIGN.CENTER)
notes(s, "왼쪽은 월간 경영 보고서입니다 — 매출·영업이익 지표와 함께 AI 분석 결과(성장·방향성·위험)가 근거 수치와 함께 반영되어 있습니다. "
         "가운데는 내부 데이터 관리, 오른쪽은 외부 뉴스 수집 화면입니다. 모두 실제 운영 서비스에서 캡처한 화면입니다.")

# ================= S14 품질/보안 =================
s = add_slide()
header(s, "품질과 보안 — 테스트로 증명합니다", 14)
cards = [
    ("자동화 테스트 244건", "pytest — API·권한·격리·인젝션 방어까지 전체 통과, CI 자동 실행"),
    ("RBAC 4단계 권한", "VIEWER<MEMBER<ADMIN<OWNER — 서버 레벨 강제, VIEWER 수정 시 403"),
    ("기업별 데이터 격리", "다른 기업 데이터 접근 차단을 테스트로 검증 — IDOR 방어"),
    ("프롬프트 인젝션 방어", "외부 입력의 AI 지시문 차단 — AI 시대의 새로운 보안 위협 대응"),
]
y = 1.45
for t, d in cards:
    box(s, Inches(0.7), Inches(y), Inches(11.9), Inches(1.15), fill=LIGHT)
    txt(s, Inches(1.0), Inches(y + 0.12), Inches(3.9), Inches(0.9), [[(t, 15.5, True, NAVY)]])
    txt(s, Inches(5.0), Inches(y + 0.15), Inches(7.4), Inches(0.9), [[(d, 12.5, False, DARK)]])
    y += 1.3
txt(s, Inches(0.7), Inches(6.85), Inches(11.9), Inches(0.5),
    [[('"동작한다"와 "검증됐다"는 다릅니다 — 모든 핵심 보안 규칙은 테스트 코드로 존재합니다', 13, True, BLUE)]])
notes(s, "품질과 보안입니다. 자동화 테스트 244건이 전체 통과하고, GitHub Actions에서 자동 실행됩니다. "
         "권한은 4단계인데 중요한 건 서버 레벨에서 강제된다는 점입니다. 읽기 전용 계정이 수정 API를 호출하면 403으로 차단됩니다. "
         "다른 기업의 데이터에 접근하지 못하는 격리도 테스트로 검증했고, AI 시대의 새로운 위협인 프롬프트 인젝션 방어까지 테스트에 포함되어 있습니다. "
         "저는 동작한다와 검증됐다는 다르다고 생각하고, 검증은 코드로 남겨야 한다고 생각합니다.")

# ================= S15 마무리 =================
s = add_slide()
bg = s.shapes.add_shape(1, 0, 0, SW, SH)
bg.fill.solid()
bg.fill.fore_color.rgb = NAVY
bg.line.fill.background()
bg.shadow.inherit = False
txt(s, Inches(0.9), Inches(0.7), Inches(11.5), Inches(0.7), [[("배운 점과 마무리", 30, True, WHITE)]])
txt(s, Inches(0.95), Inches(1.7), Inches(11.4), Inches(3.6), [
    [("운영해본 사람만 아는 것들이 있습니다", 17, True, RGBColor(0xBF, 0xD1, 0xF2))],
    [("", 6, False, WHITE)],
    [("• 개발 환경에서 통과한 코드도 운영에서는 실패할 수 있다 — 배포 검증은 운영 DB 기준으로", 14, False, WHITE)],
    [("• 무료 API의 한계는 비용이 아니라 설계로 해결할 수 있다", 14, False, WHITE)],
    [("• 협업은 기술이 아니라 프로세스 — 규칙 문서화가 충돌을 없앤다", 14, False, WHITE)],
    [("• 테스트는 비용이 아니라 자신감 — 244건의 테스트가 있어야 리팩터링이 두렵지 않다", 14, False, WHITE)],
], space_after=9)
txt(s, Inches(0.95), Inches(5.5), Inches(11.4), Inches(1.6), [
    [("라이브 데모 — https://dayribbon-web.onrender.com", 16, True, WHITE)],
    [("로그인 페이지의 '대표' 버튼 클릭 한 번으로 전체 기능을 시연해 드릴 수 있습니다", 13, False, RGBColor(0xBF, 0xD1, 0xF2))],
    [("질문을 받겠습니다. 감사합니다.", 15, True, WHITE)],
], space_after=8)
notes(s, "마무리입니다. 이 프로젝트로 저는 운영해본 사람만 아는 것들을 배웠습니다. "
         "개발 환경에서 되는 코드가 운영에서 실패할 수 있다는 것, 무료 API의 한계를 설계로 극복하는 방법, 협업은 프로세스라는 것, 그리고 테스트가 주는 자신감입니다. "
         "화면의 주소로 지금 바로 라이브 데모가 가능합니다. 로그인 페이지에서 대표 버튼 한 번이면 전체 기능을 보여드릴 수 있습니다. "
         "긴 시간 경청해주셔서 감사합니다. 질문을 받겠습니다.")

prs.save(str(OUT))
print("PPT_SAVED", OUT)
