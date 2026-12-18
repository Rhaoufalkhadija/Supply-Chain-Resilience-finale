import React from 'react'

const STYLES = {
  Critique: 'bg-[#E05252]/15 text-[#E05252] border-[#E05252]/30',
  Élevé: 'bg-[#E5A33D]/15 text-[#E5A33D] border-[#E5A33D]/30',
  Modéré: 'bg-[#318CE7]/15 text-[#318CE7] border-[#318CE7]/30',
  Faible: 'bg-[#16A36A]/15 text-[#16A36A] border-[#16A36A]/30',
  High: 'bg-[#16A36A]/15 text-[#16A36A] border-[#16A36A]/30',
  Medium: 'bg-[#E5A33D]/15 text-[#E5A33D] border-[#E5A33D]/30',
  Low: 'bg-[#E05252]/15 text-[#E05252] border-[#E05252]/30',
  Disponible: 'bg-[#16A36A]/15 text-[#16A36A] border-[#16A36A]/30',
  Manquant: 'bg-[#E05252]/15 text-[#E05252] border-[#E05252]/30',
  completed: 'bg-[#16A36A]/15 text-[#16A36A] border-[#16A36A]/30',
  ready: 'bg-[#16A36A]/15 text-[#16A36A] border-[#16A36A]/30',
  running: 'bg-[#318CE7]/15 text-[#318CE7] border-[#318CE7]/30',
  pending: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  skipped: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
  failed: 'bg-[#E05252]/15 text-[#E05252] border-[#E05252]/30',
  warning: 'bg-[#E5A33D]/15 text-[#E5A33D] border-[#E5A33D]/30',
  error: 'bg-[#E05252]/15 text-[#E05252] border-[#E05252]/30',
  success: 'bg-[#16A36A]/15 text-[#16A36A] border-[#16A36A]/30',
  validated: 'bg-[#20B8A5]/15 text-[#20B8A5] border-[#20B8A5]/30',
}

export function SeverityBadge({ value, label }) {
  const cls = STYLES[value] || 'bg-slate-700/40 text-slate-300 border-slate-600'
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {label || value || 'Non disponible'}
    </span>
  )
}
