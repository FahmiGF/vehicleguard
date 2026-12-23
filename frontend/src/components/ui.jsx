import { X } from 'lucide-react'

export function Badge({ children, className = '' }) {
  return <span className={`chip ${className}`}>{children}</span>
}

export function Spinner({ label = 'Memuat data…' }) {
  return (
    <div className="flex items-center justify-center gap-3 py-14 text-sm text-slate-500">
      <div className="h-5 w-5 animate-spin rounded-full border-2 border-white/10 border-t-signal" />
      {label}
    </div>
  )
}

export function PageHeader({ eyebrow, title, description, actions }) {
  return (
    <div className="mb-6 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
      <div>
        {eyebrow && (
          <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.2em] text-signal/80">
            {eyebrow}
          </p>
        )}
        <h1 className="text-2xl font-bold tracking-tight text-white md:text-3xl">{title}</h1>
        {description && <p className="mt-1.5 max-w-2xl text-sm text-slate-400">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function StatCard({ icon: Icon, label, value, hint, tone = 'signal' }) {
  const tones = {
    signal: 'text-signal bg-signal/10 border-signal/20',
    amber: 'text-amber-300 bg-amber-400/10 border-amber-400/20',
    emerald: 'text-emerald-300 bg-emerald-400/10 border-emerald-400/20',
    rose: 'text-rose-300 bg-rose-400/10 border-rose-400/20',
    sky: 'text-sky-300 bg-sky-400/10 border-sky-400/20',
  }
  return (
    <div className="panel animate-rise p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">{label}</p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-white">{value}</p>
          {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
        </div>
        {Icon && (
          <span className={`rounded-xl border p-2.5 ${tones[tone] || tones.signal}`}>
            <Icon size={18} strokeWidth={1.8} />
          </span>
        )}
      </div>
    </div>
  )
}

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-14 text-center">
      {Icon && (
        <span className="mb-3 rounded-2xl border border-white/10 bg-white/[0.03] p-3 text-slate-500">
          <Icon size={22} />
        </span>
      )}
      <p className="text-sm font-semibold text-slate-300">{title}</p>
      {description && <p className="mt-1 max-w-sm text-xs text-slate-500">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function Modal({ open, title, description, onClose, children, wide = false }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-ink-950/80 p-4 backdrop-blur-sm md:items-center">
      <div
        className={`panel my-auto w-full animate-rise ${wide ? 'max-w-4xl' : 'max-w-xl'}`}
        role="dialog"
        aria-modal="true"
      >
        <div className="panel-header">
          <div>
            <h2 className="text-base font-semibold text-white">{title}</h2>
            {description && <p className="mt-0.5 text-xs text-slate-500">{description}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 transition hover:bg-white/10 hover:text-white"
            aria-label="Tutup"
          >
            <X size={18} />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  )
}

export function Pagination({ page, pages, onPage, total }) {
  if (!pages || pages <= 1) return null
  return (
    <div className="flex items-center justify-between gap-3 border-t border-white/[0.06] px-5 py-3 text-xs text-slate-500">
      <span>
        Halaman {page} dari {pages}
        {typeof total === 'number' ? ` · ${total} data` : ''}
      </span>
      <div className="flex gap-2">
        <button
          type="button"
          className="btn-ghost !px-3 !py-1.5 text-xs"
          disabled={page <= 1}
          onClick={() => onPage(page - 1)}
        >
          Sebelumnya
        </button>
        <button
          type="button"
          className="btn-ghost !px-3 !py-1.5 text-xs"
          disabled={page >= pages}
          onClick={() => onPage(page + 1)}
        >
          Berikutnya
        </button>
      </div>
    </div>
  )
}

export function Alert({ tone = 'error', children }) {
  if (!children) return null
  const tones = {
    error: 'border-rose-500/30 bg-rose-500/10 text-rose-200',
    success: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200',
    info: 'border-sky-500/30 bg-sky-500/10 text-sky-200',
    warning: 'border-amber-500/30 bg-amber-500/10 text-amber-200',
  }
  return <div className={`rounded-xl border px-4 py-3 text-sm ${tones[tone] || tones.info}`}>{children}</div>
}
