import { CircleAlert, CircleCheck, Info, TriangleAlert } from 'lucide-react'
import { Toaster } from 'sonner'
import { useFeedback } from '@/stores/feedbackStore'
import { unlockNoticeSound } from '@/features/notifications/feedback'
import { useEffect } from 'react'
import { QueryClientProvider } from '@tanstack/react-query'
import { RouterProvider } from 'react-router-dom'
import { createAppRouter } from '@/routes/router'
import { queryClient } from '@/services/queryClient'
import { startThemeSync, useThemeStore } from '@/stores/themeStore'

const router = createAppRouter()

export function App() {
  useEffect(startThemeSync, [])
  const theme = useThemeStore((state) => state.theme)
  const motion = useFeedback((state) => state.reducedMotion)
  const sound = useFeedback((state) => state.sound)
  useEffect(() => {
    document.documentElement.dataset.reducedMotion = String(motion)
  }, [motion])
  useEffect(() => {
    if (!sound) return
    window.addEventListener('pointerdown', unlockNoticeSound, { once: true })
    window.addEventListener('keydown', unlockNoticeSound, { once: true })
    return () => {
      window.removeEventListener('pointerdown', unlockNoticeSound)
      window.removeEventListener('keydown', unlockNoticeSound)
    }
  }, [sound])
  return <QueryClientProvider client={queryClient}>
    <RouterProvider router={router} />
    <Toaster theme={theme} position="top-right" mobileOffset={{ top: 74, right: 12, left: 12 }} visibleToasts={2} closeButton richColors
      icons={{ success: <CircleCheck size={17} />, error: <CircleAlert size={17} />, warning: <TriangleAlert size={17} />, info: <Info size={17} /> }} />
  </QueryClientProvider>
}
