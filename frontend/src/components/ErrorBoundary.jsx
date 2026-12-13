import React from 'react'

// Catches render errors anywhere in the tree and shows a recoverable fallback
// instead of a blank white page (full detail goes to the console).
export default class ErrorBoundary extends React.Component {
  constructor(props) { super(props); this.state = { error: null } }
  static getDerivedStateFromError(error) { return { error } }
  componentDidCatch(error) { console.error('[ui] render error:', error) }
  render() {
    if (!this.state.error) return this.props.children
    return (
      <div className="mx-auto max-w-lg p-10 text-center">
        <h1 className="mb-2 text-xl font-extrabold">Something went wrong</h1>
        <p className="mb-5 text-sm text-slate-500">The page hit an unexpected error. Reloading usually fixes it.</p>
        <button className="rounded-xl bg-brand px-4 py-2.5 font-semibold text-white hover:bg-brand-dark" onClick={() => location.reload()}>Reload page</button>
      </div>
    )
  }
}
