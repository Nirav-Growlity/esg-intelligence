import { messagesFor } from './messages'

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
      'audit',
      'auth',
      'dashboard',
      'factors',
      'ghg',
      'intensity',
      'notifications',
      'reports',
      'sites',
    ])
  })
})
