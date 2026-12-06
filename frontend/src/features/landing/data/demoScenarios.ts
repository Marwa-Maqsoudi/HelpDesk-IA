export const demoScenarios = {
  refund: {
    reference: 'DEMO-101', category: 'REFUND', intent: 'get_refund', urgency: 'medium',
    subject: 'Refund for a duplicate order',
    description: 'Hi, I accidentally ordered the same desk mat twice. Could you refund the duplicate order? The parcel is still unopened.',
    source: 'Demo guide · Returns',
    excerpt: 'Unopened duplicate orders can be returned within 30 days. Confirm the duplicate order reference before providing return instructions.',
    draft: 'Hi, we can help with the duplicate order. Please share its reference so we can confirm eligibility and provide return instructions.',
  },
  technical: {
    reference: 'DEMO-102', category: 'ACCOUNT', intent: 'recover_password', urgency: 'high',
    subject: 'Password reset link has expired',
    description: 'Hi, I cannot sign in. The password reset link has expired and I need to access my account today.',
    source: 'Demo guide · Account recovery',
    excerpt: 'Request a fresh reset link from the sign-in screen. Only the latest link should be used. Never ask for the customer’s password.',
    draft: 'Hi, please request a new password reset link from the sign-in screen and open the most recent email. Let us know if it does not arrive.',
  },
  delivery: {
    reference: 'DEMO-103', category: 'DELIVERY', intent: 'delivery_period', urgency: 'low',
    subject: 'Estimated delivery for my parcel',
    description: 'Hi, when should I expect my parcel? The dispatch confirmation did not include a delivery estimate.',
    source: 'Demo guide · Delivery estimates',
    excerpt: 'Standard delivery usually takes three to five business days from dispatch. Ask for the order reference to check an individual estimate.',
    draft: 'Hi, standard delivery normally takes three to five business days after dispatch. If you share your order reference, we can check the estimate.',
  },
} as const

export type DemoScenario = keyof typeof demoScenarios
