import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'

type Flags = { toasts: boolean; reducedMotion: boolean; sound: boolean }
type Preferences = Flags & { set: (key: keyof Flags, value: boolean) => void }
const defaults: Flags = { toasts: true, reducedMotion: false, sound: false }

export const useFeedback = create<Preferences>()(persist(
  (set) => ({ ...defaults, set: (key, value) => set({ [key]: value }) }),
  {
    name: 'helpdesk-ia.feedback',
    storage: createJSONStorage(() => localStorage),
    partialize: ({ toasts, reducedMotion, sound }) => ({ toasts, reducedMotion, sound }),
    merge: (stored, current) => {
      const values = stored as Partial<Flags> | null
      return { ...current,
        toasts: typeof values?.toasts === 'boolean' ? values.toasts : defaults.toasts,
        reducedMotion: typeof values?.reducedMotion === 'boolean' ? values.reducedMotion : defaults.reducedMotion,
        sound: typeof values?.sound === 'boolean' ? values.sound : defaults.sound }
    },
  },
))
