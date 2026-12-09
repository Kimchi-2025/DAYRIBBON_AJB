import { Link } from 'react-router-dom'
import { useAuth } from '../auth'

export default function DecisionLink({ analysisId, strategyId, meetingId, simulationId }) {
  const { user } = useAuth()
  if (!['OWNER', 'ADMIN'].includes(user?.role)) return null
  const query = new URLSearchParams({ create: '1' })
  const ids = { analysis_result_id: analysisId, strategy_id: strategyId,
    meeting_id: meetingId, simulation_id: simulationId }
  for (const [key, value] of Object.entries(ids)) if (value) query.set(key, value)
  return <Link className="inline-flex items-center rounded-lg border border-brand-200 px-3 py-1.5 text-sm font-semibold text-brand-700 hover:bg-brand-50"
    to={'/app/decisions?' + query}>의사결정 등록</Link>
}
