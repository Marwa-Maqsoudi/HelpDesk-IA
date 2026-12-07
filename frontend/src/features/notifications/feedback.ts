import { toast } from 'sonner'
import { i18n } from '@/locales/i18n'
import { ApiError } from '@/services/api/errors'
import { useFeedback } from '@/stores/feedbackStore'

type Message = 'saved' | 'assignment' | 'invitation' | 'document' | 'published' | 'paymentSuccess' | 'paymentFailed' | 'subscription' | 'quota' | 'aiQueued'
export function feedback(message: Message) {
  if (!useFeedback.getState().toasts && message !== 'paymentFailed') return
  const copy = i18n.t(message, { ns: 'feedback' })
  if (message === 'aiQueued' || message === 'document') toast.info(copy, { id: message })
  else if (message === 'quota' || message === 'paymentFailed') toast.warning(copy, { id: message })
  else toast.success(copy, { id: message })
}

export function feedbackError(error: unknown) {
  if (error instanceof ApiError && ['cancelled', 'unauthenticated'].includes(error.kind)) return
  const key = error instanceof ApiError && error.kind === 'forbidden' ? 'forbidden'
    : error instanceof ApiError && ['network', 'timeout'].includes(error.kind) ? 'networkError' : 'mutationError'
  toast.error(i18n.t(key, { ns: 'feedback' }), { id: key })
}

let audio: AudioContext | undefined
export function unlockNoticeSound() {
  try {
    audio ??= new AudioContext()
    if (audio.state !== 'running') void audio.resume().catch(() => undefined)
  } catch { /* Audio is optional. */ }
}

export function noticeSound() {
  if (audio?.state !== 'running' || !useFeedback.getState().sound || document.hidden) return
  const wave = audio.createOscillator()
  const volume = audio.createGain()
  const at = audio.currentTime
  wave.frequency.value = 620
  volume.gain.setValueAtTime(.035, at)
  volume.gain.exponentialRampToValueAtTime(.001, at + .16)
  wave.connect(volume).connect(audio.destination)
  wave.start(at)
  wave.stop(at + .17)
  wave.onended = () => { wave.disconnect(); volume.disconnect() }
}
