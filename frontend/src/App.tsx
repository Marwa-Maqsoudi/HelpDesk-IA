import { useEffect } from 'react'
import { QueryClientProvider } from '@tanstack/react-query'
import { RouterProvider } from 'react-router-dom'
import { createAppRouter } from '@/routes/router'
import { queryClient } from '@/services/queryClient'
import { startThemeSync } from '@/stores/themeStore'

const router = createAppRouter()

export function App() {
  useEffect(startThemeSync, [])
  return <QueryClientProvider client={queryClient}><RouterProvider router={router} /></QueryClientProvider>
}
