import React, { useEffect, useState } from 'react'
import { Anchor, AlertCircle, Clock, Ship } from 'lucide-react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { KpiCard } from '../components/KpiCard'
import { LeafletMap } from '../components/LeafletMap'
import { SeverityBadge } from '../components/SeverityBadge'
import { ErrorBanner, LoadingState, SectionCard } from '../components/StatusBlocks'
import {
  extractErrorMessage,
  fetchMaritimeAnomalies,
  fetchMaritimeCongestion,
  fetchMaritimeMap,
  fetchMaritimeSignals,
  fetchMaritimeSummary,
} from '../services/api'

const TOOLTIP_STYLE = {
  backgroundColor: '#111C2E',
  border: '1px solid #233554',
  borderRadius: '8px',
  color: '#F1F5F9',
  fontSize: '12px',
}

export function MaritimeMonitoringPage() {
  const [summary, setSummary] = useState(null)
  const [congestion, setCongestion] = useState([])
  const [mapData, setMapData] = useState({ points: [], geographic_area: null })
  const [activeTab, setActiveTab] = useState('waiting')
  const [rows, setRows] = useState({ items: [], total: 0, page: 1, page_size: 25 })
  const [loading, setLoading] = useState(true)
  const [tableLoading, setTableLoading] = useState(false)
  const [error, setError] = useState(null)

  const [filters, setFilters] = useState({
    category: 'ALL',
    risk_level: 'ALL',
    date_from: '',
    date_to: '',
    search: '',
    mapKind: 'all',
    page: 1,
  })

  useEffect(() => {
    Promise.all([
      fetchMaritimeSummary(),
      fetchMaritimeCongestion(),
      fetchMaritimeMap({ kind: filters.mapKind, limit: 350 }),
    ])
      .then(([sum, cong, mapRes]) => {
        setSummary(sum)
        setCongestion(cong.daily || [])
        setMapData(mapRes)
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    fetchMaritimeMap({
      kind: filters.mapKind,
      category: filters.category !== 'ALL' ? filters.category : undefined,
      limit: 350,
    })
      .then(setMapData)
      .catch(() => {})
  }, [filters.mapKind, filters.category])

  useEffect(() => {
    setTableLoading(true)
    const params = {
      date_from: filters.date_from || undefined,
      date_to: filters.date_to || undefined,
      search: filters.search || undefined,
      page: filters.page,
      page_size: 25,
    }
    const call =
      activeTab === 'waiting'
        ? fetchMaritimeSignals({
            ...params,
            category: filters.category !== 'ALL' ? filters.category : undefined,
            risk_level: filters.risk_level !== 'ALL' ? filters.risk_level : undefined,
          })
        : fetchMaritimeAnomalies({ ...params, method: 'ml' })

    call
      .then(setRows)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setTableLoading(false))
  }, [activeTab, filters])

  if (loading) return <LoadingState message="Chargement des signaux AIS de l'Agent 1..." />
  if (error) return <ErrorBanner error={error} />
  if (!summary) return null

  const m = summary.metrics || {}
  const totalPages = Math.max(1, Math.ceil((rows.total || 0) / 25))

  return (
    <div className="space-y-6">
      {/* KPIs Agent 1 */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Séquences d'attente"
          value={m.waiting_sequence_count?.toLocaleString('fr-FR')}
          subtitle={`at_anchor: ${summary.waiting_by_category?.at_anchor ?? 0} | moored: ${summary.waiting_by_category?.moored ?? 0}`}
          icon={Clock}
          accent="orange"
        />
        <KpiCard
          title="Anomalies Isolation Forest"
          value={m.anomaly_record_count?.toLocaleString('fr-FR')}
          subtitle={`${m.distinct_anomaly_vessels ?? 0} navires distincts signalés`}
          icon={AlertCircle}
          accent="red"
        />
        <KpiCard
          title="Heures de congestion"
          value={m.congestion_hour_count?.toLocaleString('fr-FR')}
          subtitle="Heures AIS analysées"
          icon={Anchor}
          accent="blue"
        />
        <KpiCard
          title="Navires observés (top attente)"
          value={summary.risk_indicators?.find((r) => r.indicator === 'unique_vessels_observed')?.value?.toLocaleString('fr-FR')}
          subtitle={`Qualité High : ${m.waiting_quality_levels?.High ?? 0}`}
          icon={Ship}
          accent="teal"
        />
      </div>

      {/* Carte Leaflet + Graphique congestion */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <SectionCard
          title="Carte maritime AIS (Ports LA / Long Beach)"
          subtitle={`${mapData.count} positions réelles affichées`}
          action={
            <select
              value={filters.mapKind}
              onChange={(e) => setFilters((f) => ({ ...f, mapKind: e.target.value }))}
              className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-1.5 text-xs text-[#F1F5F9]"
            >
              <option value="all">Attentes + Anomalies</option>
              <option value="waiting">Séquences d'attente uniquement</option>
              <option value="anomalies">Anomalies Isolation Forest</option>
            </select>
          }
        >
          <LeafletMap points={mapData.points} geographicArea={mapData.geographic_area} />
        </SectionCard>

        <SectionCard
          title="Congestion portuaire quotidienne"
          subtitle="Moyenne quotidienne des navires distincts & heures de forte activité"
        >
          <div className="h-[380px]">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={congestion}>
                <defs>
                  <linearGradient id="congGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#20B8A5" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#20B8A5" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fill: '#94A3B8', fontSize: 10 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Area
                  type="monotone"
                  dataKey="avg_distinct_vessels"
                  name="Navires distincts / h"
                  stroke="#20B8A5"
                  fill="url(#congGrad)"
                />
                <Area
                  type="monotone"
                  dataKey="high_activity_hours"
                  name="Heures forte activité"
                  stroke="#E5A33D"
                  fill="transparent"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      {/* Filtres & Tableaux */}
      <SectionCard
        title="Signaux & Anomalies détectés (Agent 1)"
        subtitle="Filtrer par type, niveau d'attente heuristique, date ou MMSI"
        action={
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => {
                setActiveTab('waiting')
                setFilters((f) => ({ ...f, page: 1 }))
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${
                activeTab === 'waiting'
                  ? 'bg-[#318CE7] border-[#318CE7] text-white'
                  : 'bg-[#111C2E] border-[#233554] text-slate-300'
              }`}
            >
              Séquences d'attente ({m.waiting_sequence_count})
            </button>
            <button
              type="button"
              onClick={() => {
                setActiveTab('anomalies')
                setFilters((f) => ({ ...f, page: 1 }))
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${
                activeTab === 'anomalies'
                  ? 'bg-[#318CE7] border-[#318CE7] text-white'
                  : 'bg-[#111C2E] border-[#233554] text-slate-300'
              }`}
            >
              Anomalies AIS ({m.anomaly_record_count})
            </button>
          </div>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 mb-4">
          <input
            type="text"
            placeholder="Rechercher MMSI ou navire..."
            value={filters.search}
            onChange={(e) => setFilters((f) => ({ ...f, search: e.target.value, page: 1 }))}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          />
          {activeTab === 'waiting' && (
            <>
              <select
                value={filters.category}
                onChange={(e) => setFilters((f) => ({ ...f, category: e.target.value, page: 1 }))}
                className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
              >
                <option value="ALL">Toutes catégories</option>
                <option value="at_anchor">Au mouillage (at_anchor)</option>
                <option value="moored">À quai (moored)</option>
                <option value="low_speed_other_status">Faible vitesse</option>
              </select>
              <select
                value={filters.risk_level}
                onChange={(e) => setFilters((f) => ({ ...f, risk_level: e.target.value, page: 1 }))}
                className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
              >
                <option value="ALL">Tous niveaux</option>
                <option value="Critique">Critique (&gt;=24h mouillage)</option>
                <option value="Élevé">Élevé (&gt;=12h)</option>
                <option value="Modéré">Modéré (4-12h)</option>
                <option value="Faible">Faible (&lt;4h)</option>
              </select>
            </>
          )}
          <input
            type="date"
            value={filters.date_from}
            onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value, page: 1 }))}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          />
          <input
            type="date"
            value={filters.date_to}
            onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value, page: 1 }))}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          />
        </div>

        {tableLoading ? (
          <LoadingState message="Filtrage des signaux AIS..." />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="uppercase text-slate-400 border-b border-[#233554]">
                  {activeTab === 'waiting' ? (
                    <tr>
                      <th className="py-2.5 pr-3">Navire / MMSI</th>
                      <th className="py-2.5 pr-3">Catégorie</th>
                      <th className="py-2.5 pr-3">Durée estimée</th>
                      <th className="py-2.5 pr-3">Niveau</th>
                      <th className="py-2.5 pr-3">Qualité AIS</th>
                      <th className="py-2.5 pr-3">Début (UTC)</th>
                      <th className="py-2.5">Coordonnées</th>
                    </tr>
                  ) : (
                    <tr>
                      <th className="py-2.5 pr-3">MMSI</th>
                      <th className="py-2.5 pr-3">Méthode</th>
                      <th className="py-2.5 pr-3">Score IF</th>
                      <th className="py-2.5 pr-3">SOG (nds)</th>
                      <th className="py-2.5 pr-3">Statut navigation</th>
                      <th className="py-2.5 pr-3">Horodatage</th>
                      <th className="py-2.5">Position</th>
                    </tr>
                  )}
                </thead>
                <tbody className="divide-y divide-[#233554]/60">
                  {rows.items.map((item) =>
                    activeTab === 'waiting' ? (
                      <tr key={item.signal_id} className="hover:bg-[#111C2E]/60">
                        <td className="py-2.5 pr-3 font-medium text-[#F1F5F9]">
                          {item.vessel_name || 'Inconnu'} <span className="text-slate-400">({item.mmsi})</span>
                        </td>
                        <td className="py-2.5 pr-3 text-[#20B8A5]">{item.waiting_category}</td>
                        <td className="py-2.5 pr-3 font-medium">{item.estimated_duration_hours} h</td>
                        <td className="py-2.5 pr-3"><SeverityBadge value={item.heuristic_wait_level} /></td>
                        <td className="py-2.5 pr-3"><SeverityBadge value={item.confidence_level} /></td>
                        <td className="py-2.5 pr-3 text-slate-300">{String(item.start_time || '').slice(0, 19)}</td>
                        <td className="py-2.5 text-slate-400 font-mono">
                          {item.latitude?.toFixed(3)}, {item.longitude?.toFixed(3)}
                        </td>
                      </tr>
                    ) : (
                      <tr key={item.signal_id} className="hover:bg-[#111C2E]/60">
                        <td className="py-2.5 pr-3 font-medium text-[#F1F5F9]">{item.mmsi}</td>
                        <td className="py-2.5 pr-3 text-[#E5A33D]">{(item.detection_methods || []).join(', ')}</td>
                        <td className="py-2.5 pr-3 font-mono">{Number(item.iforest_score).toFixed(4)}</td>
                        <td className="py-2.5 pr-3">{item.speed_over_ground ?? 'N/A'}</td>
                        <td className="py-2.5 pr-3 text-slate-300">{item.navigation_status || 'Inconnu'}</td>
                        <td className="py-2.5 pr-3 text-slate-300">{String(item.timestamp || '').slice(0, 19)}</td>
                        <td className="py-2.5 text-slate-400 font-mono">
                          {item.latitude?.toFixed(3)}, {item.longitude?.toFixed(3)}
                        </td>
                      </tr>
                    )
                  )}
                </tbody>
              </table>
            </div>

            <div className="mt-4 flex items-center justify-between text-xs text-slate-400">
              <span>
                Page {rows.page} / {totalPages} — {rows.total?.toLocaleString('fr-FR')} enregistrements
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={filters.page <= 1}
                  onClick={() => setFilters((f) => ({ ...f, page: Math.max(1, f.page - 1) }))}
                  className="px-3 py-1 rounded bg-[#111C2E] border border-[#233554] disabled:opacity-40"
                >
                  Précédent
                </button>
                <button
                  type="button"
                  disabled={filters.page >= totalPages}
                  onClick={() => setFilters((f) => ({ ...f, page: Math.min(totalPages, f.page + 1) }))}
                  className="px-3 py-1 rounded bg-[#111C2E] border border-[#233554] disabled:opacity-40"
                >
                  Suivant
                </button>
              </div>
            </div>
          </>
        )}
      </SectionCard>
    </div>
  )
}
