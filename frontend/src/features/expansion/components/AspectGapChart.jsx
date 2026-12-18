/**
 * AspectGapChart.jsx
 * Bar berkelompok: Lintang Bakso vs rata-rata kompetitor sekitar per aspek.
 * Menggunakan Recharts (adaptif terhadap resolvedTheme light/dark).
 */
import React from 'react';
import PropTypes from 'prop-types';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell,
} from 'recharts';
import { FiStar } from 'react-icons/fi';
import { useTheme } from '../../../hooks/useTheme';

export default function AspectGapChart({ aspectGap, loading }) {
  const { resolvedTheme } = useTheme();
  const isDark = resolvedTheme === 'dark';

  if (loading) {
    return <div className="h-48 bg-slate-100 dark:bg-slate-800 animate-pulse rounded-xl" />;
  }
  if (!aspectGap || aspectGap.length === 0) return null;

  const maxGapAspect = aspectGap.reduce((best, cur) => {
    const gap = cur.ours - cur.competitors;
    const bestGap = best.ours - best.competitors;
    return gap > bestGap ? cur : best;
  }, aspectGap[0]);

  const data = aspectGap.map((a) => ({
    name: a.label || a.aspect,
    'Lintang Bakso': Math.round(a.ours * 100),
    Kompetitor: Math.round(a.competitors * 100),
    isOpportunity: a.aspect === maxGapAspect.aspect,
  }));

  return (
    <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4 shadow-sm transition-colors">
      <div className="flex items-center justify-between mb-2">
        <p className="text-xs font-bold text-slate-600 dark:text-slate-300 uppercase tracking-wider">
          Celah Aspek vs Kompetitor
        </p>
        {maxGapAspect && (
          <span className="inline-flex items-center gap-1 text-[10px] bg-green-100 dark:bg-green-950/60 text-green-700 dark:text-green-300 font-semibold px-2 py-0.5 rounded-full">
            <FiStar className="w-3 h-3 fill-green-600 dark:fill-green-400 shrink-0" aria-hidden="true" />
            <span>Peluang: {maxGapAspect.label || maxGapAspect.aspect}</span>
          </span>
        )}
      </div>
      <ResponsiveContainer width="100%" height={160}>
        <BarChart data={data} barSize={12}>
          <CartesianGrid strokeDasharray="3 3" stroke={isDark ? '#334155' : '#e2e8f0'} />
          <XAxis dataKey="name" tick={{ fontSize: 10, fill: isDark ? '#cbd5e1' : '#475569' }} />
          <YAxis
            domain={[0, 100]}
            tick={{ fontSize: 10, fill: isDark ? '#94a3b8' : '#64748b' }}
            tickFormatter={(v) => `${v}%`}
          />
          <Tooltip
            formatter={(v) => `${v}%`}
            contentStyle={{
              backgroundColor: isDark ? '#0f172a' : '#ffffff',
              borderColor: isDark ? '#334155' : '#e2e8f0',
              color: isDark ? '#f1f5f9' : '#0f172a',
              borderRadius: '0.75rem',
              fontSize: '11px',
            }}
          />
          <Legend iconSize={8} wrapperStyle={{ fontSize: 10, color: isDark ? '#cbd5e1' : '#475569' }} />
          <Bar dataKey="Lintang Bakso" fill="#f97316" radius={[4, 4, 0, 0]}>
            {data.map((entry, i) => (
              <Cell key={i} fill={entry.isOpportunity ? '#22c55e' : '#f97316'} />
            ))}
          </Bar>
          <Bar dataKey="Kompetitor" fill="#94a3b8" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
      <p className="text-[10px] text-slate-400 dark:text-slate-500 mt-1">
        * Nilai = % sentimen positif per aspek. Bar hijau = aspek peluang terbesar.
      </p>
    </div>
  );
}

AspectGapChart.propTypes = {
  aspectGap: PropTypes.array,
  loading: PropTypes.bool,
};
