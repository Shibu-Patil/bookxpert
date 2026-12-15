import React, { useCallback, useEffect, useState } from 'react'
import { api, fmt } from '../api/client.js'
import { alertErr, alertOk, badge, btn, btnGhost, btnSm, card, input, label, muted, statusCls, td, tdR, th, thR } from '../ui.js'
import { toastOk, toastErr } from '../ui.js'

export default function Orders() {
  const [orders, setOrders] = useState([]); const [customers, setCustomers] = useState([]); const [products, setProducts] = useState([])
  const [status, setStatus] = useState(''); const [threshold, setThreshold] = useState(10000)
  const [customerId, setCustomerId] = useState(''); const [lines, setLines] = useState([{ product_id: '', quantity: 1 }])
  const [err, setErr] = useState(''); const [ok, setOk] = useState('')
  const load = useCallback(() => {
    api(`/orders${status ? '?status_filter=' + status : ''}`).then(setOrders).catch(e => { setErr(e.message); toastErr(e.message) })
  }, [status])
  useEffect(() => { load(); api('/customers').then(setCustomers); api('/products').then(setProducts); api('/dashboard').then(d => setThreshold(d.approval_threshold)).catch(() => {}) }, [load])
  const priceOf = id => Number(products.find(p => p.id === Number(id))?.price || 0)
  const total = lines.reduce((s, l) => s + priceOf(l.product_id) * Number(l.quantity || 0), 0)
  const submit = async (e) => { e.preventDefault(); setErr(''); setOk('')
    try { const o = await api('/orders', { method: 'POST', body: { customer_id: Number(customerId), items: lines.map(l => ({ product_id: Number(l.product_id), quantity: Number(l.quantity) })) } })
      setOk(o.status === 'pending_approval'
        ? `${o.order_no} created and sent to manager for approval (total ${fmt(o.total)} is above ${fmt(threshold)}). Manager has been emailed.`
        : `${o.order_no} confirmed — inventory updated. Total ${fmt(o.total)}.`)
      toastOk(o.status === 'pending_approval' ? `${o.order_no} created — sent to manager for approval` : `${o.order_no} confirmed — inventory updated`); setLines([{ product_id: '', quantity: 1 }]); load() } catch (e) { setErr(e.message); toastErr(e.message) } }
  const cancel = async (id) => { if (!confirm('Cancel this order? Confirmed orders will restock inventory.')) return
    try { await api(`/orders/${id}/cancel`, { method: 'POST', body: {} }); setOk('Order cancelled.'); toastOk('Order cancelled.'); load() } catch (e) { setErr(e.message); toastErr(e.message) } }
  return <>
    <h1 className="text-[22px] font-extrabold md:text-[26px]">Sales Orders</h1>
    <p className="mb-6 mt-1 text-sm text-slate-500">Orders above {fmt(threshold)} go to the manager for approval before stock is deducted.</p>
    {err && <div className={alertErr}>{err}</div>}{ok && <div className={alertOk}>{ok}</div>}
    <div className="mb-4 flex flex-wrap items-end gap-3">
      <div className="min-w-0 flex-1 basis-full sm:basis-auto sm:min-w-[220px]">
        <label className={label}>Filter by status</label>
        <select className={input} value={status} onChange={e => setStatus(e.target.value)}><option value="">All statuses</option>
          {['confirmed', 'pending_approval', 'rejected', 'cancelled'].map(s => <option key={s} value={s}>{s}</option>)}</select></div></div>
    <div className={`${card} mb-5 overflow-x-auto`}><table className="w-full min-w-[600px] border-collapse">
      <thead><tr><th className={th}>Order</th><th className={th}>Customer</th><th className={th}>Items</th><th className={thR}>Total</th><th className={th}>Status</th><th className={th}></th></tr></thead>
      <tbody>{orders.map(o => <tr key={o.id}><td className={td}><b>{o.order_no}</b><div className={muted}>{new Date(o.created_at).toLocaleString()}</div></td>
        <td className={td}>{o.customer_name}</td><td className={td}>{o.items.map(i => `${i.product_name} ×${i.quantity}`).join(', ')}{o.rejection_reason && <div className={muted}>Reason: {o.rejection_reason}</div>}</td>
        <td className={tdR}>{fmt(o.total)}</td><td className={td}><span className={`${badge} ${statusCls[o.status] || 'bg-slate-100 text-slate-700'}`}>{o.status.replace('_', ' ')}</span></td>
        <td className={td}>{['pending_approval', 'confirmed'].includes(o.status) && <button className={`${btnGhost} ${btnSm}`} onClick={() => cancel(o.id)}>Cancel</button>}</td></tr>)}</tbody></table>
      {!orders.length && <p className={muted}>No orders yet.</p>}</div>
    <form className={card} onSubmit={submit}><h3 className="mb-4 font-bold">Create sales order</h3>
      <div className="mb-3.5"><label className={label}>Customer</label><select className={input} required value={customerId} onChange={e => setCustomerId(e.target.value)}>
        <option value="">Select customer…</option>{customers.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
      {lines.map((l, i) => <div className="flex flex-col gap-3 md:flex-row" key={i}>
        <div className="mb-3.5 flex-1"><label className={label}>Product</label><select className={input} required value={l.product_id} onChange={e => setLines(lines.map((x, j) => j === i ? { ...x, product_id: e.target.value } : x))}>
          <option value="">Select product…</option>{products.map(p => <option key={p.id} value={p.id}>{p.name} — {fmt(p.price)} (stock {p.stock})</option>)}</select></div>
        <div className="mb-3.5 md:w-32"><label className={label}>Qty</label><input type="number" min="1" className={input} required value={l.quantity} onChange={e => setLines(lines.map((x, j) => j === i ? { ...x, quantity: e.target.value } : x))} /></div>
        <div className="mb-3.5 flex-1"><label className={label}>Line total</label><input disabled className={input} value={fmt(priceOf(l.product_id) * Number(l.quantity || 0))} /></div></div>)}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button type="button" className={`${btnGhost} ${btnSm}`} onClick={() => setLines([...lines, { product_id: '', quantity: 1 }])}>+ Add line</button>
        <b>Order total: {fmt(total)}{total > threshold && <span className={`${badge} ml-2 bg-amber-100 text-amber-800`}>Needs manager approval</span>}</b></div>
      <button className={`${btn} mt-4`}>Create order</button></form>
  </>
}
