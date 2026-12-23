import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  Activity,
  BellRing,
  Camera,
  CarFront,
  CheckCircle2,
  ScanLine,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import CameraMap from '../components/CameraMap'
import EvidenceImage from '../components/EvidenceImage'
import { Alert, Badge, EmptyState, PageHeader, Spinner, StatCard } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import {
  ALERT_LABEL,
  ALERT_STYLE,
  actionLabel,
  confidenceTone,
  formatDate,
  formatTimeAgo,
  percent,
} from '../lib/format'

const CHART_TOOLTIP = {
  contentStyle: {
    background: '#0f1728',
    border: '1px solid rgba(255,255,255,0.08)',
    borderRadius: 12,
    fontSize: 12,
    color: '#e2e8f0',
  },
  labelStyle: { color: '#94a3b8', fontSize: 11 },
}

export default function Dashboard() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const isStaff = user?.role === 'admin' || user?.role === 'officer'
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    const requests = [api('/api/dashboard/summary'), api('/api/dashboard/series?days=14')]
    if (isStaff) {
      requests.push(
        api('/api/dashboard/recent-alerts?limit=5'),
        api('/api/dashboard/recent-activity?limit=8'),
        api('/api/dashboard/map'),
      )
    }
    Promise.all(requests)
      .then(([summary, series, alerts, activity, cameras]) => {
        if (cancelled) return
        setData({
          summary,
          series,
          alerts: alerts || [],
          activity: activity || [],
          cameras: cameras || [],
        })
      })
      .catch((err) => {
        if (!cancelled) setError(err.message)
      })
    return () => {
      cancelled = true
    }
  }, [isStaff])

  if (error) {
    return (
      <>
        <PageHeader title="Command Center" description="Ringkasan operasional VehicleGuard AI." />
        <Alert tone="error">{error}</Alert>
      </>
    )
  }

  if (!data) return <Spinner label="Menyiapkan command center…" />

  const { summary, series, alerts, activity, cameras } = data
  const chartData = series.series.map((point) => ({
    ...point,
    label: new Intl.DateTimeFormat('id-ID', { day: '2-digit', month: 'short' }).format(
      new Date(`${point.date}T00:00:00`),
    ),
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="VehicleGuard AI"
        title="Command Center"
        description="Pantau laporan kehilangan, indikasi kecocokan, dan aktivitas verifikasi petugas dalam satu tampilan."
        actions={
          isStaff ? (
            <>
              <Link to="/detection" className="btn-primary">
                <ScanLine size={16} /> Jalankan Deteksi
              </Link>
              <Link to="/alerts" className="btn-ghost">
                <BellRing size={16} /> Tinjau Alert
              </Link>
            </>
          ) : (
            <span className="rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
              Mode analis · akses baca
            </span>
          )
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          icon={CarFront}
          label="Total Laporan Hilang"
          value={summary.total_reports}
          hint={`${summary.verified_reports} laporan terverifikasi`}
        />
        <StatCard
          icon={BellRing}
          label="Menunggu Pemeriksaan"
          value={summary.pending_review}
          hint={`${summary.under_review} sedang diperiksa`}
          tone="amber"
        />
        <StatCard
          icon={Activity}
          label="Deteksi 24 Jam"
          value={summary.detections_24h}
          hint={`${summary.active_cameras} kamera berizin aktif`}
          tone="sky"
        />
        <StatCard
          icon={CheckCircle2}
          label="Kasus Terselesaikan"
          value={summary.resolved}
          hint={`${summary.confirmed} terverifikasi · ${summary.escalated} eskalasi`}
          tone="emerald"
        />
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.55fr_1fr]">
        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="text-sm font-semibold text-white">Aktivitas 14 Hari</h2>
              <p className="text-xs text-slate-500">Laporan, deteksi, dan alert per hari</p>
            </div>
            <div className="flex items-center gap-3 text-[10px] font-semibold uppercase tracking-wide">
              <span className="flex items-center gap-1.5 text-signal">
                <span className="h-1.5 w-1.5 rounded-full bg-signal" /> Deteksi
              </span>
              <span className="flex items-center gap-1.5 text-amber-300">
                <span className="h-1.5 w-1.5 rounded-full bg-amber-300" /> Alert
              </span>
              <span className="hidden items-center gap-1.5 text-emerald-300 sm:flex">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-300" /> Laporan
              </span>
            </div>
          </div>
          <div className="h-[300px] px-3 py-4">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData} margin={{ top: 8, right: 16, left: -18, bottom: 0 }}>
                <defs>
                  <linearGradient id="detections" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#22d3ee" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="#22d3ee" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="alerts" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#fbbf24" stopOpacity={0.28} />
                    <stop offset="100%" stopColor="#fbbf24" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="reports" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#34d399" stopOpacity={0.22} />
                    <stop offset="100%" stopColor="#34d399" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="rgba(255,255,255,0.05)" vertical={false} />
                <XAxis
                  dataKey="label"
                  tick={{ fill: '#64748b', fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                  interval="preserveStartEnd"
                />
                <YAxis
                  tick={{ fill: '#64748b', fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                  allowDecimals={false}
                  width={32}
                />
                <Tooltip {...CHART_TOOLTIP} />
                <Area
                  type="monotone"
                  dataKey="detections"
                  name="Deteksi"
                  stroke="#22d3ee"
                  strokeWidth={2}
                  fill="url(#detections)"
                />
                <Area
                  type="monotone"
                  dataKey="alerts"
                  name="Alert"
                  stroke="#fbbf24"
                  strokeWidth={2}
                  fill="url(#alerts)"
                />
                <Area
                  type="monotone"
                  dataKey="reports"
                  name="Laporan"
                  stroke="#34d399"
                  strokeWidth={2}
                  fill="url(#reports)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="text-sm font-semibold text-white">Kamera Berizin</h2>
              <p className="text-xs text-slate-500">Hanya terlihat oleh petugas</p>
            </div>
            <Camera size={16} className="text-slate-500" />
          </div>
          <div className="p-4">
            {isStaff ? (
              <CameraMap cameras={cameras} height={286} />
            ) : (
              <div
                className="flex flex-col items-center justify-center rounded-xl border border-dashed border-white/10 bg-white/[0.015] px-6 text-center"
                style={{ height: 286 }}
              >
                <ShieldCheck size={24} className="mb-3 text-slate-600" />
                <p className="text-xs font-semibold text-slate-400">Lokasi kamera dibatasi</p>
                <p className="mt-1 max-w-xs text-[11px] leading-relaxed text-slate-600">
                  Koordinat dan label lokasi hanya tersedia untuk petugas berwenang sesuai kebijakan
                  pelindungan data.
                </p>
              </div>
            )}
          </div>
          <div className="flex items-center justify-between border-t border-white/[0.06] px-5 py-3 text-xs text-slate-500">
            <span className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-signal" /> Aktif & disetujui
            </span>
            <span className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-amber-400" /> Menunggu / nonaktif
            </span>
          </div>
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.55fr_1fr]">
        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="text-sm font-semibold text-white">Indikasi Kecocokan Terbaru</h2>
              <p className="text-xs text-slate-500">Setiap alert wajib diverifikasi manusia</p>
            </div>
            <Link to="/alerts" className="text-xs font-semibold text-signal hover:text-signal-soft">
              Lihat semua
            </Link>
          </div>

          {!isStaff ? (
            <EmptyState
              icon={ShieldCheck}
              title="Akses terbatas"
              description="Daftar indikasi kecocokan dan bukti hanya tersedia untuk petugas berwenang."
            />
          ) : alerts.length === 0 ? (
            <EmptyState
              icon={BellRing}
              title="Belum ada indikasi kecocokan"
              description="Jalankan deteksi dari Detection Lab untuk menguji pipeline."
            />
          ) : (
            <div className="divide-y divide-white/[0.05]">
              {alerts.map((alert) => (
                <button
                  key={alert.id}
                  type="button"
                  onClick={() => navigate(`/alerts?alert=${alert.id}`)}
                  className="flex w-full items-center gap-4 px-5 py-3.5 text-left transition hover:bg-white/[0.025]"
                >
                  <EvidenceImage
                    path={alert.event?.evidence_url}
                    className="h-12 w-16 shrink-0 rounded-lg object-cover"
                    alt="Bukti"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-200">
                        {alert.vehicle?.report_id}
                      </span>
                      <Badge className={ALERT_STYLE[alert.alert_status]}>
                        {ALERT_LABEL[alert.alert_status]}
                      </Badge>
                    </div>
                    <p className="mt-1 truncate text-xs text-slate-500">
                      {alert.event?.camera?.camera_name || 'Tanpa kamera'} ·{' '}
                      {formatTimeAgo(alert.created_at)}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className={`font-mono text-sm font-semibold ${confidenceTone(alert.match_confidence)}`}>
                      {percent(alert.match_confidence)}
                    </p>
                    <p className="text-[10px] uppercase tracking-wide text-slate-600">confidence</p>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="text-sm font-semibold text-white">Aktivitas Verifikasi</h2>
              <p className="text-xs text-slate-500">Jejak audit terbaru</p>
            </div>
            <TrendingUp size={16} className="text-slate-500" />
          </div>
          {!isStaff ? (
            <EmptyState
              icon={ShieldCheck}
              title="Log aktivitas terbatas"
              description="Jejak audit operasional hanya dapat dilihat oleh petugas dan administrator."
            />
          ) : activity.length === 0 ? (
            <EmptyState icon={ShieldCheck} title="Belum ada aktivitas" />
          ) : (
            <ol className="space-y-0 px-5 py-3">
              {activity.map((entry, index) => (
                <li key={entry.id} className="relative flex gap-3 py-2.5">
                  {index < activity.length - 1 && (
                    <span className="absolute left-[5px] top-7 h-full w-px bg-white/[0.07]" />
                  )}
                  <span className="relative mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full border-2 border-ink-900 bg-signal/80" />
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-medium text-slate-300">{actionLabel(entry.action)}</p>
                    <p className="truncate text-[11px] text-slate-500">
                      {entry.actor?.name || 'Sistem'} · {formatDate(entry.created_at)}
                    </p>
                  </div>
                  <span className="text-[10px] text-slate-600">{formatTimeAgo(entry.created_at)}</span>
                </li>
              ))}
            </ol>
          )}
        </div>
      </div>

      <div className="panel flex flex-col gap-3 border-signal/15 bg-signal/[0.03] p-4 text-xs text-slate-400 md:flex-row md:items-center md:justify-between">
        <p className="flex items-start gap-2 leading-relaxed">
          <ShieldCheck size={16} className="mt-0.5 shrink-0 text-signal" />
          Mesin pencocokan tidak pernah mengonfirmasi kendaraan hilang secara otomatis. Confidence
          hanya indikator awal; keputusan akhir ada pada petugas berwenang.
        </p>
        <span className="shrink-0 rounded-full border border-white/10 px-3 py-1 font-mono text-[10px] text-slate-500">
          engine: {summary.engine?.ocr_engine} · {summary.engine?.plate_localisation}
        </span>
      </div>
    </div>
  )
}
