import { z } from 'zod'

type Translate = (key: string) => string

/** The reset, invitation and settings rule (accounts.md): 8 to 50, a capital, a digit and a
 * character outside letters and digits; no lowercase test. The server checks it again. */
export function newPasswordRule(t: Translate) {
  return z
    .string()
    .min(1, t('newPasswordRequired'))
    .min(8, t('passwordMin'))
    .max(50, t('newPasswordMax'))
    .regex(/[A-Z]/, t('uppercase'))
    .regex(/[0-9]/, t('number'))
    .regex(/[^a-zA-Z0-9]/, t('special'))
}

export function newPasswordForm(t: Translate) {
  return z
    .object({ password: newPasswordRule(t), confirm: z.string().min(1, t('confirmRequired')) })
    .refine((data) => data.password === data.confirm, {
      path: ['confirm'],
      error: t('mismatch'),
    })
}

export function emailRule(t: Translate) {
  return z
    .string()
    .trim()
    .min(1, t('emailRequired'))
    .pipe(z.email(t('emailInvalid')))
}
