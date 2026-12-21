import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link, redirect, useNavigate, useRouter } from '@tanstack/react-router'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'
import { z } from 'zod'

import { type AuthOutcome, confirmCode, requestCode, signInWithPassword } from '@/api/auth'
import { AuthLayout } from '@/components/auth-layout'
import { PasswordInput } from '@/components/password-input'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { emailRule } from '@/lib/password'
import { landing, loadSession } from '@/lib/session'
import { enterApp, shakeCard } from '@/lib/sign-in'

const SUBSCRIPTION_EXPIRED = 'Your subscription has expired.'

interface Search {
  tab?: 'code'
  next?: string
}

/** An outside agent's sign-in (ADR 0025) sends the browser here and back to the authorize
 * step; nothing else may be a destination, so this can't redirect anywhere else. */
export function agentReturn(next: unknown): string | null {
  return typeof next === 'string' && next.startsWith('/identity/o/authorize?') ? next : null
}

export const Route = createFileRoute('/login')({
  validateSearch: (search): Search => ({
    ...(search.tab === 'code' ? { tab: 'code' as const } : {}),
    ...(agentReturn(search.next) ? { next: search.next as string } : {}),
  }),
  beforeLoad: async ({ context, search }) => {
    // Already signed in: go where the session leads, as today's login layout does.
    if (await loadSession(context.queryClient)) {
      const back = agentReturn(search.next)
      if (back) window.location.assign(back)
      else throw redirect({ to: '/' })
    }
  },
  component: LoginPage,
})

function LoginPage() {
  const t = useTranslations('auth.login')
  const { tab = 'password', next } = Route.useSearch()
  const navigate = useNavigate()
  return (
    <AuthLayout title={t('title')}>
      <Tabs
        value={tab}
        onValueChange={(value) =>
          void navigate({
            to: '/login',
            search: { ...(value === 'code' ? { tab: 'code' as const } : {}), next },
          })
        }
      >
        <TabsList aria-label={t('methods')} className="w-full">
          <TabsTrigger value="password">{t('withPassword')}</TabsTrigger>
          <TabsTrigger value="code">{t('withCode')}</TabsTrigger>
        </TabsList>
        <TabsContent value="password" className="pt-4">
          <PasswordSignIn />
        </TabsContent>
        <TabsContent value="code" className="pt-4">
          <CodeSignIn />
        </TabsContent>
      </Tabs>
    </AuthLayout>
  )
}

/** Signs in after a successful step: the session query starts fresh and `/` routes on. */
function useSignedIn() {
  const t = useTranslations('auth.login.alerts')
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const router = useRouter()
  const { next } = Route.useSearch()
  return async () => {
    queryClient.clear()
    toast.success(t('loginSuccess'))
    const back = agentReturn(next)
    // The authorize step is a server page, so leave the SPA for it.
    if (back) window.location.assign(back)
    else {
      // Straight to the page `/` would pick, loaded before the transition starts, so the
      // transition wraps only the swap and isn't lost to `/`'s redirect.
      const to = await landing(queryClient)
      if (to === 'stop-login-as') return navigate({ to: '/' })
      // `preloadRoute`'s types want a route id; the landing is a plain path, as `navigate` takes.
      await router
        .preloadRoute({ href: to } as Parameters<typeof navigate>[0])
        .catch(() => undefined)
      await enterApp(() => navigate({ href: to }))
    }
  }
}

/** Today every refusal reads "Invalid email or password", except an expired subscription. */
function refusalMessage(outcome: Extract<AuthOutcome, { ok: false }>, t: (k: string) => string) {
  if (outcome.status === 429) return t('tooManyAttempts')
  if (outcome.errors.some((e) => e.message === SUBSCRIPTION_EXPIRED)) return t('subscriptionEnd')
  return t('invalidCredentials')
}

function RememberMe({ checked, onChange }: { checked: boolean; onChange: (v: boolean) => void }) {
  const t = useTranslations('auth.login')
  return (
    <label className="flex w-fit cursor-pointer items-center gap-2 text-sm select-none">
      <Checkbox
        checked={checked}
        onCheckedChange={(value) => {
          onChange(value)
        }}
      />
      {t('rememberMe')}
    </label>
  )
}

function PasswordSignIn() {
  const t = useTranslations('auth.login')
  const tv = useTranslations('auth.validation')
  const ta = useTranslations('auth.login.alerts')
  const signedIn = useSignedIn()
  const schema = z.object({
    email: emailRule(tv),
    password: z
      .string()
      .min(1, tv('passwordRequired'))
      .min(8, tv('passwordMin'))
      .max(50, tv('passwordMax')),
    remember: z.boolean(),
  })
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { email: '', password: '', remember: false },
  })
  const { errors, isSubmitting } = form.formState

  const submit = form.handleSubmit(async (values) => {
    try {
      const outcome = await signInWithPassword(values)
      if (outcome.ok) {
        await signedIn()
        return
      }
      shakeCard()
      toast.error(refusalMessage(outcome, ta))
    } catch {
      toast.error(ta('unreachable'))
    }
  })

  return (
    <form className="grid gap-4" onSubmit={(e) => void submit(e)} noValidate>
      <Field data-invalid={!!errors.email}>
        <FieldLabel htmlFor="email">{t('emailLabel')}</FieldLabel>
        <Input
          id="email"
          type="email"
          autoComplete="username"
          aria-invalid={!!errors.email}
          {...form.register('email')}
        />
        <FieldError errors={[errors.email]} />
      </Field>
      <Field data-invalid={!!errors.password}>
        <div className="flex items-baseline justify-between">
          <FieldLabel htmlFor="password">{t('passwordLabel')}</FieldLabel>
          <Link
            to="/reset-password"
            className="text-sm font-medium text-primary underline-offset-4 hover:underline"
          >
            {t('forgotPassword')}
          </Link>
        </div>
        <PasswordInput
          id="password"
          autoComplete="current-password"
          aria-invalid={!!errors.password}
          {...form.register('password')}
        />
        <FieldError errors={[errors.password]} />
      </Field>
      <Controller
        control={form.control}
        name="remember"
        render={({ field }) => <RememberMe checked={field.value} onChange={field.onChange} />}
      />
      <Button type="submit" size="lg" pending={isSubmitting} className="mt-2 w-full">
        {isSubmitting ? t('signingIn') : t('signInButton')}
      </Button>
    </form>
  )
}

function CodeSignIn() {
  const [sentTo, setSentTo] = useState<{ email: string; remember: boolean } | null>(null)
  return sentTo ? (
    <CodeEntry sent={sentTo} onRestart={() => setSentTo(null)} />
  ) : (
    <CodeRequest onSent={setSentTo} />
  )
}

function CodeRequest({ onSent }: { onSent: (sent: { email: string; remember: boolean }) => void }) {
  const t = useTranslations('auth')
  const tv = useTranslations('auth.validation')
  const ta = useTranslations('auth.login.alerts')
  const schema = z.object({ email: emailRule(tv), remember: z.boolean() })
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { email: '', remember: false },
  })
  const { errors, isSubmitting } = form.formState

  const submit = form.handleSubmit(async (values) => {
    try {
      const outcome = await requestCode(values)
      // The reply never says whether the email has an account (ADR 0010).
      if (outcome.ok) {
        onSent(values)
        return
      }
      toast.error(outcome.status === 429 ? ta('tooManyAttempts') : ta('invalidCredentials'))
    } catch {
      toast.error(ta('unreachable'))
    }
  })

  return (
    <form className="grid gap-4" onSubmit={(e) => void submit(e)} noValidate>
      <Field data-invalid={!!errors.email}>
        <FieldLabel htmlFor="code-email">{t('login.emailLabel')}</FieldLabel>
        <Input
          id="code-email"
          type="email"
          autoComplete="username"
          aria-invalid={!!errors.email}
          {...form.register('email')}
        />
        <FieldError errors={[errors.email]} />
      </Field>
      <Controller
        control={form.control}
        name="remember"
        render={({ field }) => <RememberMe checked={field.value} onChange={field.onChange} />}
      />
      <Button type="submit" size="lg" pending={isSubmitting} className="mt-2 w-full">
        {isSubmitting ? t('code.sending') : t('code.sendButton')}
      </Button>
    </form>
  )
}

function CodeEntry({
  sent,
  onRestart,
}: {
  sent: { email: string; remember: boolean }
  onRestart: () => void
}) {
  const t = useTranslations('auth')
  const ta = useTranslations('auth.login.alerts')
  const signedIn = useSignedIn()
  const schema = z.object({ code: z.string().regex(/^\d{6}$/, t('validation.codeInvalid')) })
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { code: '' },
  })
  const { errors, isSubmitting } = form.formState

  const submit = form.handleSubmit(async ({ code }) => {
    try {
      const outcome = await confirmCode(code)
      if (outcome.ok) {
        await signedIn()
        return
      }
      if (outcome.status === 429) return void toast.error(ta('tooManyAttempts'))
      if (outcome.status === 400) {
        shakeCard()
        form.setError('code', { message: t('code.incorrect') }, { shouldFocus: true })
        form.resetField('code', { keepError: true })
        return
      }
      // 409: the code expired or ran out of tries; the pending sign-in is gone.
      toast.error(t('code.expired'))
      onRestart()
    } catch {
      toast.error(ta('unreachable'))
    }
  })

  const resend = async () => {
    try {
      const outcome = await requestCode(sent)
      if (!outcome.ok && outcome.status === 429) toast.error(ta('tooManyAttempts'))
      form.reset()
    } catch {
      toast.error(ta('unreachable'))
    }
  }

  const code = form.register('code')
  return (
    <form className="grid gap-4" onSubmit={(e) => void submit(e)} noValidate>
      <p className="text-sm text-muted-foreground" aria-live="polite">
        {t('code.sentTo', { email: sent.email })}
      </p>
      <Field data-invalid={!!errors.code}>
        <FieldLabel htmlFor="code">{t('code.codeLabel')}</FieldLabel>
        <Input
          id="code"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          autoFocus
          aria-invalid={!!errors.code}
          className="h-11 text-center font-medium tracking-[0.5em] tabular-nums md:text-lg"
          {...code}
          onChange={(event) => {
            event.target.value = event.target.value.replace(/\D/g, '').slice(0, 6)
            void code.onChange(event)
            if (event.target.value.length === 6) void submit()
          }}
        />
        <FieldError errors={[errors.code]} />
      </Field>
      <Button type="submit" size="lg" pending={isSubmitting} className="w-full">
        {isSubmitting ? t('login.signingIn') : t('code.confirmButton')}
      </Button>
      <div className="flex justify-between text-sm">
        <Button variant="link" size="sm" onClick={onRestart} className="px-0">
          {t('code.otherEmail')}
        </Button>
        <Button variant="link" size="sm" onClick={() => void resend()} className="px-0">
          {t('code.resend')}
        </Button>
      </div>
    </form>
  )
}
