import os
import re
import zipfile
import xml.etree.ElementTree as ET
from math import ceil

DOCS_DIR = r"E:/송성근(심화)/dayribbon/docs"
PROJECT_ROOT = r"E:/송성근(심화)/dayribbon/dayribbon"
ARTIFACT_DIR = os.path.join(DOCS_DIR, "산출물")
LOG_DIR = os.path.join(DOCS_DIR, "진행일지")

NS = {
    "ha": "http://www.hancom.co.kr/hwpml/2011/app",
    "hp": "http://www.hancom.co.kr/hwpml/2011/paragraph",
    "hp10": "http://www.hancom.co.kr/hwpml/2016/paragraph",
    "hs": "http://www.hancom.co.kr/hwpml/2011/section",
    "hc": "http://www.hancom.co.kr/hwpml/2011/core",
    "hh": "http://www.hancom.co.kr/hwpml/2011/head",
    "hhs": "http://www.hancom.co.kr/hwpml/2011/history",
    "hm": "http://www.hancom.co.kr/hwpml/2011/master-page",
    "hpf": "http://www.hancom.co.kr/schema/2011/hpf",
    "dc": "http://purl.org/dc/elements/1.1/",
    "opf": "http://www.idpf.org/2007/opf/",
    "ooxmlchart": "http://www.hancom.co.kr/hwpml/2016/ooxmlchart",
    "epub": "http://www.idpf.org/2007/ops",
    "config": "urn:oasis:names:tc:opendocument:xmlns:config:1.0",
}
for prefix, uri in NS.items():
    ET.register_namespace(prefix, uri)

def qn(prefix, tag):
    return "{%s}%s" % (NS[prefix], tag)

def clean_text(value):
    if value is None:
        return ""
    text = str(value)
    text = text.replace("**", "").replace("`", "")
    text = text.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    return text.strip()

def make_run(parent, text, char_pr="0"):
    run = ET.SubElement(parent, qn("hp", "run"), {"charPrIDRef": char_pr})
    t = ET.SubElement(run, qn("hp", "t"))
    if text:
        t.text = text
    return run

def make_para(text="", char_pr="0", para_pr="2", page_break=False):
    p = ET.Element(qn("hp", "p"), {
        "id": "0",
        "paraPrIDRef": para_pr,
        "styleIDRef": "0",
        "pageBreak": "1" if page_break else "0",
        "columnBreak": "0",
        "merged": "0",
    })
    make_run(p, clean_text(text), char_pr)
    return p

def estimate_lines(text, width):
    text = clean_text(text)
    if not text:
        return 1
    count = 0
    chars_per_line = max(8, int(width / 930))
    for line in text.splitlines() or [""]:
        visual_len = 0
        for ch in line:
            visual_len += 1 if ord(ch) > 127 else 0.55
        count += max(1, ceil(visual_len / chars_per_line))
    return count

def make_table(rows, widths=None, table_id=2000, header=True, total_width=51024):
    if not rows:
        return make_para("")
    col_count = max(len(r) for r in rows)
    if widths is None:
        widths = [total_width // col_count] * col_count
    widths = widths[:col_count]
    if len(widths) < col_count:
        widths.extend([total_width - sum(widths)] * (col_count - len(widths)))
    widths[-1] += total_width - sum(widths)

    normalized = []
    for row in rows:
        normalized.append([clean_text(row[i]) if i < len(row) else "" for i in range(col_count)])

    row_heights = []
    for row in normalized:
        max_lines = 1
        for idx, cell in enumerate(row):
            max_lines = max(max_lines, estimate_lines(cell, widths[idx]))
        row_heights.append(max(1500, 1050 * max_lines + 450))
    total_height = sum(row_heights)

    tbl = ET.Element(qn("hp", "tbl"), {
        "id": str(table_id), "zOrder": "0", "numberingType": "TABLE",
        "textWrap": "TOP_AND_BOTTOM", "textFlow": "BOTH_SIDES", "lock": "0",
        "dropcapstyle": "None", "pageBreak": "CELL", "repeatHeader": "1" if header else "0",
        "rowCnt": str(len(normalized)), "colCnt": str(col_count), "cellSpacing": "0",
        "borderFillIDRef": "3", "noAdjust": "0",
    })
    ET.SubElement(tbl, qn("hp", "sz"), {
        "width": str(total_width), "widthRelTo": "ABSOLUTE",
        "height": str(total_height), "heightRelTo": "ABSOLUTE", "protect": "0",
    })
    ET.SubElement(tbl, qn("hp", "pos"), {
        "treatAsChar": "1", "affectLSpacing": "0", "flowWithText": "1", "allowOverlap": "0",
        "holdAnchorAndSO": "0", "vertRelTo": "PARA", "horzRelTo": "COLUMN",
        "vertAlign": "TOP", "horzAlign": "LEFT", "vertOffset": "0", "horzOffset": "0",
    })
    ET.SubElement(tbl, qn("hp", "outMargin"), {"left": "0", "right": "0", "top": "0", "bottom": "0"})
    ET.SubElement(tbl, qn("hp", "inMargin"), {"left": "510", "right": "510", "top": "141", "bottom": "141"})

    for r_idx, row in enumerate(normalized):
        tr = ET.SubElement(tbl, qn("hp", "tr"))
        for c_idx, cell in enumerate(row):
            is_header = header and r_idx == 0
            tc = ET.SubElement(tr, qn("hp", "tc"), {
                "name": "", "header": "1" if is_header else "0", "hasMargin": "0",
                "protect": "0", "editable": "0", "dirty": "0",
                "borderFillIDRef": "5" if is_header else "3",
            })
            sub = ET.SubElement(tc, qn("hp", "subList"), {
                "id": "", "textDirection": "HORIZONTAL", "lineWrap": "BREAK", "vertAlign": "CENTER",
                "linkListIDRef": "0", "linkListNextIDRef": "0", "textWidth": "0", "textHeight": "0",
                "hasTextRef": "0", "hasNumRef": "0",
            })
            lines = cell.splitlines() if cell else [""]
            for line in lines:
                sub.append(make_para(line, "1" if is_header else "0", "3" if is_header else "2"))
            ET.SubElement(tc, qn("hp", "cellAddr"), {"colAddr": str(c_idx), "rowAddr": str(r_idx)})
            ET.SubElement(tc, qn("hp", "cellSpan"), {"colSpan": "1", "rowSpan": "1"})
            ET.SubElement(tc, qn("hp", "cellSz"), {"width": str(widths[c_idx]), "height": str(row_heights[r_idx])})
            ET.SubElement(tc, qn("hp", "cellMargin"), {"left": "510", "right": "510", "top": "141", "bottom": "141"})
    return tbl

def table_paragraph(rows, widths=None, table_id=2000, header=True, total_width=51024):
    p = ET.Element(qn("hp", "p"), {
        "id": "0", "paraPrIDRef": "0", "styleIDRef": "0",
        "pageBreak": "0", "columnBreak": "0", "merged": "0",
    })
    run = ET.SubElement(p, qn("hp", "run"), {"charPrIDRef": "0"})
    run.append(make_table(rows, widths, table_id, header, total_width=total_width))
    ET.SubElement(run, qn("hp", "t"))
    return p

def parse_markdown_blocks(md):
    lines = md.strip("\n").splitlines()
    blocks = []
    i = 0
    in_code = False
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            i += 1
            continue
        if in_code:
            if stripped:
                blocks.append(("pre", line.rstrip()))
            i += 1
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            rows = []
            for tl in table_lines:
                cells = [clean_text(c) for c in tl.strip("|").split("|")]
                if all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells):
                    continue
                rows.append(cells)
            if rows:
                blocks.append(("table", rows))
            continue
        if not stripped:
            blocks.append(("blank", ""))
        elif stripped.startswith("### "):
            blocks.append(("h3", clean_text(stripped[4:])))
        elif stripped.startswith("## "):
            blocks.append(("h2", clean_text(stripped[3:])))
        elif stripped.startswith("# "):
            blocks.append(("h1", clean_text(stripped[2:])))
        elif stripped.startswith("- "):
            blocks.append(("bullet", clean_text(stripped[2:])))
        else:
            blocks.append(("para", clean_text(stripped)))
        i += 1
    compact = []
    previous_blank = False
    for block in blocks:
        if block[0] == "blank":
            if not previous_blank:
                compact.append(block)
            previous_blank = True
        else:
            compact.append(block)
            previous_blank = False
    return compact

def append_markdown(root, md, first_page_break=False, table_id_start=2000, total_width=51024):
    blocks = parse_markdown_blocks(md)
    table_id = table_id_start
    first_content = True
    for kind, value in blocks:
        if kind == "blank":
            root.append(make_para("", "0", "0"))
            continue
        pb = first_page_break and first_content
        if kind == "h1":
            root.append(make_para(value, "3", "1", pb))
        elif kind == "h2":
            root.append(make_para(value, "3", "2", pb))
        elif kind == "h3":
            root.append(make_para(value, "1", "2", pb))
        elif kind == "bullet":
            root.append(make_para("• " + value, "0", "2", pb))
        elif kind == "pre":
            root.append(make_para(value, "0", "2", pb))
        elif kind == "table":
            root.append(table_paragraph(value, table_id=table_id, total_width=total_width))
            table_id += 1
        else:
            root.append(make_para(value, "0", "0", pb))
        first_content = False
    return table_id

def xml_bytes(root):
    return b'<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>' + ET.tostring(root, encoding="utf-8", short_empty_elements=True)

def update_content_hpf(data, title):
    try:
        text = data.decode("utf-8")
        text = re.sub(r"<opf:title>.*?</opf:title>", "<opf:title>" + title + "</opf:title>", text, count=1)
        return text.encode("utf-8")
    except Exception:
        return data

def write_hwpx(src, dst, section_root, title, header_bytes=None, preview_text=""):
    section_data = xml_bytes(section_root)
    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(dst, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "Contents/section0.xml":
                data = section_data
            elif item.filename == "Contents/header.xml" and header_bytes is not None:
                data = header_bytes
            elif item.filename == "Contents/content.hpf":
                data = update_content_hpf(data, title)
            elif item.filename == "Preview/PrvText.txt":
                data = preview_text[:4000].encode("utf-8")
            zout.writestr(item, data)

def strip_linesegarray(root):
    for p in root.iter(qn("hp", "p")):
        for child in list(p):
            if child.tag == qn("hp", "linesegarray"):
                p.remove(child)

def load_section(path):
    with zipfile.ZipFile(path) as z:
        return ET.fromstring(z.read("Contents/section0.xml"))

def load_bytes(path, name):
    with zipfile.ZipFile(path) as z:
        return z.read(name)

def replace_cell(root, table_index, row_addr, col_addr, lines, para_pr="2", char_pr="0"):
    tables = root.findall(".//" + qn("hp", "tbl"))
    tbl = tables[table_index]
    for tc in tbl.findall(".//" + qn("hp", "tc")):
        addr = tc.find(qn("hp", "cellAddr"))
        if addr is not None and addr.get("rowAddr") == str(row_addr) and addr.get("colAddr") == str(col_addr):
            sub = tc.find(qn("hp", "subList"))
            for child in list(sub):
                sub.remove(child)
            if isinstance(lines, str):
                lines = [lines]
            for line in lines:
                sub.append(make_para(line, char_pr, para_pr))
            return True
    raise ValueError(f"cell not found: table {table_index} row {row_addr} col {col_addr}")

def reset_blank_section(root):
    children = list(root)
    for child in children[1:]:
        root.remove(child)
    strip_linesegarray(root)

def markdown_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        out.append("| " + " | ".join(str(c).replace("\n", "<br>") for c in row) + " |")
    return "\n".join(out)

def extract_endpoints():
    router_dir = os.path.join(PROJECT_ROOT, "backend", "app", "routers")
    rows = []
    for fn in sorted(os.listdir(router_dir)):
        if not fn.endswith(".py") or fn == "__init__.py":
            continue
        path = os.path.join(router_dir, fn)
        text = open(path, encoding="utf-8").read()
        pm = re.search(r"APIRouter\(prefix=[\"']([^\"']+)", text)
        prefix = pm.group(1) if pm else ""
        for m in re.finditer(r"@(?:router|\w+_router)\.(get|post|put|delete|patch)\([\"']([^\"']*)", text):
            ep = (prefix.rstrip("/") + "/" + m.group(2).lstrip("/")).rstrip("/") or "/"
            rows.append((fn, m.group(1).upper(), ep))
    rows.append(("main.py", "GET", "/api/health"))
    rows.append(("main.py", "GET", "/api/health/db"))
    return rows

endpoint_rows = extract_endpoints()
endpoint_md = markdown_table(["파일", "Method", "Path"], endpoint_rows)

db_rows = [
    ("companies", "기업 프로필·사업자 인증·외부 AI 승인"),
    ("users", "사용자 계정·활성 기업·기본 권한"),
    ("memberships", "사용자-기업 소속 및 역할"),
    ("company_invites", "기업 사용자 초대 토큰·상태"),
    ("password_reset_tokens", "비밀번호 재설정 토큰"),
    ("auth_tokens", "로그인 opaque 토큰 해시"),
    ("financial_monthly", "월별 재무·수출입·확장 재무 지표"),
    ("product_monthly", "제품별 월 매출·원가"),
    ("customer_monthly", "거래처별 월 매출·국가"),
    ("material_purchases", "원자재별 월 구매·통화"),
    ("market_series", "환율·금리·원자재 등 시계열"),
    ("news_items", "공통/기업 뉴스 원데이터"),
    ("company_news_scores", "기업별 뉴스 관련도·중요도"),
    ("collector_states", "수집기별 주기·최근 성공·오류"),
    ("collection_runs", "수집 실행 이력"),
    ("llm_calls", "LLM 모델·토큰·지연·상태"),
    ("analysis_jobs", "자동 분석 트리거·중복 방지"),
    ("analysis_results", "성장·방향성·위험 분석 결과"),
    ("risk_alerts", "위험 알림"),
    ("decisions", "AI 제안에 대한 사람의 의사결정"),
    ("follow_ups", "후속 조치"),
    ("notifications", "인앱 알림"),
    ("notification_settings", "기업별 알림 설정"),
    ("notification_deliveries", "이메일/카카오 실발송 큐"),
    ("upload_records", "업로드 파일·검증·처리 건수"),
    ("reports", "월간 보고서 콘텐츠·PDF 경로"),
    ("audit_logs", "사용자 활동 감사 로그"),
    ("demo_events", "개발용 데모 이벤트, 운영 자동 차단"),
]
db_md = markdown_table(["테이블", "용도"], db_rows)

wbs_md = markdown_table(["구분", "실제 확인 날짜", "주요 내용", "상태"], [
    ("기획·분석", "2026-11-25", "프로젝트 통합 기획서, 20단계 계획, 데모→정식 전환 분석", "완료"),
    ("설계", "2026-11-25~11-26", "DB·권한·워크스페이스·수집·분석·배포 구조 설계", "완료"),
    ("구현", "2026-11-25~12-02", "백엔드/프론트엔드/수집/KPI/LLM/발송/사업자 인증 구현", "완료·일부 운영 반영 대기"),
    ("배포", "2026-11-26~12-01", "Render·TiDB 실배포, 운영 검증, Gemini 운영 실연동", "완료"),
    ("피드백", "2026-12-08 기준", "외부 사용자 피드백 수집은 미실시, 운영 피드백 기반 수정만 반영", "예정"),
    ("문서화·검증", "2026-12-08", "pytest 163/163 통과, 프론트엔드 빌드 성공, 제출 문서 작성", "완료"),
])

risk_md = markdown_table(["위험", "영향", "대응", "현재 상태"], [
    ("외부 API 키 발급 지연", "일부 경제지표 실수집 불가", "키 없이 동작하는 GDELT/RSS와 Mock 테스트 병행", "EXIM/ECOS/FRED/EIA/DART 키 대기"),
    ("LLM 무료 한도·429", "AI 분석 지연 또는 실패", "규칙 기반 엔진 폴백, 토큰 예산, 호출 이력 기록", "운영에서 폴백 실증"),
    ("Render 무료 플랜 제약", "콜드스타트·SMTP 차단", "대기 안내, Resend HTTPS API 사용", "Resend 실발송 확인"),
    ("TiDB 장시간 트랜잭션", "락 대기·로그인 장애", "작업 단위별 commit, GET_LOCK, idle timeout", "근본 대응 완료"),
    ("기업 데이터 혼합", "서비스 신뢰 붕괴", "company_id 스코핑, 소속 검증, 권한 테스트", "격리 테스트 통과"),
    ("외부 데이터 이용 조건", "법적·운영 리스크", "DATA_LICENSES 문서화, 미검증 RSS 운영 기본 비활성", "정책 적용"),
    ("프롬프트 인젝션", "LLM 오동작·정보 유출", "untrusted_data 격리, 지시문 제거, 최소 데이터 전송", "테스트 통과"),
])

tech_md = markdown_table(["분야", "실제 적용 기술", "비고"], [
    ("프론트엔드", "React 18, Vite, React Router, Tailwind CSS v4, Recharts", "실제 package.json 확인"),
    ("백엔드", "Python, FastAPI, SQLAlchemy, Pydantic, Uvicorn", "실행 및 테스트 확인"),
    ("데이터베이스", "SQLite(개발), TiDB Cloud Serverless(운영), Alembic", "TiDB TLS 실연동 완료"),
    ("AI 분석", "Google Gemini OpenAI 호환 API, gemini-3.5-flash", "운영 실연동 검증, 실패 시 규칙 엔진 폴백"),
    ("데이터 처리", "pandas, openpyxl, httpx", "CSV/XLSX 업로드와 외부 API 수집"),
    ("보고서", "fpdf2, NanumGothic", "운영 컨테이너 한글 PDF 생성 확인"),
    ("이메일", "Resend HTTPS API, SMTP 폴백", "Render SMTP 차단 우회"),
    ("배포", "Render Blueprint, Docker, GitHub Actions", "자동 배포 및 CI"),
    ("검토 후 미적용", "Polars, Scikit-learn, Airflow, OCR, Playwright", "기획서 검토 대상이었으나 현재 코드 미적용"),
])

pages_md = markdown_table(["경로", "화면", "주요 기능"], [
    ("/", "서비스 소개", "서비스 가치·주요 기능 안내"),
    ("/login", "로그인", "이메일 로그인, 운영 모드별 안내"),
    ("/signup", "회원가입", "계정 생성"),
    ("/onboarding", "온보딩", "기업 등록·초대 수락·워크스페이스 선택"),
    ("/app/dashboard", "경영 대시보드", "핵심 KPI·위험·알림 요약"),
    ("/app/news", "뉴스·산업 동향", "수집 뉴스·관련도·출처"),
    ("/app/finance", "금융·경제 지표", "시장 지표·공식 이벤트·비교 차트"),
    ("/app/data", "내부 데이터 관리", "직접 입력·CSV/XLSX 미리보기·확정 업로드"),
    ("/app/kpi", "경영 KPI 분석", "16개 KPI와 데이터 부족 상태 표시"),
    ("/app/analysis", "AI 경영 분석", "성장·방향성·위험 분석과 엔진 표시"),
    ("/app/simulation", "위험 시뮬레이션", "환율·금리·원자재 변동 영향 계산"),
    ("/app/alerts", "알림 센터", "위험·분석·주간 요약 알림"),
    ("/app/decisions", "의사결정·후속 조치", "수용/보류/미수용과 후속 조치"),
    ("/app/reports", "월간 경영 보고서", "보고서 생성·PDF 다운로드"),
    ("/app/settings", "기업 설정", "기업 정보·AI 승인·사용자·알림·사업자 인증"),
    ("/app/guide", "이용 안내", "메뉴 사용법·이용 흐름·FAQ"),
    ("/app/audit", "감사 추적 로그", "사용자 활동 조회"),
    ("/app/ops", "운영 상태", "발송 큐·수집기·LLM 사용량, 관리자 전용"),
])

feature_md = markdown_table(["기능", "구현 내용", "상태"], [
    ("회원·인증", "회원가입, 로그인/로그아웃, 비밀번호 변경/재설정, 토큰 해시, 로그인 잠금", "운영 반영"),
    ("기업·워크스페이스", "기업 등록, 초대, 소속 전환, 4단계 권한, 기업별 데이터 격리", "운영 반영"),
    ("사업자 인증", "사업자번호 체크섬, 국세청 진위확인/상태조회, 중복 방지, 재인증 안정화", "로컬 검증 완료·운영 반영 대기"),
    ("내부 데이터 관리", "월별 재무·제품·거래처·원자재 입력과 CSV/XLSX 2단계 업로드", "운영 반영"),
    ("외부 데이터 수집", "GDELT 실수집, RSS 구조, EXIM/ECOS/FRED/EIA/DART 어댑터", "GDELT 실연동, 일부 키 대기"),
    ("BI 대시보드", "매출·이익·시장 지표·뉴스·위험 요약 시각화", "운영 반영"),
    ("KPI·위험 평가", "16개 KPI, 8개 위험 카테고리, 데이터 부족 상태 구분", "운영 반영"),
    ("AI 경영 분석", "Gemini 해석, Pydantic 검증, 규칙 엔진 폴백, 기업 옵트인", "운영 실연동 검증"),
    ("시뮬레이션", "환율·금리·원자재·매출 변동 영향 계산", "운영 반영"),
    ("알림·발송", "인앱 알림, 이메일 큐, Resend 실발송, 카카오 구조", "이메일 완료·카카오 후속"),
    ("의사결정", "수용/보류/미수용, 후속 조치, 이력 관리", "운영 반영"),
    ("보고서", "월간 보고서 자동 생성, 한글 PDF, 이메일 첨부", "운영 검증"),
    ("감사·운영", "감사 로그, 운영 상태 화면, 발송 이력, CI", "운영 반영"),
])

incident_md = markdown_table(["발생 문제", "원인", "해결", "검증"], [
    ("배포 회원가입/로그인 500", "기업 미등록 사용자 audit company_id=0으로 FK 위반", "company_id nullable화, sqlite FK 검사 활성화", "TiDB 실검증·회귀 테스트"),
    ("TiDB 좀비 트랜잭션", "스케줄러 장시간 미커밋 트랜잭션과 배포 중복 인스턴스", "작업 단위 commit, GET_LOCK, idle timeout", "안정성 테스트 11건 포함"),
    ("Render SMTP 발송 실패", "무료 플랜 아웃바운드 SMTP 포트 차단", "Resend HTTPS API 어댑터 도입", "실제 메일 수신 확인"),
    ("운영 PDF 미생성", "Linux 컨테이너 한글 폰트 부재", "Dockerfile fonts-nanum 설치", "PDF 생성·첨부 확인"),
    ("Gemini 응답 파싱 실패", "최상위 배열·연속 JSON 등 비결정적 응답", "raw_decode 기반 파싱 견고화", "로컬·운영 실분석 성공"),
    ("Gemini 429", "무료 등급 호출 한도", "재시도 후 규칙 엔진 폴백", "운영에서 폴백 실증"),
    ("보고서 PDF 텍스트 겹침", "긴 문자열 줄바꿈 부족", "PDF 렌더링 수정", "운영 반영 커밋 확인"),
])

planning_md = f"""# dayribbon 1단계 기획·분석 산출물

작성일: 2026-12-08  
프로젝트명: dayribbon — AI 기반 중소기업형 맞춤형 BI 시스템  
작성 기준: 실제 소스코드, Git 커밋 기록, 프로젝트 문서, 2026-12-08 테스트 결과

## 1. 프로젝트 개요

dayribbon은 중소·중견기업이 내부 재무·매출·구매 데이터와 외부 시장 데이터를 함께 분석하여 경영 상태, 위험 요소, 대응 방향을 확인할 수 있도록 개발한 B2B SaaS형 BI 서비스이다. 본 프로젝트는 ERP가 아니며, ERP의 판매·구매·재고·회계 기능을 대체하지 않는다. ERP가 있는 기업은 향후 연동하고, ERP가 없는 기업은 Excel·CSV 업로드로 이용하는 것을 목표로 한다.

## 2. 개발 배경 및 필요성

- 중소기업은 재무 데이터와 환율·금리·원자재·뉴스를 분산해서 확인하기 때문에 경영 위험을 늦게 인식할 수 있다.
- Power BI·Tableau 같은 범용 BI는 데이터 가공과 해석을 기업 내부 인력이 수행해야 한다.
- 단순 대시보드는 수치를 보여주지만, 수치가 의미하는 위험과 대응 우선순위까지 설명하지 못한다.
- AI가 임의 수치를 생성하면 경영 판단의 신뢰성이 낮아지므로, 수치 계산은 Python 엔진이 수행하고 LLM은 검증된 결과의 해석만 담당하도록 분리하였다.
- AI 제안을 그대로 실행하지 않고 사람이 수용·보류·미수용을 결정하며, 결정과 후속 조치를 감사 이력으로 남기는 구조가 필요하다.

## 3. 프로젝트 목표

- 기업별로 격리된 워크스페이스에서 내부 경영 데이터를 안전하게 관리한다.
- 월별 재무·제품·거래처·원자재 데이터를 직접 입력하거나 Excel/CSV로 업로드한다.
- 외부 시장 데이터와 뉴스를 자동 수집하여 기업별 관련도를 계산한다.
- KPI·위험 점수를 결정적으로 계산하고, Gemini LLM이 해석과 대응 제안을 생성한다.
- LLM 실패·미승인·한도 초과 시 규칙 기반 분석으로 자동 폴백한다.
- 알림, 의사결정, 후속 조치, 월간 보고서까지 하나의 경영 관리 흐름으로 연결한다.
- 무료 또는 저비용 운영이 가능한 Render·TiDB·Gemini·Resend 구성을 검증한다.

## 4. 서비스 대상 및 사용자 유형

{markdown_table(["사용자", "역할", "주요 권한"], [
    ("대표/최고관리자(OWNER)", "기업 최종 책임자", "전체 조회·쓰기·사용자 권한·외부 AI 승인"),
    ("관리자(ADMIN)", "경영관리 담당자", "데이터 입력·분석 실행·보고서·초대 관리"),
    ("실무 담당자(MEMBER)", "실무 데이터 입력자", "내부 데이터 입력·조회 중심"),
    ("감사/열람자(VIEWER)", "읽기 전용 사용자", "조회만 가능, 쓰기 API 403"),
])}

## 5. 기능 요구사항 분석

{feature_md}

## 6. 비기능 요구사항 분석

{markdown_table(["구분", "요구사항", "실제 적용"], [
    ("보안", "비밀번호·토큰 원문 저장 금지", "PBKDF2 비밀번호 해시, 토큰 SHA-256 해시"),
    ("권한", "서버 측 권한 강제", "require_write·require_admin·require_approved_company"),
    ("격리", "기업 간 데이터 접근 차단", "company_id 스코핑 및 교차 기업 테스트"),
    ("정합성", "미입력과 0을 구분", "확장 재무 항목 nullable, insufficient_data/not_computable 상태"),
    ("운영", "무료 인프라 제약 고려", "Render 무료 플랜, TiDB Serverless, Resend/Gemini 무료 등급"),
    ("감사", "주요 행위 추적", "audit_logs에 사용자·행동·대상·시각 기록"),
    ("이용 조건", "외부 데이터 라이선스 관리", "DATA_LICENSES.md와 미검증 공급처 운영 비활성"),
])}

## 7. 프로젝트 범위

### 구현 범위

- 회원가입, 로그인, 기업 등록, 초대, 권한, 워크스페이스
- 재무·제품·거래처·원자재 데이터 입력 및 검증 업로드
- 뉴스·시장 데이터 수집, KPI 계산, 위험 평가, AI 경영 분석
- 알림, 의사결정, 후속 조치, 월간 보고서, 감사 로그, 운영 상태 화면
- Render + TiDB 운영 배포와 GitHub Actions CI

### 명확히 제외하거나 후속으로 분리한 범위

- ERP 판매·구매·재고·회계 기능 자체 개발
- PDF/OCR 문서 업로드(기획상 검토되었으나 현재 미구현)
- Polars·Scikit-learn·Airflow·Playwright(기획서 검토 대상이었으나 현재 코드 미적용)
- 카카오 알림톡 실발송(사업자등록·벤더 계약 필요)
- 실제 기업 대상 시범 운영 및 외부 사용자 피드백 수집

## 8. 실제 적용 기술 스택

{tech_md}

## 9. 단계별 실행계획 및 실제 진행 결과

{wbs_md}

## 10. 위험 관리 계획

{risk_md}

## 11. 기대 효과

- 월별 실적 입력 후 KPI·위험·뉴스 분석이 자동 갱신되어 경영진의 수작업 분석 시간을 줄일 수 있다.
- 외부 환경 변화를 기업 내부 데이터와 연결하여 단순 지표 나열이 아닌 기업 맞춤형 해석을 제공한다.
- LLM이 임의 수치를 만들지 않고 검증된 KPI를 해석하므로 AI 결과의 근거를 추적할 수 있다.
- 의사결정과 후속 조치를 남겨 AI 제안 검토 과정의 책임성을 확보할 수 있다.
- 무료 인프라 조합으로 초기 중소기업 서비스의 운영 비용을 낮출 수 있다.

## 12. 사용자 확인 필요 항목

- 팀 조 번호와 팀원 전원의 정확한 성명
- 교육기관·담당 강사·제출자 표기 규칙
- 학원이 요구하는 단계별 고정 기간을 실제 개발일과 다르게 표기해야 하는지 여부
- 실제 기업 시범 적용 여부와 피드백 수집 대상
"""

design_md = f"""# dayribbon 2단계 설계 산출물

작성일: 2026-12-08  
기준: 현재 소스코드·Alembic 마이그레이션·README·설계 문서

## 1. 시스템 아키텍처

```
사용자 브라우저(React)
        │ HTTPS, opaque token
        ▼
FastAPI 백엔드(Render Docker)
 ├─ 인증·기업·권한·내부 데이터 API
 ├─ 수집 스케줄러·분석 파이프라인
 ├─ KPI/위험 계산·시뮬레이션
 ├─ Gemini LLM 또는 규칙 기반 엔진
 └─ 보고서 PDF·이메일 발송 큐
        │
        ├─ TiDB Cloud Serverless(MySQL 호환)
        ├─ GDELT·EXIM·ECOS·FRED·EIA·DART 등 외부 데이터
        ├─ Gemini OpenAI 호환 API
        └─ Resend 이메일 API
```

프론트엔드는 화면과 사용자 입력을 담당하고, 모든 데이터 접근·권한 검사·기업 격리·분석 실행은 백엔드가 수행한다. 수치 계산은 Python 서비스 계층에서 수행하고, LLM은 검증된 KPI와 위험 평가를 해석하는 역할만 담당한다.

## 2. 프론트엔드·백엔드·DB 연결 구조

{markdown_table(["구성", "설계", "실제 구현"], [
    ("프론트엔드", "React 정적 사이트, 단일 API 클라이언트", "Vite 빌드 후 Render Static Site 배포"),
    ("백엔드", "FastAPI REST API + 서비스 계층", "18개 라우터, services에 분석·수집·발송 로직 분리"),
    ("DB", "ORM 기반 SQLite/TiDB 공통 구조", "SQLAlchemy, Alembic 13개 마이그레이션"),
    ("스케줄러", "백엔드 내부 경량 스케줄러", "수집·분석·발송·월간 보고서 처리"),
    ("운영 분리", "환경변수 기반 dev/prod 분리", "production에서 SQLite 기동 거부·데모 자동 차단"),
])}

## 3. 인증·권한·워크스페이스 설계

- 로그인 토큰은 JWT가 아니라 서버 DB에 저장되는 opaque token이며, DB에는 SHA-256 해시만 저장한다.
- 사용자는 여러 기업에 소속될 수 있고 `memberships`가 실제 권한을 관리한다. `users.company_id`와 `users.role`은 현재 활성 워크스페이스의 캐시 역할을 한다.
- 역할은 OWNER, ADMIN, MEMBER, VIEWER 4단계이다. OWNER 부여·변경은 OWNER만 수행할 수 있다.
- 미소속 사용자는 데이터 메뉴에 접근할 수 없고 `/onboarding`으로 이동한다.
- 사업자 인증 강화 코드에서는 승인되지 않은 기업의 데이터 메뉴를 `require_approved_company`로 차단한다. 이 기능은 로컬 검증 완료 상태이며 운영 반영 대기이다.

## 4. 데이터베이스 설계

현재 `Base.metadata` 기준 실제 테이블 수는 28개이다.

{db_md}

### 주요 관계

```
companies 1─N memberships N─1 users
companies 1─N financial_monthly/product_monthly/customer_monthly/material_purchases
companies 1─N analysis_results/risk_alerts/decisions/follow_ups/reports/audit_logs
news_items 1─N company_news_scores N─1 companies
notification_settings 1─1 companies
notifications 1─N notification_deliveries(optional)
```

공통 외부 데이터는 `company_id=NULL`로 한 번만 저장하고, 기업별 해석은 `company_news_scores`에 분리 저장하여 기업 수만큼 뉴스를 복제하지 않도록 설계하였다.

## 5. API 설계

현재 라우터 파일 기준 79개 endpoint와 헬스체크 2개가 확인된다. 데모 이벤트 endpoint는 운영 환경에서 자동 차단된다.

{endpoint_md}

## 6. 화면 및 메뉴 설계

{pages_md}

## 7. 데이터 수집 설계

{markdown_table(["수집기", "데이터", "설계 상태", "실연동 상태"], [
    ("gdelt", "글로벌 뉴스", "공통 뉴스 수집·기업별 점수 분리", "실수집 검증"),
    ("news_rss", "RSS 뉴스", "키 없이 동작하나 이용 조건 미검증 시 운영 비활성", "로컬 실수집 30건, 운영 제한"),
    ("exim_fx", "환율", "upsert·스케줄·키 기반 활성화", "키 대기"),
    ("ecos_rate", "한국 기준금리", "월 시계열", "키 대기"),
    ("fred", "원/달러·미금리·WTI", "FRED API", "키 대기"),
    ("eia", "WTI 원유", "EIA API", "키 대기"),
    ("dart", "기업 공시", "OpenDART 매핑", "키·corp code 대기"),
])}

수집기는 `collector_states`에 주기·최근 실행·성공·오류를 저장하고 `collection_runs`에 실행 이력을 남긴다. 실패 시 마지막 정상 데이터를 유지하고 최신성 상태를 표시한다.

## 8. KPI·위험·AI 분석 설계

- KPI는 16개 지표를 Decimal 기반으로 계산하며 `ok`, `insufficient_data`, `not_computable`을 구분한다.
- 위험은 환율·금리·원자재·수익성·매출·거래처 집중·재고·재무 안정성 8개 카테고리로 평가한다.
- 수출 중심 기업과 수입 중심 기업은 동일한 환율 변동을 다르게 해석한다.
- LLM에는 검증된 KPI·위험 평가·기업 프로필 라벨·정제된 뉴스 메타데이터만 전송한다.
- 외부 데이터는 `untrusted_data`로 격리하고 지시형 패턴을 제거하여 프롬프트 인젝션을 완화한다.
- Pydantic으로 LLM 응답 JSON을 검증하며 실패 시 규칙 기반 엔진으로 폴백한다.
- `llm_calls`에 모델·토큰·지연·상태를 저장해 무료 사용량과 오류를 추적한다.

## 9. 업로드·검증 설계

내부 데이터 업로드는 미리보기와 확정 2단계이다. 미리보기는 저장하지 않고 행 번호·신규/갱신/변경 없음/오류를 보여주며, 확정 시 서버가 다시 검증한다. 검증 실패 시 저장하지 않고 업로드 이력과 감사 로그를 남긴다. UTF-8과 CP949 CSV, XLSX를 지원하며 한글 컬럼 별칭을 처리한다.

## 10. 알림·보고서·감사 설계

- 인앱 알림과 외부 발송 큐를 분리하여 이메일/카카오 발송 실패가 인앱 알림 생성을 막지 않도록 하였다.
- Resend가 설정되면 SMTP보다 우선 사용한다. Render 무료 플랜의 SMTP 포트 차단을 우회하기 위한 설계이다.
- 월간 보고서는 JSON 콘텐츠와 PDF를 생성하고 이메일 첨부 발송한다.
- 감사 로그는 읽기 전용이며 사용자·역할·행동·대상·시각을 기록한다.

## 11. 보안 설계

{markdown_table(["영역", "설계"], [
    ("비밀번호", "PBKDF2 해시 저장"),
    ("토큰", "원문 미저장, SHA-256 해시·만료·로그아웃 무효화"),
    ("로그인 보호", "5회 실패 시 15분 잠금"),
    ("CORS", "허용 Origin 환경변수 제한"),
    ("기업 격리", "모든 데이터 API company 스코핑, 타 기업 접근 404/403"),
    ("외부 AI", "기업별 allow_external_ai 옵트인, 미승인 시 호출 차단"),
    ("민감정보", ".env·인증서 Git 추적 금지, 동기화 제외, 검사 스크립트"),
    ("운영 안전", "production에서 SQLite 기동 거부, 데모 라우터 자동 차단"),
])}

## 12. 설계상 한계 및 후속 설계 과제

- LLM 분석은 현재 요청 흐름에 가까운 구조라서 장시간 호출 시 프록시 제한 영향이 있을 수 있다. 백그라운드 작업 큐 전환은 후속 과제이다.
- 카카오 알림톡은 벤더 계약·사업자등록이 필요하여 실발송 대상이 아니다.
- OCR/PDF 문서 업로드와 ERP 표준 연동은 설계만 존재하고 구현되지 않았다.
- 모바일 실기기 접근성 검증과 다중 인스턴스 부하 테스트는 아직 수행하지 않았다.
"""

implementation_md = f"""# dayribbon 3단계 구현 산출물

작성일: 2026-12-08  
검증 기준: 현재 소스코드 및 2026-12-08 실제 실행 결과

## 1. 구현 결과 요약

{markdown_table(["항목", "결과"], [
    ("백엔드 자동화 테스트", "pytest 163/163 통과(2026-12-08, 522.37초)"),
    ("프론트엔드 빌드", "vite build 성공, 656개 모듈 변환(2026-12-08)"),
    ("DB 테이블", "28개"),
    ("API endpoint", "라우터 79개 + 헬스체크 2개"),
    ("Alembic 마이그레이션", "13개"),
    ("운영 배포", "Render + TiDB 실배포 완료"),
    ("AI 분석", "Gemini 운영 실연동 및 규칙 엔진 폴백 검증"),
    ("테스트 경고", "datetime.utcnow deprecation warning 다수, 실패는 아님"),
])}

## 2. 전체 기능 구현 목록

{feature_md}

## 3. 회원가입·로그인·권한 구현

- 회원가입은 이메일 중복을 409로 차단하고 비밀번호 최소 길이를 검증한다.
- 비밀번호 변경 시 기존 세션을 무효화한다.
- 비밀번호 재설정 토큰은 해시 저장·1회용·1시간 만료로 구현되었으며 발송 큐와 연결되어 있다.
- 로그인 5회 실패 시 15분 잠금을 적용한다.
- OWNER/ADMIN/MEMBER/VIEWER 권한은 서버 측 의존성에서 검증한다.
- 기업 미소속 사용자의 쓰기 요청은 차단되고, 소속되지 않은 기업 전환 요청은 403으로 거부된다.

## 4. 기업 워크스페이스 및 사업자 인증 구현

- 기업 생성 시 등록자를 OWNER로 소속시키고 알림 설정을 자동 생성한다.
- 신규 기업은 데모 데이터 없이 빈 상태로 시작한다.
- 초대 토큰은 해시 저장·7일 만료·이메일 일치 검증을 적용한다.
- 사업자등록번호 체크섬, 대표자명·개업일자 기반 국세청 진위확인, 상태조회, 중복 등록 차단, 재인증 간격 제한이 구현되었다.
- 국세청 실제 API 연결은 2026-12-02 로컬에서 상태조회·진위확인 오류 경로까지 검증되었다. 실제 사업자정보 사용 허가가 없어 정상 승인 경로는 모의 테스트 기준이다.
- 사업자 인증 안정화 커밋은 로컬 브랜치에 있으며 운영 배포 대기 상태로 구분한다.

## 5. 내부 데이터 관리 구현

- 월별 재무, 제품별 실적, 거래처별 실적, 원자재 구매를 입력·수정·삭제할 수 있다.
- 업로드는 `.xlsx`와 CSV를 지원하며 20MB 제한을 적용한다.
- 미리보기에서 원본 행 번호, 신규·갱신·변경 없음·오류 건수를 표시한다.
- 확정 시에도 재검증하며 검증 실패 데이터는 저장하지 않는다.
- 등록 출처와 업로드 처리 건수는 마이그레이션으로 추가되어 추적 가능하다.

## 6. 외부 데이터 수집 구현

- GDELT 수집기의 저장 경로와 기업별 관련도 저장이 실검증되었다. 운영 DB에는 레거시 뉴스 이관분을 포함해 `news_items` 11,245건, `company_news_scores` 22,490건이 기록되었다.
- RSS 수집은 로컬에서 30건 실수집되었으나 상업적 이용 조건이 불명확하여 운영에서는 기본 비활성 원칙이다.
- EXIM/ECOS/FRED/EIA/DART는 실제 API 호출 코드와 Mock 파싱 테스트가 구현되었으나 키가 없어 실수집되지 않았다.
- 수집기별 주기, 수동 실행 제한, 실패 시 마지막 정상 데이터 유지, 실행 이력 저장이 구현되었다.

## 7. BI·KPI·위험 분석 구현

- 대시보드는 매출·영업이익·성장률·위험 점수·알림을 표시한다.
- KPI는 매출, 영업이익, 순이익, 이익률, 성장률, 비용 증가율, 부채비율, 유동비율, 제조원가, 원자재비, 재고회전율, 제품 수익성, 거래처 의존도, 수출입 비중, 외화 결제 비중을 계산한다.
- 데이터 부족 시 0으로 대체하지 않고 상태를 표시한다.
- 위험 평가는 수출입 구조에 따라 환율 영향을 다르게 해석한다.
- 금융·경제 지표 화면과 뉴스·공식 이벤트 화면은 팀원 병합으로 확장되었다.

## 8. AI 경영 분석 구현

- Gemini OpenAI 호환 API를 사용하며 모델은 `gemini-3.5-flash`이다.
- 2026-12-01 운영 환경에서 growth/direction/risk 3건이 `engine=llm:gemini-3.5-flash`로 생성되었다.
- 운영 검증에서는 실제 KPI만 인용하고 임의 수치가 생성되지 않았음을 확인하였다.
- 프롬프트 토큰 3,947, completion 토큰 981, 지연 약 24.2초가 기록되었다.
- 연속 호출 시 429가 발생했고 규칙 기반 폴백이 정상 동작하였다.
- `allow_external_ai`를 승인하지 않은 기업은 LLM 호출 자체가 차단된다.

## 9. 알림·의사결정·보고서 구현

- 위험 알림, 분석 완료 알림, 주간 요약 알림과 기업별 알림 설정이 구현되었다.
- 의사결정은 수용·보류·미수용과 사유·담당자·기한을 저장하고 후속 조치를 관리한다.
- 월간 보고서는 JSON 콘텐츠와 한글 PDF를 생성하고 Resend 이메일로 첨부 발송한다.
- 운영 컨테이너의 한글 폰트 문제는 NanumGothic 설치로 해결되었다.

## 10. 프론트엔드 구현

- 실제 라우트 기준 18개 주요 화면이 구현되었고 `/app` 아래 14개 업무 메뉴가 있다.
- 반응형 사이드바, 읽기 전용 권한 배지, 미확인 알림 수 배지, ErrorBoundary가 적용되어 있다.
- 사업자 미승인 기업은 설정·이용 안내 외 메뉴에서 안내 화면을 표시한다.
- 내부 데이터 화면은 직접 입력, 파일 업로드 미리보기, 확정, 전체 보기 탭을 제공한다.

## 11. 자동화 테스트 및 검증 결과

{markdown_table(["검증", "결과", "비고"], [
    ("pytest", "163/163 통과", "2026-12-08 현재 소스 기준"),
    ("프론트엔드 빌드", "성공", "656개 모듈, 13.37초"),
    ("마이그레이션", "SQLite upgrade/downgrade 검증 기록", "일부 TiDB 적용은 운영 배포 시 확인"),
    ("기업 격리", "통과", "보고서·발송 이력·업로드·뉴스 접근"),
    ("AI 안전", "통과", "옵트인 미승인 차단·인젝션 가드·민감정보 미포함"),
    ("운영 배포", "실검증", "health/db mysql 응답·TiDB TLS"),
    ("보안 취약점 스캔", "자동화 미구축", "pip-audit 미설치, npm audit 결과 문서 없음"),
])}

## 12. 대표적인 오류와 해결

{incident_md}

## 13. 미완료 및 제한 사항

- EXIM/ECOS/FRED/EIA/DART 실수집은 API 키 발급 및 등록이 필요하다.
- 카카오 알림톡 실발송은 사업자등록 및 벤더 계약이 필요하다.
- PDF/OCR 업로드, ERP 실제 연동, 머신러닝 예측 고도화는 미구현이다.
- 사업자 인증 안정화 기능은 로컬 검증 후 운영 반영 대기이다.
- Gemini 백그라운드 분석 큐, 쿨다운, 월 토큰 예산 운영값 설정은 후속 과제이다.
- datetime.utcnow deprecation warning 정리와 프론트엔드 번들 분할은 개선 과제이다.
- 실제 모바일 기기 검증, 다중 인스턴스 부하 검증, 의존성 취약점 스캔 자동화는 수행되지 않았다.
"""

deployment_md = f"""# dayribbon 4단계 배포 산출물

작성일: 2026-12-08  
배포 기준: Render·TiDB 실검증 기록과 현재 Git 브랜치 상태

## 1. 배포 개요

{markdown_table(["항목", "내용", "상태"], [
    ("프론트엔드", "https://dayribbon-web.onrender.com", "Render Static Site 배포 완료"),
    ("백엔드 API", "https://dayribbon-api.onrender.com", "Render Docker Web Service 배포 완료"),
    ("DB", "TiDB Cloud Serverless final-dayribbon", "TLS 필수, mysql dialect 확인"),
    ("배포 방식", "render.yaml Blueprint", "main 브랜치 변경 시 자동 재배포"),
    ("CI", "GitHub Actions", "pytest + vite build"),
    ("현재 운영 기준", "origin/main의 2026-12-02 09:58 커밋", "사업자 인증 안정화 이후 로컬 커밋은 운영 반영 대기"),
])}

## 2. 배포 아키텍처

```
GitHub 저장소
   │ push/Blueprint
   ▼
Render
 ├─ dayribbon-web: React 정적 사이트
 └─ dayribbon-api: FastAPI Docker Web Service
        │ TLS
        ▼
TiDB Cloud Serverless
        │
        ├─ Gemini API(기업 옵트인 시)
        ├─ Resend 이메일 API
        └─ GDELT 및 키 기반 외부 데이터 API
```

## 3. 실제 배포 이력

{markdown_table(["날짜", "작업", "결과"], [
    ("2026-11-26", "Render Blueprint·TiDB TLS·정적 사이트 설정", "api/web/TiDB 실배포 완료"),
    ("2026-11-26", "레거시 뉴스 데이터 이관", "news_items 11,245건 이관, 공통 뉴스 저장"),
    ("2026-11-26", "health/db 검증", "ok:true, dialect:mysql 확인"),
    ("2026-12-01", "팀원 병합 코드 운영 배포", "업로드 검증 기능 운영 반영"),
    ("2026-12-01", "Gemini 운영 실연동", "AI 분석 3건 생성 및 토큰 기록"),
    ("2026-12-02", "PDF 텍스트 겹침 수정", "현재 origin/main 운영 기준에 포함"),
])}

## 4. 환경변수 및 설정 설계

비밀값 자체는 문서에 기재하지 않는다. 실제 값은 로컬 `.env`와 Render Environment에만 관리한다.

{markdown_table(["분류", "주요 키", "용도"], [
    ("운영 환경", "APP_ENV, DATABASE_URL, DB_SSL_REQUIRED, DB_SSL_CA", "production 판별·TiDB 접속·TLS"),
    ("프론트엔드", "VITE_API_BASE", "백엔드 API 주소"),
    ("인증", "TOKEN_TTL_HOURS", "토큰 만료 시간"),
    ("LLM", "LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_TIMEOUT_SEC, LLM_MONTHLY_TOKEN_BUDGET", "Gemini 연동·비용 관리"),
    ("수집", "EXIM_API_KEY, ECOS_API_KEY, FRED_API_KEY, EIA_API_KEY, DART_API_KEY, DART_CORP_CODES", "외부 데이터 수집"),
    ("발송", "RESEND_API_KEY, RESEND_FROM, SMTP_HOST, SMTP_USER, SMTP_PASSWORD", "이메일 발송"),
    ("카카오", "KAKAO_API_URL, KAKAO_API_KEY, KAKAO_SENDER_KEY", "후속 알림톡"),
    ("사업자 인증", "NTS_API_KEY, NTS_API_TIMEOUT_SEC", "국세청 진위확인·상태조회"),
])}

## 5. 데이터베이스 배포 및 마이그레이션

- 운영 환경은 `APP_ENV=production`에서 SQLite 또는 DATABASE_URL 미설정 시 시작을 거부한다.
- 배포 시 `alembic upgrade head`가 실행되도록 구성되어 있다.
- 현재 13개 마이그레이션이 존재하며 초기 스키마, 공통 데이터 구조, 발송 큐, 재무 확장, 사업자 인증, 내부 데이터 등록 메타데이터를 반영한다.
- 사업자번호 unique 제약 마이그레이션에는 중복 데이터를 자동 삭제하지 않는 안전 장치가 있다. 현재 작업 트리에는 중복 발견 시 마이그레이션을 명확히 중단하도록 강화한 미커밋 변경이 존재한다.

## 6. 운영 검증 결과

{markdown_table(["검증 항목", "결과"], [
    ("API health", "정상 응답 확인"),
    ("DB 연결", "ok:true, dialect:mysql 확인"),
    ("TiDB TLS", "TLSv1.3 기반 연결 확인"),
    ("회원가입/로그인", "운영 500 수정 후 정상화"),
    ("업로드 미리보기/확정", "운영에서 가상 데이터 검증 후 원상 복구"),
    ("Gemini 분석", "engine=llm:gemini-3.5-flash 3건 생성"),
    ("Resend 이메일", "테스트 메일 실수신 확인"),
    ("월간 보고서 PDF", "한글 PDF 생성·첨부 발송 확인"),
    ("스케줄러", "GET_LOCK과 작업 단위 commit 적용"),
])}

## 7. 배포 후 발생한 장애와 대응

{incident_md}

## 8. CI/CD 구성

GitHub Actions는 develop/final-pj push와 주요 pull request에서 백엔드 pytest와 프론트엔드 빌드를 실행한다. Render는 `render.yaml` Blueprint를 사용하며 main 브랜치 변경 시 자동 재배포된다. main 반영과 운영 배포는 프로젝트 규칙상 별도 승인이 필요하다.

## 9. 현재 운영 상태와 미반영 변경 구분

- 운영에는 Gemini 실연동, Resend 이메일, 업로드 검증 개선, PDF 텍스트 겹침 수정까지 반영되어 있다.
- 사업자등록 진위확인 강화와 사업자 인증 최종 안정화는 로컬 `main`/`origin/final-pj` 기준으로 커밋되어 있으나 `origin/main` 운영 기준에는 아직 반영되지 않았다.
- 따라서 문서상 "로컬 구현·로컬 실연동 완료"와 "운영 배포 완료"를 구분해야 한다.

## 10. 무료 운영 환경 제약

- Render 무료 인스턴스는 요청이 없으면 슬립하며 첫 요청이 약 50초 지연될 수 있다.
- 무료 SMTP 포트는 차단되어 Resend HTTPS API가 필요하다.
- Gemini 무료 등급은 RPM 한도로 429가 발생할 수 있다.
- TiDB 허용 목록은 기록상 `0.0.0.0/0`이며, 보안 강화 시 Render outbound 범위와 개발 PC IP로 축소할 필요가 있다.

## 11. 향후 배포 과제

- 사업자 인증 안정화 변경의 운영 배포 여부 승인 및 TiDB 마이그레이션 적용
- LLM 분석 백그라운드 큐·쿨다운·월 토큰 예산 운영값 적용
- EXIM/ECOS/FRED/EIA/DART 키 등록 후 실수집 검증
- 백업 복구 절차 실습, 모니터링 알림, 의존성 취약점 스캔 CI 추가
- TiDB IP 허용 목록 축소와 HTTPS/인프라 운영 정책 문서화
"""

feedback_md = f"""# dayribbon 5단계 피드백 산출물

작성일: 2026-12-08  
기준: 외부 사용자 피드백 미실시, 내부 테스트 및 운영 피드백 반영 결과

## 1. 피드백 수집 현황

2026-12-08 기준으로 실제 기업 사용자 또는 외부 평가자를 대상으로 한 공식 시범 운영·설문·인터뷰는 수행하지 않았다. 따라서 본 산출물은 외부 사용자 피드백을 완료한 것으로 작성하지 않고, 개발 중 확인된 사용성 문제와 운영 장애 피드백을 내부 피드백으로 구분하여 정리한다.

## 2. 내부 피드백 및 개선 반영

{incident_md}

## 3. 사용성 개선 반영

{markdown_table(["확인된 문제", "개선", "결과"], [
    ("업로드 오류를 저장 후에야 확인할 위험", "미리보기 2단계 업로드 추가", "오류 행과 신규/갱신/변경 없음 건수 사전 확인"),
    ("내부 데이터 입력 항목 확인이 어려움", "전체 보기 탭 추가", "입력 데이터를 한 화면에서 점검 가능"),
    ("신규 사용자가 메뉴 사용법을 알기 어려움", "이용 안내 메뉴·FAQ 추가", "메뉴별 사용법과 이용 흐름 제공"),
    ("한글 PDF가 운영 환경에서 생성되지 않음", "NanumGothic 폰트 컨테이너 설치", "운영 PDF 생성·첨부 확인"),
    ("PDF 긴 텍스트 겹침·잘림", "PDF 줄바꿈 렌더링 수정", "현재 운영 기준 커밋에 반영"),
    ("사업자 인증 실패 원인 불명확", "인증 상태·실패 사유·재인증 버튼 표시", "로컬 구현, 운영 반영 대기"),
])}

## 4. 테스트 피드백 반영

- sqlite는 기본적으로 외래키를 검사하지 않아 TiDB 운영에서만 FK 오류가 나타날 수 있음을 확인하고, 테스트 sqlite 커넥션에도 `PRAGMA foreign_keys=ON`을 적용하였다.
- 스케줄러가 테스트 데이터와 경쟁하는 문제를 확인하고 `SCHEDULER_ENABLED=0` 설정을 추가하였다.
- Gemini의 비결정적 응답을 확인하고 배열 응답·배열 필드·연속 JSON 테스트를 추가하였다.
- 현재 최신 검증은 pytest 163/163 통과와 프론트엔드 빌드 성공이다.

## 5. 잔존 개선 요구사항

{markdown_table(["우선순위", "개선 과제", "사유"], [
    ("높음", "사업자 인증 안정화 운영 반영 여부 결정", "가입 승인 정책과 DB 정합성에 영향"),
    ("높음", "LLM 429 백오프·쿨다운·백그라운드 분석", "사용자 대기 시간과 무료 한도 관리"),
    ("높음", "외부 API 키 등록 후 실수집 검증", "현재 일부 지표는 구현만 완료"),
    ("중간", "datetime.utcnow deprecation warning 정리", "장기 유지보수 및 Python 변경 대응"),
    ("중간", "프론트엔드 번들 코드 분할", "현재 주요 JS chunk가 500kB 초과 경고"),
    ("중간", "의존성 취약점 스캔 자동화", "pip-audit/npm audit 결과가 문서화되어 있지 않음"),
    ("중간", "모바일 실기기 검증", "반응형은 구현되어 있으나 실기기 검증 기록 없음"),
    ("낮음", "카카오 알림톡", "사업자등록·벤더 계약 필요"),
    ("낮음", "PDF/OCR 업로드와 ERP 연동", "후속 단계 기능"),
])}

## 6. 외부 피드백 수집 계획(예정)

{markdown_table(["단계", "내용", "완료 기준"], [
    ("시범 계정 준비", "실제 민감정보가 아닌 가상 기업 데이터로 시연", "데모 워크스페이스와 권한별 계정 확인"),
    ("사용자 관찰", "회원가입→기업 등록→업로드→분석 확인→의사결정 흐름 관찰", "주요 이탈 지점 기록"),
    ("질문지 수집", "이해하기 어려운 용어·화면·분석 신뢰도·필요 기능 질문", "응답 결과 표로 정리"),
    ("우선순위 반영", "오류 수정과 사용성 개선을 분리", "수정 항목별 검증 결과 기록"),
    ("최종 제출", "피드백 반영 전후 비교", "최종 보고서와 진행일지 갱신"),
])}

## 7. 피드백 단계 평가

내부 운영 피드백은 여러 실제 장애를 통해 반영되었고, 특히 인증·DB 정합성·스케줄러·발송·PDF·AI 응답 안정성이 개선되었다. 그러나 외부 사용자 피드백은 아직 수집되지 않았으므로 5단계는 완료가 아니라 예정 상태로 관리한다.

## 8. 사용자 확인 필요 항목

- 학원 제출 시 외부 피드백 미실시 상태를 그대로 제출할지 여부
- 시연 대상과 피드백 수집 일정
- 데모 계정 공개 범위와 비밀번호 표기 여부
- 팀원 성명 및 조 번호 등 인적 정보
"""

requirements_md = f"""# dayribbon 요구사항 명세서 (작성본)

> AI 기반 중소기업형 맞춤형 BI 시스템 — 실제 구현 기준  
> 작성일: 2026-12-08

## 1. 서비스 콘셉트

dayribbon은 중소·중견기업의 내부 재무·매출·구매 데이터와 외부 시장 데이터를 연결해 경영 현황, 위험, 대응 방향을 제공하는 B2B SaaS이다. 단순히 차트를 보여주는 BI가 아니라, 수치 계산은 Python이 수행하고 AI는 검증된 결과를 해석하며, 최종 의사결정은 사람이 수행하는 구조를 목표로 한다.

### 1-1. 기존 방식과의 차이

{markdown_table(["구분", "기존 방식", "dayribbon"], [
    ("데이터 확인", "재무 자료와 시장 뉴스를 개별 확인", "내부 실적과 외부 지표를 하나의 워크스페이스에서 결합"),
    ("분석", "담당자가 수작업 해석", "KPI·위험 점수 자동 계산, LLM 해석 및 규칙 엔진 폴백"),
    ("알림", "위험을 사후에 인식", "위험·분석 완료·주간 요약 알림"),
    ("의사결정", "회의록·메신저에 분산", "수용/보류/미수용과 후속 조치 이력 관리"),
    ("보고", "월별 보고서 수작업 작성", "월간 보고서 자동 생성·PDF·이메일 발송"),
])}

### 1-2. 프로젝트 개요

- 프로젝트명: dayribbon — AI 기반 중소기업형 맞춤형 BI 시스템
- 서비스 형태: B2B SaaS
- 개발 인원: 2명(프로젝트 기획서 기준)
- 주요 고객: 국내 중소·중견기업
- 초기 집중 산업: 반도체·제조업
- 최종 의사결정: 사람
- ERP 관계: 독립 운영 및 향후 연동, 현재 ERP 기능 중복 개발 아님

## 2. 주요 링크 및 배포 도메인

{markdown_table(["구분", "URL/위치", "비고"], [
    ("Frontend", "https://dayribbon-web.onrender.com", "Render Static Site"),
    ("Backend API", "https://dayribbon-api.onrender.com", "Render Web Service"),
    ("GitHub", "https://github.com/tjdrms8353-spec/final-project", "프로젝트 문서 기준"),
    ("DB", "TiDB Cloud Serverless final-dayribbon", "외부 접속 문자열은 비공개"),
])}

## 3. 기술 스택

{tech_md}

## 4. 디렉터리 구조

```plaintext
dayribbon/
├── backend/
│   ├── app/
│   │   ├── routers/       # 기능별 API 라우터
│   │   ├── services/      # KPI·위험·LLM·수집·발송·보고서
│   │   ├── models.py      # SQLAlchemy 28개 테이블
│   │   └── main.py        # FastAPI 앱·스케줄러
│   ├── alembic/           # DB 마이그레이션 13개
│   └── tests/             # pytest 163개
├── frontend/
│   └── src/
│       ├── pages/         # 화면 19개 컴포넌트
│       ├── components/    # Layout·공통 UI
│       └── services/      # 금융 API 클라이언트
├── docs/                  # 기획·설계·진행·테스트 문서
├── sample-data/           # 업로드 테스트 데이터
└── scripts/               # 다중 PC 동기화·실행 스크립트
```

## 5. 단계별 개발 프로세스

{wbs_md}

## 6. 개발 환경 규칙

- 환경 변수는 프로젝트 루트 `.env`와 Render Environment에 관리하고 Git에 커밋하지 않는다.
- USB에는 소스코드·문서·git 이력·인증 파일만 보관하고 venv·node_modules·빌드 산출물은 각 PC에서 재생성한다.
- `APP_ENV=production`에서는 DATABASE_URL이 필요하며 SQLite로 시작할 수 없다.
- production에서는 데모 시드와 데모 이벤트가 자동 비활성화된다.
- 비밀번호·API 키·토큰 원문을 코드·문서·로그에 기록하지 않는다.

## 7. 산출물 규칙

- 원본 HWPX 양식은 수정하지 않고 작성본만 생성한다.
- 구현 완료·로컬 검증 완료·운영 배포 완료·예정 상태를 구분한다.
- 확인되지 않은 작업 시간·팀원 성명·기관 정보를 임의로 생성하지 않는다.

## 8. UI/UX 디자인 원칙

- B2B SaaS형 좌측 사이드바와 카드·차트 중심 대시보드를 사용한다.
- 권한과 데이터 상태를 색상만이 아니라 텍스트 배지로 함께 표시한다.
- AI 결과에는 엔진 표시(`llm:gemini-3.5-flash` 또는 규칙 기반)를 유지한다.
- 미승인 기업에는 데이터 메뉴 대신 인증 안내 화면을 제공한다.
- 모바일에서는 햄버거 메뉴와 반응형 레이아웃을 제공하나 실기기 검증은 후속 과제이다.

## 9. 권한 및 로그인

{markdown_table(["권한", "설명", "데이터 변경"], [
    ("OWNER", "대표/최고관리자", "전체 쓰기·사용자 권한·외부 AI 승인"),
    ("ADMIN", "관리자", "쓰기·설정·초대·보고서"),
    ("MEMBER", "실무 담당자", "내부 데이터 입력 등 제한적 쓰기"),
    ("VIEWER", "읽기 전용/감사", "조회만 가능, 쓰기 403"),
])}

로그인 토큰은 opaque token이며 DB에 해시로 저장된다. 로그인 5회 실패 시 15분 잠금이 적용된다. 기업 사용자 초대는 해시 토큰과 이메일 일치 검증을 사용한다.

## 10. 페이지별 요구사항

{pages_md}

## 11. 비기능 요구사항

{markdown_table(["항목", "요구사항", "현재 상태"], [
    ("성능", "무료 인프라에서도 핵심 기능 동작", "Render/TiDB 운영 확인, 콜드스타트 제약 있음"),
    ("보안", "토큰·비밀번호 해시, 권한 검증, 기업 격리", "구현 및 테스트 완료"),
    ("정합성", "미입력과 0 구분, 외래키 검사", "nullable 설계 및 sqlite FK 검사 적용"),
    ("AI 안전", "옵트인·최소 전송·인젝션 가드·폴백", "구현 및 테스트 완료"),
    ("감사", "주요 입력·수정·발송 추적", "audit_logs 구현"),
    ("이용 조건", "외부 데이터 출처·라이선스 관리", "DATA_LICENSES.md 문서화"),
    ("취약점 스캔", "의존성 스캔 자동화", "미구축, 후속 과제"),
])}

## 12. 결정 및 미결 사항

{markdown_table(["항목", "상태", "내용"], [
    ("서비스 콘셉트", "결정", "내부 데이터 + 외부 시장 데이터 + AI 해석 + 사람의 의사결정"),
    ("DB", "결정", "개발 SQLite, 운영 TiDB Cloud"),
    ("배포", "결정", "Render Blueprint, 실배포 완료"),
    ("LLM", "결정", "Gemini gemini-3.5-flash, 규칙 엔진 폴백"),
    ("이메일", "결정", "Resend HTTPS API 우선, SMTP 폴백"),
    ("카카오 알림", "미결", "사업자등록·벤더 계약 필요"),
    ("외부 API 키", "미결", "EXIM/ECOS/FRED/EIA/DART 키 대기"),
    ("ERP 연동", "후속", "별도 ERP 완성 후 API 연동 검토"),
    ("사업자 인증 강화 운영 반영", "미결", "로컬 검증 완료, 운영 배포 승인 필요"),
])}
"""

# 요구사항 명세서 작성본 저장
req_out = os.path.join(ARTIFACT_DIR, "dayribbon_요구사항_명세서_작성본.md")
with open(req_out, "w", encoding="utf-8") as f:
    f.write(requirements_md)

# 산출물 HWPX 생성
rich_header_src = os.path.join(LOG_DIR, "프로젝트_진행일지_1단계_기획분석.hwpx")
rich_header = load_bytes(rich_header_src, "Contents/header.xml")

artifact_specs = [
    ("01_기획분석_산출물.hwpx", "dayribbon_01_기획분석_산출물_작성본.hwpx", planning_md, "dayribbon 1단계 기획·분석 산출물 작성본"),
    ("02_설계_산출물.hwpx", "dayribbon_02_설계_산출물_작성본.hwpx", design_md, "dayribbon 2단계 설계 산출물 작성본"),
    ("03_구현_산출물.hwpx", "dayribbon_03_구현_산출물_작성본.hwpx", implementation_md, "dayribbon 3단계 구현 산출물 작성본"),
    ("04_배포_산출물.hwpx", "dayribbon_04_배포_산출물_작성본.hwpx", deployment_md, "dayribbon 4단계 배포 산출물 작성본"),
    ("05_피드백_산출물.hwpx", "dayribbon_05_피드백_산출물_작성본.hwpx", feedback_md, "dayribbon 5단계 피드백 산출물 작성본"),
]

for src_name, out_name, md, title in artifact_specs:
    src = os.path.join(ARTIFACT_DIR, src_name)
    dst = os.path.join(ARTIFACT_DIR, out_name)
    root = load_section(src)
    reset_blank_section(root)
    append_markdown(root, md, total_width=50458)
    write_hwpx(src, dst, root, title, header_bytes=rich_header, preview_text=md)

# 진행일지 작성
progress_entries = {
    1: {
        "src": "프로젝트_진행일지_1단계_기획분석.hwpx",
        "out": "dayribbon_프로젝트_진행일지_1단계_기획분석_작성본.hwpx",
        "period": "2026년 11월 25일(수) — 확인 가능한 최초 기획·개발일",
        "subject": "dayribbon BI 서비스 기획 및 정식 전환 분석",
        "task": "프로젝트 목적·차별점·20단계 계획·전환 전략 수립",
        "goal": "서비스 방향과 개발 범위 확정",
        "instruction": "데모 보존, 실제/가상 데이터 구분, 최종 결정은 사람",
        "done": "통합 기획서·전환 분석 보고서·개발 계획 작성",
        "not_done": "외부 시장 수요 실증 조사·팀원 인적 정보 확인",
        "result": "B2B SaaS BI 방향과 20단계 계획 확정",
        "meeting": "공식 회의록 없음 — 문서 기록으로 확인",
        "problem": "개발 인원 4인에서 2인으로 축소, 일정 불확실",
        "unresolved": "타깃 고객 요구사항의 현장 검증 필요",
        "next": "시스템 아키텍처·DB·권한·수집 구조 설계",
        "appendix": """## 날짜별 상세 개발 기록

| 날짜 | 확인 근거 | 실제 수행 내용 | 결과 |
|---|---|---|---|
| 2026-11-25 | 기획서 PDF | 서비스 목적, 고객, 20단계 계획, 1차~3차 개발 범위 정의 | 프로젝트 방향 확정 |
| 2026-11-25 | 데모 git 12:10~12:58 | BI 데모 초기 구현, 오류 수정, 전환 분석, 테스트·보안·전환 준비 | 데모 20단계 완료 |
| 2026-11-25 | 정식 git 13:50~17:46 | 정식 프로젝트 독립 환경 구성 및 전환 A/B/C 핵심 작업 착수 | 정식 전환 기반 확보 |

작업 시간은 개별 작업별로 기록되어 있지 않으므로 임의로 기재하지 않는다. 위 시각은 Git 커밋 기록 시각이며 실제 작업 시작·종료 시간과 동일하지 않을 수 있다.

### 작업 계획 및 실제 수행 비교

- 계획: 서비스 목적과 고객을 정의하고 경쟁 서비스와 차별점을 정리할 계획이었다.
- 실제: 통합 기획서에서 B2B SaaS, 중소·중견기업, 반도체·제조업 우선 적용, 사람이 최종 결정하는 구조를 확정하였다.
- 계획: 데모와 정식 서비스의 관계를 정리할 계획이었다.
- 실제: 원본 데모는 보존하고 정식 프로젝트를 별도 독립 저장소로 분리하였다.

### 발생한 문제와 해결

- 대시보드 `fmtDate` 누락, `Card` props 오류, `demo_events` import 누락이 확인되어 수정하였다.
- 프론트엔드 오류가 전체 화면을 중단시키지 않도록 `ErrorBoundary`를 추가하였다.
- 개발 인원이 4인에서 2인으로 축소되어 역할 분담과 개발 범위를 재조정하였다.

### 검증 및 완료 판단

- 데모 20단계 계획이 문서상 완료로 정리되었다.
- 초기 pytest 22건이 통과했고, 이후 전환 준비 단계에서 23건으로 확장되었다.
- 외부 시장 수요 실증 조사와 실제 고객 인터뷰는 수행하지 않아 후속 과제로 남겼다."""
    },
    2: {
        "src": "프로젝트_진행일지_2단계_설계.hwpx",
        "out": "dayribbon_프로젝트_진행일지_2단계_설계_작성본.hwpx",
        "period": "2026년 11월 25일(수) ~ 11월 26일(목) — 실제 설계·구현 병행",
        "subject": "인증·워크스페이스·DB·수집·AI 분석·배포 구조 설계",
        "task": "시스템 구조와 데이터 흐름 설계",
        "goal": "정식 서비스 전환이 가능한 안전한 구조 확정",
        "instruction": "기업별 격리, 무료 운영, LLM 실패 시 폴백",
        "done": "DB 28테이블·권한·수집기·KPI·LLM·배포 설계 반영",
        "not_done": "ERP 표준 연동 상세 설계·OCR 처리 설계 구현",
        "result": "Alembic·수집·분석·발송 구조가 코드로 구현됨",
        "meeting": "공식 회의록 없음 — 설계 문서와 커밋으로 확인",
        "problem": "SQLite와 TiDB의 FK 검사 차이가 후반에 발견됨",
        "unresolved": "백그라운드 분석 큐·운영 모니터링 상세 설계",
        "next": "백엔드·프론트엔드·AI 분석 기능 구현",
        "appendix": """## 날짜별 상세 개발 기록

| 날짜 | 확인 근거 | 실제 수행 내용 | 결과 |
|---|---|---|---|
| 2026-11-25 | 정식 git 14:26 | 정식 전환 A — Alembic, 회원가입, 온보딩, 워크스페이스, 권한 설계·구현 | pytest 39/39 기록 |
| 2026-11-25 | 정식 git 16:20 | 정식 전환 B — 수집기 인터페이스, RSS/EXIM/ECOS, 스케줄 설계 | 실제 데이터 수집 기반 마련 |
| 2026-11-25 | 정식 git 17:46 | 공통 데이터 구조, 수집 스케줄, KPI/위험/LLM 분석 설계 | pytest 94/94 기록 |
| 2026-11-26 | 정식 git 13:59~15:29 | Render Blueprint, TiDB TLS, 마이그레이션 운영 구조 설계 | 실배포 구조 확정 |
| 2026-11-26 | 운영 버그 수정 | audit company_id FK 문제를 통해 DB 정합성 설계 보완 | sqlite FK 검사 적용 |

설계와 구현이 같은 날 병행되었으므로 학원 일정상의 설계 기간과 실제 Git 기록이 완전히 일치하지 않는다.

### 설계 결과물

- 인증: opaque token 해시 저장, 토큰 만료, 로그인 잠금, 비밀번호 재설정 토큰 설계
- 권한: OWNER/ADMIN/MEMBER/VIEWER와 memberships 기반 워크스페이스 권한 설계
- 데이터: 공통 외부 데이터는 company_id NULL로 저장하고 기업별 점수를 분리하는 구조 설계
- 분석: KPI와 위험은 Python이 계산하고 LLM은 해석만 수행하는 책임 분리 설계
- 배포: dev SQLite와 production TiDB를 환경변수로 분리하고 production SQLite 기동을 거부하는 설계

### 설계상 확인된 문제와 보완

- 초기에는 sqlite와 TiDB의 외래키 검사 차이를 충분히 반영하지 못했다. 운영 장애 후 sqlite 테스트에도 FK 검사를 적용하였다.
- 스케줄러가 하나의 긴 트랜잭션을 유지하면 TiDB 락 경합이 발생할 수 있음을 확인하고 작업 단위 commit 구조로 보완하였다.
- 무료 인프라에서는 SMTP와 LLM 호출 한도가 제약이 되므로 Resend HTTPS API와 규칙 엔진 폴백을 설계에 반영하였다."""
    },
    3: {
        "src": "프로젝트_진행일지_3단계_구현.hwpx",
        "out": "dayribbon_프로젝트_진행일지_3단계_구현_작성본.hwpx",
        "period": "2026년 11월 25일(수) ~ 12월 2일(수) — 실제 구현 확인 기간",
        "subject": "BI·AI 분석·수집·발송·사업자 인증 기능 구현",
        "task": "백엔드·프론트엔드·분석·운영 기능 통합 구현",
        "goal": "실제 배포 가능한 정식 서비스 완성",
        "instruction": "기존 기능 보존, 완료/미완료 구분, 테스트 후 기록",
        "done": "인증·업로드·수집·KPI·Gemini·Resend·보고서 구현",
        "not_done": "카카오 실발송·OCR·ERP 연동·외부 사용자 시범",
        "result": "현재 pytest 163/163, 프론트엔드 빌드 성공",
        "meeting": "팀원 병합 및 담당 분배는 Git·문서로 확인",
        "problem": "외부 API 키·LLM 무료 한도·Render 무료 플랜 제약",
        "unresolved": "사업자 인증 운영 반영, 분석 큐, 취약점 스캔",
        "next": "운영 배포 상태 점검 및 미반영 변경 배포 승인",
        "appendix": """## 날짜별 상세 개발 기록

| 날짜 | 실제 수행 내용 | 검증 결과 |
|---|---|---|
| 2026-11-25 | 데모 구현 보완, 정식 프로젝트 생성, 회원·기업·권한·수집·KPI·LLM 기반 구현 | 당시 pytest 94/94 |
| 2026-11-26 | Render 배포, 알림 실발송 큐, 운영 상태 API, CI, 운영 FK 오류 수정 | 당시 pytest 106/106까지 확장 |
| 2026-11-27 | 초대/재설정 메일 큐, Resend 어댑터, 보고서 자동 이메일·PDF 첨부 | 당시 pytest 109/109 |
| 2026-11-30 | 스케줄러 안정성, 한글 PDF, GDELT 저장 검증, 업로드 검증 개선 | 당시 pytest 120/120 및 팀 기준 133건 기록 |
| 2026-12-01 | Gemini 실연동, 팀원 병합, 운영 배포, 사용자 가이드·아키텍처 문서, 금융 화면 통합 | 당시 pytest 136/136 |
| 2026-12-02 | PDF 겹침 수정, 전체 보기 탭, 사업자 인증·국세청 실연동·DB 정합성 강화 | 당시 pytest 146/146 이후 추가 테스트 반영 |
| 2026-12-08 | 현재 소스 전체 재검증 | pytest 163/163, vite build 성공 |

동일한 기능을 여러 날 반복 기재하지 않고, Git 커밋과 개발 문서에 확인된 실제 변경만 정리하였다.

### 주요 구현 내용 보충

- 백엔드: 인증·기업·내부 데이터·수집·KPI·분석·시뮬레이션·알림·의사결정·보고서·감사·운영 API 구현
- 프론트엔드: 온보딩, 대시보드, 뉴스, 금융 지표, 내부 데이터, KPI, AI 분석, 알림, 보고서, 설정, 이용 안내 화면 구현
- AI: Gemini 응답 파싱, 기업 옵트인, 프롬프트 인젝션 가드, 토큰 기록, 규칙 기반 폴백 구현
- 운영: 발송 큐, Resend 이메일, 월간 보고서 PDF 첨부, 스케줄러 중복 방지, CI 구현
- 팀원 병합: 내부 실적 입력·업로드 검증 개선과 금융/뉴스 화면 통합을 병합하고 양쪽 기능을 보존하였다.

### 오류 해결 및 검증

- 운영 회원가입/로그인 500은 audit FK 문제로 확인되어 nullable 마이그레이션과 FK 테스트로 해결하였다.
- Render SMTP 차단은 Resend HTTPS API로 우회하였다.
- Gemini 응답 형식 불안정은 raw_decode와 Pydantic 검증 보완으로 해결하였다.
- 최종적으로 2026-12-08 현재 소스 기준 pytest 163/163, 프론트엔드 vite build가 통과하였다. 다만 datetime deprecation warning은 남아 있다."""
    },
    4: {
        "src": "프로젝트_진행일지_4단계_배포.hwpx",
        "out": "dayribbon_프로젝트_진행일지_4단계_배포_작성본.hwpx",
        "period": "2026년 11월 26일(목) ~ 12월 1일(월) — 실제 배포 확인 기간",
        "subject": "Render·TiDB 운영 배포와 외부 서비스 실연동",
        "task": "운영 환경 구축, DB 마이그레이션, 실제 서비스 검증",
        "goal": "외부에서 접속 가능한 서비스 운영 상태 확보",
        "instruction": "main 배포 승인, 비밀값 미노출, 실데이터 보존",
        "done": "Render·TiDB·Gemini·Resend 실연동 및 CI 구성",
        "not_done": "사업자 인증 강화 운영 반영·백업 복구 실습",
        "result": "웹·API·DB 운영 배포 완료, 사업자 인증은 반영 대기",
        "meeting": "배포 승인 및 브랜치 규칙은 프로젝트 문서로 관리",
        "problem": "무료 플랜 슬립, SMTP 차단, TiDB 락, Gemini 429",
        "unresolved": "모니터링 알림·IP 허용 축소·운영 백업 정책",
        "next": "피드백 수집 및 운영 개선",
        "appendix": """## 날짜별 상세 배포 기록

| 날짜 | 실제 수행 내용 | 결과 |
|---|---|---|
| 2026-11-26 | render.yaml Blueprint, TiDB TLS 접속, alembic upgrade, 정적 사이트/API 배포 | dayribbon-web·dayribbon-api 운영 확인 |
| 2026-11-26 | 레거시 뉴스 11,245건 이관, health/db mysql 확인 | 운영 DB 실데이터 구성 |
| 2026-11-26 | 회원가입/로그인 500 원인 수정 | FK nullable화 및 sqlite FK 검사 재발 방지 |
| 2026-11-27 | SMTP 차단 확인 후 Resend HTTPS API 도입 | 실제 테스트 메일 수신 |
| 2026-11-30 | 월간 보고서 자동 생성·PDF 첨부 발송, 스케줄러 락 대응 | 운영 안정성 향상 |
| 2026-12-01 | 팀원 병합 main 배포, 업로드 운영 검증, Gemini 운영 실연동 | AI 분석 3건 생성 및 429 폴백 실증 |
| 2026-12-02 | PDF 텍스트 겹침 수정이 origin/main에 반영 | 현재 운영 기준 커밋 |

localhost를 배포 주소로 기재하지 않았고, 실제 외부 URL만 배포 URL로 표기하였다.

### 배포 검증 세부 결과

- API 헬스체크와 DB 헬스체크에서 운영 서비스와 mysql dialect 연결을 확인하였다.
- 팀원 업로드 기능은 가상 CSV로 미리보기·확정·저장 메타데이터까지 검증한 후 테스트 데이터를 정리하였다.
- Gemini 운영 분석은 실제 KPI만 인용하고 임의 수치를 생성하지 않았으며 토큰과 지연이 `llm_calls`에 기록되었다.
- 월간 보고서는 PDF 첨부 이메일 형식까지 검증되었다.

### 운영 제약 및 미완료 항목

- Render 무료 플랜은 슬립과 콜드스타트 지연이 있다.
- TiDB 허용 목록이 넓게 열려 있어 보안 강화 시 축소가 필요하다.
- 사업자 인증 안정화는 로컬 검증 후 운영 배포 대기 상태이다.
- 백업 복구 실습과 모니터링 알림은 아직 완료되지 않았다."""
    },
    5: {
        "src": "프로젝트_진행일지_5단계_피드백.hwpx",
        "out": "dayribbon_프로젝트_진행일지_5단계_피드백_작성본.hwpx",
        "period": "미착수 — 2026년 12월 8일 기준 외부 피드백 없음",
        "subject": "사용자 피드백 수집 및 개선 반영(예정)",
        "task": "시범 사용, 피드백 수집, 오류 수정, 결과 정리",
        "goal": "실제 사용 관점의 개선 사항 도출",
        "instruction": "미실시 항목을 완료로 기록하지 않음",
        "done": "내부 운영 피드백 기반 개선만 반영",
        "not_done": "외부 사용자 시범·설문·인터뷰·정식 피드백 회의",
        "result": "5단계는 예정 상태로 관리",
        "meeting": "외부 피드백 회의 없음",
        "problem": "실제 사용성 검증 부족",
        "unresolved": "시연 대상·일정·질문지·피드백 반영 범위",
        "next": "시범 계정 점검 후 사용자 피드백 수집",
        "appendix": """## 내부 피드백 반영 기록

| 확인 경로 | 문제 | 반영 결과 |
|---|---|---|
| 운영 로그인 장애 | 기업 미등록 사용자 audit FK 오류 | company_id nullable화 및 테스트 환경 FK 검사 |
| 운영 발송 실패 | Render SMTP 포트 차단 | Resend HTTPS API 도입 |
| 운영 보고서 | 한글 폰트 부재·PDF 텍스트 겹침 | NanumGothic 설치 및 줄바꿈 수정 |
| AI 실연동 | Gemini 비결정적 응답·429 | 파싱 견고화와 규칙 엔진 폴백 검증 |
| 업로드 사용성 | 저장 전 오류 확인 필요 | 미리보기 2단계 업로드 |
| 신규 사용자 안내 | 메뉴 사용법 부족 | 이용 안내 페이지 추가 |

외부 피드백은 실제로 수행하지 않았으므로 본 진행일지에서는 완료로 작성하지 않는다.

### 피드백 단계 수행 계획

- 시연 전 데모 워크스페이스와 권한별 계정을 점검한다.
- 회원가입부터 기업 등록, 업로드, 분석 확인, 의사결정까지 사용자 흐름을 관찰한다.
- 화면 이해도, 분석 신뢰도, 필요 기능, 오류 상황을 질문지로 수집한다.
- 수집 결과를 오류 수정과 기능 개선으로 구분하고 각 항목의 검증 결과를 기록한다.

### 완료 여부 판단

- 완료: 내부 운영 피드백 기반 개선 일부 반영
- 미완료: 외부 사용자 시범, 설문, 인터뷰, 피드백 회의, 반영 결과 비교
- 다음 작업: 시연 대상과 일정을 확정한 후 피드백 수집"""
    },
}

for stage, spec in progress_entries.items():
    src = os.path.join(LOG_DIR, spec["src"])
    dst = os.path.join(LOG_DIR, spec["out"])
    root = load_section(src)
    replace_cell(root, 1, 0, 2, spec["period"])
    replace_cell(root, 1, 1, 0, ["조 번호", "확인 필요"], para_pr="3", char_pr="1")
    replace_cell(root, 1, 1, 2, spec["subject"])
    replace_cell(root, 1, 2, 2, "송성근 외 1명(성명 확인 필요)")
    replace_cell(root, 1, 3, 1, spec["task"])
    replace_cell(root, 1, 4, 1, spec["goal"])
    replace_cell(root, 1, 5, 1, spec["instruction"])
    replace_cell(root, 1, 6, 1, spec["done"])
    replace_cell(root, 1, 7, 1, spec["not_done"])
    replace_cell(root, 1, 8, 1, spec["result"])
    replace_cell(root, 1, 9, 1, spec["meeting"])
    replace_cell(root, 1, 10, 1, spec["problem"])
    replace_cell(root, 1, 11, 1, spec["unresolved"])
    replace_cell(root, 1, 12, 1, spec["next"])
    replace_cell(root, 1, 13, 1, "송성근 (서명)", para_pr="4")
    strip_linesegarray(root)
    append_markdown(root, spec["appendix"], first_page_break=True, table_id_start=3000)
    write_hwpx(src, dst, root, f"dayribbon {stage}단계 프로젝트 진행일지 작성본", preview_text=spec["appendix"])

print("생성 완료")
print(req_out)
for _, out_name, _, _ in artifact_specs:
    print(os.path.join(ARTIFACT_DIR, out_name))
for spec in progress_entries.values():
    print(os.path.join(LOG_DIR, spec["out"]))
