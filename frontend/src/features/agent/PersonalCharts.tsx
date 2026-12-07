import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useTranslation } from 'react-i18next'
import type { Statistics } from './api'
import { Panel } from './shared'

export default function PersonalCharts({ data, view }: { data: NonNullable<Statistics['advanced']>; view?: 'timeline' | 'decisions' }) {
  const { t } = useTranslation('agent')
  const reviews = (['accepted', 'corrected', 'rejected'] as const).map((key) => ({ label: t(key), value: data.ai[key] }))
  const tooltip = { background: 'var(--agent-surface)', color: 'var(--foreground)', borderColor: 'var(--agent-border)' }
  return <div className={view ? undefined : "agent-chart-grid"}>
    {view !== 'decisions' && <Panel title={t('ticketActivity')}><div className="agent-chart" aria-hidden="true"><ResponsiveContainer>
      <AreaChart data={data.timeline}><CartesianGrid stroke="var(--agent-border)" vertical={false} /><YAxis allowDecimals={false} width={30} tick={{ fill: 'var(--muted-foreground)' }} /><Legend /><XAxis tick={{ fill: 'var(--muted-foreground)' }} dataKey="day" tickFormatter={(day: string) => day.slice(5)} /><Tooltip contentStyle={tooltip} />
        <Area dataKey="received" name={t('received')} stroke="#2563eb" fill="#2563eb" fillOpacity={.18} isAnimationActive={false} />
        <Area dataKey="resolved" name={t('resolvedCount')} stroke="#ff1744" fill="#ff1744" fillOpacity={.12} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer></div>
    <ul className="sr-only">{data.timeline.map((row) => <li key={row.day}>{row.day} · {t('received')} {row.received} · {t('resolvedCount')} {row.resolved}</li> )}</ul></Panel>}
    {view !== 'timeline' && <Panel title={t('decisions')}><div className="agent-chart" aria-hidden="true"><ResponsiveContainer>
      <BarChart data={reviews}><CartesianGrid stroke="var(--agent-border)" vertical={false} /><YAxis allowDecimals={false} width={30} tick={{ fill: 'var(--muted-foreground)' }} /><XAxis tick={{ fill: 'var(--muted-foreground)' }} dataKey="label" /><Tooltip cursor={{ fill: 'var(--agent-chart-hover)' }} contentStyle={tooltip} />
        <Bar radius={[5, 5, 0, 0]} dataKey="value" name={t('decisions')} isAnimationActive={false}>{reviews.map((review, index) => <Cell key={review.label} fill={['#16a34a', '#2563eb', '#ef4444'][index]} />)}</Bar>
      </BarChart>
    </ResponsiveContainer></div>
    <ul className="sr-only">{reviews.map((review) => <li key={review.label}>{review.label} {review.value}</li> )}</ul></Panel>}
  </div>
}
