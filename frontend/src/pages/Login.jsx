import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, Lock, Mail, ScanLine, ShieldCheck, Waypoints } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { Alert } from '../components/ui'

const DEMO = [
  { role: 'Administrator', email: 'admin@vehicleguard.id' },
  { role: 'Petugas', email: 'officer@vehicleguard.id' },
  { role: 'Analis', email: 'viewer@vehicleguard.id' },
]

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('officer@vehicleguard.id')
  const [password, setPassword] = useState('VehicleGuard#2026')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(email.trim().toLowerCase(), password)
      navigate(location.state?.from || '/', { replace: true })
    } catch (err) {
      setError(err.message || 'Login gagal')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden flex-col justify-between overflow-hidden border-r border-white/[0.06] p-12 lg:flex">
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.35]"
          style={{
            backgroundImage:
              'linear-gradient(rgba(34,211,238,0.08) 1px, transparent 1px), linear-gradient(90deg, rgba(34,211,238,0.08) 1px, transparent 1px)',
            backgroundSize: '44px 44px',
          }}
        />
        <div className="pointer-events-none absolute -left-24 top-1/3 h-72 w-72 rounded-full bg-signal/10 blur-3xl" />

        <div className="relative flex items-center gap-3">
          <span className="grid h-11 w-11 place-items-center rounded-xl border border-signal/30 bg-signal/10 text-signal">
            <ShieldCheck size={24} />
          </span>
          <div>
            <p className="text-sm font-bold text-white">VehicleGuard AI</p>
            <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-500">
              Intelligent Stolen Vehicle Detection
            </p>
          </div>
        </div>

        <div className="relative max-w-xl">
          <p className="mb-3 inline-flex items-center gap-2 rounded-full border border-signal/20 bg-signal/[0.07] px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.16em] text-signal">
            <span className="h-1.5 w-1.5 rounded-full bg-signal" />
            Command Center
          </p>
          <h1 className="text-4xl font-bold leading-tight tracking-tight text-white">
            Verifikasi kendaraan hilang dengan bukti yang dapat diaudit.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-slate-400">
            Pipeline Computer Vision membaca plat nomor dari sumber kamera berizin, mencocokkannya
            dengan database laporan, lalu menyerahkan keputusan akhir kepada petugas. Tidak ada
            konfirmasi otomatis.
          </p>

          <div className="mt-10 grid gap-4 sm:grid-cols-3">
            {[
              { icon: ScanLine, title: 'ALPR Pipeline', text: 'Deteksi plat + OCR + quality gate' },
              { icon: Waypoints, title: 'Matching', text: 'Threshold konservatif & human-in-the-loop' },
              { icon: Lock, title: 'Audit Trail', text: 'Setiap akses bukti tercatat' },
            ].map(({ icon: Icon, title, text }) => (
              <div key={title} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
                <Icon size={18} className="mb-2 text-signal" />
                <p className="text-xs font-semibold text-slate-200">{title}</p>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-500">{text}</p>
              </div>
            ))}
          </div>
        </div>

        <p className="relative text-[11px] leading-relaxed text-slate-600">
          Prototipe akademik · Data sintetis · Tidak mengambil data pribadi dari aplikasi pihak lain
          dan tidak mengakses CCTV publik tanpa izin.
        </p>
      </div>

      <div className="flex items-center justify-center px-5 py-12">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden">
            <span className="mb-3 grid h-11 w-11 place-items-center rounded-xl border border-signal/30 bg-signal/10 text-signal">
              <ShieldCheck size={22} />
            </span>
            <p className="text-lg font-bold text-white">VehicleGuard Command Center</p>
          </div>

          <h2 className="text-2xl font-bold tracking-tight text-white">Masuk ke dashboard</h2>
          <p className="mt-1 text-sm text-slate-400">
            Gunakan akun petugas yang berwenang. Semua aktivitas login dicatat.
          </p>

          <form onSubmit={submit} className="mt-7 space-y-4">
            <div>
              <label className="label" htmlFor="email">
                Email institusi
              </label>
              <div className="relative">
                <Mail size={16} className="pointer-events-none absolute left-3.5 top-3 text-slate-500" />
                <input
                  id="email"
                  type="email"
                  className="input pl-10"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="petugas@vehicleguard.id"
                  required
                  autoComplete="username"
                />
              </div>
            </div>

            <div>
              <label className="label" htmlFor="password">
                Password
              </label>
              <div className="relative">
                <Lock size={16} className="pointer-events-none absolute left-3.5 top-3 text-slate-500" />
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  className="input px-10"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="••••••••"
                  required
                  autoComplete="current-password"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((value) => !value)}
                  className="absolute right-3 top-2.5 rounded p-1 text-slate-500 hover:text-slate-300"
                  aria-label={showPassword ? 'Sembunyikan password' : 'Tampilkan password'}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {error && <Alert tone="error">{error}</Alert>}

            <button type="submit" className="btn-primary w-full" disabled={loading}>
              {loading ? (
                <>
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-ink-950/30 border-t-ink-950" />
                  Memverifikasi…
                </>
              ) : (
                'Masuk ke Command Center'
              )}
            </button>
          </form>

          <div className="mt-8 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              Akun demo · password: VehicleGuard#2026
            </p>
            <div className="mt-3 space-y-1.5">
              {DEMO.map((account) => (
                <button
                  key={account.email}
                  type="button"
                  onClick={() => {
                    setEmail(account.email)
                    setPassword('VehicleGuard#2026')
                  }}
                  className="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left text-xs transition hover:bg-white/[0.05]"
                >
                  <span className="text-slate-400">{account.role}</span>
                  <span className="font-mono text-[11px] text-signal">{account.email}</span>
                </button>
              ))}
            </div>
          </div>

          <p className="mt-6 text-center text-[11px] leading-relaxed text-slate-600">
            Dengan masuk, Anda menyetujui pemrosesan data sesuai UU PDP No. 27/2022 dan kebijakan
            retensi bukti yang berlaku.
          </p>
        </div>
      </div>
    </div>
  )
}
