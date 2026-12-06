export type Theme = 'light' | 'dark'
export type ThemePreference = Theme | 'system'

// Keep this factory self-contained. Vite embeds it verbatim before the first paint.
export function createThemeRuntime(host: Window, root: HTMLElement) {
  const storageKey = 'helpdesk-ia.theme'
  const media = host.matchMedia?.('(prefers-color-scheme: dark)')

  function normalize(value: unknown): ThemePreference {
    return value === 'light' || value === 'dark' ? value : 'system'
  }

  function readPreference(): ThemePreference {
    try {
      return normalize(host.localStorage.getItem(storageKey))
    } catch {
      return 'system'
    }
  }

  function savePreference(preference: ThemePreference) {
    try {
      host.localStorage.setItem(storageKey, preference)
    } catch {
      // An unavailable storage must not prevent a theme change in this tab.
    }
  }

  function apply(preference: ThemePreference): Theme {
    const theme = preference === 'system' ? (media?.matches ? 'dark' : 'light') : preference
    root.dataset.theme = theme
    root.classList.toggle('dark', theme === 'dark')
    root.style.colorScheme = theme
    return theme
  }

  function watchSystem(onChange: () => void) {
    media?.addEventListener('change', onChange)
    return () => media?.removeEventListener('change', onChange)
  }

  const preference = readPreference()
  return { normalize, savePreference, apply, watchSystem, preference, theme: apply(preference) }
}
