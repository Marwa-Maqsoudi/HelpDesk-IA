import { z } from 'zod'

const quota = z.number().int().nonnegative()

const planSchema = z.object({
  code: z.enum(['free', 'pro']),
  name: z.string().trim().min(1),
  price: z.string().regex(/^\d+(\.\d+)?$/).refine((price) => Number.isFinite(Number(price))),
  currency: z.string().regex(/^[A-Z]{3}$/),
  tickets: quota,
  documents: quota,
  owners: z.literal(1),
  admins: quota,
  agents: quota,
  dashboard: z.enum(['standard', 'advanced']),
  capabilities: z.object({
    classification: z.boolean(),
    rag: z.boolean(),
    generation: z.boolean(),
    human_review: z.boolean(),
  }),
})

export const planCatalogSchema = z.array(planSchema).refine((plans) =>
  new Set(plans.map(({ code }) => code)).size === plans.length,
)

export type Plan = z.infer<typeof planSchema>
