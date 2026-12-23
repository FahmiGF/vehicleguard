import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  BellRing,
  Camera,
  CarFront,
  ChevronRight,
  LayoutDashboard,
  LogOut,
  Menu,
  ScanLine,
  ScrollText,
  ShieldCheck,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { ROLE_LABEL } from '../lib/format'

const NAV = [
  { to: '/', label: 'Command Center', icon: LayoutDashboard, end: true },
  { to: '/vehicles', label: 'Kendaraan Hilang', icon: CarFront },
  { to: '/detection', label: 'Detection Lab', icon: ScanLine, staffOnly: true },
  { to: '/alerts', label: 'Alert & Verifikasi', icon: BellRing, staffOnly: true },
  { to: '/cameras', label: 'Kamera Berizin', icon: Camera },
  { to: '/audit', label: 'Audit Log', icon: ScrollText, adminOnly: true },
]

function Clock() {
  const [now, setNow] = useState(new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])
  return (
    <span className="font-mono text-xs text-slate-500">
      {new Intl.DateTimeFormat('id-ID', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        day: '2-digit',
        month: 'short',
      }).format(now)}
    </span>
  )
}

export default function Layout() {
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const location = useLocation()

  useEffect(() => {
    setOpen(false)
  }, [location.pathname])

  const items = NAV.filter((item) => {
    if (item.adminOnly) return user?.role === 'admin'
    if (item.staffOnly) return user?.role === 'admin' || user?.role === 'officer'
    return true
  })

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 px-5 py-6">
        <span className="grid h-10 w-10 place-items-center rounded-xl border border-signal/30 bg-signal/10 text-signal shadow-glow">
          <ShieldCheck size={22} strokeWidth={2} />
        </span>
        <div>
          <p className="text-sm font-bold leading-tight text-white">VehicleGuard</p>
          <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
            Command Center
          </p>
        </div>
      </div>

      <nav className="flex-1 space-y-1 px-3">
        {items.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition ${
                isActive
                  ? 'bg-signal/10 font-semibold text-signal'
                  : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-100'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Icon size={17} strokeWidth={1.9} />
                <span className="flex-1">{label}</span>
                {isActive && <ChevronRight size={14} className="text-signal/70" />}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="m-3 rounded-xl border border-amber-400/15 bg-amber-400/[0.05] p-3">
        <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-amber-300/80">
          Mode Demonstrasi
        </p>
        <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
          Seluruh data kendaraan, kamera, dan bukti adalah sintetis. Bukan laporan nyata.
        </p>
      </div>

      <div className="border-t border-white/[0.06] p-3">
        <div className="flex items-center gap-3 rounded-xl px-2 py-2">
          <span className="grid h-9 w-9 place-items-center rounded-full bg-gradient-to-br from-signal/30 to-emerald-400/20 text-xs font-bold text-white">
            {user?.name?.slice(0, 2)?.toUpperCase() || 'VG'}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-semibold text-slate-200">{user?.name}</p>
            <p className="text-[10px] uppercase tracking-wide text-slate-500">
              {ROLE_LABEL[user?.role] || user?.role}
            </p>
          </div>
          <button
            type="button"
            onClick={logout}
            className="rounded-lg p-2 text-slate-500 transition hover:bg-rose-500/10 hover:text-rose-300"
            title="Keluar"
          >
            <LogOut size={16} />
          </button>
        </div>
      </div>
    </div>
  )

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-64 shrink-0 border-r border-white/[0.06] bg-ink-900/50 lg:block">
        <div className="sticky top-0 h-screen">{sidebar}</div>
      </aside>

      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-ink-950/80 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <aside className="absolute left-0 top-0 h-full w-72 border-r border-white/10 bg-ink-900">
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-2 text-slate-400 hover:bg-white/10"
            >
              <X size={18} />
            </button>
            {sidebar}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-white/[0.06] bg-ink-950/80 px-4 py-3 backdrop-blur md:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="rounded-lg border border-white/10 p-2 text-slate-300 lg:hidden"
              onClick={() => setOpen(true)}
            >
              <Menu size={18} />
            </button>
            <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex">
              <span className="h-1.5 w-1.5 animate-pulseSoft rounded-full bg-emerald-400" />
              Sistem aktif
              <span className="text-slate-700">·</span>
              <span>Data sintetis</span>
            </div>
          </div>
          <div className="flex items-center gap-4">
            <Clock />
            <div className="hidden items-center gap-2 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1 sm:flex">
              <span className="h-1.5 w-1.5 rounded-full bg-signal" />
              <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">
                {user?.role}
              </span>
            </div>
          </div>
        </header>

        <main className="min-w-0 flex-1 px-4 py-6 md:px-6 lg:px-8">
          <Outlet />
        </main>

        <footer className="border-t border-white/[0.04] px-6 py-4 text-[11px] leading-relaxed text-slate-600">
          VehicleGuard AI · Sistem pendukung verifikasi, bukan alat pelacakan publik. Hasil OCR
          dan skor kemiripan bukan bukti otomatis. Patuh UU PDP No. 27/2022.
        </footer>
      </div>
    </div>
  )
}
