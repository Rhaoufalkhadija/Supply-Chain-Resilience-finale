import React, { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  Activity,
  Anchor,
  Bell,
  Boxes,
  Bot,
  Database,
  LayoutDashboard,
  Menu,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  X,
} from 'lucide-react'
import { fetchDashboardSummary, fetchHealth } from '../services/api'

const NAV_ITEMS = [
  { path: '/', label: 'Executive Dashboard', subtitle: 'Vue stratégique globale', icon: LayoutDashboard },
  { path: '/maritime', label: 'Maritime Monitoring', subtitle: 'Agent 1 — Signaux AIS', icon: Anchor },
  { path: '/forecasting', label: 'Demand Forecasting', subtitle: 'Agent 2 — Prévisions M5', icon: TrendingUp },
  { path: '/simulation', label: 'Inventory & Simulation', subtitle: 'Agent 3 — Moteur SimPy', icon: Boxes },
  { path: '/risks', label: 'Risk Management', subtitle: 'Registre & Matrice des risques', icon: ShieldAlert },
  { path: '/recommendations', label: 'AI Recommendations', subtitle: 'Agent 4 — Optimiseur', icon: Sparkles },
  { path: '/agents', label: 'AI Agents Center', subtitle: 'Orchestration LangGraph', icon: Bot },
  { path: '/data-sources', label: 'Data Sources', subtitle: 'Audit des données & modèles', icon: Database },
]

export function MainLayout() {
  const location = useLocation()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [health, setHealth] = useState(null)
  const [alerts, setAlerts] = useState([])
  const [notifOpen, setNotifOpen] = useState(false)

  const currentPage = NAV_ITEMS.find((i) => i.path === location.pathname) || NAV_ITEMS[0]

  useEffect(() => {
    let mounted = true
    fetchHealth()
      .then((res) => mounted && setHealth(res))
      .catch(() => mounted && setHealth({ status: 'offline' }))
    fetchDashboardSummary()
      .then((res) => mounted && setAlerts((res.recent_alerts || []).slice(0, 6)))
      .catch(() => {})
    return () => {
      mounted = false
    }
  }, [])

  const todayFormatted = new Intl.DateTimeFormat('fr-FR', {
    weekday: 'short',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(new Date())

  const isOnline = health?.status === 'ok'

  return (
    <div className="min-h-screen bg-[#0B1220] text-[#F1F5F9] flex">
      {/* Backdrop mobile */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar fixe */}
      <aside
        className={`fixed top-0 left-0 z-40 h-screen w-64 bg-[#111C2E] border-r border-[#233554] flex flex-col transition-transform duration-200 lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="h-16 px-5 border-b border-[#233554] flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[#318CE7] to-[#20B8A5] flex items-center justify-center shadow">
              <Activity className="w-4 h-4 text-white" />
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-[#F1F5F9]">
                SupplyChain
              </div>
              <div className="text-[10px] font-medium uppercase tracking-wider text-[#20B8A5]">
                Intelligence AI
              </div>
            </div>
          </div>
          <button
            type="button"
            className="lg:hidden text-slate-400 hover:text-white"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === '/'}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors ${
                    isActive
                      ? 'bg-[#318CE7]/15 text-[#F1F5F9] border border-[#318CE7]/40 font-medium'
                      : 'text-slate-400 hover:text-[#F1F5F9] hover:bg-[#172438]'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0 text-[#318CE7]" />
                <div className="min-w-0">
                  <div className="truncate">{item.label}</div>
                  <div className="text-[11px] text-slate-500 truncate">{item.subtitle}</div>
                </div>
              </NavLink>
            )
          })}
        </nav>

        <div className="p-4 border-t border-[#233554] text-xs text-slate-400 space-y-1">
          <div className="font-medium text-slate-300">Architecture Multi-Agents</div>
          <div>LangGraph + SimPy + RF</div>
          <div className="text-[11px] text-slate-500">4 Agents préservés</div>
        </div>
      </aside>

      {/* Contenu principal */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="sticky top-0 z-20 h-16 bg-[#111C2E]/90 backdrop-blur border-b border-[#233554] px-4 lg:px-8 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              className="lg:hidden p-2 rounded-lg bg-[#172438] border border-[#233554] text-slate-300"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="min-w-0">
              <h1 className="text-base lg:text-lg font-semibold text-[#F1F5F9] truncate">
                {currentPage.label}
              </h1>
              <p className="text-xs text-slate-400 truncate hidden sm:block">
                AI-Powered Supply Chain Resilience &amp; Forecasting Platform
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden md:inline-block text-xs text-slate-400 bg-[#172438] border border-[#233554] px-3 py-1.5 rounded-lg">
              {todayFormatted}
            </span>

            <div
              className={`flex items-center gap-2 text-xs px-3 py-1.5 rounded-lg border ${
                isOnline
                  ? 'bg-[#16A36A]/10 border-[#16A36A]/30 text-[#16A36A]'
                  : 'bg-[#E05252]/10 border-[#E05252]/30 text-[#E05252]'
              }`}
            >
              <span
                className={`w-2 h-2 rounded-full ${
                  isOnline ? 'bg-[#16A36A]' : 'bg-[#E05252]'
                }`}
              />
              <span>{isOnline ? 'Système Actif' : 'API Hors Ligne'}</span>
            </div>

            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((v) => !v)}
                className="relative p-2 rounded-lg bg-[#172438] border border-[#233554] text-slate-300 hover:border-[#318CE7]"
                aria-label="Notifications"
              >
                <Bell className="w-4 h-4" />
                {alerts.length > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[#E05252] text-[10px] font-semibold flex items-center justify-center text-white">
                    {alerts.length}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 bg-[#172438] border border-[#233554] rounded-xl shadow-xl p-3 z-50">
                  <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#233554]">
                    <span className="text-xs font-semibold text-[#F1F5F9]">Alertes récentes</span>
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      className="text-xs text-slate-400 hover:text-white"
                    >
                      Fermer
                    </button>
                  </div>
                  {alerts.length === 0 ? (
                    <p className="text-xs text-slate-400 py-3">Aucune alerte récente.</p>
                  ) : (
                    <div className="space-y-2 max-h-72 overflow-y-auto">
                      {alerts.map((a) => (
                        <div key={a.id} className="p-2 rounded-lg bg-[#111C2E] border border-[#233554] text-xs">
                          <div className="font-medium text-[#F1F5F9] truncate">{a.title}</div>
                          <div className="text-slate-400 mt-0.5">{a.detail}</div>
                          <div className="text-[10px] text-[#318CE7] mt-1">{a.source} • {a.date}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Zone de page */}
        <main className="flex-1 p-4 lg:p-8 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
