export const ROLE_LABEL = {
  admin: 'Administrator',
  officer: 'Petugas',
  viewer: 'Analis',
}

export const ALERT_LABEL = {
  POTENTIAL_MATCH: 'Indikasi Kecocokan',
  UNDER_REVIEW: 'Sedang Diperiksa',
  CONFIRMED: 'Terverifikasi',
  REJECTED: 'Ditolak',
  ESCALATED: 'Dieskalasi',
}

export const ALERT_STYLE = {
  POTENTIAL_MATCH: 'border-amber-400/30 bg-amber-400/10 text-amber-300',
  UNDER_REVIEW: 'border-sky-400/30 bg-sky-400/10 text-sky-300',
  CONFIRMED: 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300',
  REJECTED: 'border-slate-400/20 bg-slate-400/10 text-slate-400',
  ESCALATED: 'border-rose-400/30 bg-rose-400/10 text-rose-300',
}

export const STATUS_STYLE = {
  MISSING: 'border-amber-400/30 bg-amber-400/10 text-amber-300',
  FOUND: 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300',
  CLOSED: 'border-slate-400/20 bg-slate-400/10 text-slate-400',
  VERIFIED: 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300',
  PENDING: 'border-sky-400/30 bg-sky-400/10 text-sky-300',
  REJECTED: 'border-rose-400/30 bg-rose-400/10 text-rose-300',
  APPROVED: 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300',
  REVOKED: 'border-rose-400/30 bg-rose-400/10 text-rose-300',
  PROCESSED: 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300',
  LOW_QUALITY: 'border-amber-400/30 bg-amber-400/10 text-amber-300',
  NO_PLATE: 'border-slate-400/20 bg-slate-400/10 text-slate-400',
  NO_PLATE_TEXT: 'border-slate-400/20 bg-slate-400/10 text-slate-400',
}

export const VEHICLE_LABEL = {
  motorcycle: 'Motor',
  car: 'Mobil',
  truck: 'Truk',
  bus: 'Bus',
  unknown: 'Tidak diketahui',
}

export function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  return new Intl.DateTimeFormat('id-ID', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

export function formatDateTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  return new Intl.DateTimeFormat('id-ID', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function formatTimeAgo(value) {
  if (!value) return '—'
  const diff = Date.now() - new Date(value).getTime()
  const minutes = Math.round(diff / 60000)
  if (minutes < 1) return 'baru saja'
  if (minutes < 60) return `${minutes} menit lalu`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours} jam lalu`
  const days = Math.round(hours / 24)
  if (days < 30) return `${days} hari lalu`
  return formatDate(value)
}

export function percent(value) {
  const numeric = Number(value || 0)
  return `${Math.round(numeric * 100)}%`
}

export function confidenceTone(value) {
  const numeric = Number(value || 0)
  if (numeric >= 0.85) return 'text-emerald-300'
  if (numeric >= 0.6) return 'text-amber-300'
  return 'text-slate-400'
}

export function actionLabel(action) {
  const labels = {
    'auth.login': 'Login berhasil',
    'auth.login_failed': 'Login gagal',
    'vehicle.create': 'Laporan dibuat',
    'vehicle.update': 'Laporan diperbarui',
    'vehicle.plate_reveal': 'Nomor polisi dibuka',
    'vehicle.image_upload': 'Foto kendaraan diunggah',
    'camera.create': 'Kamera ditambahkan',
    'camera.update': 'Kamera diperbarui',
    'detection.create': 'Deteksi diproses',
    'alert.start_review': 'Pemeriksaan dimulai',
    'alert.verify': 'Kecocokan diverifikasi',
    'alert.reject': 'Kecocokan ditolak',
    'alert.escalate': 'Alert dieskalasi',
    'alert.view': 'Detail alert dibuka',
    'evidence.view': 'Bukti diakses',
    'evidence.view_plate': 'Crop plat diakses',
    'audit.export': 'Audit diekspor',
    'system.seed': 'Seed database demo',
  }
  return labels[action] || action.replaceAll('.', ' · ')
}
