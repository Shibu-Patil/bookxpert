import React, { useCallback, useEffect, useState } from 'react'
import { api, fmt, isManager } from '../api/client.js'
import { alertErr, alertOk, badge, btn, btnGhost, btnSm, card, input, label, muted, stockCls, td, tdR, th, thR } from '../ui.js'
import { toastOk, toastErr } from '../ui.js'

const empty = { sku: '', name: '', description: '', price: '', stock: 0, reorder_level: 5, is_active: true }
const pageTitle = 'text-[22px] font-extrabold md:text-[26px]'
const pageSub = 'mb-6 mt-1 text-sm text-slate-500'

export default function Products() {
  const [rows, setRows] = useState([]); const [q, setQ] = useState(''); const [low, setLow] = useState(false)
  const [form, setForm] = useState(empty); const [editing, setEditing] = useState(null); const [err, setErr] = useState(''); const [ok, setOk] = useState('')
  const load = useCallback(() => api(`/products?${q ? 'q=' + encodeURIComponent(q) + '&' : ''}${low ? 'low=true' : ''}`).then(setRows).catch(e => { setErr(e.message); toastErr(e.message) }), [q, low])
  useEffect(() => { load() }, [load])
  const save = async (e) => { e.preventDefault(); setErr(''); setOk('')
    try { await api(editing ? `/products/${editing}` : '/products', { method: editing ? 'PUT' : 'POST', body: { ...form, price: Number(form.price), stock: Number(form.stock), reorder_level: Number(form.reorder_level) } }); setOk(editing ? 'Product updated.' : 'Product created.'); toastOk(editing ? 'Product updated.' : 'Product created.'); setForm(empty); setEditing(null); load() }
    catch (e) { setErr(e.message); toastErr(e.message) } }
  const adjust = async (id) => { const delta = Number(prompt('Stock change (+ restock / − correction):')); if (!delta) return
    const note = prompt('Note (optional):') || ''
    try { await api(`/products/${id}/adjust-stock`, { method: 'POST', body: { delta, note } }); setOk('Stock adjusted (recorded in inventory ledger).'); toastOk('Stock adjusted (recorded in inventory ledger).'); load() } catch (e) { setErr(e.message); toastErr(e.message) } }
  return <>
    <h1 className={pageTitle}>Products &amp; Inventory</h1><p className={pageSub}>Stock changes only through adjustments/sales so every movement stays in the ledger.</p>
    {err && <div className={alertErr}>{err}</div>}{ok && <div className={alertOk}>{ok}</div>}
    <div className="mb-4 flex flex-wrap items-end gap-3">
      <div className="min-w-0 flex-1 basis-full sm:basis-auto"><input className={input} placeholder="Search name or SKU…" value={q} onChange={e => setQ(e.target.value)} /></div>
      <label className="flex items-center gap-2 text-sm font-medium"><input type="checkbox" className="h-4 w-4" checked={low} onChange={e => setLow(e.target.checked)} /> Low stock only</label>
    </div>
    <div className={`${card} mb-5 overflow-x-auto`}><table className="w-full min-w-[560px] border-collapse">
      <thead><tr><th className={th}>SKU</th><th className={th}>Product</th><th className={thR}>Price</th><th className={thR}>Stock</th><th className={th}>Reorder ≤</th><th className={th}>Status</th>{isManager() && <th className={th}>Actions</th>}</tr></thead>
      <tbody>{rows.map(p => <tr key={p.id}><td className={td}>{p.sku}</td><td className={td}><b>{p.name}</b>{p.description && <div className={muted}>{p.description}</div>}</td>
        <td className={tdR}>{fmt(p.price)}</td><td className={tdR}><b>{p.stock}</b></td><td className={td}>{p.reorder_level}</td>
        <td className={td}><span className={`${badge} ${stockCls(p.stock <= p.reorder_level)}`}>{p.stock <= p.reorder_level ? 'Low stock' : 'In stock'}</span></td>
        {isManager() && <td className={td}><div className="flex flex-wrap gap-2"><button className={`${btnGhost} ${btnSm}`} onClick={() => { setForm(p); setEditing(p.id) }}>Edit</button>
          <button className={`${btnGhost} ${btnSm}`} onClick={() => adjust(p.id)}>Adjust stock</button></div></td>}</tr>)}</tbody></table>
      {!rows.length && <p className={muted}>No products found.</p>}</div>
    {isManager() && <form className={card} onSubmit={save}><h3 className="mb-4 font-bold">{editing ? 'Edit product' : 'Add product'}</h3>
      <div className="flex flex-col gap-3 md:flex-row">
        <div className="mb-3.5 flex-1"><label className={label}>SKU</label><input className={input} required value={form.sku} onChange={e => setForm({ ...form, sku: e.target.value })} /></div>
        <div className="mb-3.5 flex-1"><label className={label}>Name</label><input className={input} required value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} /></div></div>
      <div className="flex flex-col gap-3 md:flex-row">
        <div className="mb-3.5 flex-1"><label className={label}>Price (₹)</label><input type="number" min="0" step="0.01" className={input} required value={form.price} onChange={e => setForm({ ...form, price: e.target.value })} /></div>
        <div className="mb-3.5 flex-1"><label className={label}>Opening stock</label><input type="number" min="0" className={input} value={form.stock} onChange={e => setForm({ ...form, stock: e.target.value })} /></div>
        <div className="mb-3.5 flex-1"><label className={label}>Reorder level</label><input type="number" min="0" className={input} value={form.reorder_level} onChange={e => setForm({ ...form, reorder_level: e.target.value })} /></div></div>
      <div className="mb-3.5"><label className={label}>Description</label><input className={input} value={form.description || ''} onChange={e => setForm({ ...form, description: e.target.value })} /></div>
      <div className="flex flex-wrap gap-2">
        <button className={btn}>{editing ? 'Save changes' : 'Add product'}</button>
        {editing && <button type="button" className={btnGhost} onClick={() => { setEditing(null); setForm(empty) }}>Cancel</button>}</div></form>}
  </>
}
