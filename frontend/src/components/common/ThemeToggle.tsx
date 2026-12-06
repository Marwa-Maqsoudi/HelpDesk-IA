import { Moon, Sun } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { useThemeStore } from '@/stores/themeStore'

export function ThemeToggle({ container }: { container?: HTMLElement | null }) {
  const { t } = useTranslation('theme')
  const theme = useThemeStore((state) => state.theme)
  const setPreference = useThemeStore((state) => state.setPreference)
  const next = theme === 'dark' ? 'light' : 'dark'
  const Icon = next === 'dark' ? Moon : Sun
  const label = t(next === 'light' ? 'switchLight' : 'switchDark')

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <Button variant="outline" className="size-10 p-0" aria-label={label} onClick={() => setPreference(next)}>
            <Icon aria-hidden="true" />
          </Button>
        </TooltipTrigger>
        <TooltipContent container={container}>{label}</TooltipContent>
      </Tooltip>
    </TooltipProvider>
  )
}
