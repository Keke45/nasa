import { useState } from 'react'
import { login, setSession } from '../services/api'
import '../login.css'

export default function LoginScreen({ onLogin }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setSubmitting(true)
    setError('')

    try {
      const data = await login(username.trim(), password)
      const session = { token: data.token, user: data.user }
      setSession(session)
      onLogin(session)
    } catch (err) {
      setError(err.message || 'Unable to sign in')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="login-screen">
      <form className="login-card" onSubmit={handleSubmit}>
        <div className="login-brand">
          <span className="login-mark">A</span>
          <div>
            <strong>ASTRA</strong>
            <span>MISSION HEALTH SYSTEM</span>
          </div>
        </div>

        <h1>Sign in</h1>
        <p className="login-note">
          Personnel and crew use the same secure account.
        </p>

        {error && (
          <p className="login-error" role="alert">
            {error}
          </p>
        )}

        <label className="login-field">
          <span>Username</span>
          <input
            type="text"
            autoComplete="username"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            required
          />
        </label>

        <label className="login-field">
          <span>Password</span>
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
        </label>

        <button
          className="login-submit"
          type="submit"
          disabled={submitting}
        >
          {submitting ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </div>
  )
}
