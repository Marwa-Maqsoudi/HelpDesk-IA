import type { Language } from '../locales/i18n.ts'

export function formatDateTime(value: Date | number, language: Language, options: Intl.DateTimeFormatOptions = { dateStyle: 'medium', timeStyle: 'short' }) {
  return new Intl.DateTimeFormat(language, options).format(value)
}

export function formatNumber(value: number, language: Language, options?: Intl.NumberFormatOptions) {
  return new Intl.NumberFormat(language, options).format(value)
}

export function formatPercentage(ratio: number, language: Language, options?: Intl.NumberFormatOptions) {
  return formatNumber(ratio, language, { ...options, style: 'percent' })
}

export function formatMad(value: number, language: Language, options?: Intl.NumberFormatOptions) {
  return formatNumber(value, language, { ...options, style: 'currency', currency: 'MAD' })
}
