const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'
// Access token lives in MEMORY only (15-min JWT). The long-lived refresh token
// is an httpOnly cookie the JS cannot read — the backend rotates/revokes it in DB.
let accessToken = null
let refreshPromise = null

export const getToken = () => accessToken
export const getUser = () => JSON.parse(localStorage.getItem('sims_user') || 'null')
export const setSession = (token, user) => { accessToken = token; sessionStorage.removeItem('sims_logged_out'); if (user) localStorage.setItem('sims_user', JSON.stringify(user)) }
export const isManager = () => getUser()?.role === 'manager'
export const fmt = (n) => '₹' + Number(n || 0).toLocaleString('en-IN', { maximumFractionDigits: 2 })

// MUST be awaited before navigating away, otherwise the browser aborts the
// logout request — the refresh cookie survives and boot-time refreshSession()
// silently logs the user straight back in. The sessionStorage flag is a second
// guard: App boot skips auto-refresh right after an explicit logout.
export async function clearSession() {
  accessToken = null
  localStorage.removeItem('sims_user')
  sessionStorage.setItem('sims_logged_out', '1')
  try { await fetch(BASE + '/auth/logout', { method: 'POST', credentials: 'include' }) } catch { /* flag above still prevents auto-login */ }
}

/** Exchange the httpOnly refresh cookie for a new access token. Returns true on success. */
export async function refreshSession() {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(BASE + '/auth/refresh', { method: 'POST', credentials: 'include' })
        if (!res.ok) return false
        const data = await res.json()
        setSession(data.access_token, data.user)
        return true
      } catch { return false } finally { refreshPromise = null }
    })()
  }
  return refreshPromise
}

async function rawApi(path, { method = 'GET', body } = {}) {
  const res = await fetch(BASE + path, {
    method, credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await res.json().catch(() => ({}))
  return { res, data }
}

export async function api(path, opts = {}) {
  let { res, data } = await rawApi(path, opts)
  if (res.status === 401 && !path.startsWith('/auth/') && await refreshSession()) {
    ;({ res, data } = await rawApi(path, opts))  // one silent retry with the fresh token
  }
  if (!res.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map(d => d.msg).join(', ') : (data.detail || `Request failed (${res.status})`)
    throw new Error(detail)
  }
  return data
}
