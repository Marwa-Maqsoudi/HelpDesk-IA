import { createInstance } from 'i18next'
import { initReactI18next } from 'react-i18next'
import { resources } from './resources.ts'

export type Language = keyof typeof resources
export const languageStorageKey = 'helpdesk-ia.language'
export const defaultLanguage: Language = 'en'

export function resolveLanguage(value: string | null | undefined): Language {
  if (!value) return defaultLanguage
  try {
    return new Intl.Locale(value.trim()).language === 'fr' ? 'fr' : defaultLanguage
  } catch {
    return defaultLanguage
  }
}

function readPreference(): Language {
  try {
    return resolveLanguage(globalThis.localStorage.getItem(languageStorageKey))
  } catch {
    return defaultLanguage
  }
}

export const i18n = createInstance()

function syncDocument(language: string) {
  if (typeof document !== 'undefined') document.documentElement.lang = resolveLanguage(language)
}

i18n.on('languageChanged', syncDocument)

export const translationsReady = i18n.use(initReactI18next).init({
  resources,
  lng: readPreference(),
  fallbackLng: defaultLanguage,
  supportedLngs: ['en', 'fr'],
  load: 'languageOnly',
  defaultNS: 'common',
  ns: Object.keys(resources.en),
  initAsync: false,
  interpolation: { escapeValue: false },
})

export async function setLanguage(language: Language) {
  await i18n.changeLanguage(language)
  try {
    globalThis.localStorage.setItem(languageStorageKey, language)
  } catch {
    // The current tab remains usable when storage is blocked.
  }
}
