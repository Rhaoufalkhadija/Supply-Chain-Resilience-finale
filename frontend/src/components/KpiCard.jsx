import React from 'react'

export function KpiCard({ title, value, unit, subtitle, icon: Icon, accent = 'blue', badge }) {
  const accentMap = {
    blue: 'text-[#318CE7] bg-[#318CE7]/15 border-[#318CE7]/30',
    teal: 'text-[#20B8A5] bg-[#20B8A5]/15 border-[#20B8A5]/30',
    green: 'text-[#16A36A] bg-[#16A36A]/15 border-[#16A36A]/30',
    orange: 'text-[#E5A33D] bg-[#E5A33D]/15 border-[#E5A33D]/30',
    red: 'text-[#E05252] bg-[#E05252]/15 border-[#E05252]/30',
  }

  return (
    <div className="bg-[#172438] border border-[#233554] rounded-xl p-5 shadow-card hover:border-[#318CE7]/50 transition-colors">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{title}</p>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-semibold text-[#F1F5F9] tabular-nums">
              {value !== null && value !== undefined ? value : 'Non disponible'}
            </span>
            {unit && <span className="text-xs text-slate-400">{unit}</span>}
          </div>
        </div>
        {Icon && (
          <div className={`p-2.5 rounded-lg border ${accentMap[accent] || accentMap.blue}`}>
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
      {(subtitle || badge) && (
        <div className="mt-3 pt-3 border-t border-[#233554]/70 flex items-center justify-between gap-2 text-xs text-slate-400">
          <span className="truncate">{subtitle}</span>
          {badge}
        </div>
      )}
    </div>
  )
}
