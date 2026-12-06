import { Area, AreaChart, Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis } from 'recharts'
import { useTranslation } from 'react-i18next'
import type { Statistics } from './api'
import { Panel } from './shared'

export default function PersonalCharts({ data }: { data: NonNullable<Statistics['advanced']> }) {
  const { t } = useTranslation('agent')
  const reviews = (['accepted', 'corrected', 'rejected'] as const).map((key) => ({ label: t(key), value: data.ai[key] }))
  const tooltip = { background: 'var(--agent-surface)', color: 'var(--foreground)', borderColor: 'var(--agent-border)' }
  return <div className="agent-chart-grid">
    <Panel title={t('ticketActivity')}><div className="agent-chart" aria-hidden="true"><ResponsiveContainer>
      <AreaChart data={data.timeline}><XAxis tick={{ fill: 'var(--muted-foreground)' }} dataKey="day" tickFormatter={(day: string) => day.slice(5)} /><Tooltip contentStyle={tooltip} />
        <Area dataKey="received" name={t('received')} stroke="#2563eb" fill="#2563eb" fillOpacity={.18} isAnimationActive={false} />
        <Area dataKey="resolved" name={t('resolvedCount')} stroke="#ff1744" fill="#ff1744" fillOpacity={.12} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer></div>
    <ul className="sr-only">{data.timeline.map((row) => <li key={row.day}>{row.day} · {t('received')} {row.received} · {t('resolvedCount')} {row.resolved}</li>)}</ul></Panel>
    <Panel title={t('decisions')}><div className="agent-chart" aria-hidden="true"><ResponsiveContainer>
      <BarChart data={reviews}><XAxis tick={{ fill: 'var(--muted-foreground)' }} dataKey="label" /><Tooltip cursor={{ fill: 'var(--agent-chart-hover)' }} contentStyle={tooltip} />
        <Bar dataKey="value" name={t('decisions')} isAnimationActive={false}>{reviews.map((review, index) => <Cell key={review.label} fill={['#16a34a', '#2563eb', '#ef4444'][index]} />)}</Bar>
      </BarChart>
    </ResponsiveContainer></div>
    <ul className="sr-only">{reviews.map((review) => <li key={review.label}>{review.label} {review.value}</li>)}</ul></Panel>
  </div>
}
