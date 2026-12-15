// Shared Tailwind class strings for repeated controls (single source, still pure utilities).
export const card = 'bg-white border border-slate-200 rounded-2xl p-5 shadow-sm'
export const btn = 'inline-flex items-center justify-center gap-2 rounded-xl bg-brand px-4 py-2.5 font-semibold text-white transition hover:bg-brand-dark disabled:opacity-60'
export const btnGhost = 'inline-flex items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 font-semibold text-ink transition hover:bg-slate-50'
export const btnDanger = 'inline-flex items-center justify-center gap-2 rounded-xl bg-red-600 px-4 py-2.5 font-semibold text-white transition hover:bg-red-700'
export const btnSm = 'px-3 py-1.5 text-[13px]'
export const input = 'w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-base md:text-sm focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30'
export const label = 'mb-1.5 block text-[13px] font-semibold text-slate-700'
export const th = 'px-2 py-2.5 text-left text-xs font-semibold uppercase tracking-wide text-slate-500 border-b border-slate-200'
export const thR = th + ' text-right'
export const td = 'px-2 py-3 align-top border-b border-slate-100 text-sm'
export const tdR = td + ' text-right'
export const badge = 'inline-block rounded-full px-2.5 py-1 text-xs font-semibold'
export const alertErr = 'mb-4 rounded-xl bg-red-100 px-4 py-3 text-sm text-red-800'
export const alertOk = 'mb-4 rounded-xl bg-green-100 px-4 py-3 text-sm text-green-800'
export const muted = 'text-slate-500'

// Full literal class strings — Tailwind's JIT scanner picks these up from source.
export const statusCls = {
  confirmed: 'bg-green-100 text-green-800',
  approved: 'bg-green-100 text-green-800',
  pending_approval: 'bg-amber-100 text-amber-800',
  rejected: 'bg-red-100 text-red-800',
  cancelled: 'bg-red-100 text-red-800',
  SENT: 'bg-green-100 text-green-800',
  FAILED: 'bg-red-100 text-red-800',
  PENDING: 'bg-amber-100 text-amber-800',
}
export const stockCls = (low) => (low ? 'bg-red-100 text-red-800' : 'bg-green-100 text-green-800')

// Toast popups: App renders <Toasts/> which listens for these events (works from any page/handler).
export const toastOk = (msg) => window.dispatchEvent(new CustomEvent('sims-toast', { detail: { type: 'ok', msg } }))
export const toastErr = (msg) => window.dispatchEvent(new CustomEvent('sims-toast', { detail: { type: 'err', msg: typeof msg === 'string' ? msg : (msg?.message || 'Something went wrong') } }))
