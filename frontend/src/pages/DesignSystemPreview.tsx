import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Activity, ArrowUpRight, Clock, Ellipsis, Sparkles, Ticket, Zap } from 'lucide-react'
import { AnimatePresence, domAnimation, LazyMotion, useReducedMotion } from 'motion/react'
import * as m from 'motion/react-m'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { PriorityBadge } from '@/components/common/PriorityBadge'
import { StatCard } from '@/components/common/StatCard'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Progress } from '@/components/ui/progress'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Separator } from '@/components/ui/separator'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/textarea'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { resolveLanguage } from '@/locales/i18n'
import type { TicketStatus, TicketUrgency } from '@/types/ticket'
import { formatNumber, formatPercentage } from '@/utils/format'

const buttons = ['primary', 'secondary', 'outline', 'ghost', 'destructive', 'gradient'] as const
const urgencies = ['low', 'medium', 'high', 'critical'] as const satisfies readonly TicketUrgency[]
type GalleryAction = (typeof buttons)[number] | 'view' | 'copyReference'

const tickets = [
  { id: 'HD-104', subjectKey: 'workspace', status: 'pending', urgency: 'high' },
  { id: 'HD-105', subjectKey: 'profile', status: 'in_progress', urgency: 'medium' },
  { id: 'HD-106', subjectKey: 'sync', status: 'resolved', urgency: 'critical' },
  { id: 'HD-107', subjectKey: 'notifications', status: 'closed', urgency: 'low' },
] as const satisfies readonly { id: string; subjectKey: string; status: TicketStatus; urgency: TicketUrgency }[]

export function DesignSystemPreview({ theme }: { theme: 'light' | 'dark' }) {
  const { t, i18n } = useTranslation('design-system')
  const { t: ticketText } = useTranslation('tickets')
  const { t: validation } = useTranslation('validation')
  const { t: errors } = useTranslation('errors')
  const language = resolveLanguage(i18n.resolvedLanguage)
  const [container, setContainer] = useState<HTMLDivElement | null>(null)
  const [motionVisible, setMotionVisible] = useState(false)
  const [selection, setSelection] = useState<GalleryAction | null>(null)
  const reduced = useReducedMotion()

  return (
    <div ref={setContainer} data-theme={theme} className="rounded-2xl border border-border bg-background p-4 text-foreground sm:p-6">
      <TooltipProvider>
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-xl font-bold">{t(`surfaces.${theme}`)}</h3>
          <Badge tone="neutral">{t('fictional')}</Badge>
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          <StatCard label={t('stats.received')} value={formatNumber(128, language)} detail={t('stats.period', { count: 30 })} icon={<Ticket />} />
          <StatCard label={t('stats.firstReply')} value={formatNumber(24, language, { style: 'unit', unit: 'minute' })} detail={t('stats.average')} icon={<Clock />} />
          <StatCard label={t('stats.resolved')} value={formatPercentage(0.86, language)} detail={t('stats.period', { count: 30 })} icon={<Activity />} />
        </div>
        <div className="mt-4 grid gap-4 lg:grid-cols-[1.15fr_1fr]">
          <Card>
            <CardHeader>
              <CardTitle>{t('forms.title')}</CardTitle>
              <CardDescription>{t('forms.description')}</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4">
              <div className="flex flex-wrap gap-2">
                {buttons.map((variant) => <Button key={variant} variant={variant} onClick={() => setSelection(variant)}>{t(`actions.${variant}`)}</Button>)}
              </div>
              <p role="status" className="min-h-5 text-sm text-muted-foreground">{selection && t('forms.selected', { label: t(`actions.${selection}`) })}</p>
              <Separator />
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="grid gap-2">
                  <Label htmlFor={`${theme}-subject`}>{t('forms.subject')}</Label>
                  <Input id={`${theme}-subject`} placeholder={t('forms.subjectPlaceholder')} />
                </div>
                <div className="grid gap-2">
                  <Label htmlFor={`${theme}-urgency`}>{t('forms.urgency')}</Label>
                  <Select>
                    <SelectTrigger id={`${theme}-urgency`}><SelectValue placeholder={validation('selectOption')} /></SelectTrigger>
                    <SelectContent container={container}>
                      {urgencies.map((urgency) => <SelectItem key={urgency} value={urgency}>{ticketText(`urgency.${urgency}`)}</SelectItem>)}
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="grid gap-2">
                <Label htmlFor={`${theme}-description`}>{t('forms.details')}</Label>
                <Textarea id={`${theme}-description`} placeholder={t('forms.detailsPlaceholder')} />
              </div>
              <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
                <div className="flex items-center gap-2"><Checkbox id={`${theme}-copy`} /><Label htmlFor={`${theme}-copy`}>{t('forms.copy')}</Label></div>
                <div className="flex items-center gap-2"><Switch id={`${theme}-notify`} defaultChecked /><Label htmlFor={`${theme}-notify`}>{t('forms.notifications')}</Label></div>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>{t('states.title')}</CardTitle>
              <CardDescription>{t('states.description')}</CardDescription>
            </CardHeader>
            <CardContent>
              <Tabs defaultValue="loading">
                <TabsList aria-label={t('states.title')}>
                  <TabsTrigger value="loading">{t('states.loading')}</TabsTrigger><TabsTrigger value="empty">{t('states.empty')}</TabsTrigger><TabsTrigger value="error">{t('states.error')}</TabsTrigger>
                </TabsList>
                <TabsContent value="loading" className="grid gap-3">
                  <LoadingSpinner label={t('states.simulatedLoading')} />
                  <Skeleton className="h-3 w-4/5" /><Skeleton className="h-3 w-2/3" />
                  <Progress value={64} aria-label={t('states.progress')} />
                </TabsContent>
                <TabsContent value="empty"><EmptyState title={t('states.noTickets')} description={t('states.newTickets')} /></TabsContent>
                <TabsContent value="error"><ErrorState title={errors('loadingInterrupted')} description={errors('galleryTickets')} /></TabsContent>
              </Tabs>
              <Separator className="my-5" />
              <div className="flex flex-wrap items-center gap-2">
                <Dialog>
                  <DialogTrigger asChild><Button variant="outline">{t('dialog.open')}</Button></DialogTrigger>
                  <DialogContent container={container}>
                    <DialogTitle>{t('dialog.title')}</DialogTitle>
                    <DialogDescription>{t('dialog.description')}</DialogDescription>
                    <DialogClose asChild><Button className="justify-self-end">{t('dialog.done')}</Button></DialogClose>
                  </DialogContent>
                </Dialog>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild><Button variant="secondary" aria-label={t('menu')}><Ellipsis aria-hidden="true" /></Button></DropdownMenuTrigger>
                  <DropdownMenuContent container={container}>
                    <DropdownMenuItem onSelect={() => setSelection('view')}>{t('actions.view')}</DropdownMenuItem>
                    <DropdownMenuSeparator />
                    <DropdownMenuItem onSelect={() => setSelection('copyReference')}>{t('actions.copyReference')}</DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
                <Tooltip>
                  <TooltipTrigger asChild><Button variant="ghost" aria-label={t('help')}><ArrowUpRight aria-hidden="true" /></Button></TooltipTrigger>
                  <TooltipContent container={container}>{t('simulated')}</TooltipContent>
                </Tooltip>
              </div>
              <Button variant="ghost" className="mt-3" aria-expanded={motionVisible} aria-controls={`${theme}-motion`} onClick={() => setMotionVisible(!motionVisible)}>
                <Zap aria-hidden="true" /> {t(motionVisible ? 'motion.hide' : 'motion.show')}
              </Button>
              <div id={`${theme}-motion`} className="mt-2 min-h-12">
                <LazyMotion features={domAnimation} strict>
                  <AnimatePresence initial={false}>
                    {motionVisible && (
                      <m.div initial={reduced ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
                        exit={reduced ? undefined : { opacity: 0, y: 8 }} transition={{ duration: reduced ? 0 : 0.18 }}
                        className="flex items-center gap-2 rounded-md bg-accent p-3 text-sm text-accent-foreground">
                        <Sparkles aria-hidden="true" className="size-4" /> {t('motion.shown')}
                      </m.div>
                    )}
                  </AnimatePresence>
                </LazyMotion>
              </div>
            </CardContent>
          </Card>
        </div>
        <Card className="mt-4 overflow-hidden">
          <CardHeader className="flex flex-row items-center justify-between gap-3">
            <div><CardTitle>{t('table.title')}</CardTitle><CardDescription>{t('table.description')}</CardDescription></div>
            <Avatar><AvatarFallback>HD</AvatarFallback></Avatar>
          </CardHeader>
          <Table>
            <TableCaption>{t('table.caption')}</TableCaption>
            <TableHeader><TableRow><TableHead>{t('table.reference')}</TableHead><TableHead>{t('forms.subject')}</TableHead><TableHead>{t('table.status')}</TableHead><TableHead>{t('forms.urgency')}</TableHead></TableRow></TableHeader>
            <TableBody>
              {tickets.map((ticket) => (
                <TableRow key={ticket.id}>
                  <TableCell className="font-mono text-xs whitespace-nowrap text-muted-foreground">{ticket.id}</TableCell>
                  <TableCell className="min-w-40 font-medium">{t(`table.subjects.${ticket.subjectKey}`)}</TableCell>
                  <TableCell className="whitespace-nowrap"><StatusBadge status={ticket.status} /></TableCell>
                  <TableCell><PriorityBadge urgency={ticket.urgency} /></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
      </TooltipProvider>
    </div>
  )
}
