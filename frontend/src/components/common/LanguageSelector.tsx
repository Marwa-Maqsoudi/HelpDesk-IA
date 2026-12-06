import { Globe } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { resolveLanguage, setLanguage } from '@/locales/i18n'

const names = { fr: 'Français', en: 'English' } as const

export function LanguageSelector() {
  const { t, i18n } = useTranslation('common')
  const language = resolveLanguage(i18n.resolvedLanguage)

  return (
    <Select value={language} onValueChange={(value) => {
      if (value === 'en' || value === 'fr') void setLanguage(value)
    }}>
      <SelectTrigger className="w-36" aria-label={t('language')}>
        <SelectValue>
          <span className="flex items-center gap-2">
            <Globe aria-hidden="true" className="size-4" />
            <span lang={language}>{names[language]}</span>
          </span>
        </SelectValue>
      </SelectTrigger>
      <SelectContent>
        <SelectItem value="fr"><span lang="fr">Français</span></SelectItem>
        <SelectItem value="en"><span lang="en">English</span></SelectItem>
      </SelectContent>
    </Select>
  )
}
