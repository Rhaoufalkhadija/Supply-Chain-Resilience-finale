import React, { useEffect, useState } from 'react'
import { AlertTriangle, ShieldAlert } from 'lucide-react'
import { KpiCard } from '../components/KpiCard'
import { SeverityBadge } from '../components/SeverityBadge'
import { ErrorBanner, LoadingState, SectionCard } from '../components/StatusBlocks'
import { extractErrorMessage, fetchRisks } from '../services/api'

export function RiskManagementPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [filters, setFilters] = useState({
    severity: 'ALL',
    category: 'ALL',
    agent_id: 'ALL',
    search: '',
    page: 1,
  })

  useEffect(() => {
    setLoading(true)
    fetchRisks({
      severity: filters.severity !== 'ALL' ? filters.severity : undefined,
      category: filters.category !== 'ALL' ? filters.category : undefined,
      agent_id: filters.agent_id !== 'ALL' ? filters.agent_id : undefined,
      search: filters.search || undefined,
      page: filters.page,
      page_size: 25,
    })
      .then(setData)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [filters])

  if (error) return <ErrorBanner error={error} />
  if (loading && !data) return <LoadingState message="Centralisation des risques..." />
  if (!data) return null

  const counts = data.counts_by_severity || {}
  const ais = (data.counts_by_source || {}).agent1 || {}
  const pct = (x) => `${Math.round(x * 100)} %`
  const range = (level) => {
    const t = (data.risk_thresholds || []).find((r) => r.level === level)
    if (!t) return ''
    if (t.min <= 0) return `P < ${pct(t.max)}`
    if (t.max >= 1) return `P ≥ ${pct(t.min)}`
    return `P ${pct(t.min)}–${pct(t.max)}`
  }
  const matrix = data.risk_matrix || { probability_axes: [], impact_axes: [], cells: {} }
  const totalPages = Math.max(1, Math.ceil((data.total || 0) / 25))

  const cellColor = (pAxis, iAxis, count) => {
    if (count === 0) return 'bg-[#111C2E] text-slate-500 border-[#233554]'
    if (pAxis.startsWith('Critique') || (pAxis.startsWith('Élevé') && iAxis.startsWith('Majeur')))
      return 'bg-[#E05252]/25 text-[#E05252] border-[#E05252]/50 font-semibold'
    if (pAxis.startsWith('Élevé') || iAxis.startsWith('Majeur') || iAxis.startsWith('Significatif'))
      return 'bg-[#E5A33D]/20 text-[#E5A33D] border-[#E5A33D]/40 font-semibold'
    if (pAxis.startsWith('Modéré'))
      return 'bg-[#318CE7]/20 text-[#318CE7] border-[#318CE7]/40'
    return 'bg-[#16A36A]/15 text-[#16A36A] border-[#16A36A]/30'
  }

  return (
    <div className="space-y-6">
      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard title="Risques Critiques" value={counts.Critique ?? 0} subtitle={`Produits (Agent 3, ${range('Critique')}) · + ${ais.Critique ?? 0} attentes AIS ≥ 48 h`} icon={ShieldAlert} accent="red" />
        <KpiCard title="Risques Élevés" value={counts['Élevé'] ?? 0} subtitle={`Produits (Agent 3, ${range('Élevé')}) · + ${ais['Élevé'] ?? 0} attentes AIS 12–48 h`} icon={AlertTriangle} accent="orange" />
        <KpiCard title="Risques Modérés" value={counts['Modéré'] ?? 0} subtitle={`Produits (Agent 3, ${range('Modéré')})`} icon={ShieldAlert} accent="blue" />
        <KpiCard title="Risques Faibles" value={counts.Faible ?? 0} subtitle={`Produits (Agent 3, ${range('Faible')})`} icon={ShieldAlert} accent="green" />
      </div>

      {/* Matrice des risques 2D */}
      <SectionCard
        title="Matrice des risques (Probabilité vs Impact financier)"
        subtitle={matrix.note}
      >
        <div className="overflow-x-auto">
          <table className="w-full text-xs border-separate border-spacing-1.5">
            <thead>
              <tr>
                <th className="text-left text-slate-400 p-2">Probabilité \ Impact</th>
                {matrix.impact_axes.map((im) => (
                  <th key={im} className="text-center text-slate-300 p-2 font-medium">{im}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {matrix.probability_axes.map((pb) => (
                <tr key={pb}>
                  <td className="text-slate-300 font-medium p-2 whitespace-nowrap">{pb}</td>
                  {matrix.impact_axes.map((im) => {
                    const count = matrix.cells?.[pb]?.[im] ?? 0
                    return (
                      <td
                        key={im}
                        className={`text-center p-3 rounded-lg border ${cellColor(pb, im, count)}`}
                      >
                        {count} série{count > 1 ? 's' : ''}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* Registre des risques */}
      <SectionCard
        title="Registre centralisé des risques"
        subtitle="Aucune criticité artificielle : niveaux issus directement des règles Agent 3 et durées AIS Agent 1"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
          <div className="flex flex-wrap gap-1.5 sm:col-span-2 lg:col-span-4">
            {['ALL', 'Critique', 'Élevé', 'Modéré', 'Faible'].map((sev) => (
              <button
                key={sev}
                type="button"
                onClick={() => setFilters((f) => ({ ...f, severity: sev, page: 1 }))}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${
                  filters.severity === sev
                    ? 'bg-[#318CE7] border-[#318CE7] text-white'
                    : 'bg-[#111C2E] border-[#233554] text-slate-300'
                }`}
              >
                {sev === 'ALL' ? 'Tous les niveaux' : sev}
              </button>
            ))}
          </div>

          <input
            type="text"
            placeholder="Rechercher produit ou navire..."
            value={filters.search}
            onChange={(e) => setFilters((f) => ({ ...f, search: e.target.value, page: 1 }))}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          />

          <select
            value={filters.category}
            onChange={(e) => setFilters((f) => ({ ...f, category: e.target.value, page: 1 }))}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          >
            <option value="ALL">Toutes catégories</option>
            <option value="FOODS">FOODS</option>
            <option value="HOUSEHOLD">HOUSEHOLD</option>
            <option value="HOBBIES">HOBBIES</option>
            <option value="MARITIME">MARITIME (AIS)</option>
          </select>

          <select
            value={filters.agent_id}
            onChange={(e) => setFilters((f) => ({ ...f, agent_id: e.target.value, page: 1 }))}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          >
            <option value="ALL">Tous les agents</option>
            <option value="agent3">Agent 3 — Simulateur-Rupture</option>
            <option value="agent1">Agent 1 — Signaux Externes</option>
          </select>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="uppercase text-slate-400 border-b border-[#233554]">
              <tr>
                <th className="py-2.5 pr-3">Criticité</th>
                <th className="py-2.5 pr-3">Risque / Produit</th>
                <th className="py-2.5 pr-3">Catégorie</th>
                <th className="py-2.5 pr-3">Probabilité</th>
                <th className="py-2.5 pr-3">Impact estimé</th>
                <th className="py-2.5 pr-3">Date événement</th>
                <th className="py-2.5">Agent source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#233554]/60">
              {data.items.map((r) => (
                <tr key={r.risk_id} className="hover:bg-[#111C2E]/60">
                  <td className="py-2.5 pr-3"><SeverityBadge value={r.severity} /></td>
                  <td className="py-2.5 pr-3">
                    <div className="font-medium text-[#F1F5F9]">{r.title}</div>
                    <div className="text-[11px] text-slate-400">{r.series_id}</div>
                  </td>
                  <td className="py-2.5 pr-3 text-[#20B8A5]">{r.category}</td>
                  <td className="py-2.5 pr-3">
                    {r.probability != null ? `${(r.probability * 100).toFixed(1)}%` : 'Non disponible'}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-200">
                    {r.impact_value != null ? `${Number(r.impact_value).toFixed(2)} ${r.impact_unit}` : 'Non disponible'}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-400">{r.event_date || 'Aucune'}</td>
                  <td className="py-2.5 text-[#318CE7]">{r.agent}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex items-center justify-between text-xs text-slate-400">
          <span>Page {data.page} / {totalPages} — {data.total} risques</span>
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
      </SectionCard>
    </div>
  )
}
