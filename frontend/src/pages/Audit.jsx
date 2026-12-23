import { useCallback, useEffect, useState } from 'react'
import { Download, ScrollText, Search, ShieldCheck } from 'lucide-react'
import { Alert, Badge, EmptyState, PageHeader, Pagination, Spinner } from '../components/ui'
import { api, downloadFile } from '../lib/api'
import { ROLE_LABEL, actionLabel, formatDateTime } from '../lib/format'

const ACTIONS = [
  { value: '', label: 'Semua aksi' },
  { value: 'auth.', label: 'Autentikasi' },
  { value: 'vehicle.', label: 'Kendaraan' },
  { value: 'camera.', label: 'Kamera' },
  { value: 'detection.', label: 'Deteksi' },
  { value: 'alert.', label: 'Alert' },
  { value: 'evidence.', label: 'Akses bukti' },
  { value: 'audit.', label: 'Audit' },
]

const ACTION_TONE = {
  auth: 'border-sky-400/25 bg-sky-400/10 text-sky-300',
  vehicle: 'border-emerald-400/25 bg-emerald-400/10 text-emerald-300',
  camera: 'border-violet-400/25 bg-violet-400/10 text-violet-300',
  detection: 'border-signal/25 bg-signal/10 text-signal',
  alert: 'border-amber-400/25 bg-amber-400/10 text-amber-300',
  evidence: 'border-rose-400/25 bg-rose-400/10 text-rose-300',
  audit: 'border-slate-400/20 bg-slate-400/10 text-slate-300',
}

export default function Audit() {
  const [items, setItems] = useState([])
  const [meta, setMeta] = useState({ total: 0, pages: 1, page: 1 })
  const [query, setQuery] = useState('')
  const [action, setAction] = useState('')
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [exporting, setExporting] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams({ page: String(page), size: '25' })
      if (query.trim()) params.set('q', query.trim())
      if (action) params.set('action', action)
      const data = await api(`/api/audit?${params}`)
      setItems(data.items)
      setMeta({ total: data.total, pages: data.pages, page: data.page })
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [action, page, query])

  useEffect(() => {
    load()
  }, [load])

  const exportCsv = async () => {
    setExporting(true)
    setError('')
    try {
      const suffix = action ? `?action=${encodeURIComponent(action)}` : ''
      await downloadFile(`/api/audit/export.csv${suffix}`, 'vehicleguard-audit.csv')
    } catch (err) {
      setError(err.message)
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Accountability"
        title="Audit Log"
        description="Catatan siapa melihat, mengubah, memverifikasi, atau mengekspor informasi. Hanya administrator."
        actions={
          <button type="button" className="btn-ghost" onClick={exportCsv} disabled={exporting}>
            <Download size={15} /> {exporting ? 'Mengekspor…' : 'Export CSV'}
          </button>
        }
      />

      {error && <Alert tone="error">{error}</Alert>}

      <div className="panel flex flex-col gap-3 p-4 md:flex-row md:items-center">
        <form
          className="relative flex-1"
          onSubmit={(event) => {
            event.preventDefault()
            setPage(1)
            load()
          }}
        >
          <Search size={16} className="absolute left-3.5 top-3 text-slate-500" />
          <input
            className="input pl-10"
            placeholder="Cari aksi, entitas, atau detail…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </form>
        <select
          className="input md:w-52"
          value={action}
          onChange={(event) => {
            setAction(event.target.value)
            setPage(1)
          }}
        >
          {ACTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      <div className="panel">
        {loading ? (
          <Spinner />
        ) : items.length === 0 ? (
          <EmptyState icon={ScrollText} title="Tidak ada catatan audit" description="Coba ubah filter pencarian." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[940px] text-sm">
              <thead>
                <tr className="bg-white/[0.015]">
                  <th className="table-head px-5 py-3">Waktu</th>
                  <th className="table-head px-4 py-3">Aktor</th>
                  <th className="table-head px-4 py-3">Aksi</th>
                  <th className="table-head px-4 py-3">Entitas</th>
                  <th className="table-head px-4 py-3">Detail</th>
                  <th className="table-head px-5 py-3">IP</th>
                </tr>
              </thead>
              <tbody>
                {items.map((entry) => {
                  const prefix = entry.action.split('.')[0]
                  return (
                    <tr key={entry.id} className="table-row">
                      <td className="px-5 py-3 text-xs text-slate-400">{formatDateTime(entry.created_at)}</td>
                      <td className="px-4 py-3">
                        {entry.actor ? (
                          <div>
                            <p className="text-xs font-medium text-slate-200">{entry.actor.name}</p>
                            <p className="text-[10px] uppercase tracking-wide text-slate-500">
                              {ROLE_LABEL[entry.actor.role] || entry.actor.role}
                            </p>
                          </div>
                        ) : (
                          <span className="text-xs text-slate-600">Sistem / anonim</span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <Badge className={ACTION_TONE[prefix] || ACTION_TONE.audit}>
                          {actionLabel(entry.action)}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 font-mono text-[11px] text-slate-400">
                        {entry.entity || '—'}
                        {entry.entity_id && (
                          <span className="block text-[10px] text-slate-600">
                            {entry.entity_id.slice(0, 10)}…
                          </span>
                        )}
                      </td>
                      <td className="max-w-[320px] px-4 py-3">
                        <p className="truncate text-xs text-slate-400" title={entry.detail}>
                          {entry.detail || '—'}
                        </p>
                      </td>
                      <td className="px-5 py-3 font-mono text-[11px] text-slate-500">
                        {entry.ip_address || '—'}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
        <Pagination page={meta.page} pages={meta.pages} total={meta.total} onPage={setPage} />
      </div>

      <div className="panel flex items-start gap-3 border-emerald-400/15 bg-emerald-400/[0.03] p-4 text-[11px] leading-relaxed text-slate-400">
        <ShieldCheck size={16} className="mt-0.5 shrink-0 text-emerald-300" />
        Audit log bersifat append-only dari sisi aplikasi. Ekspor CSV juga dicatat sebagai aktivitas
        audit agar penyalahgunaan data dapat ditelusuri.
      </div>
    </div>
  )
}
