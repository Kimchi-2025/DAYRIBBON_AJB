// AI 의사결정 안건 초안의 브라우저 로컬 저장소 — 회의·기업·사용자별로 격리한다.
// DB 스키마 변경 없이 페이지 이동·새로고침 후에도 초안을 복원하기 위한 최소 대안이며,
// 저장 범위는 해당 브라우저에 한정된다(다른 PC·브라우저와 공유되지 않음).
const PREFIX = 'dayribbon:agenda-draft:'
const FORM_PREFIX = 'dayribbon:decision-form:'

export function draftKey(companyId, meetingId) {
  return `${PREFIX}${companyId || 'none'}:${meetingId}`
}

export function loadDraft(companyId, meetingId) {
  try {
    const raw = localStorage.getItem(draftKey(companyId, meetingId))
    if (!raw) return null
    const saved = JSON.parse(raw)
    return saved && saved.draft && saved.links ? saved : null
  } catch { return null }
}

export function saveDraft(companyId, meetingId, record) {
  try {
    localStorage.setItem(draftKey(companyId, meetingId),
      JSON.stringify({ ...record, saved_at: new Date().toISOString() }))
  } catch { /* 저장소를 쓸 수 없으면 화면 상태만 유지한다. */ }
}

export function clearDraft(companyId, meetingId) {
  try { localStorage.removeItem(draftKey(companyId, meetingId)) } catch { /* 무시 */ }
}

// 기업의 '등록 대기' 초안 목록 — 의사결정 페이지가 다른 메뉴 이동 후 복원할 때 사용한다.
export function pendingDrafts(companyId) {
  const prefix = `${PREFIX}${companyId || 'none'}:`
  const found = []
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i)
      if (!key?.startsWith(prefix)) continue
      const saved = JSON.parse(localStorage.getItem(key) || 'null')
      if (saved?.pending_registration && saved.draft && saved.links) {
        found.push({ ...saved, meeting_id: Number(key.slice(prefix.length)) })
      }
    }
  } catch { /* 무시 */ }
  return found.sort((a, b) => String(b.saved_at).localeCompare(String(a.saved_at)))
}

// 의사결정 등록 폼의 작성 중 내용 — 안건 초안과 별도 키로 보관한다.
export function saveFormDraft(companyId, meetingId, form) {
  try {
    localStorage.setItem(FORM_PREFIX + (companyId || 'none') + ':' + (meetingId || 'new'),
      JSON.stringify(form))
  } catch { /* 무시 */ }
}
export function loadFormDraft(companyId, meetingId) {
  try {
    const saved = JSON.parse(localStorage.getItem(
      FORM_PREFIX + (companyId || 'none') + ':' + (meetingId || 'new')) || 'null')
    return saved && typeof saved === 'object' ? saved : null
  } catch { return null }
}
export function clearFormDraft(companyId, meetingId) {
  try { localStorage.removeItem(FORM_PREFIX + (companyId || 'none') + ':' + (meetingId || 'new')) }
  catch { /* 무시 */ }
}

// 안건 실행 사항 한 항목을 한 줄 텍스트로 — 구조화 객체와 기존 문자열 초안을 모두 처리한다.
export function actionText(action) {
  if (!action || typeof action !== 'object') return String(action || '')
  const meta = [['담당', action.assignee], ['기한', action.due_date]]
    .filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`).join(' · ')
  return [action.title, action.description, meta && `(${meta})`].filter(Boolean).join(' — ')
}

// 안건 초안 → 의사결정 등록 폼 초기값(안건 등록은 별도 — 채택이 아니다).
export function decisionDraftFrom(agenda, links) {
  const lines = (label, items) => (items || []).length ? `${label}\n${items.map(actionText).join('\n')}` : ''
  const refs = [['회의', links?.meeting_id && '#' + links.meeting_id],
    ['분석', links?.analysis_result_id && '#' + links.analysis_result_id],
    ['시뮬레이션', (links?.simulation_ids || []).map(id => '#' + id).join(', ')]]
    .filter(([, v]) => v).map(([k, v]) => `${k} ${v}`).join(' · ')
  const reason = [['해결하려는 경영 문제', agenda.problem], ['논의 결과 · 제안 전략', agenda.proposal],
    ['논의 근거', agenda.basis], refs && ['참조', refs]]
    .filter(([, v]) => v?.trim()).map(([k, v]) => `${k} · ${v}`).join('\n\n')
    + lines('\n\n주요 위험', agenda.risks)
  const execution_plan = [lines('주요 실행 사항', agenda.actions),
    lines('예상 효과', agenda.expected_effects), lines('전제 조건', agenda.preconditions)]
    .filter(Boolean).join('\n\n')
  return { title: agenda.title || '', reason, execution_plan,
    assignee: agenda.assignee || '', due_date: agenda.due_date || '',
    actions: agenda.actions || [], links }
}
