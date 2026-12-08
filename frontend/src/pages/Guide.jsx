import React from 'react'
import { Link } from 'react-router-dom'
import { Card, SectionTitle } from '../components/ui'

const GUIDES = [
  {
    menu: '경영 대시보드', path: 'dashboard', icon: '📊',
    who: '대표·경영진 — 매일 아침 확인',
    how: '회사 전체 상태를 한눈에 봅니다. 이번 달 매출·영업이익, 위험 점수, 긴급 알림이 카드로 표시됩니다. 숫자가 비어 있으면 내부 데이터 관리에서 실적을 먼저 입력하세요.',
    result: '오늘 무엇을 살펴야 하는지 우선순위를 파악할 수 있습니다.',
  },
  {
    menu: '뉴스 · 산업 동향', path: 'news', icon: '📰',
    who: '전 직원',
    how: '우리 회사의 업종·제품·거래 국가와 관련된 뉴스를 자동으로 모아 보여줍니다. 6시간마다 자동 수집되며, 위험 키워드가 포함된 뉴스는 따로 표시됩니다.',
    result: '환율·관세·원자재 등 회사에 영향을 줄 외부 변화를 놓치지 않습니다.',
  },
  {
    menu: '금융 · 경제 지표', path: 'finance', icon: '📈',
    who: '재무 담당·경영진',
    how: '환율·금리·원자재 가격 등 시장 지표를 확인합니다.',
    result: '수출입·자금 계획에 필요한 시장 흐름을 파악합니다.',
  },
  {
    menu: '내부 데이터 관리', path: 'data', icon: '🗄️',
    who: '실무 담당자 — 매달 초 입력',
    how: '월별 재무 실적(매출·영업이익 등)과 제품별·거래처별·원자재별 데이터를 입력하거나 엑셀 파일로 올립니다. 가장 중요한 메뉴입니다 — 여기 입력된 데이터가 모든 분석의 기초가 됩니다. 전체 보기 탭에서는 모든 월 데이터를 한눈에 조회할 수 있습니다.',
    result: '실적 입력 즉시 KPI·위험 분석이 자동으로 다시 계산됩니다.',
  },
  {
    menu: '경영 KPI 분석', path: 'kpi', icon: '🎯',
    who: '경영진',
    how: '매출 성장률·영업이익률·고객 집중도 같은 핵심 지표를 월별 추이로 확인합니다.',
    result: '회사의 체력이 좋아지는지 나빠지는지 숫자로 확인합니다.',
  },
  {
    menu: 'AI 경영 분석', path: 'analysis', icon: '🤖',
    who: '경영진',
    how: 'AI가 최신 실적과 뉴스를 종합해 위험 요인과 대응 제안을 작성합니다. 분석 실행 버튼을 누르면 최신 데이터로 다시 분석합니다. AI를 사용할 수 없는 경우 규칙 기반 분석으로 표시됩니다.',
    result: '데이터를 사람의 말로 풀이한 경영 진단과 행동 제안을 얻습니다.',
  },
  {
    menu: '위험 시뮬레이션', path: 'simulation', icon: '🎛️',
    who: '경영진·재무 담당',
    how: '"환율이 5% 오르면?" "주요 거래처 매출이 20% 줄면?" 같은 가정을 입력해 영업이익 변화를 미리 계산해 봅니다.',
    result: '최악의 상황에서 손익이 어떻게 되는지 미리 대비할 수 있습니다.',
  },
  {
    menu: '알림 센터', path: 'alerts', icon: '🔔',
    who: '전 직원',
    how: '위험 점수 상승, 긴급 뉴스, 실적 입력 지연 같은 중요 변화가 자동으로 알림으로 옵니다. 읽지 않은 알림은 메뉴에 숫자로 표시됩니다.',
    result: '급한 일을 놓치지 않고 바로 확인할 수 있습니다.',
  },
  {
    menu: '의사결정 · 후속 조치', path: 'decisions', icon: '✅',
    who: '경영진 — 결정권자가 기록',
    how: 'AI 분석이나 알림을 보고 내린 결정(예: "원자재 선구매", "거래처 다변화 추진")을 기록하고 후속 조치를 추적합니다.',
    result: '왜 그런 결정을 했는지 기록이 남고, 실행까지 관리됩니다.',
  },
  {
    menu: '월간 경영 보고서', path: 'reports', icon: '📄',
    who: '대표 — 매달 자동 발송',
    how: '매월 초 지난달 실적·분석·뉴스를 모은 PDF 보고서가 자동으로 만들어져 이메일로 발송됩니다. 여기서 직접 생성하거나 다시 내려받을 수도 있습니다.',
    result: '회의 자료로 바로 쓸 수 있는 월간 보고서를 받습니다.',
  },
  {
    menu: '기업 설정', path: 'settings', icon: '⚙️',
    who: '관리자',
    how: '회사 정보(업종·제품·수출국가 등)를 등록·수정합니다. 사업자등록번호를 수정하면 인증이 다시 진행됩니다. 직원 초대와 권한 관리, 알림 설정도 여기서 합니다.',
    result: '회사 정보가 정확할수록 뉴스 선별과 분석이 정확해집니다.',
  },
  {
    menu: '감사 추적 로그', path: 'audit', icon: '🧾',
    who: '관리자·감사 담당',
    how: '누가 언제 데이터를 입력·수정·발송했는지 기록을 조회합니다.',
    result: '데이터 변경 이력을 투명하게 추적할 수 있습니다.',
  },
  {
    menu: '운영 상태', path: 'ops', icon: '🖥️',
    who: '관리자 전용',
    how: '뉴스 수집기·자동 분석 등 시스템 자동화 작업의 동작 상태를 확인합니다.',
    result: '시스템이 정상적으로 돌고 있는지 점검할 수 있습니다.',
  },
]

const FLOW = [
  ['1. 회사 정보 등록', '기업 설정에서 업종·제품·거래 국가를 정확히 입력 — 분석의 출발점'],
  ['2. 실적 입력', '내부 데이터 관리에서 매달 초 지난달 실적 입력 또는 엑셀 업로드'],
  ['3. 대시보드 확인', '아침에 대시보드와 알림 센터로 회사 상태 점검'],
  ['4. 분석 검토', 'AI 경영 분석과 KPI로 위험 요인과 대응 방향 확인'],
  ['5. 결정과 기록', '의사결정 메뉴에 결정 내용과 후속 조치를 기록'],
  ['6. 보고서 공유', '월간 보고서로 경영진·팀과 결과 공유'],
]

export default function Guide() {
  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">이용 안내</h1>
        <p className="text-sm text-slate-500 mt-1">
          dayribbon은 회사의 실적 데이터와 외부 뉴스·경제 지표를 모아 AI가 경영 위험과 기회를 분석해 드리는 서비스입니다.
          아래에서 메뉴별 사용법을 확인하세요.
        </p>
      </div>

      <Card>
        <SectionTitle>처음 시작하기 — 한 달 이용 흐름</SectionTitle>
        <div className="mt-3 space-y-2">
          {FLOW.map(([title, desc]) => (
            <div key={title} className="flex gap-3 items-start">
              <div className="font-bold text-brand-700 text-sm whitespace-nowrap w-28">{title}</div>
              <div className="text-sm text-slate-600">{desc}</div>
            </div>
          ))}
        </div>
        <div className="mt-4 bg-brand-50 border border-brand-100 rounded-lg px-4 py-3 text-sm text-brand-900">
          핵심 — 사용자가 직접 하는 일은 3가지뿐입니다: <b>회사 정보 등록 · 매달 실적 입력 · 결정 기록</b>.
          뉴스 수집, 분석, 알림, 보고서는 모두 자동입니다.
        </div>
      </Card>

      <div>
        <h2 className="text-base font-bold text-slate-800 mb-3">메뉴별 사용법</h2>
        <div className="space-y-3">
          {GUIDES.map(g => (
            <Card key={g.menu}>
              <div className="flex items-center gap-2 mb-2">
                <span className="text-lg">{g.icon}</span>
                <Link to={`/app/${g.path}`} className="font-bold text-slate-800 hover:text-brand-700">{g.menu}</Link>
                <span className="text-xs text-slate-400 ml-auto">{g.who}</span>
              </div>
              <p className="text-sm text-slate-600 leading-relaxed">{g.how}</p>
              <p className="text-sm text-emerald-700 mt-1.5">→ {g.result}</p>
            </Card>
          ))}
        </div>
      </div>

      <Card>
        <SectionTitle>자주 묻는 질문</SectionTitle>
        <div className="mt-2 space-y-3 text-sm">
          <div>
            <div className="font-medium text-slate-800">사업자 인증이 확인 중이라고 나옵니다.</div>
            <div className="text-slate-600 mt-0.5">사업자등록번호·대표자명·개업일자가 국세청 등록 정보와 일치하는지 확인하는 중입니다. 신규 사업자는 국세청 반영까지 1~2일 걸릴 수 있습니다. 정보를 잘못 입력했다면 기업 설정에서 수정하거나, 설정의 "다시 인증하기"로 재시도할 수 있습니다. 이 확인은 등록 정보의 일치 여부를 보는 것으로 대표자 본인 인증은 아닙니다.</div>
          </div>
          <div>
            <div className="font-medium text-slate-800">분석이 비어 있거나 "규칙 기반"이라고 나옵니다.</div>
            <div className="text-slate-600 mt-0.5">AI 분석은 회사가 외부 AI 이용을 승인한 경우에만 동작합니다. 미승인 시에도 규칙 기반 분석은 동일하게 제공되며, 화면에 분석 방식이 표시됩니다.</div>
          </div>
          <div>
            <div className="font-medium text-slate-800">우리 회사 데이터가 다른 회사에 보이나요?</div>
            <div className="text-slate-600 mt-0.5">아닙니다. 모든 데이터는 기업 단위로 완전히 격리되어 다른 기업 사용자는 볼 수 없습니다.</div>
          </div>
        </div>
      </Card>
    </div>
  )
}
