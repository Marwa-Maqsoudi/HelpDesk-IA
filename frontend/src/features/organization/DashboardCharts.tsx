import { useId } from 'react'
import { useTranslation } from 'react-i18next'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Panel } from '@/features/agent/shared'
import type { Stats } from './api'

type TooltipEntry = { label: string; value: number | string }

function ChartTooltip({ title, entries }: { title?: string; entries: TooltipEntry[] }) {
  return <div className="org-chart-tooltip">{title && <strong>{title}</strong>}
    {entries.map(({ label, value }) => <div key={label}><span>{label}</span><b>{value}</b></div>)}
  </div>
}

export default function DashboardCharts({ stats, view }: { stats: Stats; view?: 'timeline' | 'status' | 'decisions' }) {
  const { t } = useTranslation('organization')
  const { t: labels } = useTranslation('tickets')
  const { t: chart } = useTranslation('agent')
  const gradient = useId()
  const date = new Intl.DateTimeFormat(t('localeCode'), { day: 'numeric', month: 'short', timeZone: 'UTC' })
  const percent = new Intl.NumberFormat(t('localeCode'), { style: 'percent', maximumFractionDigits: 1 })
  const tick = { fill: 'var(--muted-foreground)', fontSize: 11 }
  const series = [{ key: 'received', label: chart('received'), color: 'var(--org-chart-blue)' },
    { key: 'resolved', label: chart('resolvedCount'), color: 'var(--org-chart-red)' }] as const
  const counts = view === 'status' ? stats.tickets : stats.operational_tickets
  const statuses = ([['pending', '#d88a12'], ['in_progress', '#3678ef'], ['resolved', '#159a60'], ['closed', '#64748b']] as const)
    .map(([key, color]) => ({ key, color, label: labels(`status.${key}`), value: counts.by_status[key] ?? 0 }))
  const decisions = ([['accepted', '#159a60'], ['corrected', '#3678ef'], ['rejected', '#e72954']] as const)
    .map(([key, color]) => ({ label: chart(key), color, value: stats.advanced?.ai[key] ?? 0 }))
  const legend = (items: { label: string; color: string }[]) => <ul className="org-chart-legend">{items.map(({ label, color }) =>
    <li key={label}><i style={{ background: color }} aria-hidden="true" />{label}</li>)}</ul>

  return <div className={view ? "org-report-chart" : "org-dashboard-charts"} data-advanced={Boolean(stats.advanced)}>
    {stats.advanced && (!view || view === 'timeline') && <Panel title={chart('ticketActivity')}>
      <div className="org-chart-plot"><ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <AreaChart data={stats.advanced.timeline}>
          <defs>{series.map(({ key, color }) => <linearGradient key={key} id={gradient + key} x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity={.32} /><stop offset="100%" stopColor={color} stopOpacity={.02} />
          </linearGradient>)}</defs>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis dataKey="day" minTickGap={20} tick={tick} tickFormatter={(value: string) => date.format(new Date(value))} />
          <YAxis width={29} tick={tick} allowDecimals={false} />
          <Tooltip content={({ active, label, payload }) => active && payload?.length
            ? <ChartTooltip title={date.format(new Date(String(label)))} entries={payload.map((entry) => ({ label: String(entry.name), value: String(entry.value) }))} /> : null} />
          {series.map(({ key, label, color }) => <Area key={key} type="monotone" dataKey={key} name={label} stroke={color}
            strokeWidth={2.5} fill={`url(#${gradient + key})`} dot={stats.advanced?.timeline.length === 1} isAnimationActive={false} />)}
        </AreaChart>
      </ResponsiveContainer></div>
      {legend([...series])}
    </Panel>}
    {(!view || view === 'status') && <Panel title={t('status')}>
      <div className="org-chart-plot org-status-plot">
        {counts.total > 0 ? <ResponsiveContainer width="100%" height="100%" minWidth={0}>
          <PieChart><Pie data={statuses} dataKey="value" nameKey="label" innerRadius="62%" outerRadius="88%" stroke="none" isAnimationActive={false}>
            {statuses.map(({ key, color }) => <Cell key={key} fill={color} />)}
          </Pie><Tooltip content={({ active, payload }) => {
            const row = payload?.[0]
            return active && row ? <ChartTooltip title={String(row.name)} entries={[
              { label: t('tickets'), value: Number(row.value) }, { label: t('share'), value: percent.format(Number(row.value) / counts.total) },
            ]} /> : null
          }} /></PieChart>
        </ResponsiveContainer> : <span className="org-empty-ring" aria-hidden="true" />}
        <strong className="org-chart-total" aria-label={t('statusTotal', { count: counts.total })}>{counts.total}</strong>
      </div>
      {legend(statuses)}
      <ul className="sr-only">{statuses.map(({ key, label, value }) => <li key={key}>{label}: {value}</li>)}</ul>
    </Panel>}
    {stats.advanced && (!view || view === 'decisions') && <Panel title={chart('decisions')}>
      <div className="org-chart-plot"><ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <BarChart data={decisions} margin={{ right: 6 }}>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis dataKey="label" interval={0} tick={tick} />
          <YAxis width={28} tick={tick} allowDecimals={false} />
          <Tooltip cursor={{ fill: 'var(--muted)' }} content={({ active, payload }) => active && payload?.length
            ? <ChartTooltip entries={[{ label: String(payload[0].payload.label), value: Number(payload[0].value) }]} /> : null} />
          <Bar dataKey="value" maxBarSize={41} radius={[6, 6, 0, 0]} isAnimationActive={false}>
            {decisions.map(({ label, color }) => <Cell key={label} fill={color} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer></div>
      <ul className="sr-only">{decisions.map(({ label, value }) => <li key={label}>{label}: {value}</li>)}</ul>
    </Panel>}
  </div>
}
