import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ArrowRight,
  Camera,
  CheckCircle2,
  Cpu,
  FileImage,
  Gauge,
  Play,
  ScanLine,
  ShieldAlert,
  Upload,
  XCircle,
} from 'lucide-react'
import EvidenceImage from '../components/EvidenceImage'
import { Alert, Badge, EmptyState, PageHeader, Spinner } from '../components/ui'
import { api } from '../lib/api'
import {
  ALERT_LABEL,
  ALERT_STYLE,
  STATUS_STYLE,
  VEHICLE_LABEL,
  confidenceTone,
  formatTimeAgo,
  percent,
} from '../lib/format'

const PIPELINE_LABEL = {
  decode: 'Decode frame',
  plate_localisation: 'Plate localisation',
  ocr: 'OCR reading',
  quality_gate: 'Quality gate',
}

export default function DetectionLab() {
  const [cameras, setCameras] = useState([])
  const [engine, setEngine] = useState(null)
  const [recent, setRecent] = useState([])
  const [loadingRecent, setLoadingRecent] = useState(true)
  const [error, setError] = useState('')

  const [plate, setPlate] = useState('L 1234 ABC')
  const [vehicleType, setVehicleType] = useState('car')
  const [cameraId, setCameraId] = useState('')
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState(null)

  const [file, setFile] = useState(null)
  const [notes, setNotes] = useState('')
  const [uploading, setUploading] = useState(false)
  const fileInput = useRef(null)

  const loadRecent = useCallback(async () => {
    setLoadingRecent(true)
    try {
      const data = await api('/api/detections?limit=10')
      setRecent(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoadingRecent(false)
    }
  }, [])

  useEffect(() => {
    Promise.all([api('/api/cameras'), api('/api/detections/engine')])
      .then(([cameraList, engineInfo]) => {
        setCameras(cameraList)
        setEngine(engineInfo)
        const active = cameraList.find((camera) => camera.active_status && camera.permission_status === 'APPROVED')
        if (active) setCameraId(active.id)
      })
      .catch((err) => setError(err.message))
    loadRecent()
  }, [loadRecent])

  const runDemo = async (event) => {
    event.preventDefault()
    setRunning(true)
    setError('')
    setResult(null)
    try {
      const data = await api('/api/detections/demo', {
        method: 'POST',
        body: {
          plate_number: plate.trim() || null,
          vehicle_type: vehicleType,
          camera_id: cameraId || null,
        },
      })
      setResult(data)
      loadRecent()
    } catch (err) {
      setError(err.message)
    } finally {
      setRunning(false)
    }
  }

  const runUpload = async (event) => {
    event.preventDefault()
    if (!file) return
    setUploading(true)
    setError('')
    setResult(null)
    try {
      const body = new FormData()
      body.append('file', file)
      if (cameraId) body.append('camera_id', cameraId)
      body.append('vehicle_type', vehicleType)
      body.append('notes', notes)
      const data = await api('/api/detections/analyze', { method: 'POST', body, form: true })
      setResult(data)
      loadRecent()
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
    }
  }

  const detection = result?.detection
  const analysis = result?.analysis
  const alert = result?.alert
  const evidencePath = analysis?.annotated_url || detection?.evidence_url

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Computer Vision Pipeline"
        title="Detection Lab"
        description="Uji deteksi kendaraan dan pembacaan plat pada frame sintetis atau gambar yang diunggah dengan izin."
        actions={
          <div className="rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 font-mono text-[10px] uppercase tracking-wide text-slate-400">
            OCR: {engine?.ocr_engine || '—'} · YOLO: {engine?.yolo_configured ? 'aktif' : 'belum dikonfigurasi'}
          </div>
        }
      />

      {error && <Alert tone="error">{error}</Alert>}

      <div className="grid gap-4 sm:grid-cols-3">
        {[
          {
            icon: Cpu,
            label: 'OCR Engine',
            value: engine?.ocr_engine || '—',
            hint: 'PaddleOCR → Tesseract → template fallback',
          },
          {
            icon: ScanLine,
            label: 'Plate Localisation',
            value: engine?.plate_localisation || '—',
            hint: 'OpenCV contour + bright-region candidates',
          },
          {
            icon: Gauge,
            label: 'Vehicle Detection',
            value: engine?.vehicle_detection || '—',
            hint: 'Set VG_YOLO_MODEL untuk mengaktifkan YOLO',
          },
        ].map(({ icon: Icon, label, value, hint }) => (
          <div key={label} className="panel flex items-start gap-3 p-4">
            <span className="rounded-xl border border-signal/20 bg-signal/10 p-2 text-signal">
              <Icon size={17} />
            </span>
            <div className="min-w-0">
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">{label}</p>
              <p className="mt-1 truncate font-mono text-sm font-semibold text-white">{value}</p>
              <p className="mt-0.5 text-[10px] leading-relaxed text-slate-600">{hint}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-5 xl:grid-cols-[1fr_1.25fr]">
        <div className="space-y-5">
          <form onSubmit={runDemo} className="panel">
            <div className="panel-header">
              <div>
                <h2 className="text-sm font-semibold text-white">Frame Sintetis</h2>
                <p className="text-xs text-slate-500">Menguji pipeline tanpa data kendaraan nyata</p>
              </div>
              <Play size={16} className="text-signal" />
            </div>
            <div className="space-y-3 p-5">
              <div>
                <label className="label">Nomor polisi (opsional)</label>
                <input
                  className="input font-mono uppercase"
                  value={plate}
                  onChange={(event) => setPlate(event.target.value)}
                  placeholder="Kosongkan untuk plat acak"
                  maxLength={16}
                />
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="label">Jenis kendaraan</label>
                  <select className="input" value={vehicleType} onChange={(event) => setVehicleType(event.target.value)}>
                    <option value="car">Mobil</option>
                    <option value="motorcycle">Motor</option>
                  </select>
                </div>
                <div>
                  <label className="label">Kamera</label>
                  <select className="input" value={cameraId} onChange={(event) => setCameraId(event.target.value)}>
                    <option value="">Tanpa kamera</option>
                    {cameras.map((camera) => (
                      <option key={camera.id} value={camera.id}>
                        {camera.camera_code} · {camera.camera_name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <button type="submit" className="btn-primary w-full" disabled={running}>
                {running ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-ink-950/30 border-t-ink-950" />
                    Memproses frame…
                  </>
                ) : (
                  <>
                    <Play size={15} /> Jalankan Pipeline
                  </>
                )}
              </button>
              <p className="text-[10px] leading-relaxed text-slate-600">
                Frame dihasilkan secara lokal oleh OpenCV/Pillow. Nomor polisi pada demo bukan laporan nyata.
              </p>
            </div>
          </form>

          <form onSubmit={runUpload} className="panel">
            <div className="panel-header">
              <div>
                <h2 className="text-sm font-semibold text-white">Unggah Gambar</h2>
                <p className="text-xs text-slate-500">Gunakan gambar yang Anda miliki izinnya</p>
              </div>
              <Upload size={16} className="text-slate-400" />
            </div>
            <div className="space-y-3 p-5">
              <input
                ref={fileInput}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={(event) => setFile(event.target.files?.[0] || null)}
              />
              <button
                type="button"
                onClick={() => fileInput.current?.click()}
                className="flex w-full flex-col items-center justify-center rounded-xl border border-dashed border-white/15 bg-white/[0.02] px-4 py-8 text-center transition hover:border-signal/40 hover:bg-signal/[0.03]"
              >
                <FileImage size={24} className="mb-2 text-slate-500" />
                <span className="text-xs font-medium text-slate-300">
                  {file ? file.name : 'Pilih gambar JPEG, PNG, atau WebP'}
                </span>
                <span className="mt-1 text-[10px] text-slate-600">Maksimal 8MB</span>
              </button>

              <div>
                <label className="label">Catatan pengujian</label>
                <input
                  className="input"
                  value={notes}
                  onChange={(event) => setNotes(event.target.value)}
                  placeholder="Contoh: uji gambar mitra dengan izin"
                />
              </div>

              <button
                type="submit"
                className="btn-ghost w-full"
                disabled={!file || uploading}
              >
                {uploading ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/20 border-t-white" />
                    Menganalisis…
                  </>
                ) : (
                  <>
                    <ScanLine size={15} /> Analisis Gambar
                  </>
                )}
              </button>
            </div>
          </form>
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="text-sm font-semibold text-white">Hasil Analisis</h2>
              <p className="text-xs text-slate-500">Bukti, confidence, dan tahapan pipeline</p>
            </div>
            {detection && (
              <Badge className={STATUS_STYLE[detection.processing_status]}>
                {detection.processing_status}
              </Badge>
            )}
          </div>

          {!detection ? (
            <EmptyState
              icon={ScanLine}
              title="Belum ada hasil"
              description="Jalankan frame sintetis atau unggah gambar untuk melihat keluaran pipeline di sini."
            />
          ) : (
            <div className="space-y-5 p-5">
              <EvidenceImage
                path={evidencePath}
                className="max-h-[320px] w-full rounded-xl border border-white/[0.07] bg-ink-950 object-contain"
                alt="Annotated evidence"
              />

              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                  <p className="text-[10px] uppercase tracking-wide text-slate-500">OCR Text</p>
                  <p className="mt-1 font-mono text-lg font-bold tracking-wide text-white">
                    {detection.plate_number || '—'}
                  </p>
                </div>
                <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                  <p className="text-[10px] uppercase tracking-wide text-slate-500">OCR Confidence</p>
                  <p className={`mt-1 font-mono text-lg font-bold ${confidenceTone(detection.ocr_confidence)}`}>
                    {percent(detection.ocr_confidence)}
                  </p>
                </div>
                <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                  <p className="text-[10px] uppercase tracking-wide text-slate-500">Plate Confidence</p>
                  <p className={`mt-1 font-mono text-lg font-bold ${confidenceTone(detection.plate_confidence)}`}>
                    {percent(detection.plate_confidence)}
                  </p>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-xl border border-white/[0.06] p-3 text-xs">
                  <p className="text-[10px] uppercase tracking-wide text-slate-500">Kendaraan</p>
                  <p className="mt-1 text-slate-200">{VEHICLE_LABEL[detection.vehicle_type] || detection.vehicle_type}</p>
                </div>
                <div className="rounded-xl border border-white/[0.06] p-3 text-xs">
                  <p className="text-[10px] uppercase tracking-wide text-slate-500">Kamera</p>
                  <p className="mt-1 text-slate-200">{detection.camera?.camera_name || 'Tanpa kamera'}</p>
                </div>
              </div>

              <div>
                <p className="label">Pipeline</p>
                <ol className="space-y-2">
                  {(analysis?.pipeline || []).map((step) => (
                    <li
                      key={step.step}
                      className="flex items-center gap-3 rounded-lg border border-white/[0.05] bg-white/[0.015] px-3 py-2"
                    >
                      {step.status === 'ok' || step.status === 'processed' ? (
                        <CheckCircle2 size={14} className="shrink-0 text-emerald-400" />
                      ) : (
                        <XCircle size={14} className="shrink-0 text-slate-500" />
                      )}
                      <div className="min-w-0 flex-1">
                        <p className="text-xs font-medium text-slate-200">
                          {PIPELINE_LABEL[step.step] || step.step}
                        </p>
                        <p className="truncate text-[10px] text-slate-500">{step.detail || step.status}</p>
                      </div>
                      {step.confidence != null && (
                        <span className={`font-mono text-[11px] ${confidenceTone(step.confidence)}`}>
                          {percent(step.confidence)}
                        </span>
                      )}
                    </li>
                  ))}
                </ol>
              </div>

              {result.ground_truth && (
                <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500">Ground truth sintetis</span>
                    <span className="font-mono text-slate-300">{result.ground_truth.plate_number}</span>
                  </div>
                  <div className="mt-1 flex items-center justify-between">
                    <span className="text-slate-500">OCR benar?</span>
                    <span className={result.ocr_correct ? 'text-emerald-300' : 'text-amber-300'}>
                      {result.ocr_correct ? 'Ya' : 'Tidak'}
                    </span>
                  </div>
                </div>
              )}

              {alert ? (
                <div className="rounded-xl border border-amber-400/25 bg-amber-400/[0.06] p-4">
                  <div className="flex items-center gap-2">
                    <ShieldAlert size={16} className="text-amber-300" />
                    <p className="text-xs font-semibold text-amber-200">Indikasi kecocokan ditemukan</p>
                    <Badge className={ALERT_STYLE[alert.alert_status]}>{ALERT_LABEL[alert.alert_status]}</Badge>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-slate-300">{alert.match_reason}</p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                    <span>Report {alert.vehicle?.report_id}</span>
                    <span className={confidenceTone(alert.match_confidence)}>
                      confidence {percent(alert.match_confidence)}
                    </span>
                  </div>
                  <p className="mt-2 text-[10px] leading-relaxed text-amber-200/70">
                    Alert ini belum menjadi bukti. Petugas harus memeriksa bukti dan laporan sebelum verifikasi.
                  </p>
                </div>
              ) : (
                <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-xs text-slate-500">
                  Tidak ada kecocokan dengan database kendaraan hilang aktif pada pengujian ini.
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="text-sm font-semibold text-white">Deteksi Terbaru</h2>
            <p className="text-xs text-slate-500">10 event terakhir dari semua kamera</p>
          </div>
          <Camera size={16} className="text-slate-500" />
        </div>
        {loadingRecent ? (
          <Spinner />
        ) : recent.length === 0 ? (
          <EmptyState icon={ScanLine} title="Belum ada deteksi" />
        ) : (
          <div className="grid gap-3 p-4 sm:grid-cols-2 xl:grid-cols-3">
            {recent.map((event) => (
              <div key={event.id} className="overflow-hidden rounded-xl border border-white/[0.06] bg-white/[0.015]">
                <EvidenceImage path={event.evidence_url} className="h-32 w-full object-cover" alt="Deteksi" />
                <div className="p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-200">{event.plate_number}</span>
                    <Badge className={STATUS_STYLE[event.processing_status]}>{event.processing_status}</Badge>
                  </div>
                  <p className="mt-1 truncate text-[11px] text-slate-500">
                    {event.camera?.camera_name || 'Tanpa kamera'} · {formatTimeAgo(event.created_at)}
                  </p>
                  <div className="mt-2 flex items-center justify-between text-[10px]">
                    <span className={confidenceTone(event.ocr_confidence)}>
                      OCR {percent(event.ocr_confidence)}
                    </span>
                    {event.has_alert && (
                      <span className="flex items-center gap-1 text-amber-300">
                        alert <ArrowRight size={11} />
                      </span>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
