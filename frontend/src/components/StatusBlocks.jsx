import React from 'react'
import { AlertTriangle, Loader2 } from 'lucide-react'

export function LoadingState({ message = 'Chargement des données réelles...' }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-slate-400 gap-3">
      <Loader2 className="w-7 h-7 animate-spin text-[#318CE7]" />
      <p className="text-sm">{message}</p>
    </div>
  )
}

export function ErrorBanner({ error, missingFiles = [] }) {
  if (!error) return null
  return (
    <div className="bg-[#E05252]/10 border border-[#E05252]/40 rounded-xl p-4 text-sm text-[#F1F5F9] flex items-start gap-3">
      <AlertTriangle className="w-5 h-5 text-[#E05252] shrink-0 mt-0.5" />
      <div className="space-y-1">
        <p className="font-medium text-[#E05252]">Erreur ou ressource manquante</p>
        <p className="text-slate-200">{error}</p>
        {missingFiles.length > 0 && (
          <ul className="list-disc list-inside text-xs text-slate-300 mt-1">
            {missingFiles.map((f) => (
              <li key={f} className="font-mono">{f}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

export function SectionCard({ title, subtitle, action, children, className = '' }) {
  return (
    <div className={`bg-[#172438] border border-[#233554] rounded-xl p-5 shadow-card ${className}`}>
      {(title || action) && (
        <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
          <div>
            {title && <h2 className="text-base font-semibold text-[#F1F5F9]">{title}</h2>}
            {subtitle && <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </div>
  )
}
