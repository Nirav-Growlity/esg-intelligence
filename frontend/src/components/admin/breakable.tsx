import { Fragment } from 'react'

/** A web or e-mail address that wraps after a dot, slash or @ instead of inside a word. */
export function Breakable({ text }: { text: string }) {
  return text.split(/(?<=[./@])/).map((part, index) => (
    <Fragment key={index}>
      {part}
      <wbr />
    </Fragment>
  ))
}
