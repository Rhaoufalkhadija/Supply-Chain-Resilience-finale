import React, { useEffect, useState } from 'react'
import { ArrowRight, Bot, GitBranch, Play, RefreshCw, Terminal } from 'lucide-react'
import { SeverityBadge } from '../components/SeverityBadge'
import { ErrorBanner, LoadingState, SectionCard } from '../components/StatusBlocks'
import {
  extractErrorMessage,
  fetchAgentsLogs,
  fetchAgentsStatus,
  fetchWorkflowHistory,
  fetchWorkflowStatus,
  runSingleAgent,
  runWorkflow,
} from '../services/api'

export function AgentsCenterPage() {
  const [agents, setAgents] = useState([])
  const [history, setHistory] = useState([])
  const [logs, setLogs] = useState([])
  const [activeRun, setActiveRun] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [agentActionMsg, setAgentActionMsg] = useState(null)
  const [runningAgentId, setRunningAgentId] = useState(null)

  const [wfForm, setWfForm] = useState({
    scenario: 'ais',
    delay_days: '',
    demand_multiplier: 1.0,
    n_runs: 100,
    service_target: 0.97,
    run_upstream: false,
  })

  const refreshAll = () => {
    Promise.all([fetchAgentsStatus(), fetchWorkflowHistory(15), fetchAgentsLogs({ limit: 40 })])
      .then(([ag, hist, lg]) => {
        setAgents(ag.agents || [])
        setHistory(hist.items || [])
        setLogs(lg.items || [])
        if (!activeRun && hist.items?.length) {
          setActiveRun(hist.items[0])
        }
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    refreshAll()
  }, [])

  // Polling non bloquant lorsqu'un workflow est pending/running
  useEffect(() => {
    if (!activeRun || !['pending', 'running'].includes(activeRun.status)) return
    const timer = setInterval(() => {
      fetchWorkflowStatus(activeRun.run_id)
        .then((updated) => {
          setActiveRun(updated)
          if (!['pending', 'running'].includes(updated.status)) {
            refreshAll()
          }
        })
        .catch(() => {})
    }, 1500)
    return () => clearInterval(timer)
  }, [activeRun?.run_id, activeRun?.status])

  const handleLaunchWorkflow = async (e) => {
    e.preventDefault()
    setError(null)
    try {
      const payload = {
        scenario: wfForm.scenario,
        delay_days: wfForm.delay_days !== '' ? Number(wfForm.delay_days) : null,
        demand_multiplier: Number(wfForm.demand_multiplier),
        n_runs: Number(wfForm.n_runs),
        service_target: Number(wfForm.service_target),
        run_upstream: wfForm.run_upstream,
        write: false,
      }
      const started = await runWorkflow(payload)
      const status = await fetchWorkflowStatus(started.run_id)
      setActiveRun(status)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleRunAgent = async (agentId) => {
    setError(null)
    setAgentActionMsg(null)
    setRunningAgentId(agentId)
    try {
      const res = await runSingleAgent(agentId)
      setAgentActionMsg(`Exécution ${agentId} terminée (${res.duration_ms ?? 0} ms).`)
      refreshAll()
    } catch (err) {
      setError(extractErrorMessage(err))
      refreshAll()
    } finally {
      setRunningAgentId(null)
    }
  }

  if (loading) return <LoadingState message="Chargement de l'orchestration multi-agents..." />

  const steps = activeRun?.steps || {}

  return (
    <div className="space-y-6">
      {error && <ErrorBanner error={error} />}
      {agentActionMsg && (
        <div className="bg-[#16A36A]/15 border border-[#16A36A]/40 rounded-xl p-3 text-xs text-[#F1F5F9]">
          {agentActionMsg}
        </div>
      )}

      {/* Cartes des 4 agents */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        {agents.map((ag) => (
          <div
            key={ag.agent_id}
            className="bg-[#172438] border border-[#233554] rounded-xl p-5 flex flex-col justify-between gap-4 shadow-card"
          >
            <div className="space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <div className="p-2 rounded-lg bg-[#318CE7]/15 border border-[#318CE7]/30 text-[#318CE7]">
                    <Bot className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-semibold text-[#F1F5F9]">{ag.name}</h3>
                    <p className="text-[11px] text-slate-400">{ag.french_name}</p>
                  </div>
                </div>
                <SeverityBadge value={ag.status} />
              </div>

              <div className="text-xs text-slate-400 space-y-1 pt-1">
                <div>Dernière exécution : <span className="text-slate-200">{ag.last_run ? String(ag.last_run).slice(0, 19) : 'Non disponible'}</span></div>
                {ag.agent_id === 'agent1' && ag.metrics && (
                  <div>Attentes : {ag.metrics.waiting_sequence_count} | Anomalies : {ag.metrics.anomaly_record_count}</div>
                )}
                {ag.agent_id === 'agent2' && ag.metrics && (
                  <div>{ag.metrics.model} | {ag.metrics.series_count} séries ({ag.metrics.horizon_days} j)</div>
                )}
                {ag.agent_id === 'agent3' && ag.metrics && (
                  <div>Fill rate : {(ag.metrics.portfolio_fill_rate * 100).toFixed(1)}% | Pertes : {ag.metrics.expected_lost_units?.toFixed(0)} u.</div>
                )}
                {ag.agent_id === 'agent4' && ag.metrics && (
                  <div>Actions : {ag.metrics.n_series_with_action}/{ag.metrics.n_series_analysed} | Stratégie : {ag.metrics.best_global_option?.option_id}</div>
                )}
              </div>

              {ag.missing_files?.length > 0 && (
                <div className="text-[11px] text-[#E5A33D] bg-[#E5A33D]/10 border border-[#E5A33D]/30 rounded p-2">
                  Fichiers bruts/modèles absents : {ag.missing_files.join(', ')} (outputs JSON actifs).
                </div>
              )}
            </div>

            <button
              type="button"
              disabled={runningAgentId === ag.agent_id}
              onClick={() => handleRunAgent(ag.agent_id)}
              className="w-full py-2 px-3 rounded-lg bg-[#111C2E] border border-[#233554] hover:border-[#318CE7] text-xs font-medium text-[#F1F5F9] flex items-center justify-center gap-2 transition-colors"
            >
              <Play className="w-3.5 h-3.5 text-[#318CE7]" />
              <span>{runningAgentId === ag.agent_id ? 'Exécution...' : 'Exécuter / Vérifier'}</span>
            </button>
          </div>
        ))}
      </div>

      {/* Visualisation du graphe LangGraph & Lancement Workflow Global */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <SectionCard
          title="Workflow Multi-Agents LangGraph (src/orchestrator/graph.py)"
          subtitle="Agent 1 & Agent 2 en parallèle → Agent 3 (SimPy) → condition risque >= Modéré → Agent 4 → Rapport"
          className="xl:col-span-2"
        >
          {/* Diagramme interactif d'état */}
          <div className="bg-[#111C2E] border border-[#233554] rounded-xl p-4 mb-5">
            <div className="flex flex-col md:flex-row items-center justify-between gap-3 text-xs">
              <div className="flex flex-col gap-2 w-full md:w-1/4">
                <div className="p-3 rounded-lg bg-[#172438] border border-[#233554]">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-semibold">1. Agent 1</span>
                    <SeverityBadge value={steps.agent1?.status || 'pending'} />
                  </div>
                  <div className="text-slate-400">Signaux AIS</div>
                </div>
                <div className="p-3 rounded-lg bg-[#172438] border border-[#233554]">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-semibold">2. Agent 2</span>
                    <SeverityBadge value={steps.agent2?.status || 'pending'} />
                  </div>
                  <div className="text-slate-400">Prévisions M5</div>
                </div>
              </div>

              <ArrowRight className="w-5 h-5 text-[#318CE7] rotate-90 md:rotate-0 shrink-0" />

              <div className="p-3 rounded-lg bg-[#172438] border border-[#233554] w-full md:w-1/4">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-semibold">3. Agent 3</span>
                  <SeverityBadge value={steps.agent3?.status || 'pending'} />
                </div>
                <div className="text-slate-400">Simulateur SimPy</div>
              </div>

              <ArrowRight className="w-5 h-5 text-[#318CE7] rotate-90 md:rotate-0 shrink-0" />

              <div className="p-3 rounded-lg bg-[#172438] border border-[#233554] w-full md:w-1/4">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-semibold">4. Agent 4</span>
                  <SeverityBadge value={steps.agent4?.status || 'pending'} />
                </div>
                <div className="text-slate-400">Optimiseur (si risque)</div>
              </div>

              <ArrowRight className="w-5 h-5 text-[#318CE7] rotate-90 md:rotate-0 shrink-0" />

              <div className="p-3 rounded-lg bg-[#172438] border border-[#233554] w-full md:w-1/6">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-semibold">Rapport</span>
                  <SeverityBadge value={steps.report?.status || 'pending'} />
                </div>
                <div className="text-slate-400">Synthèse MD</div>
              </div>
            </div>
          </div>

          {/* Formulaire de lancement global */}
          <form onSubmit={handleLaunchWorkflow} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
            <div>
              <label className="block text-slate-400 mb-1">Scénario</label>
              <select
                value={wfForm.scenario}
                onChange={(e) => setWfForm((f) => ({ ...f, scenario: e.target.value }))}
                className="w-full bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-[#F1F5F9]"
              >
                <option value="ais">ais (Signaux Agent 1)</option>
                <option value="ais_pire">ais_pire (Quartile haut)</option>
                <option value="stress_7j">stress_7j (+7 jours)</option>
                <option value="nominal">nominal (Sans retard)</option>
              </select>
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Retard fixe (j)</label>
              <input
                type="number"
                min="0"
                max="90"
                step="0.5"
                placeholder="Optionnel"
                value={wfForm.delay_days}
                onChange={(e) => setWfForm((f) => ({ ...f, delay_days: e.target.value }))}
                className="w-full bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-[#F1F5F9]"
              />
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Monte-Carlo (runs)</label>
              <input
                type="number"
                min="20"
                max="500"
                step="20"
                value={wfForm.n_runs}
                onChange={(e) => setWfForm((f) => ({ ...f, n_runs: e.target.value }))}
                className="w-full bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-[#F1F5F9]"
              />
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Cible de service</label>
              <input
                type="number"
                min="0.5"
                max="0.999"
                step="0.01"
                value={wfForm.service_target}
                onChange={(e) => setWfForm((f) => ({ ...f, service_target: e.target.value }))}
                className="w-full bg-[#111C2E] border border-[#233554] rounded-lg px-3 py-2 text-[#F1F5F9]"
              />
            </div>
            <div className="flex items-end">
              <button
                type="submit"
                disabled={['pending', 'running'].includes(activeRun?.status)}
                className="w-full flex items-center justify-center gap-2 bg-[#20B8A5] hover:bg-[#199687] disabled:opacity-50 text-[#0B1220] font-semibold py-2 px-4 rounded-lg transition-colors"
              >
                <GitBranch className="w-4 h-4" />
                <span>Lancer Workflow</span>
              </button>
            </div>
          </form>

          {activeRun && (
            <div className="mt-5 space-y-3">
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-300">
                  Run actif : <code className="font-mono text-[#318CE7]">{activeRun.run_id}</code>
                </span>
                <div className="flex items-center gap-2">
                  {activeRun.duration_ms && <span className="text-slate-400">{activeRun.duration_ms} ms</span>}
                  <SeverityBadge value={activeRun.status} />
                </div>
              </div>

              {activeRun.error && <ErrorBanner error={activeRun.error} />}

              {activeRun.logs?.length > 0 && (
                <div className="bg-[#0B1220] border border-[#233554] rounded-lg p-3 font-mono text-xs text-slate-300 space-y-1">
                  {activeRun.logs.map((line, i) => (
                    <div key={i}>&gt; {line}</div>
                  ))}
                </div>
              )}

              {activeRun.report_md && (
                <details className="bg-[#111C2E] border border-[#233554] rounded-lg p-3 text-xs">
                  <summary className="cursor-pointer font-semibold text-[#F1F5F9]">
                    Consulter le rapport final généré (Markdown)
                  </summary>
                  <pre className="mt-3 whitespace-pre-wrap text-slate-300 font-sans leading-relaxed max-h-72 overflow-y-auto">
                    {activeRun.report_md}
                  </pre>
                </details>
              )}
            </div>
          )}
        </SectionCard>

        {/* Historique des workflows */}
        <SectionCard
          title="Historique des exécutions"
          subtitle="Runs LangGraph & référence pré-calculée"
          action={
            <button type="button" onClick={refreshAll} className="p-1.5 rounded bg-[#111C2E] border border-[#233554] text-slate-300">
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          }
        >
          <div className="space-y-2.5 max-h-96 overflow-y-auto">
            {history.map((h) => (
              <button
                key={h.run_id}
                type="button"
                onClick={() => setActiveRun(h)}
                className={`w-full text-left p-3 rounded-lg border text-xs transition-colors ${
                  activeRun?.run_id === h.run_id
                    ? 'bg-[#318CE7]/15 border-[#318CE7]/50'
                    : 'bg-[#111C2E] border-[#233554] hover:border-[#318CE7]/40'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-[#F1F5F9] truncate">
                    {h.run_id === 'baseline_output' ? 'Référence pré-calculée' : h.params?.scenario || 'Workflow'}
                  </span>
                  <SeverityBadge value={h.status} />
                </div>
                <div className="text-slate-400 mt-1">
                  {h.created_at?.slice(0, 19)} {h.duration_ms ? `• ${h.duration_ms} ms` : ''}
                </div>
              </button>
            ))}
          </div>
        </SectionCard>
      </div>

      {/* Journaux techniques */}
      <SectionCard
        title="Journaux d'exécution des agents"
        subtitle="Traces d'appels, erreurs de fichiers manquants et simulations"
      >
        <div className="overflow-x-auto max-h-72 overflow-y-auto">
          <table className="w-full text-xs text-left">
            <thead className="uppercase text-slate-400 border-b border-[#233554] sticky top-0 bg-[#172438]">
              <tr>
                <th className="py-2 pr-3">Horodatage</th>
                <th className="py-2 pr-3">Agent</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Statut</th>
                <th className="py-2 pr-3">Durée</th>
                <th className="py-2">Message</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#233554]/60">
              {logs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-4 text-center text-slate-400">
                    Aucun log applicatif enregistré pour cette session.
                  </td>
                </tr>
              ) : (
                logs.map((lg) => (
                  <tr key={lg.id} className="hover:bg-[#111C2E]/60">
                    <td className="py-2 pr-3 text-slate-400 whitespace-nowrap">{String(lg.timestamp).slice(0, 19)}</td>
                    <td className="py-2 pr-3 font-medium text-[#318CE7]">{lg.agent_id}</td>
                    <td className="py-2 pr-3">{lg.action}</td>
                    <td className="py-2 pr-3"><SeverityBadge value={lg.status} /></td>
                    <td className="py-2 pr-3 text-slate-400">{lg.duration_ms != null ? `${lg.duration_ms} ms` : '-'}</td>
                    <td className="py-2 text-slate-200">{lg.message}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  )
}
