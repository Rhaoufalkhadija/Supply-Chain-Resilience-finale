import React, { useEffect, useState } from 'react'
import { CheckCircle2, DollarSign, Play, ShieldCheck, Sparkles, TrendingUp } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { KpiCard } from '../components/KpiCard'
import { SeverityBadge } from '../components/SeverityBadge'
import { ErrorBanner, LoadingState, SectionCard } from '../components/StatusBlocks'
import {
  extractErrorMessage,
  fetchRecommendations,
  simulateStrategy,
  validateStrategy,
} from '../services/api'

const TOOLTIP_STYLE = {
  backgroundColor: '#111C2E',
  border: '1px solid #233554',
  borderRadius: '8px',
  color: '#F1F5F9',
  fontSize: '12px',
}

export function RecommendationsPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [simResult, setSimResult] = useState(null)
  const [simulatingId, setSimulatingId] = useState(null)
  const [validatingId, setValidatingId] = useState(null)
  const [toast, setToast] = useState(null)

  const [filters, setFilters] = useState({
    family: 'ALL',
    category: 'ALL',
    action_only: true,
    search: '',
    page: 1,
  })

  const loadData = () => {
    fetchRecommendations({
      family: filters.family !== 'ALL' ? filters.family : undefined,
      category: filters.category !== 'ALL' ? filters.category : undefined,
      action_only: filters.action_only,
      search: filters.search || undefined,
      page: filters.page,
      page_size: 25,
    })
      .then(setData)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    loadData()
  }, [filters])

  const handleSimulate = async (optionId, seriesId = null) => {
    setError(null)
    const key = `${optionId}_${seriesId || 'global'}`
    setSimulatingId(key)
    try {
      const res = await simulateStrategy({
        option_id: optionId,
        series_id: seriesId,
        scenario: 'ais',
        n_runs: 100,
      })
      setSimResult(res)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSimulatingId(null)
    }
  }

  const handleValidate = async (seriesId, optionId) => {
    setError(null)
    setValidatingId(seriesId)
    try {
      await validateStrategy(seriesId, {
        option_id: optionId,
        notes: 'Validé depuis AI Recommendations (aucune action externe déclenchée).',
      })
      setToast(`Recommandation ${optionId} validée et enregistrée pour ${seriesId}.`)
      loadData()
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setValidatingId(null)
    }
  }

  if (loading && !data) return <LoadingState message="Chargement des recommandations de l'Agent 4..." />
  if (!data) return <ErrorBanner error={error || 'Données Agent 4 indisponibles.'} />

  const s = data.summary || {}
  const best = s.best_global_option || {}
  const totalPages = Math.max(1, Math.ceil((data.total || 0) / 25))

  return (
    <div className="space-y-6">
      {error && <ErrorBanner error={error} />}
      {toast && (
        <div className="bg-[#16A36A]/15 border border-[#16A36A]/40 rounded-xl p-3 text-xs text-[#F1F5F9] flex items-center justify-between">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-[#16A36A]" /> {toast}
          </span>
          <button type="button" onClick={() => setToast(null)} className="text-slate-400 hover:text-white">
            Fermer
          </button>
        </div>
      )}

      {/* KPIs Agent 4 */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Meilleure stratégie globale"
          value={best.label}
          subtitle={`Taux de service : ${(best.fill_rate * 100).toFixed(1)}% | Coût : ${best.cost_total?.toFixed(0)} u.m.`}
          icon={Sparkles}
          accent="teal"
        />
        <KpiCard
          title="Actions ciblées recommandées"
          value={s.n_series_with_action}
          unit={`/ ${s.n_series_analysed} séries`}
          subtitle={`${data.validated_count || 0} validée(s) en base`}
          icon={ShieldCheck}
          accent="blue"
        />
        <KpiCard
          title="Unités perdues évitées"
          value={s.expected_lost_units_avoided?.toFixed(1)}
          unit="unités"
          subtitle={`${s.expected_lost_units_before?.toFixed(0)} → ${s.expected_lost_units_after?.toFixed(0)} u.`}
          icon={TrendingUp}
          accent="green"
        />
        <KpiCard
          title="Coût total attendu"
          value={`${s.total_cost_after?.toFixed(0)} u.m.`}
          subtitle={`Avant : ${s.total_cost_before?.toFixed(0)} u.m. (actions : ${s.strategy_spend?.toFixed(0)} u.m.)`}
          icon={DollarSign}
          accent="orange"
        />
      </div>

      {/* Comparaison des 9 stratégies Agent 4 */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <SectionCard
          title="Comparaison des coûts & taux de service (Agent 4)"
          subtitle={`Application uniforme de chaque stratégie sur les ${data.summary?.n_series_analysed ?? data.strategy_comparison?.[0]?.n_series ?? ""} séries à risque`}
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.strategy_comparison}>
                <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                <XAxis dataKey="option_id" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend />
                <Bar dataKey="cost_holding" stackId="a" name="Possession" fill="#318CE7" />
                <Bar dataKey="cost_stockout" stackId="a" name="Rupture" fill="#E05252" />
                <Bar dataKey="cost_strategy" stackId="a" name="Prime stratégie" fill="#E5A33D" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Catalogue des stratégies (Simulation SimPy directe)"
          subtitle="Tester n'importe quelle stratégie sur l'ensemble des séries à risque avec l'Agent 3"
        >
          <div className="overflow-x-auto max-h-72 overflow-y-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-400 border-b border-[#233554] sticky top-0 bg-[#172438]">
                <tr>
                  <th className="py-2 pr-2">Stratégie</th>
                  <th className="py-2 pr-2">Service</th>
                  <th className="py-2 pr-2">Coût total</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#233554]/60">
                {data.strategy_comparison.map((st) => (
                  <tr key={st.option_id} className="hover:bg-[#111C2E]/60">
                    <td className="py-2 pr-2">
                      <div className="font-medium text-[#F1F5F9]">{st.option_label}</div>
                      <div className="text-[11px] text-slate-400">{st.family_label} • {st.n_meeting_target}/{st.n_series} à la cible</div>
                    </td>
                    <td className="py-2 pr-2 text-[#20B8A5] font-medium">{(st.fill_rate * 100).toFixed(1)}%</td>
                    <td className="py-2 pr-2">{st.cost_total.toFixed(0)} u.m.</td>
                    <td className="py-2">
                      <button
                        type="button"
                        disabled={simulatingId === `${st.option_id}_global`}
                        onClick={() => handleSimulate(st.option_id, null)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#318CE7]/20 border border-[#318CE7]/40 text-[#318CE7] hover:bg-[#318CE7] hover:text-white transition-colors"
                      >
                        <Play className="w-3 h-3" />
                        <span>{simulatingId === `${st.option_id}_global` ? 'SimPy...' : 'Simulate Strategy'}</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      </div>

      {/* Résultat interactif Simulate Strategy */}
      {simResult && (
        <SectionCard
          title={`Résultat SimPy (Agent 3) — ${simResult.option.label}`}
          subtitle={`Périmètre : ${simResult.scope.series_id || `${simResult.scope.n_series} séries à risque`} | ${simResult.scope.n_runs} réplications | Calculé en ${simResult.duration_ms} ms`}
        >
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs mb-4">
            <div className="p-3 rounded-lg bg-[#111C2E] border border-[#233554]">
              <div className="text-slate-400">Taux de service (Avant → Après)</div>
              <div className="font-semibold text-[#20B8A5] mt-1">
                {(simResult.before.fill_rate * 100).toFixed(2)}% → {(simResult.after.fill_rate * 100).toFixed(2)}%
              </div>
            </div>
            <div className="p-3 rounded-lg bg-[#111C2E] border border-[#233554]">
              <div className="text-slate-400">Unités perdues évitées</div>
              <div className="font-semibold text-[#16A36A] mt-1">{simResult.lost_units_avoided.toFixed(2)} u.</div>
            </div>
            <div className="p-3 rounded-lg bg-[#111C2E] border border-[#233554]">
              <div className="text-slate-400">Coût total (Avant → Après)</div>
              <div className="font-semibold text-[#F1F5F9] mt-1">
                {simResult.before.cost_total.toFixed(2)} → {simResult.after.cost_total.toFixed(2)} u.m.
              </div>
            </div>
            <div className="p-3 rounded-lg bg-[#111C2E] border border-[#233554]">
              <div className="text-slate-400">Gain net</div>
              <div className={`font-semibold mt-1 ${simResult.net_gain >= 0 ? 'text-[#16A36A]' : 'text-[#E5A33D]'}`}>
                {simResult.net_gain >= 0 ? '+' : ''}{simResult.net_gain.toFixed(2)} u.m.
              </div>
            </div>
          </div>

          {simResult.stock_paths?.length > 0 && (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={simResult.stock_paths}>
                  <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                  <XAxis dataKey="date" tick={{ fill: '#94A3B8', fontSize: 10 }} tickFormatter={(v) => v.slice(5)} />
                  <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend />
                  <Line type="monotone" dataKey="before_mean" name="Sans action (S0)" stroke="#E05252" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="after_mean" name={simResult.option.id} stroke="#16A36A" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </SectionCard>
      )}

      {/* Recommandations par série + Validate Strategy */}
      <SectionCard
        title="Recommandations par série & Validation"
        subtitle="La validation enregistre votre décision en base locale sans déclencher d'action fournisseur externe"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
          <input
            type="text"
            placeholder="Rechercher série ou SKU..."
            value={filters.search}
            onChange={(e) => setFilters((f) => ({ ...f, search: e.target.value, page: 1 }))}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          />
          <select
            value={filters.family}
            onChange={(e) => setFilters((f) => ({ ...f, family: e.target.value, page: 1 }))}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          >
            <option value="ALL">Toutes familles</option>
            <option value="S1">S1 — Stock de sécurité</option>
            <option value="S2">S2 — Fournisseur alternatif</option>
            <option value="S3">S3 — Changement d'itinéraire</option>
            <option value="S4">S4 — Accélération livraisons</option>
          </select>
          <select
            value={filters.category}
            onChange={(e) => setFilters((f) => ({ ...f, category: e.target.value, page: 1 }))}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          >
            <option value="ALL">Toutes catégories</option>
            <option value="FOODS">FOODS</option>
            <option value="HOUSEHOLD">HOUSEHOLD</option>
            <option value="HOBBIES">HOBBIES</option>
          </select>
          <label className="inline-flex items-center gap-2 text-xs text-slate-300 px-3 py-2 bg-[#111C2E] border border-[#233554] rounded-lg cursor-pointer">
            <input
              type="checkbox"
              checked={filters.action_only}
              onChange={(e) => setFilters((f) => ({ ...f, action_only: e.target.checked, page: 1 }))}
              className="accent-[#318CE7]"
            />
            <span>Uniquement actions actives</span>
          </label>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="uppercase text-slate-400 border-b border-[#233554]">
              <tr>
                <th className="py-2.5 pr-3">Série</th>
                <th className="py-2.5 pr-3">Stratégie recommandée</th>
                <th className="py-2.5 pr-3">Justification</th>
                <th className="py-2.5 pr-3">Service (Avant → Après)</th>
                <th className="py-2.5 pr-3">Gain (u.m.)</th>
                <th className="py-2.5">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#233554]/60">
              {data.items.map((r) => (
                <tr key={r.series_id} className="hover:bg-[#111C2E]/60">
                  <td className="py-2.5 pr-3">
                    <div className="font-medium text-[#F1F5F9]">{r.series_id}</div>
                    <div className="text-[11px] text-slate-400">{r.cat_id} • {r.store_id}</div>
                  </td>
                  <td className="py-2.5 pr-3">
                    <div className="font-medium text-[#20B8A5]">{r.recommended_label}</div>
                    {r.validated && <SeverityBadge value="validated" label="Validée" />}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-300 max-w-xs">{r.reason}</td>
                  <td className="py-2.5 pr-3 whitespace-nowrap">
                    {(r.fill_rate_before * 100).toFixed(1)}% →{' '}
                    <span className="text-[#16A36A] font-medium">{(r.fill_rate_after * 100).toFixed(1)}%</span>
                  </td>
                  <td className={`py-2.5 pr-3 font-medium ${r.gain >= 0 ? 'text-[#16A36A]' : 'text-[#E5A33D]'}`}>
                    {r.gain >= 0 ? '+' : ''}{r.gain.toFixed(2)}
                  </td>
                  <td className="py-2.5">
                    <div className="flex flex-wrap gap-1.5">
                      <button
                        type="button"
                        disabled={simulatingId === `${r.recommended_option}_${r.series_id}`}
                        onClick={() => handleSimulate(r.recommended_option, r.series_id)}
                        className="px-2.5 py-1 rounded bg-[#111C2E] border border-[#318CE7]/50 text-[#318CE7] hover:bg-[#318CE7] hover:text-white transition-colors"
                      >
                        Simulate Strategy
                      </button>
                      <button
                        type="button"
                        disabled={validatingId === r.series_id || r.validated}
                        onClick={() => handleValidate(r.series_id, r.recommended_option)}
                        className="px-2.5 py-1 rounded bg-[#16A36A]/20 border border-[#16A36A]/40 text-[#16A36A] hover:bg-[#16A36A] hover:text-white disabled:opacity-40 transition-colors"
                      >
                        {r.validated ? 'Validée' : 'Validate Strategy'}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex items-center justify-between text-xs text-slate-400">
          <span>Page {data.page} / {totalPages} — {data.total} recommandations</span>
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

      {/* Limites documentées */}
      <SectionCard title="Hypothèses et limites de l'optimiseur (Agent 4)">
        <ul className="list-disc list-inside space-y-1 text-xs text-slate-300">
          {(data.limitations || []).map((l, idx) => (
            <li key={idx}>{l}</li>
          ))}
        </ul>
      </SectionCard>
    </div>
  )
}
