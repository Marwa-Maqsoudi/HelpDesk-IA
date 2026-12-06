import { create } from 'zustand'
import { createThemeRuntime, type Theme, type ThemePreference } from './themeRuntime.ts'

type ThemeState = {
  preference: ThemePreference
  theme: Theme
  setPreference: (preference: ThemePreference) => void
}

const host = window as Window & { __helpdeskTheme?: ReturnType<typeof createThemeRuntime> }
const runtime = host.__helpdeskTheme ?? createThemeRuntime(host, document.documentElement)
delete host.__helpdeskTheme

export const useThemeStore = create<ThemeState>()((set) => ({
  preference: runtime.preference,
  theme: runtime.theme,
  setPreference: (value) => {
    const preference = runtime.normalize(value)
    runtime.savePreference(preference)
    set({ preference, theme: runtime.apply(preference) })
  },
}))

export function startThemeSync() {
  function syncSystem() {
    if (useThemeStore.getState().preference !== 'system') return
    const theme = runtime.apply('system')
    if (theme !== useThemeStore.getState().theme) useThemeStore.setState({ theme })
  }

  const stopWatching = runtime.watchSystem(syncSystem)
  syncSystem()
  return stopWatching
}
