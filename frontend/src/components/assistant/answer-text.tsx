import type { ReactNode } from 'react'
import { Streamdown, type StreamdownProps } from 'streamdown/core'

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

/** What an answer's words may become. A link's text stays and its address goes, an image goes
 * whole: the text is a model's, and an address in it could carry figures out (ADR 0038). */
const ELEMENTS = [
  ...['p', 'br', 'strong', 'em', 'del', 'code', 'pre', 'blockquote', 'hr'],
  ...['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li'],
  ...['table', 'thead', 'tbody', 'tr', 'th', 'td'],
]

const Heading = ({ children }: { children?: ReactNode }) => (
  <p className="font-medium">{children}</p>
)

// Each names its own children only, so nothing the text says reaches an attribute.
const COMPONENTS: StreamdownProps['components'] = {
  p: ({ children }) => <p>{children}</p>,
  strong: ({ children }) => <strong className="font-medium">{children}</strong>,
  em: ({ children }) => <em>{children}</em>,
  del: ({ children }) => <del>{children}</del>,
  h1: ({ children }) => <Heading>{children}</Heading>,
  h2: ({ children }) => <Heading>{children}</Heading>,
  h3: ({ children }) => <Heading>{children}</Heading>,
  h4: ({ children }) => <Heading>{children}</Heading>,
  h5: ({ children }) => <Heading>{children}</Heading>,
  h6: ({ children }) => <Heading>{children}</Heading>,
  ul: ({ children }) => <ul className="list-disc space-y-1 pl-5">{children}</ul>,
  ol: ({ children }) => <ol className="list-decimal space-y-1 pl-5">{children}</ol>,
  li: ({ children }) => <li>{children}</li>,
  blockquote: ({ children }) => (
    <blockquote className="text-muted-foreground">{children}</blockquote>
  ),
  hr: () => <hr className="border-border" />,
  pre: ({ children }) => <pre className="whitespace-pre-wrap">{children}</pre>,
  code: ({ children }) => <code className="rounded-sm bg-muted px-1 py-0.5">{children}</code>,
  table: ({ children }) => <Table>{children}</Table>,
  thead: ({ children }) => <TableHeader>{children}</TableHeader>,
  tbody: ({ children }) => <TableBody>{children}</TableBody>,
  tr: ({ children }) => <TableRow>{children}</TableRow>,
  th: ({ children }) => <TableHead>{children}</TableHead>,
  td: ({ children }) => <TableCell>{children}</TableCell>,
}

export function AnswerText({ text, writing }: { text: string; writing: boolean }) {
  return (
    <Streamdown
      className="max-w-[65ch] space-y-2 leading-relaxed wrap-anywhere"
      mode={writing ? 'streaming' : 'static'}
      allowedElements={ELEMENTS}
      unwrapDisallowed
      // No plugin reads HTML in the text, so a tag in it is dropped, never parsed.
      skipHtml
      rehypePlugins={[]}
      controls={false}
      components={COMPONENTS}
    >
      {text}
    </Streamdown>
  )
}
