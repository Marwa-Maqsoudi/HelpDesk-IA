import axios from 'axios'
import { i18n, resolveLanguage } from '@/locales/i18n'
import { normalizeApiError } from './errors'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL?.trim() || '/api',
  timeout: 10_000,
})

api.interceptors.request.use((config) => {
  config.headers.set('Accept-Language', resolveLanguage(i18n.resolvedLanguage), false)
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error: unknown) => Promise.reject(normalizeApiError(error)),
)
