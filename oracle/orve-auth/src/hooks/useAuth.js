import { useState, useCallback } from 'react'

const API_BASE = '/api'

export function useAuth() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const handleSuccess = useCallback((token, user, redirect) => {
    localStorage.setItem('orve_token', token)
    localStorage.setItem('orve_user', JSON.stringify(user))
    window.location.href = redirect || '/app'
  }, [])

  const loginWithGoogle = useCallback(async (idToken, redirect) => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch(`${API_BASE}/auth/google`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id_token: idToken }),
      })
      if (!res.ok) {
        localStorage.removeItem('orve_token')
        throw new Error('Invalid email or password')
      }
      const data = await res.json()
      handleSuccess(data.token, data.user, redirect)
    } catch (err) {
      setError(err.message)
      setLoading(false)
    }
  }, [handleSuccess])

  const loginWithEmail = useCallback(async (email, password, redirect) => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })
      if (!res.ok) {
        localStorage.removeItem('orve_token')
        throw new Error('Invalid email or password')
      }
      const data = await res.json()
      handleSuccess(data.token, data.user, redirect)
    } catch (err) {
      setError(err.message)
      setLoading(false)
    }
  }, [handleSuccess])

  const clearError = useCallback(() => setError(null), [])

  return { loading, error, clearError, loginWithGoogle, loginWithEmail }
}
