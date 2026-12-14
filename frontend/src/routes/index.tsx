import { zodResolver } from '@hookform/resolvers/zod'
import { createFileRoute } from '@tanstack/react-router'
import { Eye, Save } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { ApiError } from '@/api/fetcher'
import { useCoreHealth } from '@/api/generated/core/core'
import type { CreateNoteResult } from '@/api/generated/model'
import { useSandboxCreateNote } from '@/api/generated/sandbox/sandbox'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'

export const Route = createFileRoute('/')({ component: HomePage })

function HomePage() {
  return (
    <div className="grid gap-4 md:grid-cols-[1fr_2fr]">
      <HealthCard />
      <SampleOperationCard />
    </div>
  )
}

function HealthCard() {
  const health = useCoreHealth({ query: { retry: false, refetchInterval: 15_000 } })
  const ok = health.data?.database === 'ok'
  return (
    <Card>
      <CardHeader>
        <CardTitle>System</CardTitle>
      </CardHeader>
      <CardContent className="flex items-center justify-between text-sm">
        <span>Database</span>
        {health.isPending ? (
          <Badge variant="secondary">Checking</Badge>
        ) : (
          <Badge variant={ok ? 'default' : 'destructive'}>{ok ? 'Connected' : 'Unreachable'}</Badge>
        )}
      </CardContent>
    </Card>
  )
}

const noteSchema = z.object({ text: z.string().trim().min(1, 'Required').max(200) })
type NoteForm = z.infer<typeof noteSchema>

function SampleOperationCard() {
  const form = useForm<NoteForm>({ resolver: zodResolver(noteSchema), defaultValues: { text: '' } })
  const createNote = useSandboxCreateNote()

  const submit = (dryRun: boolean) => () =>
    void form.handleSubmit(async (values) => {
      try {
        const outcome = await createNote.mutateAsync({ data: values, params: { dryRun } })
        if (!dryRun) {
          toast.success('Note saved')
          form.reset()
        }
        return outcome
      } catch (error) {
        if (error instanceof ApiError) {
          for (const [field, message] of Object.entries(error.fieldErrors)) {
            form.setError(field as keyof NoteForm, { message })
          }
          if (!Object.keys(error.fieldErrors).length) toast.error(error.message)
        } else {
          toast.error('Could not reach the server.')
        }
      }
    })()

  return (
    <Card>
      <CardHeader>
        <CardTitle>Sample operation</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4">
        <form className="grid gap-3" onSubmit={(e) => e.preventDefault()}>
          <Field data-invalid={!!form.formState.errors.text}>
            <FieldLabel htmlFor="note-text">Note</FieldLabel>
            <Input
              id="note-text"
              autoComplete="off"
              aria-invalid={!!form.formState.errors.text}
              {...form.register('text')}
            />
            <FieldError errors={[form.formState.errors.text]} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={createNote.isPending}
              onClick={submit(true)}
            >
              <Eye data-icon="inline-start" /> Preview
            </Button>
            <Button type="submit" disabled={createNote.isPending} onClick={submit(false)}>
              <Save data-icon="inline-start" /> Save
            </Button>
          </div>
        </form>
        {createNote.data && <OperationResult outcome={createNote.data} />}
      </CardContent>
    </Card>
  )
}

function OperationResult({ outcome }: { outcome: CreateNoteResult }) {
  const { result, dryRun } = outcome
  return (
    <dl
      aria-label="Result"
      className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 rounded-lg bg-accent p-3 text-sm text-accent-foreground"
    >
      <dt>Status</dt>
      <dd>{dryRun ? 'Preview, not saved' : 'Saved'}</dd>
      <dt>Note</dt>
      <dd>{result.text}</dd>
      <dt>Notes in total</dt>
      <dd className="tabular-nums">{result.noteCount}</dd>
      <dt>ID</dt>
      <dd className="font-mono text-xs">{result.id ?? 'None'}</dd>
    </dl>
  )
}
