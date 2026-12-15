import React, { useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes } from 'react-router-dom'
import { clearSession, getToken, getUser, isManager, refreshSession } from './api/client.js'
import { btnGhost, btnSm } from './ui.js'
import Login from './pages/Login.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Products from './pages/Products.jsx'
import Customers from './pages/Customers.jsx'
import Orders from './pages/Orders.jsx'
import Approvals from './pages/Approvals.jsx'
import EmailLogs from './pages/EmailLogs.jsx'

function Toasts() {
  const [items, setItems] = useState([])
  useEffect(() => {
    const h = (e) => {
      const id = Date.now() + Math.random()
      setItems(xs => [...xs.slice(-3), { id, ...e.detail }])
      setTimeout(() => setItems(xs => xs.filter(x => x.id !== id)), 4500)
    }
    window.addEventListener('sims-toast', h)
    return () => window.removeEventListener('sims-toast', h)
  }, [])
  return (
    <div className="pointer-events-none fixed right-4 top-4 z-[100] flex w-[min(92vw,360px)] flex-col gap-2">
      {items.map(t => (
        <div key={t.id} className={`pointer-events-auto flex items-start justify-between gap-3 rounded-xl px-4 py-3 text-sm font-medium text-white shadow-lg ${t.type === 'ok' ? 'bg-green-600' : 'bg-red-600'}`}>
          <span>{t.type === 'ok' ? '✅ ' : '⛔ '}{t.msg}</span>
          <button className="shrink-0 opacity-80 hover:opacity-100" aria-label="Dismiss" onClick={() => setItems(xs => xs.filter(x => x.id !== t.id))}>×</button>
        </div>
      ))}
    </div>
  )
}

export default function App() {
  const [, force] = useState(0)
  const [booted, setBooted] = useState(false)
  useEffect(() => {
    const f = () => force(x => x + 1); window.addEventListener('storage', f)
    // Page reload: access token (memory) is gone — restore it via the refresh cookie,
    // unless the user just explicitly logged out (then stay on the login screen).
    if (!getToken() && sessionStorage.getItem('sims_logged_out')) {
      sessionStorage.removeItem('sims_logged_out'); setBooted(true)
    } else if (!getToken()) refreshSession().finally(() => setBooted(true))
    else setBooted(true)
    return () => window.removeEventListener('storage', f)
  }, [])
  if (!booted) return <p className="p-10 text-slate-500">Loading…</p>
  if (!getToken()) return <><Toasts /><Routes><Route path="*" element={<Login />} /></Routes></>
  const user = getUser() || {}
  const links = [
    ['/', '📊 Dashboard'], ['/products', '📦 Products'], ['/customers', '👥 Customers'],
    ['/orders', '🧾 Sales Orders'], ...(isManager() ? [['/approvals', '✅ Approvals']] : []),
    ['/email-logs', '✉️ Email Logs'],
  ]
  const navCls = ({ isActive }) =>
    `flex items-center gap-2.5 whitespace-nowrap rounded-[10px] px-3 py-2.5 text-sm font-medium transition ${isActive ? 'bg-brand text-white' : 'text-[#c3d2ea] hover:bg-[#16294a] hover:text-white'}`
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <Toasts />
      <aside className="no-scrollbar sticky top-0 z-50 flex w-full items-center gap-1 overflow-x-auto bg-sidebar p-3 text-[#dbe4f5] md:sticky md:h-screen md:w-64 md:flex-col md:items-stretch md:overflow-visible md:p-4">
        <div className="mr-2 whitespace-nowrap text-[15px] font-extrabold leading-tight text-white md:mb-5 md:mr-0 md:text-lg">
          BookExpert<small className="mt-1 hidden text-xs font-medium text-[#93a7c9] md:block">Sales &amp; Inventory</small>
        </div>
        {links.map(([to, label]) => (
          <NavLink key={to} to={to} end={to === '/'} className={navCls}><span>{label}</span></NavLink>
        ))}
        <div className="ml-auto flex items-center gap-2 whitespace-nowrap p-1 text-xs text-[#93a7c9] md:ml-0 md:mt-auto md:flex-col md:items-start">
          <div className="hidden sm:block md:block">{user.name} · {user.role}</div>
          <button className={`${btnGhost} ${btnSm}`} onClick={async () => { await clearSession(); location.href = '/login' }}>Logout</button>
        </div>
      </aside>
      <main className="mx-auto w-full max-w-7xl flex-1 p-4 pb-8 md:p-7">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/products" element={<Products />} />
          <Route path="/customers" element={<Customers />} />
          <Route path="/orders" element={<Orders />} />
          <Route path="/approvals" element={isManager() ? <Approvals /> : <Navigate to="/orders" />} />
          <Route path="/email-logs" element={<EmailLogs />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </main>
    </div>
  )
}
