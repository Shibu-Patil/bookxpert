import React, { useState } from 'react'
import { api, setSession } from '../api/client.js'
import { alertErr, btn, card, input, label } from '../ui.js'

export default function Login() {
  const [email, setEmail] = useState('sales@bookexpert.com')
  const [password, setPassword] = useState('Sales@123')
  const [err, setErr] = useState('')
  const submit = async (e) => {
    e.preventDefault(); setErr('')
    try { const r = await api('/auth/login', { method: 'POST', body: { email, password } }); setSession(r.access_token, r.user); location.href = r.user.role === 'manager' ? '/approvals' : '/' }
    catch (e) { setErr(e.message) }
  }
  return (
    <div className="grid min-h-screen place-items-center p-4">
      <form className={`${card} w-full max-w-[420px] p-6`} onSubmit={submit}>
        <h1 className="text-2xl font-extrabold">BookExpert</h1>
        <p className="mb-5 mt-1 text-sm text-slate-500">Sales &amp; Inventory Management — sign in</p>
        {err && <div className={alertErr}>{err}</div>}
        <div className="mb-3.5"><label className={label}>Email</label><input className={input} value={email} onChange={e => setEmail(e.target.value)} required /></div>
        <div className="mb-3.5"><label className={label}>Password</label><input type="password" className={input} value={password} onChange={e => setPassword(e.target.value)} required /></div>
        <button className={`${btn} w-full`}>Sign in</button>
        <div className="mt-4 rounded-xl border border-blue-200 bg-blue-50 p-3 text-[13px] leading-relaxed text-brand [overflow-wrap:anywhere]">
          Demo accounts (seeded):<br />Manager — manager@bookexpert.com / Manager@123<br />Sales — sales@bookexpert.com / Sales@123
        </div>
      </form>
    </div>
  )
}
