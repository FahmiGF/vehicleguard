import { useCallback, useEffect, useRef, useState } from 'react'
import {
  CarFront,
  Eye,
  FileUp,
  ImagePlus,
  PencilLine,
  Plus,
  Search,
  ShieldCheck,
} from 'lucide-react'
import EvidenceImage from '../components/EvidenceImage'
import { Alert, Badge, EmptyState, Modal, PageHeader, Pagination, Spinner } from '../components/ui'
import { api } from '../lib/api'
import {
  STATUS_STYLE,
  VEHICLE_LABEL,
  formatDate,
  formatDateTime,
  percent,
} from '../lib/format'
import { useAuth } from '../context/AuthContext'

const EMPTY_FORM = {
  plate_number: '',
  vehicle_type: 'car',
  brand: '',
  model: '',
  color: '',
  year: '',
  missing_area: '',
  missing_date: '',
  report_status: 'MISSING',
  verification_status: 'PENDING',
}

export default function Vehicles() {
  const { user } = useAuth()
  const canEdit = user?.role === 'admin' || user?.role === 'officer'

  const [items, setItems] = useState([])
  const [meta, setMeta] = useState({ total: 0, pages: 1, page: 1 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)

  const [createOpen, setCreateOpen] = useState(false)
  const [form, setForm] = useState(EMPTY_FORM)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')

  const [selected, setSelected] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [manageOpen, setManageOpen] = useState(false)
  const [manageError, setManageError] = useState('')
  const fileRef = useRef(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams({ page: String(page), size: '12' })
      if (query.trim()) params.set('q', query.trim())
      if (status) params.set('status', status)
      const data = await api(`/api/vehicles?${params}`)
      setItems(data.items)
      setMeta({ total: data.total, pages: data.pages, page: data.page })
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [page, query, status])

  useEffect(() => {
    load()
  }, [load])

  const submitSearch = (event) => {
    event.preventDefault()
    setPage(1)
    load()
  }

  const openCreate = () => {
    setForm(EMPTY_FORM)
    setFormError('')
    setCreateOpen(true)
  }

  const createVehicle = async (event) => {
    event.preventDefault()
    setSaving(true)
    setFormError('')
    try {
      const payload = {
        ...form,
        year: form.year ? Number(form.year) : null,
        missing_date: form.missing_date ? new Date(form.missing_date).toISOString() : null,
      }
      const created = await api('/api/vehicles', { method: 'POST', body: payload })
      setCreateOpen(false)
      setItems((current) => [created, ...current])
      setMeta((current) => ({ ...current, total: current.total + 1 }))
      setSelected(created)
      setManageOpen(true)
    } catch (err) {
      setFormError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const openVehicle = async (vehicle) => {
    setSelected(vehicle)
    setManageOpen(true)
    setManageError('')
    setDetailLoading(true)
    try {
      const data = await api(`/api/vehicles/${vehicle.id}`)
      setSelected(data)
    } catch (err) {
      setManageError(err.message)
    } finally {
      setDetailLoading(false)
    }
  }

  const reveal = async () => {
    if (!selected) return
    try {
      const data = await api(`/api/vehicles/${selected.id}/reveal`, { method: 'POST' })
      setSelected(data)
      setItems((current) => current.map((item) => (item.id === data.id ? { ...item, ...data } : item)))
    } catch (err) {
      setManageError(err.message)
    }
  }

  const updateVehicle = async (fields) => {
    if (!selected) return
    setManageError('')
    try {
      const data = await api(`/api/vehicles/${selected.id}`, { method: 'PATCH', body: fields })
      setSelected(data)
      setItems((current) => current.map((item) => (item.id === data.id ? { ...item, ...data } : item)))
    } catch (err) {
      setManageError(err.message)
    }
  }

  const uploadImage = async (event) => {
    const file = event.target.files?.[0]
    if (!file || !selected) return
    const body = new FormData()
    body.append('file', file)
    setManageError('')
    try {
      await api(`/api/vehicles/${selected.id}/image`, { method: 'POST', body, form: true })
      const data = await api(`/api/vehicles/${selected.id}`)
      setSelected(data)
      setItems((current) => current.map((item) => (item.id === data.id ? { ...item, ...data } : item)))
    } catch (err) {
      setManageError(err.message)
    } finally {
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Lost Vehicle Database"
        title="Laporan Kendaraan Hilang"
        description="Kelola laporan kehilangan dengan data yang diminimalkan dan terlindungi. Nomor polisi disimpan terenkripsi."
        actions={
          canEdit && (
            <button type="button" className="btn-primary" onClick={openCreate}>
              <Plus size={16} /> Laporan Baru
            </button>
          )
        }
      />

      <div className="panel">
        <div className="flex flex-col gap-3 p-4 md:flex-row md:items-center">
          <form onSubmit={submitSearch} className="relative flex-1">
            <Search size={16} className="absolute left-3.5 top-3 text-slate-500" />
            <input
              className="input pl-10"
              placeholder="Cari report ID, plat, merek, warna, atau wilayah…"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </form>
          <select
            className="input md:w-52"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value)
              setPage(1)
            }}
          >
            <option value="">Semua status laporan</option>
            <option value="MISSING">Hilang</option>
            <option value="FOUND">Ditemukan</option>
            <option value="CLOSED">Ditutup</option>
          </select>
        </div>

        {error && (
          <div className="px-4 pb-4">
            <Alert tone="error">{error}</Alert>
          </div>
        )}

        {loading ? (
          <Spinner />
        ) : items.length === 0 ? (
          <EmptyState
            icon={CarFront}
            title="Tidak ada laporan"
            description="Belum ada laporan yang cocok dengan filter saat ini."
            action={canEdit && <button className="btn-primary" onClick={openCreate}>Buat laporan</button>}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-sm">
              <thead>
                <tr className="border-t border-white/[0.06] bg-white/[0.015]">
                  <th className="table-head px-5 py-3">Report ID</th>
                  <th className="table-head px-4 py-3">Nomor Polisi</th>
                  <th className="table-head px-4 py-3">Kendaraan</th>
                  <th className="table-head px-4 py-3">Wilayah</th>
                  <th className="table-head px-4 py-3">Tanggal Hilang</th>
                  <th className="table-head px-4 py-3">Status</th>
                  <th className="table-head px-4 py-3">Verifikasi</th>
                  <th className="table-head px-5 py-3 text-right">Aksi</th>
                </tr>
              </thead>
              <tbody>
                {items.map((vehicle) => (
                  <tr key={vehicle.id} className="table-row">
                    <td className="px-5 py-3 font-mono text-xs text-slate-300">{vehicle.report_id}</td>
                    <td className="px-4 py-3">
                      <span className="font-mono text-xs font-semibold tracking-wider text-white">
                        {vehicle.plate_number}
                      </span>
                      {vehicle.plate_number.includes('*') && (
                        <span className="ml-2 text-[10px] text-slate-600">masked</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <p className="text-xs text-slate-200">
                        {vehicle.brand} {vehicle.model}
                      </p>
                      <p className="text-[11px] text-slate-500">
                        {VEHICLE_LABEL[vehicle.vehicle_type]} · {vehicle.color}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-400">{vehicle.missing_area || '—'}</td>
                    <td className="px-4 py-3 text-xs text-slate-400">{formatDate(vehicle.missing_date)}</td>
                    <td className="px-4 py-3">
                      <Badge className={STATUS_STYLE[vehicle.report_status]}>
                        {vehicle.report_status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">
                      <Badge className={STATUS_STYLE[vehicle.verification_status]}>
                        {vehicle.verification_status}
                      </Badge>
                    </td>
                    <td className="px-5 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => openVehicle(vehicle)}
                        className="rounded-lg border border-white/10 p-2 text-slate-400 transition hover:border-signal/30 hover:text-signal"
                        title="Kelola laporan"
                      >
                        <Eye size={15} />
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
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Buat laporan kendaraan hilang"
        description="Gunakan data yang sah dan telah disetujui pemilik atau petugas."
        wide
      >
        <form onSubmit={createVehicle} className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="label">Nomor polisi *</label>
            <input
              className="input font-mono uppercase"
              value={form.plate_number}
              onChange={(event) => setForm({ ...form, plate_number: event.target.value })}
              placeholder="L 1234 ABC"
              required
              maxLength={16}
            />
          </div>
          <div>
            <label className="label">Jenis kendaraan</label>
            <select
              className="input"
              value={form.vehicle_type}
              onChange={(event) => setForm({ ...form, vehicle_type: event.target.value })}
            >
              <option value="car">Mobil</option>
              <option value="motorcycle">Motor</option>
              <option value="truck">Truk</option>
              <option value="bus">Bus</option>
              <option value="unknown">Tidak diketahui</option>
            </select>
          </div>
          <div>
            <label className="label">Merek</label>
            <input
              className="input"
              value={form.brand}
              onChange={(event) => setForm({ ...form, brand: event.target.value })}
              placeholder="Honda"
            />
          </div>
          <div>
            <label className="label">Model</label>
            <input
              className="input"
              value={form.model}
              onChange={(event) => setForm({ ...form, model: event.target.value })}
              placeholder="Vario"
            />
          </div>
          <div>
            <label className="label">Warna</label>
            <input
              className="input"
              value={form.color}
              onChange={(event) => setForm({ ...form, color: event.target.value })}
              placeholder="Hitam"
            />
          </div>
          <div>
            <label className="label">Tahun</label>
            <input
              type="number"
              className="input"
              value={form.year}
              onChange={(event) => setForm({ ...form, year: event.target.value })}
              placeholder="2021"
              min={1970}
              max={2100}
            />
          </div>
          <div>
            <label className="label">Wilayah kehilangan</label>
            <input
              className="input"
              value={form.missing_area}
              onChange={(event) => setForm({ ...form, missing_area: event.target.value })}
              placeholder="Surabaya"
            />
          </div>
          <div>
            <label className="label">Tanggal kehilangan</label>
            <input
              type="date"
              className="input"
              value={form.missing_date}
              onChange={(event) => setForm({ ...form, missing_date: event.target.value })}
            />
          </div>
          <div>
            <label className="label">Status laporan</label>
            <select
              className="input"
              value={form.report_status}
              onChange={(event) => setForm({ ...form, report_status: event.target.value })}
            >
              <option value="MISSING">Hilang</option>
              <option value="FOUND">Ditemukan</option>
              <option value="CLOSED">Ditutup</option>
            </select>
          </div>
          <div>
            <label className="label">Status verifikasi</label>
            <select
              className="input"
              value={form.verification_status}
              onChange={(event) => setForm({ ...form, verification_status: event.target.value })}
            >
              <option value="PENDING">Menunggu</option>
              <option value="VERIFIED">Terverifikasi</option>
              <option value="REJECTED">Ditolak</option>
            </select>
          </div>

          {formError && (
            <div className="md:col-span-2">
              <Alert tone="error">{formError}</Alert>
            </div>
          )}

          <div className="flex justify-end gap-2 md:col-span-2">
            <button type="button" className="btn-ghost" onClick={() => setCreateOpen(false)}>
              Batal
            </button>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? 'Menyimpan…' : 'Simpan laporan'}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={manageOpen}
        onClose={() => setManageOpen(false)}
        title={selected ? `Laporan ${selected.report_id}` : 'Detail laporan'}
        description="Perubahan status dan akses nomor polisi dicatat pada audit log."
        wide
      >
        {detailLoading ? (
          <Spinner />
        ) : selected ? (
          <div className="space-y-5">
            {manageError && <Alert tone="error">{manageError}</Alert>}

            <div className="grid gap-4 md:grid-cols-[1.2fr_1fr]">
              <div className="space-y-3">
                <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
                  <div className="flex items-center justify-between gap-3">
                    <div>
                      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                        Nomor polisi
                      </p>
                      <p className="mt-1 font-mono text-2xl font-bold tracking-[0.12em] text-white">
                        {selected.plate_number}
                      </p>
                    </div>
                    {canEdit && selected.plate_number.includes('*') && (
                      <button type="button" className="btn-ghost !px-3 !py-2 text-xs" onClick={reveal}>
                        <ShieldCheck size={14} /> Buka
                      </button>
                    )}
                  </div>
                </div>

                <dl className="grid grid-cols-2 gap-3 text-xs">
                  {[
                    ['Jenis', VEHICLE_LABEL[selected.vehicle_type]],
                    ['Merek / Model', `${selected.brand || '—'} ${selected.model || ''}`],
                    ['Warna', selected.color || '—'],
                    ['Tahun', selected.year || '—'],
                    ['Wilayah', selected.missing_area || '—'],
                    ['Tanggal hilang', formatDateTime(selected.missing_date)],
                  ].map(([label, value]) => (
                    <div key={label} className="rounded-lg border border-white/[0.05] px-3 py-2">
                      <dt className="text-[10px] uppercase tracking-wide text-slate-500">{label}</dt>
                      <dd className="mt-0.5 text-slate-200">{value}</dd>
                    </div>
                  ))}
                </dl>

                {canEdit && (
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="label">Status laporan</label>
                      <select
                        className="input"
                        value={selected.report_status}
                        onChange={(event) => updateVehicle({ report_status: event.target.value })}
                      >
                        <option value="MISSING">Hilang</option>
                        <option value="FOUND">Ditemukan</option>
                        <option value="CLOSED">Ditutup</option>
                      </select>
                    </div>
                    <div>
                      <label className="label">Status verifikasi</label>
                      <select
                        className="input"
                        value={selected.verification_status}
                        onChange={(event) => updateVehicle({ verification_status: event.target.value })}
                      >
                        <option value="PENDING">Menunggu</option>
                        <option value="VERIFIED">Terverifikasi</option>
                        <option value="REJECTED">Ditolak</option>
                      </select>
                    </div>
                  </div>
                )}
              </div>

              <div>
                <p className="label">Foto kendaraan</p>
                {selected.has_image ? (
                  <EvidenceImage
                    path={selected.image_url}
                    alt="Foto kendaraan"
                    className="h-48 w-full rounded-xl border border-white/[0.06] object-cover"
                  />
                ) : (
                  <div className="flex h-48 flex-col items-center justify-center rounded-xl border border-dashed border-white/10 text-xs text-slate-600">
                    <ImagePlus size={22} className="mb-2" />
                    Belum ada foto
                  </div>
                )}
                {canEdit && (
                  <>
                    <input
                      ref={fileRef}
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                      className="hidden"
                      onChange={uploadImage}
                    />
                    <button
                      type="button"
                      className="btn-ghost mt-3 w-full text-xs"
                      onClick={() => fileRef.current?.click()}
                    >
                      <FileUp size={14} /> Unggah / ganti foto
                    </button>
                    <p className="mt-2 text-[10px] text-slate-600">
                      Maksimal 8MB · JPEG/PNG/WebP · hanya untuk data yang diizinkan.
                    </p>
                  </>
                )}
              </div>
            </div>

            <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] px-4 py-3 text-[11px] text-slate-500">
              <span className="flex items-center gap-2">
                <PencilLine size={13} /> Terakhir diperbarui {formatDateTime(selected.updated_at)}
              </span>
              <span className="font-mono text-[10px]">confidential · {selected.id.slice(0, 8)}</span>
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  )
}
