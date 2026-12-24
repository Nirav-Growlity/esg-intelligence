import { loadMessages, messagesFor, withEnglish } from './messages'

describe('messagesFor', () => {
  it('nests each file under its namespace for the locale', () => {
    const files = {
      '/messages/en/auth.json': { signIn: 'Sign in' },
      '/messages/en/app.json': { save: 'Save' },
      '/messages/de/auth.json': { signIn: 'Anmelden' },
    }

    expect(messagesFor('en', files)).toEqual({
      auth: { signIn: 'Sign in' },
      app: { save: 'Save' },
    })
  })

  it('leaves out the mail namespace, which only the backend uses', () => {
    const files = { '/messages/en/mail.json': { mail: {} }, '/messages/en/app.json': {} }

    expect(Object.keys(messagesFor('en', files))).toEqual(['app'])
  })

  it('loads the shared English files the screens use', () => {
    expect(Object.keys(messagesFor('en')).sort()).toEqual([
      'admin',
      'agents',
      'app',
      'approvals',
      'assistant',
      'audit',
      'auth',
      'dashboard',
      'documents',
      'factors',
      'ghg',
      'intensity',
      'notifications',
      'reports',
      'sites',
      'summary',
    ])
  })
})

describe('withEnglish', () => {
  const english = {
    app: { save: 'Save', nav: { home: 'Home', reports: 'Reports' } },
    sites: { title: 'Sites' },
  }

  it('takes the locale text and fills what it lacks from English', () => {
    const german = { app: { save: 'Speichern', nav: { home: 'Start' } } }

    expect(withEnglish(english, german)).toEqual({
      app: { save: 'Speichern', nav: { home: 'Start', reports: 'Reports' } },
      sites: { title: 'Sites' },
    })
  })

  it('drops what English lacks and anything of the wrong shape', () => {
    const odd = { app: { save: { deep: 'x' }, extra: 'x' }, other: { a: 'b' } }

    expect(withEnglish(english, odd)).toEqual(english)
  })
})

describe('loadMessages', () => {
  const english = { '/messages/en/app.json': { save: 'Save', cancel: 'Cancel' } }

  it('is the English files for English', async () => {
    expect(await loadMessages('en', english, {})).toEqual({
      app: { save: 'Save', cancel: 'Cancel' },
    })
  })

  it('loads the locale files on demand, English behind them', async () => {
    const lazy = {
      '/messages/de/app.json': () => Promise.resolve({ save: 'Speichern' }),
      '/messages/fr/app.json': () => Promise.reject(new Error('never loaded')),
    }

    expect(await loadMessages('de', english, lazy)).toEqual({
      app: { save: 'Speichern', cancel: 'Cancel' },
    })
  })

  it('falls back to the English file when a locale file fails to load', async () => {
    const lazy = { '/messages/de/app.json': () => Promise.reject(new Error('offline')) }

    expect(await loadMessages('de', english, lazy)).toEqual({
      app: { save: 'Save', cancel: 'Cancel' },
    })
  })
})
