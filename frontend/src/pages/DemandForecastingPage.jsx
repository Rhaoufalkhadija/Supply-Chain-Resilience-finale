import React, { useEffect, useState } from 'react'
import { BarChart3, Calendar, Info, Layers, TrendingUp } from 'lucide-react'
import {
  Area,
  AreaChart,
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
  fetchForecastOverview,
  fetchForecastProducts,
  fetchProductForecast,
} from '../services/api'

const TOOLTIP_STYLE = {
  backgroundColor: '#111C2E',
  border: '1px solid #233554',
  borderRadius: '8px',
  color: '#F1F5F9',
  fontSize: '12px',
}

export function DemandForecastingPage() {
  const [overview, setOverview] = useState(null)
  const [products, setProducts] = useState([])
  const [selectedSeries, setSelectedSeries] = useState('')
  const [detail, setDetail] = useState(null)
  const [category, setCategory] = useState('ALL')
  const [store, setStore] = useState('ALL')
  const [search, setSearch] = useState('')
  const [horizon, setHorizon] = useState(28)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetchForecastOverview()
      .then((res) => {
        setOverview(res)
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    fetchForecastProducts({
      category: category !== 'ALL' ? category : undefined,
      store: store !== 'ALL' ? store : undefined,
      search: search || undefined,
      page: 1,
      page_size: 100,
    })
      .then((res) => {
        setProducts(res.items || [])
        if (res.items?.length && (!selectedSeries || !res.items.some((p) => p.series_id === selectedSeries))) {
          setSelectedSeries(res.items[0].series_id)
        }
      })
      .catch((err) => setError(extractErrorMessage(err)))
  }, [category, store, search])

  useEffect(() => {
    if (!selectedSeries) return
    fetchProductForecast(selectedSeries, horizon)
      .then(setDetail)
      .catch((err) => setError(extractErrorMessage(err)))
  }, [selectedSeries, horizon])

  if (loading) return <LoadingState message="Chargement des prévisions M5 (Agent 2)..." />
  if (error) return <ErrorBanner error={error} />
  if (!overview) return null

  const { metadata, summary, category_forecasts, daily_by_category, model_metrics, runtime_status, filters } = overview
  const selectedModel = model_metrics?.models?.find((m) => m.selected) || {}

  return (
    <div className="space-y-6">
      {!runtime_status?.model_file_available && (
        <div className="bg-[#318CE7]/10 border border-[#318CE7]/30 rounded-xl p-4 flex items-start gap-3 text-xs text-slate-200">
          <Info className="w-4 h-4 text-[#318CE7] shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold text-[#F1F5F9]">Mode lecture des prévisions validées :</span>{' '}
            {runtime_status.note} (fichier attendu pour inférence directe :{' '}
            <code className="font-mono text-[#20B8A5]">{runtime_status.expected_model_path}</code>).
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Modèle sélectionné"
          value={metadata.model}
          subtitle={`600 séries M5 (${metadata.scope})`}
          icon={Layers}
          accent="blue"
        />
        <KpiCard
          title="Demande totale prévue"
          value={summary.total_predicted_sales?.toLocaleString('fr-FR')}
          unit="unités (28 j)"
          subtitle={`Moyenne : ${summary.average_daily_predicted_sales} / jour`}
          icon={TrendingUp}
          accent="teal"
        />
        <KpiCard
          title="Période de prévision"
          value={`${metadata.forecast_horizon_days} j`}
          subtitle={`${metadata.forecast_start} → ${metadata.forecast_end}`}
          icon={Calendar}
          accent="green"
        />
        <KpiCard
          title="Performance RF (Validation)"
          value={selectedModel.mae}
          unit="MAE"
          subtitle={`RMSE : ${selectedModel.rmse} | WAPE : ${selectedModel.wape_percent}%`}
          icon={BarChart3}
          accent="orange"
        />
      </div>

      {/* Sélecteur produit + courbe */}
      <SectionCard
        title="Prévision par produit / série"
        subtitle="Sélectionner une catégorie, un magasin et une série M5"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 mb-5">
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          >
            <option value="ALL">Toutes catégories</option>
            {filters.categories.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>

          <select
            value={store}
            onChange={(e) => setStore(e.target.value)}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          >
            <option value="ALL">Tous magasins</option>
            {filters.stores.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>

          <input
            type="text"
            placeholder="Filtrer série / SKU..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          />

          <select
            value={selectedSeries}
            onChange={(e) => setSelectedSeries(e.target.value)}
            className="bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs text-[#F1F5F9]"
          >
            {products.map((p) => (
              <option key={p.series_id} value={p.series_id}>
                {p.item_id} ({p.store}) — {p.total_predicted_sales.toFixed(1)} u.
              </option>
            ))}
          </select>

          <div className="flex items-center gap-2 bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-xs">
            <span className="text-slate-400 whitespace-nowrap">Horizon : {horizon}j</span>
            <input
              type="range"
              min="7"
              max="28"
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value))}
              className="w-full accent-[#318CE7]"
            />
          </div>
        </div>

        {detail && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-[#111C2E] border border-[#233554]">
                <div className="text-slate-400">Série</div>
                <div className="font-semibold text-[#F1F5F9] truncate">{detail.series_id}</div>
              </div>
              <div className="p-3 rounded-lg bg-[#111C2E] border border-[#233554]">
                <div className="text-slate-400">Total prévu ({detail.horizon_days} j)</div>
                <div className="font-semibold text-[#20B8A5]">{detail.total_predicted_sales} unités</div>
              </div>
              <div className="p-3 rounded-lg bg-[#111C2E] border border-[#233554]">
                <div className="text-slate-400">Moyenne / jour</div>
                <div className="font-semibold text-[#F1F5F9]">
                  {detail.average_daily_sales} u. (cat: {detail.category_average_daily_sales?.toFixed(2) ?? 'N/A'})
                </div>
              </div>
              <div className="p-3 rounded-lg bg-[#111C2E] border border-[#233554]">
                <div className="text-slate-400">Prix unitaire (M5)</div>
                <div className="font-semibold text-[#F1F5F9]">
                  {detail.sell_price != null ? `${detail.sell_price} $` : 'Non disponible'}
                </div>
              </div>
            </div>

            {!detail.historical_actuals_available && (
              <p className="text-xs text-slate-400 italic">{detail.historical_actuals_note}</p>
            )}

            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={detail.forecasts}>
                  <defs>
                    <linearGradient id="prodGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#20B8A5" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#20B8A5" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                  <XAxis dataKey="date" tick={{ fill: '#94A3B8', fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                  <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Area
                    type="monotone"
                    dataKey="predicted_sales"
                    name="Demande prévue"
                    stroke="#20B8A5"
                    strokeWidth={2}
                    fill="url(#prodGrad)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </SectionCard>

      {/* Comparaison par catégorie + Métriques modèles */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <SectionCard
          title="Prévisions quotidiennes par catégorie"
          subtitle="FOODS, HOUSEHOLD et HOBBIES"
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={daily_by_category}>
                <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fill: '#94A3B8', fontSize: 10 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend />
                <Line type="monotone" dataKey="FOODS" stroke="#318CE7" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="HOUSEHOLD" stroke="#20B8A5" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="HOBBIES" stroke="#E5A33D" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Performances des modèles (Validation récursive 28 j)"
          subtitle={model_metrics.source}
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-400 border-b border-[#233554]">
                <tr>
                  <th className="py-2.5 pr-3">Modèle</th>
                  <th className="py-2.5 pr-3">MAE</th>
                  <th className="py-2.5 pr-3">RMSE</th>
                  <th className="py-2.5 pr-3">WAPE</th>
                  <th className="py-2.5 pr-3">RMSSE</th>
                  <th className="py-2.5">Bias</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#233554]/60">
                {model_metrics.models.map((m) => (
                  <tr key={m.model} className={m.selected ? 'bg-[#318CE7]/10' : ''}>
                    <td className="py-2.5 pr-3 font-medium text-[#F1F5F9]">
                      {m.model}{' '}
                      {m.selected && <SeverityBadge value="ready" label="Sélectionné" />}
                    </td>
                    <td className="py-2.5 pr-3">{m.mae}</td>
                    <td className="py-2.5 pr-3">{m.rmse}</td>
                    <td className="py-2.5 pr-3">{m.wape_percent}%</td>
                    <td className="py-2.5 pr-3 text-slate-400">
                      {m.rmsse !== null ? m.rmsse : 'Non disponible'}
                    </td>
                    <td className="py-2.5 text-slate-400">
                      {m.bias !== null ? m.bias : 'Non disponible'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-4 h-36">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={category_forecasts}>
                <CartesianGrid stroke="#233554" strokeDasharray="3 3" />
                <XAxis dataKey="category" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="total_predicted_sales" name="Total 28 j" fill="#318CE7" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>
    </div>
  )
}
