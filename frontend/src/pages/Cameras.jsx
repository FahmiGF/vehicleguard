import { useEffect, useState } from 'react'
import { Camera, MapPin, PencilLine, Plus, ShieldCheck } from 'lucide-react'
import CameraMap from '../components/CameraMap'
import { Alert, Badge, EmptyState, Modal, PageHeader, Spinner } from '../components/ui'
import { api } from '../lib/api'
import { STATUS_STYLE, formatDate } from '../lib/format'
import { useAuth } from '../context/AuthContext'

const EMPTY = {
  camera_code: '',
  camera_name: '',
  location_label: '',
  permission_status: 'APPROVED',
  active_status: true,
  lat: '-7.2575',
  lon: '112.7521',
  retention_days: 30,
}

export default function Cameras() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const [cameras, setCameras] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState(EMPTY)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      setCameras(await api('/api/cameras'))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const openCreate = () => {
    setEditing(null)
    setForm(EMPTY)
    setFormError('')
    setOpen(true)
  }

  const openEdit = (camera) => {
    setEditing(camera)
    setForm({
      camera_code: camera.camera_code,
      camera_name: camera.camera_name,
      location_label: camera.location_label,
      permission_status: camera.permission_status,
      active_status: camera.active_status,
      lat: camera.lat ?? '',
      lon: camera.lon ?? '',
      retention_days: camera.retention_days,
    })
    setFormError('')
    setOpen(true)
  }

  const submit = async (event) => {
    event.preventDefault()
    setSaving(true)
    setFormError('')
    try {
      const payload = {
        ...form,
        lat: form.lat === '' ? null : Number(form.lat),
        lon: form.lon === '' ? null : Number(form.lon),
        retention_days: Number(form.retention_days),
      }
      if (editing) {
        const { camera_code, lat, lon, ...updatable } = payload
        const updated = await api(`/api/cameras/${editing.id}`, { method: 'PATCH', body: updatable })
        setCameras((current) => current.map((item) => (item.id === updated.id ? updated : item)))
      } else {
        const created = await api('/api/cameras', { method: 'POST', body: payload })
        setCameras((current) => [...current, created])
      }
      setOpen(false)
    } catch (err) {
      setFormError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const active = cameras.filter((camera) => camera.active_status && camera.permission_status === 'APPROVED')
  const pending = cameras.filter((camera) => camera.permission_status === 'PENDING')

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Authorized Camera Registry"
        title="Kamera Berizin"
        description="Registry kamera dengan izin penggunaan. Lokasi dan koordinat hanya ditampilkan kepada petugas berwenang."
        actions={
          isAdmin && (
            <button type="button" className="btn-primary" onClick={openCreate}>
              <Plus size={16} /> Tambah Kamera
            </button>
          )
        }
      />

      {error && <Alert tone="error">{error}</Alert>}

      <div className="grid gap-4 sm:grid-cols-3">
        {[
          { label: 'Total Kamera', value: cameras.length, hint: 'terdaftar dalam registry' },
          { label: 'Aktif & Disetujui', value: active.length, hint: 'siap menerima frame' },
          { label: 'Menunggu Izin', value: pending.length, hint: 'tidak dapat dipakai deteksi' },
        ].map((item) => (
          <div key={item.label} className="panel p-4">
            <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
              {item.label}
            </p>
            <p className="mt-1.5 text-2xl font-bold text-white">{item.value}</p>
            <p className="text-[11px] text-slate-600">{item.hint}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.15fr_1fr]">
        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="text-sm font-semibold text-white">Peta Lokasi Berizin</h2>
              <p className="text-xs text-slate-500">
                {isAdmin || user?.role === 'officer'
                  ? 'Koordinat hanya untuk pengguna berwenang'
                  : 'Koordinat disembunyikan untuk peran Anda'}
              </p>
            </div>
            <MapPin size={16} className="text-slate-500" />
          </div>
          <div className="p-4">
            {cameras.some((camera) => camera.lat != null) ? (
              <CameraMap cameras={cameras} height={420} />
            ) : (
              <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-white/10 bg-white/[0.015] px-6 text-center" style={{ height: 420 }}>
                <ShieldCheck size={26} className="mb-3 text-slate-600" />
                <p className="text-sm font-semibold text-slate-400">Lokasi dibatasi</p>
                <p className="mt-1 max-w-xs text-xs leading-relaxed text-slate-600">
                  Peran Anda tidak memiliki akses ke koordinat kamera. Hubungi administrator jika akses
                  diperlukan untuk tugas resmi.
                </p>
              </div>
            )}
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="text-sm font-semibold text-white">Daftar Kamera</h2>
              <p className="text-xs text-slate-500">Status izin dan kebijakan retensi</p>
            </div>
            <Camera size={16} className="text-slate-500" />
          </div>
          {loading ? (
            <Spinner />
          ) : cameras.length === 0 ? (
            <EmptyState icon={Camera} title="Belum ada kamera" description="Tambahkan kamera berizin untuk memulai." />
          ) : (
            <div className="divide-y divide-white/[0.05]">
              {cameras.map((camera) => (
                <div key={camera.id} className="flex items-start gap-3 px-5 py-3.5">
                  <span
                    className={`mt-1 h-2 w-2 shrink-0 rounded-full ${
                      camera.active_status && camera.permission_status === 'APPROVED'
                        ? 'bg-emerald-400'
                        : 'bg-amber-400'
                    }`}
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px] text-slate-400">{camera.camera_code}</span>
                      <span className="text-xs font-semibold text-slate-200">{camera.camera_name}</span>
                      <Badge className={STATUS_STYLE[camera.permission_status]}>
                        {camera.permission_status}
                      </Badge>
                    </div>
                    <p className="mt-1 truncate text-[11px] text-slate-500">{camera.location_label}</p>
                    <p className="mt-0.5 text-[10px] text-slate-600">
                      retensi {camera.retention_days} hari · terdaftar {formatDate(camera.created_at)}
                    </p>
                  </div>
                  {isAdmin && (
                    <button
                      type="button"
                      onClick={() => openEdit(camera)}
                      className="rounded-lg border border-white/10 p-2 text-slate-400 transition hover:border-signal/30 hover:text-signal"
                      title="Edit kamera"
                    >
                      <PencilLine size={14} />
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="panel border-amber-400/15 bg-amber-400/[0.03] p-4 text-[11px] leading-relaxed text-slate-400">
        Kamera hanya boleh digunakan dengan izin pemilik/penanggung jawab. Status <b className="text-amber-200">PENDING</b>{' '}
        tidak dapat menerima frame deteksi, dan setiap akses bukti dicatat pada audit log.
      </div>

      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title={editing ? `Edit ${editing.camera_code}` : 'Tambah kamera berizin'}
        description="Pastikan izin penggunaan dan kebijakan retensi telah disetujui sebelum mengaktifkan kamera."
      >
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label">Kode kamera *</label>
            <input
              className="input font-mono uppercase"
              value={form.camera_code}
              onChange={(event) => setForm({ ...form, camera_code: event.target.value })}
              placeholder="CAM-007"
              required
              disabled={Boolean(editing)}
            />
          </div>
          <div>
            <label className="label">Nama kamera *</label>
            <input
              className="input"
              value={form.camera_name}
              onChange={(event) => setForm({ ...form, camera_name: event.target.value })}
              placeholder="Kamera Uji Kampus C"
              required
            />
          </div>
          <div className="sm:col-span-2">
            <label className="label">Label lokasi</label>
            <input
              className="input"
              value={form.location_label}
              onChange={(event) => setForm({ ...form, location_label: event.target.value })}
              placeholder="Simulasi - Gerbang C"
            />
          </div>
          <div>
            <label className="label">Latitude</label>
            <input
              className="input"
              value={form.lat}
              onChange={(event) => setForm({ ...form, lat: event.target.value })}
              placeholder="-7.2575"
            />
          </div>
          <div>
            <label className="label">Longitude</label>
            <input
              className="input"
              value={form.lon}
              onChange={(event) => setForm({ ...form, lon: event.target.value })}
              placeholder="112.7521"
            />
          </div>
          <div>
            <label className="label">Status izin</label>
            <select
              className="input"
              value={form.permission_status}
              onChange={(event) => setForm({ ...form, permission_status: event.target.value })}
            >
              <option value="APPROVED">Approved</option>
              <option value="PENDING">Pending</option>
              <option value="REVOKED">Revoked</option>
            </select>
          </div>
          <div>
            <label className="label">Retensi bukti (hari)</label>
            <input
              type="number"
              className="input"
              min={1}
              max={365}
              value={form.retention_days}
              onChange={(event) => setForm({ ...form, retention_days: event.target.value })}
            />
          </div>
          <div className="sm:col-span-2">
            <label className="flex items-center gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3 py-2.5 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={form.active_status}
                onChange={(event) => setForm({ ...form, active_status: event.target.checked })}
                className="h-4 w-4 rounded border-white/20 bg-ink-950 accent-cyan-400"
              />
              Kamera aktif dan boleh menerima frame deteksi
            </label>
          </div>

          {formError && (
            <div className="sm:col-span-2">
              <Alert tone="error">{formError}</Alert>
            </div>
          )}

          <div className="flex justify-end gap-2 sm:col-span-2">
            <button type="button" className="btn-ghost" onClick={() => setOpen(false)}>
              Batal
            </button>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? 'Menyimpan…' : editing ? 'Simpan perubahan' : 'Tambah kamera'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
