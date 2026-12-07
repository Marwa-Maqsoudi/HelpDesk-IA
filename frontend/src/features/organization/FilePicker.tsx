import { useId, useRef, useState } from 'react'
import { FileText, UploadCloud, X } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'

export function FilePicker({ accept, formats, file, onChange, disabled }: {
  accept: string; formats: string; file?: File; onChange: (file?: File) => void; disabled?: boolean
}) {
  const { t } = useTranslation('organization')
  const input = useRef<HTMLInputElement>(null)
  const help = useId()
  const [over, setOver] = useState(false)
  return <div className="org-file-picker" data-over={over} onDragOver={(event) => {
    event.preventDefault()
    if (!disabled) setOver(true)
  }} onDragLeave={() => setOver(false)} onDrop={(event) => {
    event.preventDefault()
    setOver(false)
    if (!disabled && event.dataTransfer.files.length === 1) onChange(event.dataTransfer.files[0])
  }}>
    <UploadCloud size={25} aria-hidden="true" />
    <p id={help}>{formats}</p>
    <input ref={input} type="file" accept={accept} hidden disabled={disabled} onChange={(event) => {
      if (event.currentTarget.files?.[0]) onChange(event.currentTarget.files[0])
      event.currentTarget.value = ''
    }} />
    <Button variant="outline" type="button" disabled={disabled} aria-describedby={help} onClick={() => input.current?.click()}>{t('browseFiles')}</Button>
    {file && <div className="org-selected-file"><FileText size={16} aria-hidden="true" />
      <span>{file.name} · {Math.ceil(file.size / 1024)} KiB</span>
      <Button variant="ghost" type="button" disabled={disabled} aria-label={t('removeSelectedFile')} onClick={() => onChange()}><X /></Button>
    </div>}
  </div>
}
