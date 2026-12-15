import React, { useEffect, useState } from 'react'
import { api, fmt } from '../api/client.js'
import { alertErr, badge, card, muted, statusCls, td, tdR, th, thR } from '../ui.js'
import { toastOk, toastErr } from '../ui.js'

export default function Dashboard() {
  const [d, setD] = useState(null); const [err, setErr] = useState('')
  useEffect(() => { api('/dashboard').then(setD).catch(e => { setErr(e.message); toastErr(e.message) }) }, [])
  if (err) return <div className={alertErr}>{err}</div>
  if (!d) return <p className={muted}>Loading dashboard…</p>
  const max = Math.max(1, ...d.orders_by_status.map(s => s.count))
  const stats = [['Confirmed revenue', fmt(d.total_revenue)], ['Total orders', d.orders_count],
    ['Pending approvals', d.pending_approvals], ['Low-stock products', d.low_stock_count],
    ['Products', d.products_count], ['Stock value', fmt(d.stock_value)]]
  return <>
    <h1 className="text-[22px] font-extrabold md:text-[26px]">Dashboard</h1>
    <p className="mb-6 mt-1 text-sm text-slate-500">Sales, orders, approvals and inventory at a glance. Orders above {fmt(d.approval_threshold)} need manager approval.</p>
    <div className="mb-5 grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-6">
      {stats.map(([k, v]) => (
        <div className={card} key={k}><span className="text-[13px] text-slate-500">{k}</span><b className="mt-1.5 block text-xl md:text-2xl">{v}</b></div>))}
    </div>
    <div className="grid gap-4 lg:grid-cols-2">
      <div className={card}><h3 className="mb-4 font-bold">Orders by status</h3>
        {d.orders_by_status.map(s => <div key={s.status} className="mb-3">
          <div className="mb-1.5 flex items-center justify-between"><span className={`${badge} ${statusCls[s.status] || 'bg-slate-100 text-slate-700'}`}>{s.status}</span><b>{s.count}</b></div>
          <div className="h-2.5 overflow-hidden rounded-full bg-slate-200"><i className="block h-full rounded-full bg-brand" style={{ width: `${s.count / max * 100}%` }} /></div></div>)}
      </div>
      <div className={`${card} overflow-x-auto`}><h3 className="mb-2 font-bold">Recent orders</h3>
        <table className="w-full min-w-[440px] border-collapse">
          <thead><tr><th className={th}>Order</th><th className={th}>Customer</th><th className={thR}>Total</th><th className={th}>Status</th></tr></thead>
          <tbody>{d.recent_orders.map((o, i) => <tr key={i}><td className={td}>{o.order_no}</td><td className={td}>{o.customer}</td><td className={tdR}>{fmt(o.total)}</td><td className={td}><span className={`${badge} ${statusCls[o.status] || ''}`}>{o.status}</span></td></tr>)}</tbody>
        </table>
      </div>
    </div>
  </>
}
