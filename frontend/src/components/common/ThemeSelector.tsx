import { Monitor, Moon, Sun } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import type { ThemePreference } from '@/stores/themeRuntime'
import { useThemeStore } from '@/stores/themeStore'

const icons = { light: Sun, dark: Moon, system: Monitor }
const preferences = ['light', 'dark', 'system'] as const satisfies readonly ThemePreference[]

export function ThemeSelector({ container }: { container?: HTMLElement | null }) {
  const { t } = useTranslation('theme')
  const preference = useThemeStore((state) => state.preference)
  const setPreference = useThemeStore((state) => state.setPreference)
  const Icon = icons[preference]

  return (
    <TooltipProvider>
      <Tooltip>
        <Select value={preference} onValueChange={(value) => {
          const selected = preferences.find((option) => option === value)
          if (selected) setPreference(selected)
        }}>
          <TooltipTrigger asChild>
            <SelectTrigger className="w-36" aria-label={t('preference')}>
              <SelectValue>
                <span className="flex items-center gap-2">
                  <Icon aria-hidden="true" className="size-4" />
                  {t(preference)}
                </span>
              </SelectValue>
            </SelectTrigger>
          </TooltipTrigger>
          <SelectContent container={container}>
            {preferences.map((option) => <SelectItem key={option} value={option}>{t(option)}</SelectItem>)}
          </SelectContent>
        </Select>
        <TooltipContent container={container}>{t('preference')}</TooltipContent>
      </Tooltip>
    </TooltipProvider>
  )
}
