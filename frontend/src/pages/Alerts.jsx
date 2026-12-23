import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  BellRing,
  CheckCircle2,
  Clock3,
  FileWarning,
  History,
  ShieldAlert,
  ShieldCheck,
  Siren,
  XCircle,
} from 'lucide-react'
import EvidenceImage from '../components/EvidenceImage'
import { Alert, Badge, EmptyState, Modal, PageHeader, Pagination, Spinner } from '../components/ui'
import { api } from '../lib/api'
import {
  ALERT_LABEL,
  ALERT_STYLE,
  STATUS_STYLE,
  VEHICLE_LABEL,
  actionLabel,
  confidenceTone,
  formatDateTime,
  formatTimeAgo,
  percent,
} from '../lib/format'
import { useAuth } from '../context/AuthContext'

const FILTERS = [
  { value: '', label: 'Semua' },
  { value: 'POTENTIAL_MATCH', label: 'Indikasi' },
  { value: 'UNDER_REVIEW', label: 'Diperiksa' },
  { value: 'ESCALATED', label: 'Eskalasi' },
  { value: 'CONFIRMED', label: 'Terverifikasi' },
  { value: 'REJECTED', label: 'Ditolak' },
]

const ACTIONS = {
  POTENTIAL_MATCH: [
    { action: 'start_review', label: 'Mulai Pemeriksaan', icon: Clock3, className: 'btn-primary' },
    { action: 'escalate', label: 'Eskalasi', icon: Siren, className: 'btn-ghost' },
    { action: 'reject', label: 'Tolak', icon: XCircle, className: 'btn-danger' },
  ],
  UNDER_REVIEW: [
    { action: 'verify', label: 'Verifikasi Kecocokan', icon: ShieldCheck, className: 'btn-primary' },
    { action: 'escalate', label: 'Eskalasi', icon: Siren, className: 'btn-ghost' },
    { action: 'reject', label: 'Tolak', icon: XCircle, className: 'btn-danger' },
  ],
  ESCALATED: [
    { action: 'start_review', label: 'Ambil Alih Pemeriksaan', icon: Clock3, className: 'btn-primary' },
    { action: 'reject', label: 'Tolak', icon: XCircle, className: 'btn-danger' },
  ],
}

export default function Alerts() {
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const [items, setItems] = useState([])
  const [meta, setMeta] = useState({ total: 0, pages: 1, page: 1 })
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [detail, setDetail] = useState(null)
  const [history, setHistory] = useState([])
  const [detailLoading, setDetailLoading] = useState(false)
  const [notes, setNotes] = useState('')
  const [acting, setActing] = useState(false)
  const [actionError, setActionError] = useState('')

  const selectedId = searchParams.get('alert')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams({ page: String(page), size: '10' })
      if (status) params.set('status', status)
      const data = await api(`/api/alerts?${params}`)
      setItems(data.items)
      setMeta({ total: data.total, pages: data.pages, page: data.page })
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [page, status])

  useEffect(() => {
    load()
  }, [load])

  const openDetail = useCallback(async (id) => {
    setDetailLoading(true)
    setActionError('')
    try {
      const [alertData, historyData] = await Promise.all([
        api(`/api/alerts/${id}`),
        api(`/api/alerts/${id}/history`).catch(() => []),
      ])
      setDetail(alertData)
      setHistory(historyData)
      setNotes('')
    } catch (err) {
      setActionError(err.message)
    } finally {
      setDetailLoading(false)
    }
  }, [])

  useEffect(() => {
    if (selectedId) openDetail(selectedId)
    else {
      setDetail(null)
      setHistory([])
    }
  }, [selectedId, openDetail])

  const close = () => {
    setSearchParams({})
  }

  const act = async (action) => {
    if (!detail) return
    setActing(true)
    setActionError('')
    try {
      const updated = await api(`/api/alerts/${detail.id}/review`, {
        method: 'POST',
        body: { action, notes },
      })
      setDetail(updated)
      setNotes('')
      const historyData = await api(`/api/alerts/${detail.id}/history`).catch(() => [])
      setHistory(historyData)
      setItems((current) => current.map((item) => (item.id === updated.id ? updated : item)))
    } catch (err) {
      setActionError(err.message)
    } finally {
      setActing(false)
    }
  }

  const actions = detail ? ACTIONS[detail.alert_status] || [] : []

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Alert Management"
        title="Alert & Verifikasi"
        description="Setiap indikasi kecocokan diperiksa manusia. Verifikasi hanya dapat dilakukan setelah pemeriksaan dimulai."
        actions={
          <div className="flex items-center gap-2 rounded-full border border-amber-400/20 bg-amber-400/[0.06] px-3 py-1.5 text-[11px] text-amber-200">
            <ShieldAlert size={13} /> human-in-the-loop wajib
          </div>
        }
      />

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((filter) => (
          <button
            key={filter.value}
            type="button"
            onClick={() => {
              setStatus(filter.value)
              setPage(1)
            }}
            className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
              status === filter.value
                ? 'border-signal/40 bg-signal/10 text-signal'
                : 'border-white/10 bg-white/[0.02] text-slate-400 hover:border-white/20 hover:text-slate-200'
            }`}
          >
            {filter.label}
          </button>
        ))}
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      <div className="panel">
        {loading ? (
          <Spinner />
        ) : items.length === 0 ? (
          <EmptyState
            icon={BellRing}
            title="Tidak ada alert"
            description="Jalankan deteksi yang cocok dengan laporan aktif untuk menghasilkan indikasi."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[860px] text-sm">
              <thead>
                <tr className="bg-white/[0.015]">
                  <th className="table-head px-5 py-3">Alert</th>
                  <th className="table-head px-4 py-3">Laporan</th>
                  <th className="table-head px-4 py-3">Waktu Deteksi</th>
                  <th className="table-head px-4 py-3">Kamera</th>
                  <th className="table-head px-4 py-3">Kendaraan</th>
                  <th className="table-head px-4 py-3">Confidence</th>
                  <th className="table-head px-4 py-3">Status</th>
                  <th className="table-head px-5 py-3 text-right">Aksi</th>
                </tr>
              </thead>
              <tbody>
                {items.map((alert) => (
                  <tr key={alert.id} className="table-row">
                    <td className="px-5 py-3">
                      <div className="flex items-center gap-3">
                        <EvidenceImage
                          path={alert.event?.evidence_url}
                          className="h-10 w-14 rounded-md object-cover"
                          alt="Bukti"
                        />
                        <span className="font-mono text-[11px] text-slate-400">
                          ALT-{alert.id.slice(0, 6).toUpperCase()}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-mono text-xs text-slate-200">{alert.vehicle?.report_id}</p>
                      <p className="text-[11px] text-slate-500">{alert.vehicle?.plate_number}</p>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-400">
                      {formatDateTime(alert.event?.event_timestamp)}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-400">
                      {alert.event?.camera?.camera_name || '—'}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300">
                      {VEHICLE_LABEL[alert.event?.vehicle_type] || alert.event?.vehicle_type}
                    </td>
                    <td className={`px-4 py-3 font-mono text-sm font-semibold ${confidenceTone(alert.match_confidence)}`}>
                      {percent(alert.match_confidence)}
                    </td>
                    <td className="px-4 py-3">
                      <Badge className={ALERT_STYLE[alert.alert_status]}>
                        {ALERT_LABEL[alert.alert_status]}
                      </Badge>
                    </td>
                    <td className="px-5 py-3 text-right">
                      <button
                        type="button"
                        className="btn-ghost !px-3 !py-1.5 text-xs"
                        onClick={() => setSearchParams({ alert: alert.id })}
                      >
                        Review
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pagination page={meta.page} pages={meta.pages} total={meta.total} onPage={setPage} />
      </div>

      <Modal
        open={Boolean(selectedId)}
        onClose={close}
        title="Detail Alert & Verifikasi"
        description="Bandingkan bukti deteksi dengan data laporan sebelum mengambil keputusan."
        wide
      >
        {detailLoading ? (
          <Spinner />
        ) : detail ? (
          <div className="space-y-5">
            {actionError && <Alert tone="error">{actionError}</Alert>}

            <div className="flex flex-wrap items-center gap-2">
              <Badge className={ALERT_STYLE[detail.alert_status]}>{ALERT_LABEL[detail.alert_status]}</Badge>
              <span className="font-mono text-[11px] text-slate-500">
                ALT-{detail.id.slice(0, 8).toUpperCase()}
              </span>
              <span className="text-slate-700">·</span>
              <span className="text-[11px] text-slate-500">{formatDateTime(detail.created_at)}</span>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <div>
                <p className="label">Bukti frame deteksi</p>
                <EvidenceImage
                  path={detail.event?.evidence_url}
                  className="max-h-[280px] w-full rounded-xl border border-white/[0.07] bg-ink-950 object-contain"
                  alt="Bukti deteksi"
                />
                {detail.event?.plate_crop_url && (
                  <div className="mt-2">
                    <p className="label">Crop plat</p>
                    <EvidenceImage
                      path={detail.event.plate_crop_url}
                      className="h-20 w-full rounded-lg border border-white/[0.07] bg-ink-950 object-contain"
                      alt="Crop plat"
                    />
                  </div>
                )}
              </div>

              <div>
                <p className="label">Foto kendaraan dari laporan</p>
                {detail.vehicle?.has_image ? (
                  <EvidenceImage
                    path={detail.vehicle.image_url}
                    className="max-h-[280px] w-full rounded-xl border border-white/[0.07] bg-ink-950 object-contain"
                    alt="Foto kendaraan laporan"
                  />
                ) : (
                  <div className="flex h-[180px] items-center justify-center rounded-xl border border-dashed border-white/10 text-xs text-slate-600">
                    Laporan tidak memiliki foto
                  </div>
                )}
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {[
                ['Report ID', detail.vehicle?.report_id],
                ['Nomor polisi laporan', detail.vehicle?.plate_number],
                ['Waktu deteksi', formatDateTime(detail.event?.event_timestamp)],
                ['Kamera', detail.event?.camera?.camera_name || '—'],
                ['Lokasi', detail.event?.camera?.location_label || '—'],
                ['Jenis kendaraan', VEHICLE_LABEL[detail.event?.vehicle_type]],
                ['OCR confidence', percent(detail.event?.ocr_confidence)],
                ['Match confidence', percent(detail.match_confidence)],
              ].map(([label, value]) => (
                <div key={label} className="rounded-xl border border-white/[0.06] bg-white/[0.02] px-3 py-2.5">
                  <p className="text-[10px] uppercase tracking-wide text-slate-500">{label}</p>
                  <p className="mt-0.5 truncate text-xs font-medium text-slate-200">{value || '—'}</p>
                </div>
              ))}
            </div>

            <div className="rounded-xl border border-amber-400/20 bg-amber-400/[0.05] p-4">
              <p className="flex items-center gap-2 text-xs font-semibold text-amber-200">
                <FileWarning size={14} /> Mengapa alert ini muncul?
              </p>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{detail.match_reason}</p>
              <p className="mt-2 text-[10px] leading-relaxed text-amber-200/60">
                Skor kemiripan dan OCR bukan bukti hukum. Verifikasi harus mengikuti prosedur resmi.
              </p>
            </div>

            {detail.alert_status === 'CONFIRMED' && (
              <div className="flex items-start gap-3 rounded-xl border border-emerald-400/25 bg-emerald-400/[0.07] p-4">
                <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-emerald-300" />
                <div>
                  <p className="text-xs font-semibold text-emerald-200">Kecocokan telah diverifikasi petugas</p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    Diverifikasi {formatDateTime(detail.reviewed_at)}. Tindak lanjut mengikuti prosedur
                    kepolisian yang berwenang.
                  </p>
                </div>
              </div>
            )}

            <div>
              <p className="label">Riwayat pemeriksaan</p>
              {history.length === 0 ? (
                <p className="rounded-lg border border-white/[0.05] bg-white/[0.015] px-3 py-3 text-xs text-slate-500">
                  Belum ada riwayat tindakan.
                </p>
              ) : (
                <ul className="space-y-1.5">
                  {history.map((entry) => (
                    <li
                      key={entry.id}
                      className="flex items-center gaps-3 justify-between rounded-lg border border-white/[0.05] bg-white/[0.015] px-3 py-2 text-xs"
                    >
                      <span className="flex items-center gap-2 text-slate-300">
                        <History size={12} className="text-slate-500" />
                        {actionLabel(entry.action)}
                      </span>
                      <span className="text-[10px] text-slate-600">{formatTimeAgo(entry.created_at)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {actions.length > 0 ? (
              <div className="space-y-3 border-t border-white/[0.06] pt-4">
                <div>
                  <label className="label">Catatan pemeriksaan (opsional)</label>
                  <textarea
                    className="input min-h-[76px] resize-y"
                    value={notes}
                    onChange={(event) => setNotes(event.target.value)}
                    placeholder="Tuliskan hasil pemeriksaan, misalnya perbandingan ciri kendaraan atau alasan penolakan…"
                  />
                </div>
                <div className="flex flex-wrap justify-end gap-2">
                  {actions.map(({ action, label, icon: Icon, className }) => (
                    <button
                      key={action}
                      type="button"
                      className={className}
                      disabled={acting}
                      onClick={() => act(action)}
                    >
                      <Icon size={15} /> {label}
                    </button>
                  ))}
                </div>
                {user?.role === 'viewer' && (
                  <p className="text-right text-[10px] text-slate-600">
                    Akun analis tidak dapat mengubah status alert.
                  </p>
                )}
              </div>
            ) : (
              <p className="border-t border-white/[0.06] pt-4 text-center text-xs text-slate-500">
                Tidak ada tindakan lanjutan untuk status ini.
              </p>
            )}
          </div>
        ) : (
          <EmptyState icon={BellRing} title="Alert tidak ditemukan" />
        )}
      </Modal>
    </div>
  )
}
