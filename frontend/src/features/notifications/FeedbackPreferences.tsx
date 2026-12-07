import { useTranslation } from 'react-i18next'
import { useFeedback } from '@/stores/feedbackStore'
import { unlockNoticeSound } from './feedback'

export function FeedbackPreferences() {
  const { t } = useTranslation('feedback')
  const values = useFeedback()
  return <fieldset className="feedback-preferences">
    <legend>{t('feedbackPreferences')}</legend>
    <p>{t('localPreferences')}</p>
    {(['toasts', 'sound', 'reducedMotion'] as const).map((key) => <label key={key}>
      <input type="checkbox" checked={values[key]} onChange={(event) => {
        if (key === 'sound' && event.target.checked) unlockNoticeSound()
        values.set(key, event.target.checked)
      }} />{t(key)}
    </label>)}
    <p>{t('soundAvailability')}</p>
  </fieldset>
}
