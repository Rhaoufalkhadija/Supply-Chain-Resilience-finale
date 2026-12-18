import React, { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, Database, FileWarning } from 'lucide-react'
import { KpiCard } from '../components/KpiCard'
import { SeverityBadge } from '../components/SeverityBadge'
import { ErrorBanner, LoadingState, SectionCard } from '../components/StatusBlocks'
import { extractErrorMessage, fetchDataSources } from '../services/api'

export function DataSourcesPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetchDataSources()
      .then(setData)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <LoadingState message="Audit des sources de données et modèles..." />
  if (error) return <ErrorBanner error={error} />
  if (!data) return null

  const { summary, sources } = data

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <KpiCard
          title="Fichiers suivis"
          value={summary.total_tracked}
          subtitle="Sources brutes, modèles & contrats"
          icon={Database}
          accent="blue"
        />
        <KpiCard
          title="Fichiers disponibles"
          value={summary.available_count}
          subtitle="Exploitables immédiatement par l'application"
          icon={CheckCircle2}
          accent="green"
        />
        <KpiCard
          title="Fichiers volumineux manquants"
          value={summary.missing_count}
          subtitle="À ajouter manuellement si réentraînement / recalcul brut"
          icon={FileWarning}
          accent="orange"
        />
      </div>

      {summary.missing_count > 0 && (
        <SectionCard
          title="Identification des fichiers manquants (Datasets & Modèles volumineux)"
          subtitle="L'application fonctionne sur les outputs pré-calculés. Ajoutez ces fichiers uniquement pour relancer les pipelines amont."
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-400 border-b border-[#233554]">
                <tr>
                  <th className="py-2.5 pr-3">Fichier attendu</th>
                  <th className="py-2.5 pr-3">Emplacement</th>
                  <th className="py-2.5 pr-3">Agent dépendant</th>
                  <th className="py-2.5 pr-3">Rôle</th>
                  <th className="py-2.5">Comment l'ajouter</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#233554]/60">
                {summary.missing_files.map((f) => (
                  <tr key={f.path} className="hover:bg-[#111C2E]/60">
                    <td className="py-2.5 pr-3 font-medium text-[#E5A33D] flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                      <span>{f.name}</span>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-300">{f.path}</td>
                    <td className="py-2.5 pr-3 text-[#318CE7]">{f.dependent_agent}</td>
                    <td className="py-2.5 pr-3 text-slate-300">{f.role}</td>
                    <td className="py-2.5 text-slate-400">{f.add_instructions || 'Voir REQUIRED_FILES.md'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      )}

      {sources.map((src) => (
        <SectionCard
          key={src.id}
          title={src.name}
          subtitle={`${src.description} (${src.data_type})`}
          action={<SeverityBadge value={src.status.startsWith('Opérationnel') ? 'Disponible' : 'Manquant'} label={src.status} />}
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-400 border-b border-[#233554]">
                <tr>
                  <th className="py-2.5 pr-3">Fichier</th>
                  <th className="py-2.5 pr-3">Statut</th>
                  <th className="py-2.5 pr-3">Enregistrements</th>
                  <th className="py-2.5 pr-3">Taille</th>
                  <th className="py-2.5 pr-3">Dernière MAJ (UTC)</th>
                  <th className="py-2.5">Rôle</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#233554]/60">
                {src.files.map((f) => (
                  <tr key={f.path} className="hover:bg-[#111C2E]/60">
                    <td className="py-2.5 pr-3">
                      <div className="font-medium text-[#F1F5F9]">{f.name}</div>
                      <div className="text-[11px] font-mono text-slate-400">{f.path}</div>
                    </td>
                    <td className="py-2.5 pr-3">
                      <SeverityBadge value={f.available ? 'Disponible' : 'Manquant'} label={f.status} />
                    </td>
                    <td className="py-2.5 pr-3">
                      {f.record_count != null ? f.record_count.toLocaleString('fr-FR') : 'Non disponible'}
                    </td>
                    <td className="py-2.5 pr-3">
                      {f.size_mb != null ? `${f.size_mb} Mo` : 'Non disponible'}
                    </td>
                    <td className="py-2.5 pr-3 text-slate-400">
                      {f.last_updated_utc ? String(f.last_updated_utc).slice(0, 19) : 'Non disponible'}
                    </td>
                    <td className="py-2.5 text-slate-300">{f.role}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      ))}
    </div>
  )
}
