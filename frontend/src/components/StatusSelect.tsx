import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { STATUS_META, TONE_CLASS } from '../lib/format'

export function StatusPill({ status }: { status: string }) {
  const meta = STATUS_META[status] ?? { label: status, tone: 'neutral' }
  return (
    <span className={`chip border ${TONE_CLASS[meta.tone]}`}>{meta.label}</span>
  )
}

export function StatusSelect({
  value, onChange, disabled,
}: { value: string; onChange: (next: string) => void; disabled?: boolean }) {
  const { data: statuses } = useQuery({
    queryKey: ['statuses'],
    queryFn: api.statuses,
    staleTime: Infinity,
  })
  return (
    <select
      value={value}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value)}
      className="input h-9 w-auto min-w-[9.5rem] cursor-pointer py-0 text-sm"
      aria-label="Application status"
    >
      {(statuses ?? []).map((s) => (
        <option key={s.value} value={s.value}>{s.label}</option>
      ))}
    </select>
  )
}
