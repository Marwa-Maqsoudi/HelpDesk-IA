import { Bold, Italic, Link2, List, ListOrdered, Pilcrow } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useBlocker } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import type { Block, Mark } from './api'

function readLink(value: string) {
  try {
    const url = new URL(value)
    return url.protocol === 'https:' && !url.username && !url.password ? url.href : undefined
  } catch {
    return undefined
  }
}

export function RichReply({ blocks }: { blocks: Block[] }) {
  return <div className="agent-text">{blocks.map((block, index) => <p key={index}>
    {block.kind === 'unordered_item' ? '• ' : block.kind === 'ordered_item' ? `${index + 1}. ` : ''}
    {block.runs.map((run, i) => {
      const href = run.href ? readLink(run.href) : undefined
      const text = <span className={run.marks.map((mark) => `agent-mark-${mark}`).join(' ')}>{run.text}</span>
      return href ? <a className="agent-link" key={i} href={href} target="_blank" rel="noopener noreferrer">{text}</a> : <span key={i}>{text}</span>
    })}
  </p>)}</div>
}

export function ReplyEditor({ initial = '', onChange, onDirty }: {
  initial?: string; onChange: (value: { text: string } | { content: Block[] } | null) => void; onDirty: (dirty: boolean) => void
}) {
  const { t } = useTranslation('agent')
  const [text, setText] = useState(initial)
  const [bold, setBold] = useState(false)
  const [italic, setItalic] = useState(false)
  const [kind, setKind] = useState<Block['kind']>('paragraph')
  const [link, setLink] = useState('')
  const [showLink, setShowLink] = useState(false)
  const [previous, setPrevious] = useState(initial)
  if (initial !== previous) {
    setPrevious(initial)
    setText(initial)
  }
  const dirty = text !== initial || bold || italic || kind !== 'paragraph' || Boolean(link)
  const marks: Mark[] = [...(bold ? ['bold' as const] : []), ...(italic ? ['italic' as const] : [])]
  const href = link.trim() && readLink(link.trim())
  const formatted = marks.length > 0 || kind !== 'paragraph' || Boolean(link)
  const content: Block[] = text.trim().split(/\r?\n/).filter(Boolean).map((line) => ({
    kind, runs: Array.from(line).reduce<Block['runs']>((runs, character, index) => {
      if (index % 1000 === 0) runs.push({ text: '', marks, href: href || null })
      runs[runs.length - 1].text += character
      return runs
    }, []),
  }))
  const payload = text.trim() && (!link || href) && (!formatted || content.length <= 100)
    ? formatted ? { content } : { text: text.trim() }
    : null
  const serialized = JSON.stringify(payload)
  useEffect(() => { onChange(JSON.parse(serialized)) }, [onChange, serialized])
  useEffect(() => { onDirty(dirty); return () => onDirty(false) }, [dirty, onDirty])

  return <div className="agent-stack">
    <div className="agent-editor-toolbar" role="group" aria-label={t('format')}>
      <Button variant="ghost" title={t('bold')} aria-label={t('bold')} aria-pressed={bold} onClick={() => setBold(!bold)}><Bold /></Button>
      <Button variant="ghost" title={t('italic')} aria-label={t('italic')} aria-pressed={italic} onClick={() => setItalic(!italic)}><Italic /></Button>
      {([['paragraph', Pilcrow, 'paragraph'], ['unordered_item', List, 'bullets'], ['ordered_item', ListOrdered, 'numbered']] as const).map(([value, Icon, label]) =>
        <Button key={value} variant="ghost" title={t(label)} aria-label={t(label)} aria-pressed={kind === value} onClick={() => setKind(value)}><Icon /></Button>)}
      <Button variant="ghost" title={t('httpsLink')} aria-label={t('httpsLink')} aria-expanded={showLink} onClick={() => setShowLink(!showLink)}><Link2 /></Button>
    </div>
    {showLink && <label>{t('httpsLink')}<Input type="url" maxLength={2083} value={link} onChange={(event) => setLink(event.target.value)} /></label>}
    <label>{t('replyText')}<Textarea required maxLength={12000} value={text} onChange={(event) => setText(event.target.value)} /></label>
    <p>{t('characterCount', { count: text.length })}</p>
    {link && !href && <p role="status">{t('invalidLink')}</p>}
    {formatted && content.length > 100 && <p role="status">{t('tooManyBlocks')}</p>}
    {text.trim() && <details><summary>{t('preview')}</summary>{formatted ? <RichReply blocks={content} /> : <p className="agent-text">{text}</p>}</details>}
  </div>
}

export function DraftGuard({ dirty }: { dirty: boolean }) {
  const { t } = useTranslation('agent')
  const blocker = useBlocker(dirty)
  useEffect(() => {
    if (!dirty) return
    const protect = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', protect)
    return () => window.removeEventListener('beforeunload', protect)
  }, [dirty])
  useEffect(() => {
    if (blocker.state === 'blocked') {
      if (window.confirm(t('discardDraft'))) blocker.proceed()
      else blocker.reset()
    }
  }, [blocker, t])
  return null
}
