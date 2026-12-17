import { ImageIcon } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { orgsCheckLogo } from '@/api/generated/orgs/orgs'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { LOGO_ACCEPT, logoFileIssue, NO_LOGO_CHANGE, type LogoValue } from '@/lib/logo'
import { cn } from '@/lib/utils'

const ISSUES = new Set([
  'empty',
  'unsupported_format',
  'too_large',
  'too_many_pixels',
  'animated',
  'corrupt',
  'invisible',
  'blank',
  'too_small',
])

/** A company logo: today's saved one, a newly picked one once the server has checked it, or a
 * removal when `canRemove`. Picking is refused while a check runs (`onChecking`). */
export function LogoField({
  id,
  label,
  currentUrl,
  value,
  onChange,
  onChecking,
  canRemove = false,
  disabled = false,
}: {
  id: string
  label: string
  currentUrl: string | null
  value: LogoValue
  onChange: (value: LogoValue) => void
  onChecking?: (checking: boolean) => void
  canRemove?: boolean
  disabled?: boolean
}) {
  const t = useTranslations('app.logo')
  const input = useRef<HTMLInputElement>(null)
  const sequence = useRef(0)
  const [checking, setChecking] = useState(false)
  const [issue, setIssue] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const [brokenUrl, setBrokenUrl] = useState<string | null>(null)
  const [preview, setPreview] = useState<{ file: File; url: string } | null>(null)
  const picked = value.file && preview?.file === value.file ? preview.url : null

  useEffect(() => {
    const file = value.file
    if (!file) return
    const reader = new FileReader()
    reader.onload = () => {
      if (typeof reader.result === 'string') setPreview({ file, url: reader.result })
    }
    reader.readAsDataURL(file)
    return () => reader.abort()
  }, [value.file])

  useEffect(
    () => () => {
      sequence.current++
      onChecking?.(false)
    },
    [onChecking],
  )

  const busy = (on: boolean) => {
    setChecking(on)
    onChecking?.(on)
  }

  const choose = async (file: File) => {
    const mine = ++sequence.current
    const local = logoFileIssue(file)
    if (local) {
      busy(false)
      setIssue(local)
      return
    }
    setIssue(null)
    busy(true)
    try {
      await orgsCheckLogo({ file })
      if (mine !== sequence.current) return
      onChange({ file, remove: false })
    } catch (error) {
      if (mine !== sequence.current) return
      const code = error instanceof ApiError ? error.problem.type : ''
      setIssue(ISSUES.has(code) ? code : 'checkFailed')
    } finally {
      if (mine === sequence.current) busy(false)
    }
  }

  const pickOne = (files: FileList | null) => {
    if (!files || files.length === 0) return
    if (files.length > 1) {
      sequence.current++
      busy(false)
      setIssue('multiple')
      return
    }
    void choose(files[0])
  }

  const broken = brokenUrl !== null && brokenUrl === currentUrl
  const shown = picked ?? (value.remove || broken ? null : currentUrl)
  const hasCurrent = !!currentUrl && !broken

  return (
    <div className="grid gap-1.5">
      <span id={`${id}-label`} className="text-sm font-medium">
        {label}
      </span>
      <div className="flex flex-wrap items-center gap-3">
        <div
          onDragEnter={(e) => {
            e.preventDefault()
            if (!disabled) setDragging(true)
          }}
          onDragOver={(e) => e.preventDefault()}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            if (!disabled && !checking) pickOne(e.dataTransfer.files)
          }}
          className={cn(
            'flex h-16 w-44 shrink-0 items-center justify-center overflow-hidden rounded-lg border bg-input/40 p-2 transition-colors dark:bg-input/20',
            dragging && 'border-primary bg-primary/5',
            issue && 'border-destructive ring-3 ring-destructive/20',
          )}
        >
          {checking ? (
            <Spinner className="size-5 text-muted-foreground" />
          ) : shown ? (
            <img
              src={shown}
              alt={label}
              className="max-h-full max-w-full object-contain"
              onError={() => {
                if (!picked) setBrokenUrl(currentUrl)
              }}
            />
          ) : (
            <ImageIcon className="size-5 text-muted-foreground" aria-hidden />
          )}
        </div>
        {!disabled && (
          <div className="flex flex-wrap items-center gap-1.5">
            <Button
              id={id}
              type="button"
              variant="outline"
              size="sm"
              disabled={checking}
              aria-describedby={issue ? `${id}-issue` : undefined}
              onClick={() => input.current?.click()}
            >
              {shown ? t('replace') : t('choose')}
            </Button>
            {value.file && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => {
                  setIssue(null)
                  onChange(NO_LOGO_CHANGE)
                }}
              >
                {t('removeSelected')}
              </Button>
            )}
            {canRemove && !value.file && hasCurrent && !value.remove && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => onChange({ file: null, remove: true })}
              >
                {t('remove')}
              </Button>
            )}
            {value.remove && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => onChange(NO_LOGO_CHANGE)}
              >
                {t('keep')}
              </Button>
            )}
            {checking && (
              <span className="text-sm text-muted-foreground" aria-live="polite">
                {t('checking')}
              </span>
            )}
          </div>
        )}
        <input
          ref={input}
          type="file"
          accept={LOGO_ACCEPT}
          className="hidden"
          aria-labelledby={`${id}-label`}
          onChange={(e) => {
            pickOne(e.target.files)
            e.target.value = ''
          }}
        />
      </div>
      {issue && (
        <p id={`${id}-issue`} role="alert" className="text-sm text-destructive">
          {t(`issues.${issue}` as 'issues.empty', { minLong: 220, minShort: 48 })}
        </p>
      )}
    </div>
  )
}
