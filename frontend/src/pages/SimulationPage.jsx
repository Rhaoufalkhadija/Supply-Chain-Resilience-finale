import React, { useEffect, useState } from 'react'
import { Boxes, Play, RotateCcw, ShieldAlert } from 'lucide-react'
import {
  Area,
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
  fetchInventorySummary,
  fetchSimulationById,
  fetchSimulationHistory,
  runSimulation,
} from '../services/api'

const TOOLTIP_STYLE = {
  backgroundColor: '#111C2E',
  border: '1px solid #233554',
  borderRadius: '8px',
  color: '#F1F5F9',
  fontSize: '12px',
}

export function SimulationPage() {
  const [baseline, setBaseline] = useState(null)
  const [history, setHistory] = useState([])
  const [activeSim, setActiveSim] = useState(null)
  const [loading, setLoading] = useState(true)
  const [simulating, setSimulating] = useState(false)
  const [error, setError] = useState(null)

  const [form, setForm] = useState({
    scenario: 'ais',
    delay_days: '',
    cat_id: 'ALL',
    series_id: '',
    demand_multiplier: 1.0,
    n_runs: 100,
    useCustomStock: false,
    initial_stock_override: '',
  })

  useEffect(() => {
    Promise.all([fetchInventorySummary(), fetchSimulationHistory(10)])
      .then(([inv, hist]) => {
        setBaseline(inv)
        setHistory(hist.items || [])
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  const handleRun = async (e) => {
    e.preventDefault()
    setError(null)
    setSimulating(true)
    try {
      const payload = {
        scenario: form.scenario,
        delay_days: form.scenario === 'custom' || form.delay_days !== '' ? Number(form.delay_days || 14) : null,
        cat_id: form.cat_id,
        series_id: form.series_id.trim() || null,
        demand_multiplier: Number(form.demand_multiplier),
        n_runs: Number(form.n_runs),
        initial_stock_override:
          form.useCustomStock && form.initial_stock_override !== ''
            ? Number(form.initial_stock_override)
            : null,
      }
      const res = await runSimulation(payload)
      setActiveSim(res)
      const hist = await fetchSimulationHistory(10)
      setHistory(hist.items || [])
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSimulating(false)
    }
  }

  const handleLoadHistory = async (simId) => {
    setError(null)
    try {
      const sim = await fetchSimulationById(simId)
      setActiveSim(sim)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  if (loading) return <LoadingState message="Chargement du moteur de simulation SimPy (Agent 3)..." />
  if (!baseline) return <ErrorBanner error={error || 'Données Agent 3 indisponibles.'} />

  const currentMetrics = activeSim?.metrics || baseline.metrics
  const currentSeries = activeSim?.series_results || (baseline.stockout_signals || []).slice(0, 50)
  const stockPaths = activeSim?.stock_paths || []

  return (
    <div className="space-y-6">
      {error && <ErrorBanner error={error} />}

      {/* Formulaire de scénario */}
      <SectionCard
        title="Configuration du scénario de perturbation (SimPy — Agent 3)"
        subtitle="Utilise exactement le moteur SimPy et la politique (s, S) de l'Agent 3. Les paramètres natifs restent les valeurs par défaut."
      >
        <form onSubmit={handleRun} className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
          <div>
            <label className="block text-slate-400 mb-1.5">Type de scénario</label>
            <select
              value={form.scenario}
              onChange={(e) => setForm((f) => ({ ...f, scenario: e.target.value }))}
              className="w-full bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-[#F1F5F9]"
            >
              {baseline.available_scenarios.map((s) => (
                <option key={s.id} value={s.id}>{s.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-slate-400 mb-1.5">Retard personnalisé (jours)</label>
            <input
              type="number"
              min="0"
              max="90"
              step="0.5"
              placeholder={form.scenario === 'custom' ? 'Ex: 14' : 'Optionnel (remplace scénario)'}
              value={form.delay_days}
              onChange={(e) => setForm((f) => ({ ...f, delay_days: e.target.value }))}
              className="w-full bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-[#F1F5F9]"
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1.5">Catégorie M5</label>
            <select
              value={form.cat_id}
              onChange={(e) => setForm((f) => ({ ...f, cat_id: e.target.value }))}
              className="w-full bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-[#F1F5F9]"
            >
              <option value="ALL">Toutes catégories (600 séries)</option>
              <option value="FOODS">FOODS (200 séries)</option>
              <option value="HOUSEHOLD">HOUSEHOLD (200 séries)</option>
              <option value="HOBBIES">HOBBIES (200 séries)</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-400 mb-1.5">Série spécifique (optionnel)</label>
            <input
              type="text"
              placeholder="Ex: FOODS_3_191_WI_2_evaluation"
              value={form.series_id}
              onChange={(e) => setForm((f) => ({ ...f, series_id: e.target.value }))}
              className="w-full bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-[#F1F5F9]"
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1.5">Multiplicateur demande</label>
            <input
              type="number"
              min="0.1"
              max="5"
              step="0.1"
              value={form.demand_multiplier}
              onChange={(e) => setForm((f) => ({ ...f, demand_multiplier: e.target.value }))}
              className="w-full bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-[#F1F5F9]"
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1.5">Réplications Monte-Carlo (n_runs)</label>
            <input
              type="number"
              min="20"
              max="500"
              step="20"
              value={form.n_runs}
              onChange={(e) => setForm((f) => ({ ...f, n_runs: e.target.value }))}
              className="w-full bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-[#F1F5F9]"
            />
          </div>

          <div className="flex flex-col justify-end">
            <label className="inline-flex items-center gap-2 text-slate-300 cursor-pointer mb-2">
              <input
                type="checkbox"
                checked={form.useCustomStock}
                onChange={(e) => setForm((f) => ({ ...f, useCustomStock: e.target.checked }))}
                className="accent-[#318CE7]"
              />
              <span>Personnaliser le stock initial (couche adaptateur)</span>
            </label>
            {form.useCustomStock && (
              <input
                type="number"
                min="0"
                placeholder="Stock initial total (unités)"
                value={form.initial_stock_override}
                onChange={(e) => setForm((f) => ({ ...f, initial_stock_override: e.target.value }))}
                className="w-full bg-[#111C2E] border border-[#E5A33D]/50 rounded-lg px-3 py-2 text-[#F1F5F9]"
              />
            )}
          </div>

          <div className="flex items-end gap-2">
            <button
              type="submit"
              disabled={simulating}
              className="w-full flex items-center justify-center gap-2 bg-[#318CE7] hover:bg-[#2574C7] disabled:opacity-50 text-white font-medium py-2.5 px-4 rounded-lg transition-colors"
            >
              <Play className="w-4 h-4" />
              <span>{simulating ? 'Simulation SimPy...' : 'Lancer la simulation'}</span>
            </button>
            {activeSim && (
              <button
                type="button"
                onClick={() => setActiveSim(null)}
                title="Revenir au contrat de référence Agent 3"
                className="p-2.5 rounded-lg bg-[#111C2E] border border-[#233554] text-slate-300 hover:text-white"
              >
                <RotateCcw className="w-4 h-4" />
              </button>
            )}
          </div>
        </form>

        {activeSim?.parameters?.assumptions_mode === 'custom_override' && (
          <div className="mt-3 text-xs text-[#E5A33D] bg-[#E5A33D]/10 border border-[#E5A33D]/30 rounded-lg px-3 py-2">
            Mode personnalisé actif : stock initial simulé = {activeSim.parameters.simulated_initial_stock_total} u.
            (hypothèse native Agent 3 = {activeSim.parameters.native_initial_stock_total} u.).
          </div>
        )}
      </SectionCard>

      {/* KPIs résultats */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Taux de service portefeuille"
          value={`${(currentMetrics.portfolio_fill_rate * 100).toFixed(2)}%`}
          subtitle={`P10 : ${(currentMetrics.portfolio_fill_rate_p10 * 100).toFixed(2)}% | Retard moyen : ${currentMetrics.mean_simulated_delay_days?.toFixed(2)} j`}
          icon={Boxes}
          accent="teal"
        />
        <KpiCard
          title="Demande non satisfaite"
          value={currentMetrics.expected_lost_units?.toFixed(1)}
          unit="unités perdues"
          subtitle={`Nominal sans retard : ${currentMetrics.expected_lost_units_baseline?.toFixed(1)} u.`}
          icon={ShieldAlert}
          accent="red"
        />
        <KpiCard
          title="Probabilité moyenne de rupture"
          value={`${(currentMetrics.mean_p_stockout * 100).toFixed(1)}%`}
          subtitle={`Nominal : ${(currentMetrics.mean_p_stockout_baseline * 100).toFixed(1)}%`}
          icon={ShieldAlert}
          accent="orange"
        />
        <KpiCard
          title="Revenu à risque"
          value={`${currentMetrics.expected_revenue_at_risk?.toFixed(2)} $`}
          subtitle={`${currentMetrics.n_series} séries simulées (${activeSim ? 'Simulation active' : 'Référence Agent 3'})`}
          icon={Boxes}
          accent="blue"
        />
      </div>

      {/* Courbe d'évolution du stock SimPy */}
      <SectionCard
        title="Évolution quotidienne du stock (Scénario vs Nominal)"
        subtitle={
          stockPaths.length > 0
            ? `Trajectoires SimPy enregistrées sur : ${(activeSim?.parameters?.tracked_series_for_curve || []).join(', ')}`
            : 'Lancez une simulation ci-dessus pour tracer les courbes journalières SimPy (moyenne & intervalle P10-P90).'
        }
      >
        {stockPaths.length > 0 ? (
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={stockPaths}>
                <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fill: '#94A3B8', fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend />
                <Line type="monotone" dataKey="nominal_mean" name="Nominal (moyenne)" stroke="#16A36A" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="scenario_mean" name="Scénario perturbé (moy.)" stroke="#E5A33D" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="scenario_p10" name="Scénario P10 (bas)" stroke="#E05252" strokeDasharray="4 4" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="py-10 text-center text-xs text-slate-400">
            Les sorties pré-calculées contiennent les métriques agrégées des 600 séries. Cliquez sur « Lancer la simulation » pour calculer et afficher les trajectoires journalières SimPy.
          </div>
        )}
      </SectionCard>

      {/* Table des ruptures + historique */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <SectionCard
          title="Séries les plus exposées aux ruptures"
          subtitle="Dates potentielles de première rupture (P10 / Médiane P50 / P90)"
          className="xl:col-span-2"
        >
          <div className="overflow-x-auto max-h-96 overflow-y-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-400 border-b border-[#233554] sticky top-0 bg-[#172438]">
                <tr>
                  <th className="py-2.5 pr-3">Série</th>
                  <th className="py-2.5 pr-3">Risque</th>
                  <th className="py-2.5 pr-3">P(rupture)</th>
                  <th className="py-2.5 pr-3">Unités perdues</th>
                  <th className="py-2.5 pr-3">Fill Rate</th>
                  <th className="py-2.5">Rupture P50</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#233554]/60">
                {currentSeries.slice(0, 50).map((s) => (
                  <tr key={s.series_id} className="hover:bg-[#111C2E]/60">
                    <td className="py-2 pr-3 font-medium text-[#F1F5F9]">{s.series_id}</td>
                    <td className="py-2 pr-3"><SeverityBadge value={s.risk_level} /></td>
                    <td className="py-2 pr-3">{(s.p_stockout * 100).toFixed(1)}%</td>
                    <td className="py-2 pr-3 text-[#E5A33D]">{s.lost_units_mean?.toFixed(2)}</td>
                    <td className="py-2 pr-3">{(s.fill_rate * 100).toFixed(2)}%</td>
                    <td className="py-2 text-slate-300">{s.stockout_date_p50 || 'Aucune'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        <SectionCard title="Historique des simulations" subtitle="Conservé en base SQLite">
          {history.length === 0 ? (
            <p className="text-xs text-slate-400 py-6">Aucune simulation lancée depuis l'interface pour l'instant.</p>
          ) : (
            <div className="space-y-2.5 max-h-96 overflow-y-auto">
              {history.map((h) => (
                <button
                  key={h.simulation_id}
                  type="button"
                  onClick={() => handleLoadHistory(h.simulation_id)}
                  className="w-full text-left p-3 rounded-lg bg-[#111C2E] border border-[#233554] hover:border-[#318CE7] text-xs transition-colors"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#F1F5F9]">
                      {h.scenario} {h.delay_days != null ? `(${h.delay_days}j)` : ''}
                    </span>
                    <span className="text-[#20B8A5]">{(h.portfolio_fill_rate * 100).toFixed(1)}% service</span>
                  </div>
                  <div className="text-slate-400 mt-1">
                    {h.cat_id} • {h.n_series} séries • {h.n_runs} runs • {h.duration_ms} ms
                  </div>
                </button>
              ))}
            </div>
          )}
        </SectionCard>
      </div>
    </div>
  )
}
