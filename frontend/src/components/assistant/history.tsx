import { useQueryClient } from '@tanstack/react-query'
import { Trash2 } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { useFormatter, useTranslations } from 'use-intl'

import {
  getAssistantConversationsQueryKey,
  useAssistantConversations,
  useAssistantDeleteConversation,
} from '@/api/generated/assistant/assistant'
import type { ConversationRow } from '@/api/generated/model'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { openConversation, startNew, useChat } from '@/lib/assistant/chat'
import { errorMessage } from '@/lib/errors'
import { cn } from '@/lib/utils'

/** The person's own conversations, newest first. */
export function History() {
  const t = useTranslations('assistant.history')
  const [leaving, setLeaving] = useState<ConversationRow | null>(null)
  // Kept through the dialog's closing, so its words don't vanish before it does.
  const [confirming, setConfirming] = useState(false)
  // Asked again on every visit, since an answer moves its conversation to the top, and never
  // kept: the next person at this screen must not see it.
  const list = useAssistantConversations({ query: { staleTime: 0, gcTime: 0 } })
  const queryClient = useQueryClient()
  const remove = useAssistantDeleteConversation()

  const confirm = async () => {
    if (!leaving) return true
    try {
      await remove.mutateAsync({ data: { id: leaving.id } })
      if (useChat.getState().conversationId === leaving.id) {
        startNew()
        useChat.setState({ listing: true })
      }
      await queryClient.invalidateQueries({ queryKey: getAssistantConversationsQueryKey() })
      toast.success(t('deleted'))
      return true
    } catch (error) {
      toast.error(errorMessage(error, t('deleteFailed')))
      return false
    }
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-2">
      {list.isPending ? (
        <div aria-hidden className="grid gap-1">
          {['w-3/5', 'w-4/5', 'w-1/2', 'w-2/3'].map((width) => (
            <div key={width} className="grid h-13 content-center gap-1.5 px-2">
              <Skeleton className={cn('h-4', width)} />
              <Skeleton className="h-3 w-20" />
            </div>
          ))}
        </div>
      ) : list.isError ? (
        <p className="px-2 py-8 text-center text-muted-foreground">
          {errorMessage(list.error, t('failed'))}
        </p>
      ) : list.data.items.length === 0 ? (
        <p className="px-2 py-8 text-center text-muted-foreground">{t('empty')}</p>
      ) : (
        <ul className="grid gap-0.5">
          {list.data.items.map((row) => (
            <Row
              key={row.id}
              row={row}
              onDelete={() => {
                setLeaving(row)
                setConfirming(true)
              }}
            />
          ))}
        </ul>
      )}
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t('deleteTitle')}
        body={t('deleteBody', { title: leaving?.title ?? '' })}
        confirmLabel={t('deleteConfirm')}
        onConfirm={confirm}
      />
    </div>
  )
}

function Row({ row, onDelete }: { row: ConversationRow; onDelete: () => void }) {
  const t = useTranslations('assistant.history')
  const format = useFormatter()
  const current = useChat((chat) => chat.conversationId === row.id)
  return (
    <li
      className={cn(
        'group/row flex items-center gap-1 rounded-lg pr-1 transition-colors hover:bg-muted/50',
        current && 'bg-accent text-accent-foreground hover:bg-accent',
      )}
    >
      <button
        type="button"
        aria-current={current || undefined}
        onClick={() => {
          if (current) useChat.setState({ listing: false })
          else void openConversation(row.id)
        }}
        className="grid min-w-0 flex-1 gap-0.5 rounded-lg px-2 py-2 text-left outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <span className={cn('truncate', current && 'font-medium')}>{row.title}</span>
        <span className="text-xs text-muted-foreground">
          {format.relativeTime(new Date(row.updatedAt), new Date())}
        </span>
      </button>
      <Button
        variant="ghost"
        size="icon"
        aria-label={t('delete', { title: row.title })}
        onClick={onDelete}
        className="text-muted-foreground opacity-0 transition-opacity group-hover/row:opacity-100 focus-visible:opacity-100 pointer-coarse:size-11 pointer-coarse:opacity-100"
      >
        <Trash2 aria-hidden />
      </Button>
    </li>
  )
}
