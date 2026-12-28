import { useChat } from '@/lib/assistant/chat'
import { useIsMobile } from '@/hooks/use-mobile'

/** On a phone the panel covers the page, so following a link out of it closes it. */
export function useLeavePanel() {
  const covers = useIsMobile()
  return () => {
    if (covers) useChat.setState({ open: false })
  }
}
