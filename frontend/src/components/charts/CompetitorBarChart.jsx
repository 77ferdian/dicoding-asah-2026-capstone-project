import React from 'react';
import PropTypes from 'prop-types';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts';
import { FiStar } from 'react-icons/fi';
import { useTheme } from '../../hooks/useTheme';

export default function CompetitorBarChart({ mainBusiness, competitors = [] }) {
  const { resolvedTheme } = useTheme();
  const isDark = resolvedTheme === 'dark';

  const allBusinesses = [
    { ...mainBusiness, isMain: true },
    ...competitors.map((c) => ({ ...c, isMain: false })),
  ];

  const chartData = allBusinesses.map((b) => {
    const rawName = String(b.name || '');
    const shortName = rawName.length > 26 ? `${rawName.slice(0, 24)}…` : rawName;
    return {
      name: rawName,
      shortName,
      positiveRatio: b.positivePercentage || 0,
      rating: b.rating || 0,
      totalReviews: b.totalReviews || 0,
      isMain: b.isMain,
    };
  });

  const chartHeight = Math.max(280, chartData.length * 52);

  const CustomTooltip = ({ active, payload }) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload;
      return (
        <div className="bg-slate-900 dark:bg-slate-800 border border-slate-700 text-white text-xs px-3.5 py-2.5 rounded-xl shadow-lg space-y-1">
          <p className="font-bold flex items-center gap-1.5">
            {data.name} {data.isMain && <span className="text-[10px] text-orange-400 font-semibold">(Lintang Bakso)</span>}
          </p>
          <p className="text-emerald-400">● Kepuasan Positif: {data.positiveRatio}%</p>
          <p className="text-amber-400 flex items-center gap-1.5">
            <FiStar className="w-3 h-3 fill-amber-400 text-amber-400 shrink-0" aria-hidden="true" />
            <span>Rating Google Maps: {data.rating} / 5.0</span>
          </p>
          <p className="text-slate-300">Total Ulasan: {data.totalReviews}</p>
        </div>
      );
    }
    return null;
  };

  return (
    <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200/80 dark:border-slate-800 shadow-xs transition-colors">
      <div className="mb-4">
        <h3 className="text-base font-bold text-slate-900 dark:text-white">Perbandingan Rasio Kepuasan Pelanggan (%)</h3>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Persentase ulasan bernada positif dibandingkan kompetitor kuliner sejenis
        </p>
      </div>

      <div className="w-full" style={{ height: `${chartHeight}px` }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={chartData}
            layout="vertical"
            margin={{ top: 10, right: 30, left: 10, bottom: 5 }}
            barCategoryGap="24%"
          >
            <CartesianGrid
              strokeDasharray="3 3"
              horizontal={false}
              stroke={isDark ? '#334155' : '#e2e8f0'}
            />
            <XAxis
              type="number"
              domain={[0, 100]}
              axisLine={false}
              tickLine={false}
              tick={{ fill: isDark ? '#94a3b8' : '#64748b', fontSize: 11 }}
              unit="%"
            />
            <YAxis
              type="category"
              dataKey="shortName"
              axisLine={false}
              tickLine={false}
              interval={0}
              width={185}
              tick={{ fill: isDark ? '#cbd5e1' : '#475569', fontSize: 12, fontWeight: 600 }}
            />
            <Tooltip content={<CustomTooltip />} />
            <Bar dataKey="positiveRatio" barSize={20} radius={[0, 8, 8, 0]}>
              {chartData.map((entry, index) => (
                <Cell
                  key={`cell-${index}`}
                  fill={entry.isMain ? '#ea580c' : '#3b82f6'}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-4 flex items-center justify-center gap-6 text-xs font-semibold text-slate-600 dark:text-slate-300">
        <span className="flex items-center gap-2">
          <span className="w-3 h-3 rounded-full bg-orange-600 inline-block"></span>
          Lintang Bakso (Bisnis Anda)
        </span>
        <span className="flex items-center gap-2">
          <span className="w-3 h-3 rounded-full bg-blue-500 inline-block"></span>
          Kompetitor Sekitar
        </span>
      </div>
    </div>
  );
}

CompetitorBarChart.propTypes = {
  mainBusiness: PropTypes.object,
  competitors: PropTypes.array,
};
