import type { ComponentPropsWithoutRef } from 'react'
import horizontalDark from '@/assets/branding/logo-horizontal-dark.svg'
import horizontalLight from '@/assets/branding/logo-horizontal-light.svg'
import verticalDark from '@/assets/branding/logo-vertical-dark.svg'
import verticalLight from '@/assets/branding/logo-vertical-light.svg'
import symbol from '@/assets/branding/logo-symbol.svg'
import { useThemeStore } from '@/stores/themeStore'
import type { Theme } from '@/stores/themeRuntime'

const logos = {
  horizontal: { dark: horizontalDark, light: horizontalLight },
  vertical: { dark: verticalDark, light: verticalLight },
  symbol: { dark: symbol, light: symbol },
} as const

export type LogoVariant = keyof typeof logos
export type LogoTheme = Theme

type LogoProps = Omit<ComponentPropsWithoutRef<'img'>, 'src' | 'srcSet'> & {
  variant?: LogoVariant
  theme?: LogoTheme
}

export function Logo({ variant = 'horizontal', theme, alt = 'HelpDesk IA', ...props }: LogoProps) {
  const effectiveTheme = useThemeStore((state) => theme ?? state.theme)
  return <img {...props} src={logos[variant][effectiveTheme]} alt={alt} />
}
