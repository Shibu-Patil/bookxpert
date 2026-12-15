import React, { useCallback, useEffect, useState } from 'react'
import { api, fmt } from '../api/client.js'
import { alertErr, alertOk, btn, btnDanger, btnSm, card, muted, td, tdR, th, thR } from '../ui.js'
import { toastOk, toastErr } from '../ui.js'

export default function Approvals() {
  const [rows, setRows] = useState([]); const [err, setErr] = useState(''); const [ok, setOk] = useState('')
  const load = useCallback(() => api('/orders?status_filter=pending_approval').then(setRows).catch(e => { setErr(e.message); toastErr(e.message) }), [])
  useEffect(() => { load() }, [load])
  const act = async (id, kind) => { setErr(''); setOk('')
    try { const reason = kind === 'reject' ? (prompt('Rejection reason (sent to the creator by email):') || '') : undefined
      const o = await api(`/orders/${id}/${kind}`, { method: 'POST', body: kind === 'reject' ? { reason } : {} })
      setOk(`${o.order_no}: ${o.status}. The creator was notified by email.`); toastOk(`${o.order_no}: ${o.status}. The creator was notified by email.`); load() } catch (e) { setErr(e.message); toastErr(e.message) } }
  return <>
    <h1 className="text-[22px] font-extrabold md:text-[26px]">Manager Approvals</h1>
    <p className="mb-6 mt-1 text-sm text-slate-500">Orders above the approval threshold. Approving re-checks stock and deducts inventory.</p>
    {err && <div className={alertErr}>{err}</div>}{ok && <div className={alertOk}>{ok}</div>}
    <div className={`${card} overflow-x-auto`}><table className="w-full min-w-[560px] border-collapse">
      <thead><tr><th className={th}>Order</th><th className={th}>Customer / Created by</th><th className={th}>Items</th><th className={thR}>Total</th><th className={th}>Decision</th></tr></thead>
      <tbody>{rows.map(o => <tr key={o.id}><td className={td}><b>{o.order_no}</b><div className={muted}>{new Date(o.created_at).toLocaleString()}</div></td>
        <td className={td}>{o.customer_name}<div className={muted}>{o.creator_name}</div></td>
        <td className={td}>{o.items.map(i => `${i.product_name} ×${i.quantity} @ ${fmt(i.unit_price)}`).join(', ')}</td>
        <td className={tdR}><b>{fmt(o.total)}</b></td>
        <td className={td}><div className="flex flex-wrap gap-2"><button className={`${btn} ${btnSm}`} onClick={() => act(o.id, 'approve')}>Approve</button>
          <button className={`${btnDanger} ${btnSm}`} onClick={() => act(o.id, 'reject')}>Reject</button></div></td></tr>)}</tbody></table>
      {!rows.length && <p className={muted}>🎉 No orders are waiting for approval.</p>}</div>
  </>
}
