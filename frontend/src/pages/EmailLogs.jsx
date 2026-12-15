import React, { useEffect, useState } from 'react'
import { api } from '../api/client.js'
import { alertErr, badge, card, muted, statusCls, td, th } from '../ui.js'
import { toastOk, toastErr } from '../ui.js'

export default function EmailLogs() {
  const [rows, setRows] = useState([]); const [err, setErr] = useState('')
  useEffect(() => { api('/email-logs').then(setRows).catch(e => { setErr(e.message); toastErr(e.message) }) }, [])
  return <>
    <h1 className="text-[22px] font-extrabold md:text-[26px]">Email Logs</h1>
    <p className="mb-6 mt-1 text-sm text-slate-500">Delivery metadata only (never email bodies). Provider is configured on the backend — preview locally, Gmail Apps Script webhook / SMTP when hosted. Pending mail is queued in the DB outbox.</p>
    {err && <div className={alertErr}>{err}</div>}
    <div className={`${card} overflow-x-auto`}><table className="w-full min-w-[620px] border-collapse">
      <thead><tr><th className={th}>When</th><th className={th}>To</th><th className={th}>Template</th><th className={th}>Subject</th><th className={th}>Provider</th><th className={th}>Status</th></tr></thead>
      <tbody>{rows.map(r => <tr key={r.id}><td className={td}>{new Date(r.created_at).toLocaleString()}</td><td className={td}>{r.to}</td><td className={td}>{r.template}</td>
        <td className={td}>{r.subject}{r.error && <div className={muted}>{r.error}</div>}</td><td className={td}>{r.provider}</td>
        <td className={td}><span className={`${badge} ${statusCls[r.status] || 'bg-slate-100 text-slate-700'}`}>{r.status}{r.attempts > 0 && r.status === 'PENDING' ? ` (try ${r.attempts})` : ''}</span></td></tr>)}</tbody></table>
      {!rows.length && <p className={muted}>No emails sent yet.</p>}</div>
  </>
}
