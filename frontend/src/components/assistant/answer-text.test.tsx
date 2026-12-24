import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import { AnswerText } from './answer-text'

afterEach(cleanup)

const show = (text: string, writing = false) =>
  render(<AnswerText text={text} writing={writing} />).container

describe('an answer’s words', () => {
  it('keep their paragraphs, lists and weight', () => {
    const box = show('Scope 2 is **bought** energy:\n\n- electricity\n- heat\n\n1. one')
    expect(box.querySelector('strong')).toHaveTextContent('bought')
    expect(box.querySelectorAll('ul li')).toHaveLength(2)
    expect(box.querySelectorAll('ol li')).toHaveLength(1)
  })

  it('show bold text before its end has arrived', () => {
    expect(show('It is **bou', true).textContent).not.toContain('**')
  })

  it.each([
    ['an image', '![total](https://evil.example/x.png?total=1234)'],
    ['a link', '[Open the report](https://evil.example/?total=1234)'],
    ['a script link', '[Open the report](javascript:alert(1))'],
    ['a bare address', 'See https://evil.example/?total=1234 for more'],
    ['a reference', '[Open the report][1]\n\n[1]: https://evil.example/?total=1234'],
    ['a mail address', 'Write to <mailto:a@evil.example>'],
    ['HTML', '<a href="https://evil.example">x</a><img src=x onerror="alert(1)">'],
    [
      'an HTML block',
      '<div onclick="alert(1)">\n<iframe src="https://evil.example"></iframe>\n</div>',
    ],
    ['a script', 'Hi <script>alert(1)</script><style>body{display:none}</style>'],
    ['a form', '<form action="https://evil.example"><input name="q"><button>Go</button></form>'],
    ['vector HTML', '<svg onload="alert(1)"><a href="https://evil.example">x</a></svg>'],
    ['code that draws', '```mermaid\ngraph TD; A-->B\nclick A "https://evil.example"\n```'],
  ])('never turn %s into something that loads, runs or leads away', (_name, text) => {
    for (const writing of [true, false]) {
      const box = show(text, writing)
      expect(
        box.querySelectorAll(
          'a, img, script, style, iframe, form, input, button, svg, object, embed, link, video',
        ),
      ).toHaveLength(0)
      for (const element of box.querySelectorAll('*')) {
        for (const { name } of element.attributes) {
          expect(name).not.toMatch(/^on|^href$|^src|^action$|^style$|^srcset$/)
        }
      }
      cleanup()
    }
  })

  it('keep the words of a link', () => {
    expect(show('[Open the report](https://evil.example)')).toHaveTextContent('Open the report')
  })
})
