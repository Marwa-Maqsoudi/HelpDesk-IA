import enFeedback from './en/feedback.json' with { type: 'json' }
import frFeedback from './fr/feedback.json' with { type: 'json' }
import enBilling from './en/billing.json' with { type: 'json' }
import frBilling from './fr/billing.json' with { type: 'json' }
import enPlatform from './en/platform.json' with { type: 'json' }
import frPlatform from './fr/platform.json' with { type: 'json' }
import enOrganization from './en/organization.json' with { type: 'json' }
import frOrganization from './fr/organization.json' with { type: 'json' }
import enAgent from './en/agent.json' with { type: 'json' }
import frAgent from './fr/agent.json' with { type: 'json' }
import enSupport from './en/support.json' with { type: 'json' }
import frSupport from './fr/support.json' with { type: 'json' }
import enAuth from './en/auth.json' with { type: 'json' }
import frAuth from './fr/auth.json' with { type: 'json' }
import enCommon from './en/common.json' with { type: 'json' }
import enTheme from './en/theme.json' with { type: 'json' }
import enTickets from './en/tickets.json' with { type: 'json' }
import enValidation from './en/validation.json' with { type: 'json' }
import enErrors from './en/errors.json' with { type: 'json' }
import enDesignSystem from './en/design-system.json' with { type: 'json' }
import enLanding from './en/landing.json' with { type: 'json' }
import frCommon from './fr/common.json' with { type: 'json' }
import frTheme from './fr/theme.json' with { type: 'json' }
import frTickets from './fr/tickets.json' with { type: 'json' }
import frValidation from './fr/validation.json' with { type: 'json' }
import frErrors from './fr/errors.json' with { type: 'json' }
import frDesignSystem from './fr/design-system.json' with { type: 'json' }
import frLanding from './fr/landing.json' with { type: 'json' }

export const resources = {
  en: { feedback: enFeedback, billing: enBilling, platform: enPlatform, organization: enOrganization, agent: enAgent, support: enSupport, auth: enAuth, common: enCommon, theme: enTheme, tickets: enTickets, validation: enValidation, errors: enErrors, 'design-system': enDesignSystem, landing: enLanding },
  fr: { feedback: frFeedback, billing: frBilling, platform: frPlatform, organization: frOrganization, agent: frAgent, support: frSupport, auth: frAuth, common: frCommon, theme: frTheme, tickets: frTickets, validation: frValidation, errors: frErrors, 'design-system': frDesignSystem, landing: frLanding },
} as const
