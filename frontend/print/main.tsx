/** The print bundle (ADR 0022): the dashboard drawn from the JSON the server embeds, with no
 * network calls. Gotenberg prints once `window.reportReady` is true. */
import { createRoot } from 'react-dom/client'
import { IntlProvider } from 'use-intl'

import './print.css'
import { messagesFor } from '@/lib/messages'

import { readReportData } from './data'
import { PrintDashboard } from './print-dashboard'
import { Ready } from './ready'

const LOCALE = 'en'

// Charts draw without animation, as today's capture switches motion off (route.ts:44-77).
const matchMedia = window.matchMedia.bind(window)
window.matchMedia = (query: string) => {
  const list = matchMedia(query)
  if (query.includes('prefers-reduced-motion')) {
    Object.defineProperty(list, 'matches', { value: true })
  }
  return list
}

const container = document.getElementById('root')
if (!container) throw new Error('Missing #root element in index.html')

createRoot(container).render(
  <IntlProvider locale={LOCALE} messages={messagesFor(LOCALE)} timeZone="UTC">
    <Ready>
      <PrintDashboard data={readReportData()} />
    </Ready>
  </IntlProvider>,
)
