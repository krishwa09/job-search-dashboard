import { useMemo, useState } from 'react'
import type { ReactNode } from 'react'

/* Stat tile — a single headline number is not a chart, so it isn't drawn as one. */
export function StatTile({
  label, value, hint, icon, tone = 'neutral', onClick,
}: {
  label: string; value: number | string; hint?: string
  icon?: ReactNode; tone?: 'neutral' | 'brand' | 'good' | 'warning'
  onClick?: () => void
}) {
  const toneRing = {
    neutral: 'bg-plane text-ink-muted',
    brand: 'bg-brand-50 text-brand-600',
    good: 'bg-green-50 text-state-goodInk',
    warning: 'bg-amber-50 text-amber-700',
  }[tone]
  const Tag = onClick ? 'button' : 'div'
  return (
    <Tag
      onClick={onClick}
      className={`card flex items-start gap-3 p-4 text-left ${
        onClick ? 'transition-colors hover:border-brand-200 hover:bg-brand-50/30' : ''
      }`}
    >
      {icon && <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-lg ${toneRing}`}>{icon}</span>}
      <div className="min-w-0">
        <div className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">{label}</div>
        <div className="tabular mt-0.5 text-2xl font-bold leading-tight text-ink">{value}</div>
        {hint && <div className="mt-0.5 truncate text-xs text-ink-faint">{hint}</div>}
      </div>
    </Tag>
  )
}

/* Ordered magnitude bands (Excellent → Low) on one validated ordinal blue ramp.
   Every segment is directly labelled, so identity never rests on colour alone. */
export function MatchBandBar({
  bands, total,
}: { bands: { label: string; count: number; token: string }[]; total: number }) {
  if (!total) {
    return <p className="text-sm text-ink-muted">No jobs scored yet.</p>
  }
  return (
    <div>
      <div className="flex h-3 w-full gap-[2px] overflow-hidden rounded-full" role="img"
           aria-label={bands.map((b) => `${b.label}: ${b.count}`).join(', ')}>
        {bands.filter((b) => b.count > 0).map((b) => (
          <div
            key={b.label}
            style={{ width: `${(b.count / total) * 100}%`, background: b.token }}
            className="h-full first:rounded-l-full last:rounded-r-full"
            title={`${b.label}: ${b.count}`}
          />
        ))}
      </div>
      <ul className="mt-4 space-y-2.5">
        {bands.map((b) => (
          <li key={b.label} className="flex items-center gap-2.5 text-sm">
            <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: b.token }} aria-hidden />
            <span className="flex-1 truncate text-ink">{b.label}</span>
            <span className="tabular font-semibold text-ink">{b.count}</span>
            <span className="tabular w-11 text-right text-xs text-ink-faint">
              {total ? Math.round((b.count / total) * 100) : 0}%
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

/* Magnitude by category. One hue, direct labels on every row — no categorical
   palette, so no hue is ever recycled for a new category. */
export function BarList({
  rows, hue = 'var(--series-1)', emptyText = 'Nothing yet.', max: maxOverride,
}: {
  rows: { label: string; value: number; onClick?: () => void }[]
  hue?: string; emptyText?: string; max?: number
}) {
  const max = maxOverride ?? Math.max(1, ...rows.map((r) => r.value))
  if (!rows.length) return <p className="text-sm text-ink-muted">{emptyText}</p>
  return (
    <ul className="space-y-2.5">
      {rows.map((row) => (
        <li key={row.label}>
          <button
            type="button"
            onClick={row.onClick}
            disabled={!row.onClick}
            className={`group w-full text-left ${row.onClick ? 'cursor-pointer' : 'cursor-default'}`}
          >
            <div className="mb-1 flex items-baseline justify-between gap-3 text-sm">
              <span className={`truncate text-ink ${row.onClick ? 'group-hover:text-brand-600' : ''}`}>
                {row.label}
              </span>
              <span className="tabular shrink-0 font-semibold text-ink">{row.value}</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-plane">
              <div
                className="h-full rounded-full transition-all"
                style={{ width: `${Math.max(2, (row.value / max) * 100)}%`, background: hue }}
              />
            </div>
          </button>
        </li>
      ))}
    </ul>
  )
}

/* Change over time — one series, so no legend; 2px line, crosshair + tooltip. */
export function TrendChart({
  data, height = 160,
}: { data: { date: string; count: number }[]; height?: number }) {
  const [hover, setHover] = useState<number | null>(null)
  const width = 640
  const pad = { top: 12, right: 10, bottom: 22, left: 28 }

  const { points, max, areaPath, linePath } = useMemo(() => {
    const maxValue = Math.max(1, ...data.map((d) => d.count))
    const innerW = width - pad.left - pad.right
    const innerH = height - pad.top - pad.bottom
    const step = data.length > 1 ? innerW / (data.length - 1) : 0
    const pts = data.map((d, i) => ({
      x: pad.left + i * step,
      y: pad.top + innerH - (d.count / maxValue) * innerH,
      ...d,
    }))
    const line = pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ')
    const area = pts.length
      ? `${line} L${pts[pts.length - 1].x.toFixed(1)},${pad.top + innerH} L${pts[0].x.toFixed(1)},${pad.top + innerH} Z`
      : ''
    return { points: pts, max: maxValue, areaPath: area, linePath: line }
  }, [data, height, pad.bottom, pad.left, pad.right, pad.top])

  if (!data.length) return <p className="text-sm text-ink-muted">No application history yet.</p>

  const active = hover != null ? points[hover] : null
  const totalApplied = data.reduce((sum, d) => sum + d.count, 0)

  return (
    <div className="relative">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full"
        style={{ height }}
        role="img"
        aria-label={`Applications submitted per day over the last 30 days. Total ${totalApplied}.`}
        onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const rect = e.currentTarget.getBoundingClientRect()
          const x = ((e.clientX - rect.left) / rect.width) * width
          let nearest = 0
          let best = Infinity
          points.forEach((p, i) => {
            const d = Math.abs(p.x - x)
            if (d < best) { best = d; nearest = i }
          })
          setHover(nearest)
        }}
      >
        {[0, 0.5, 1].map((t) => {
          const y = pad.top + (height - pad.top - pad.bottom) * t
          return (
            <g key={t}>
              <line x1={pad.left} x2={width - pad.right} y1={y} y2={y} stroke="var(--gridline)" strokeWidth={1} />
              <text x={pad.left - 6} y={y + 3.5} textAnchor="end" fontSize={10} fill="var(--text-secondary)">
                {Math.round(max * (1 - t))}
              </text>
            </g>
          )
        })}
        <defs>
          <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--series-1)" stopOpacity="0.18" />
            <stop offset="100%" stopColor="var(--series-1)" stopOpacity="0.01" />
          </linearGradient>
        </defs>
        <path d={areaPath} fill="url(#trendFill)" />
        <path d={linePath} fill="none" stroke="var(--series-1)" strokeWidth={2}
              strokeLinecap="round" strokeLinejoin="round" />
        {active && (
          <>
            <line x1={active.x} x2={active.x} y1={pad.top} y2={height - pad.bottom}
                  stroke="var(--baseline)" strokeWidth={1} strokeDasharray="3 3" />
            <circle cx={active.x} cy={active.y} r={4.5} fill="var(--series-1)"
                    stroke="var(--surface-1)" strokeWidth={2} />
          </>
        )}
        {points.map((p, i) =>
          i % 7 === 0 || i === points.length - 1 ? (
            <text key={p.date} x={p.x} y={height - 6} textAnchor="middle" fontSize={10}
                  fill="var(--text-secondary)">
              {new Date(p.date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}
            </text>
          ) : null,
        )}
      </svg>
      {active && (
        <div
          className="pointer-events-none absolute -translate-x-1/2 rounded-lg border border-hair bg-surface px-2.5 py-1.5 text-xs shadow-pop"
          style={{ left: `${(active.x / width) * 100}%`, top: 0 }}
        >
          <div className="font-semibold text-ink">
            {active.count} {active.count === 1 ? 'application' : 'applications'}
          </div>
          <div className="text-ink-muted">
            {new Date(active.date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}
          </div>
        </div>
      )}
    </div>
  )
}

export function CardSection({
  title, subtitle, action, children, className = '',
}: {
  title: string; subtitle?: string; action?: ReactNode
  children: ReactNode; className?: string
}) {
  return (
    <section className={`card p-5 ${className}`}>
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          {subtitle && <p className="mt-0.5 text-xs text-ink-muted">{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  )
}
