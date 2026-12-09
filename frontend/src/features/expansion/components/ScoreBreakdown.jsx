/**
 * ScoreBreakdown.jsx
 * Bar horizontal per komponen skor + bobot + tooltip cara hitung singkat.
 */
import React from 'react';
import PropTypes from 'prop-types';
import { FiInfo } from 'react-icons/fi';

export default function ScoreBreakdown({ breakdown, loading }) {
  if (loading) {
    return (
      <div className="space-y-3 animate-pulse">
        {[1, 2, 3, 4, 5].map((i) => (
          <div key={i} className="h-8 bg-slate-100 dark:bg-slate-800 rounded-lg" />
        ))}
      </div>
    );
  }
  if (!breakdown || breakdown.length === 0) return null;

  return (
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4 space-y-3 shadow-sm transition-colors">
        <p className="text-xs font-bold text-slate-600 dark:text-slate-300 uppercase tracking-wider">
          Rincian Skor per Komponen
        </p>
        {breakdown.map((item) => {
          const tooltipText = item.description
            ? `${item.description} (Bobot: ${(item.weight * 100).toFixed(0)}%)`
            : `Bobot: ${(item.weight * 100).toFixed(0)}%`;

          return (
            <div key={item.key}>
              <div className="flex justify-between items-center text-xs mb-1 gap-2">
                  <span className="font-medium text-slate-700 dark:text-slate-200 flex items-center gap-1" title={tooltipText}>
                    <span>{item.label}</span>
                    <span className="text-slate-400 dark:text-slate-500 text-[10px]">({(item.weight * 100).toFixed(0)}%)</span>
                    {item.description && (
                      <button
                        type="button"
                        aria-label={`Info perhitungan ${item.label}: ${item.description}`}
                        title={tooltipText}
                        className="text-slate-400 hover:text-indigo-500 focus:outline-none"
                      >
                        <FiInfo className="text-xs" />
                      </button>
                    )}
                  </span>
                  <span className="font-bold text-slate-800 dark:text-slate-100">{item.score}</span>
              </div>
              <div
                className="w-full bg-slate-100 dark:bg-slate-800 rounded-full h-2.5"
                role="progressbar"
                aria-valuenow={item.score}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-label={`${item.label}: ${item.score} dari 100`}
              >
                <div
                  className="h-2.5 rounded-full transition-all duration-500"
                  style={{
                    width: `${item.score}%`,
                    backgroundColor:
                      item.score >= 75
                        ? '#22c55e'
                        : item.score >= 60
                          ? '#84cc16'
                          : item.score >= 40
                            ? '#eab308'
                            : '#ef4444',
                  }}
                />
              </div>
            </div>
          );
        })}
      </div>
      );
}

      ScoreBreakdown.propTypes = {
        breakdown: PropTypes.array,
      loading: PropTypes.bool,
};
