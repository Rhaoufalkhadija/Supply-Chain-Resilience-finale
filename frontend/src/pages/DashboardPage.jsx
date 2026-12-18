import React, { useEffect, useState } from 'react'
import {
  Anchor,
  Boxes,
  PackageX,
  ShieldAlert,
  Sparkles,
  TrendingUp,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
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
import { extractErrorMessage, fetchDashboardSummary } from '../services/api'

const RISK_COLORS = {
  Critique: '#E05252',
  Élevé: '#E5A33D',
  Modéré: '#318CE7',
  Faible: '#16A36A',
}

const TOOLTIP_STYLE = {
  backgroundColor: '#111C2E',
  border: '1px solid #233554',
  borderRadius: '8px',
  color: '#F1F5F9',
  fontSize: '12px',
}

export function DashboardPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetchDashboardSummary()
      .then(setData)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <LoadingState message="Chargement de la synthèse Supply Chain..." />
  if (error) return <ErrorBanner error={error} />
  if (!data) return null

  const { kpis, charts, recent_alerts, ai_insights } = data

  return (
    <div className="space-y-6">
      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        <KpiCard
          title="Total Inventory"
          value={kpis.total_inventory?.value?.toLocaleString('fr-FR')}
          unit={kpis.total_inventory?.unit}
          subtitle={kpis.total_inventory?.note}
          icon={Boxes}
          accent="blue"
        />
        <KpiCard
          title="Forecasted Demand"
          value={kpis.forecasted_demand?.value?.toLocaleString('fr-FR')}
          unit={kpis.forecasted_demand?.unit}
          subtitle={`Moyenne : ${kpis.forecasted_demand?.daily_avg ?? 'Non disponible'} unités / jour`}
          icon={TrendingUp}
          accent="teal"
        />
        <KpiCard
          title="Active Risks"
          value={kpis.active_risks?.value}
          unit={kpis.active_risks?.unit}
          subtitle={`Dont ${kpis.active_risks?.high_or_critical ?? 0} Élevé / Critique`}
          icon={ShieldAlert}
          accent="orange"
        />
        <KpiCard
          title="Detected Maritime Signals"
          value={kpis.detected_maritime_signals?.value?.toLocaleString('fr-FR')}
          unit={kpis.detected_maritime_signals?.unit}
          subtitle={`${kpis.detected_maritime_signals?.anomalies?.toLocaleString('fr-FR') ?? 0} anomalies Isolation Forest`}
          icon={Anchor}
          accent="blue"
        />
        <KpiCard
          title="Potential Stockouts"
          value={kpis.potential_stockouts?.value?.toLocaleString('fr-FR')}
          unit={kpis.potential_stockouts?.unit}
          subtitle={`Revenu à risque : ${kpis.potential_stockouts?.revenue_at_risk ?? 0} $`}
          icon={PackageX}
          accent="red"
        />
        <KpiCard
          title="Active Recommendations"
          value={kpis.active_recommendations?.value}
          unit={kpis.active_recommendations?.unit}
          subtitle={`${kpis.active_recommendations?.validated ?? 0} validée(s) par l'utilisateur`}
          icon={Sparkles}
          accent="green"
        />
      </div>

      {/* AI Insights */}
      <SectionCard
        title="AI Insights — Synthèse Décisionnelle Multi-Agents"
        subtitle="Synthèse générée à partir des sorties réelles des 4 agents"
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
          <div className="bg-[#111C2E] border border-[#233554] rounded-lg p-4">
            <div className="text-xs font-semibold text-[#318CE7] uppercase mb-1.5">Surveillance Maritime (Agent 1)</div>
            <p className="text-slate-200 leading-relaxed">{ai_insights.maritime_headline}</p>
          </div>
          <div className="bg-[#111C2E] border border-[#233554] rounded-lg p-4">
            <div className="text-xs font-semibold text-[#E5A33D] uppercase mb-1.5">Risques &amp; Ruptures (Agent 3)</div>
            <p className="text-slate-200 leading-relaxed">{ai_insights.risk_headline}</p>
          </div>
          <div className="bg-[#111C2E] border border-[#233554] rounded-lg p-4">
            <div className="text-xs font-semibold text-[#16A36A] uppercase mb-1.5">Optimisation Contingence (Agent 4)</div>
            <p className="text-slate-200 leading-relaxed">{ai_insights.recommendation_headline}</p>
          </div>
        </div>
        {ai_insights.gemini?.enabled && ai_insights.gemini?.text && (
          <div className="mt-4 p-4 rounded-lg bg-[#318CE7]/10 border border-[#318CE7]/30 text-sm text-slate-200">
            <span className="text-xs font-semibold text-[#318CE7] block mb-1">
              Explication Gemini ({ai_insights.gemini.provider})
            </span>
            {ai_insights.gemini.text}
          </div>
        )}
      </SectionCard>

      {/* Row 1 Charts: Demand & Stock */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <SectionCard
          title="Évolution de la demande prévue (Agent 2)"
          subtitle="Horizon 28 jours agrégé sur 600 séries M5"
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.demand_evolution}>
                <defs>
                  <linearGradient id="demGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#318CE7" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#318CE7" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fill: '#94A3B8', fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Area
                  type="monotone"
                  dataKey="total_predicted_sales"
                  name="Ventes prévues"
                  stroke="#318CE7"
                  strokeWidth={2}
                  fill="url(#demGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Évolution des stocks"
          subtitle={charts.stock_evolution_source}
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.stock_evolution}>
                <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fill: '#94A3B8', fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="nominal_mean"
                  name="Nominal"
                  stroke="#20B8A5"
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="scenario_mean"
                  name="Scénario perturbé"
                  stroke="#E5A33D"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      {/* Row 2 Charts: Risk distribution, Alert history, Maritime disruptions */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <SectionCard title="Répartition des risques (Agent 3)" subtitle="600 séries simulées">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.risk_distribution}>
                <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                <XAxis dataKey="level" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="count" name="Séries" radius={[6, 6, 0, 0]}>
                  {charts.risk_distribution.map((entry) => (
                    <Cell key={entry.level} fill={RISK_COLORS[entry.level] || '#318CE7'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard title="Historique des alertes AIS" subtitle="Heures de forte activité par mois">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.alert_history}>
                <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                <XAxis dataKey="month" tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="high_activity_hours" name="Heures congestion" fill="#E5A33D" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard title="Perturbations maritimes (Agent 1)" subtitle="Indicateurs clés observés">
          <div className="space-y-2.5">
            {charts.maritime_disruptions.map((item) => (
              <div
                key={item.indicator}
                className="flex items-center justify-between p-2.5 rounded-lg bg-[#111C2E] border border-[#233554] text-xs"
              >
                <span className="text-slate-300 truncate pr-2">{item.label}</span>
                <span className="font-semibold text-[#F1F5F9] whitespace-nowrap">
                  {Number(item.value).toLocaleString('fr-FR')} {item.unit}
                </span>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      {/* Recent Alerts Table */}
      <SectionCard
        title="Recent Alerts"
        subtitle="Alertes réelles issues de l'Agent 1 (attentes longues au mouillage) et de l'Agent 3 (séries à risque Élevé/Critique)"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-slate-400 border-b border-[#233554]">
              <tr>
                <th className="py-2.5 pr-4">Source</th>
                <th className="py-2.5 pr-4">Criticité</th>
                <th className="py-2.5 pr-4">Alerte</th>
                <th className="py-2.5 pr-4">Détail</th>
                <th className="py-2.5">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#233554]/60">
              {recent_alerts.map((alert) => (
                <tr key={alert.id} className="hover:bg-[#111C2E]/60">
                  <td className="py-2.5 pr-4 text-xs text-[#318CE7] font-medium whitespace-nowrap">{alert.source}</td>
                  <td className="py-2.5 pr-4"><SeverityBadge value={alert.severity} /></td>
                  <td className="py-2.5 pr-4 font-medium text-[#F1F5F9]">{alert.title}</td>
                  <td className="py-2.5 pr-4 text-slate-300 text-xs">{alert.detail}</td>
                  <td className="py-2.5 text-slate-400 text-xs whitespace-nowrap">{alert.date || 'Non disponible'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  )
}
