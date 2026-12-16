# -*- coding: utf-8 -*-
"""TTS 먼저 생성 — 나레이션 길이를 재서 녹화 구간 길이를 결정."""
import asyncio, json, re, subprocess
from pathlib import Path
import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = Path(r"E:/송성근(심화)/dayribbon/dayribbon")
OUT = ROOT / "docs" / "ppt_assets_v3"
AUDIO = OUT / "_audio"
AUDIO.mkdir(exist_ok=True)
VOICE = "ko-KR-SunHiNeural"

# 존댓말 나레이션 — 순서는 영상 흐름과 동일
NARR = [
    ("login", "데모 회사의 대표 계정으로 로그인하겠습니다. 로그인을 하면, 우리 회사의 경영 화면이 바로 열립니다."),
    ("dashboard", "경영 대시보드입니다. 매출과 영업이익 같은 핵심 지표가 카드로 모여 있어서, 회사의 상태를 한눈에 파악할 수 있습니다. 오른쪽 위의 분석 기준일을 바꾸시면, 그 날짜를 기준으로 모든 숫자가 다시 계산됩니다."),
    ("news", "뉴스 산업 동향입니다. 공시와 뉴스를 자동으로 수집하고, 인공지능이 중요도를 매겨서 핵심 내용을 요약해 드립니다. 항목을 눌러 보시면 상세 분석이 펼쳐집니다."),
    ("finance", "금융 경제 지표 화면입니다. 환율, 금리, 원자재 가격처럼 회사 밖의 경제 숫자를 수집기가 자동으로 모아서, 흐름과 함께 보여드립니다."),
    ("data", "내부 데이터 관리입니다. 실적을 직접 입력하거나 파일로 올리시면, 저장하기 전에 무엇이 바뀌는지 미리 검증해 드립니다. 지금 화면처럼 회사 총매출과 거래처 매출 합계가 다르면 차이 금액을 바로 계산해 보여드리기 때문에, 누락이나 입력 오류를 놓치지 않으실 수 있습니다."),
    ("closing", "월별 마감 탭을 눌러 보시면, 최근 열두 달 동안 어떤 자료가 등록되어 있고 어떤 달이 비어 있는지, 히트맵으로 한눈에 보실 수 있습니다. 검토가 끝난 달은 마감을 기록해서, 이후에 변경이 생기면 다시 확인하실 수 있습니다."),
    ("kpi", "경영 KPI 분석입니다. 재무, 판매, 구매, 생산, 자금 다섯 분야로 나누어 목표 대비 달성률을 보여드리며, 아직 없는 지표는 어떤 자료가 필요한지도 안내해 드립니다."),
    ("analysis", "AI 종합 경영 분석입니다. 분석 생성 버튼을 누르시면, 인공지능이 회사의 내부 실적과 외부 뉴스를 함께 읽고, 이번 달 무엇이 문제이고 무엇이 기회인지 문장으로 정리해 드립니다. 아래에는 진단의 근거가 된 숫자들이 함께 표시되어, 결과를 직접 검증해 보실 수 있습니다."),
    ("meeting", "AI 경영전략 회의실입니다. 분석으로 도출된 전략들이 우선순위와 함께 정리되어 있고, 전략을 선택하시면 인공지능과 대화하며 실행 방법과 조건을 상담받으실 수 있습니다. 필요하면 시뮬레이션 검토로 바로 이어집니다."),
    ("simulation", "위험 시뮬레이션입니다. 환율 급등 같은 시나리오를 눌러 보시면, 회사의 자금과 손익이 얼마나 달라지는지 미리 계산해서 보여드립니다. 전략을 실행하기 전에 위험을 먼저 확인하실 수 있습니다."),
    ("decisions", "의사결정 후속 조치 화면입니다. 인공지능의 제안을 사람이 검토해서 채택 여부를 기록하고, 실행 과제와 결과를 끝까지 추적합니다. 최종 결정은 항상 사람이 합니다."),
    ("reports", "월간 경영 보고서입니다. 매달 분석 결과가 보고서로 자동 정리되며, PDF로 내려받아 회의 자료로 바로 활용하실 수 있습니다."),
    ("notif", "알림 설정입니다. 위험 알림이나 지표 변동처럼 어떤 알림을 받을지 고르시고, 이메일이나 카카오톡 가운데 받으실 방법을 정하실 수 있습니다. 설정해 두시면 조건이 맞을 때 자동으로 발송됩니다."),
    ("audit", "감사 추적 로그입니다. 누가 언제 무엇을 했는지 시스템이 자동으로 기록하고, 관리자도 수정하거나 삭제할 수 없게 만들어서, 숫자를 믿고 쓰실 수 있습니다."),
    ("ops", "운영 상태 화면입니다. 알림이 몇 건 발송되었는지, 데이터 수집기 일곱 개가 제대로 돌아가고 있는지를, 한 화면에서 감시합니다."),
]

async def gen():
    import edge_tts
    out = []
    for i, (key, text) in enumerate(NARR):
        mp3 = AUDIO / f"step{i}.mp3"
        tts = edge_tts.Communicate(text, VOICE, rate="+8%")
        await tts.save(str(mp3))
        # 길이 측정 — ffmpeg 출력의 Duration 파싱
        r = subprocess.run([FF, "-i", str(mp3)], capture_output=True)
        info = r.stderr.decode(errors="ignore")
        mm = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
        secs = 0.0
        if mm:
            secs = int(mm.group(1)) * 3600 + int(mm.group(2)) * 60 + float(mm.group(3))
        out.append({"key": key, "idx": i, "secs": secs})
        print(f"{key}: {secs:.1f}s")
    (OUT / "tts_durations.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TTS_FIRST_DONE")

asyncio.run(gen())
