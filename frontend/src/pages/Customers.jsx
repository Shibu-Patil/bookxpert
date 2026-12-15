import React, { useCallback, useEffect, useState } from 'react'
import { api } from '../api/client.js'
import { alertErr, alertOk, btn, btnGhost, btnSm, card, input, label, muted, td, th } from '../ui.js'
import { toastOk, toastErr } from '../ui.js'

export default function Customers() {
  const [rows, setRows] = useState([]); const [form, setForm] = useState({ name: '', email: '', phone: '', address: '' })
  const [editing, setEditing] = useState(null); const [err, setErr] = useState(''); const [ok, setOk] = useState('')
  const load = useCallback(() => api('/customers').then(setRows).catch(e => { setErr(e.message); toastErr(e.message) }), [])
  useEffect(() => { load() }, [load])
  const save = async (e) => { e.preventDefault(); setErr(''); setOk('')
    try { await api(editing ? `/customers/${editing}` : '/customers', { method: editing ? 'PUT' : 'POST', body: { ...form, email: form.email || null, phone: form.phone || null, address: form.address || null } })
      setOk('Customer saved.'); toastOk('Customer saved.'); setForm({ name: '', email: '', phone: '', address: '' }); setEditing(null); load() } catch (e) { setErr(e.message); toastErr(e.message) } }
  return <>
    <h1 className="text-[22px] font-extrabold md:text-[26px]">Customers</h1><p className="mb-6 mt-1 text-sm text-slate-500">Buyers for sales orders.</p>
    {err && <div className={alertErr}>{err}</div>}{ok && <div className={alertOk}>{ok}</div>}
    <div className={`${card} mb-5 overflow-x-auto`}><table className="w-full min-w-[540px] border-collapse">
      <thead><tr><th className={th}>Name</th><th className={th}>Email</th><th className={th}>Phone</th><th className={th}>Address</th><th className={th}></th></tr></thead>
      <tbody>{rows.map(c => <tr key={c.id}><td className={td}><b>{c.name}</b></td><td className={td}>{c.email || '—'}</td><td className={td}>{c.phone || '—'}</td><td className={td}>{c.address || '—'}</td>
        <td className={td}><button className={`${btnGhost} ${btnSm}`} onClick={() => { setForm({ name: c.name, email: c.email || '', phone: c.phone || '', address: c.address || '' }); setEditing(c.id) }}>Edit</button></td></tr>)}</tbody></table>
      {!rows.length && <p className={muted}>No customers yet.</p>}</div>
    <form className={card} onSubmit={save}><h3 className="mb-4 font-bold">{editing ? 'Edit customer' : 'Add customer'}</h3>
      <div className="flex flex-col gap-3 md:flex-row">
        <div className="mb-3.5 flex-1"><label className={label}>Name *</label><input className={input} required value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} /></div>
        <div className="mb-3.5 flex-1"><label className={label}>Email</label><input type="email" className={input} value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} /></div></div>
      <div className="flex flex-col gap-3 md:flex-row">
        <div className="mb-3.5 flex-1"><label className={label}>Phone</label><input className={input} value={form.phone} onChange={e => setForm({ ...form, phone: e.target.value })} /></div>
        <div className="mb-3.5 flex-1"><label className={label}>Address</label><input className={input} value={form.address} onChange={e => setForm({ ...form, address: e.target.value })} /></div></div>
      <div className="flex flex-wrap gap-2">
        <button className={btn}>{editing ? 'Save changes' : 'Add customer'}</button>
        {editing && <button type="button" className={btnGhost} onClick={() => { setEditing(null); setForm({ name: '', email: '', phone: '', address: '' }) }}>Cancel</button>}</div></form>
  </>
}
