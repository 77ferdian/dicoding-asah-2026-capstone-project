/**
 * WeightEditor.jsx
 * Panel opsional untuk mengubah bobot penilaian skor lokasi secara real-time.
 */
import React, { useState } from 'react';
import PropTypes from 'prop-types';
import { FiSliders, FiRotateCcw, FiChevronDown, FiChevronUp } from 'react-icons/fi';
import { DEFAULT_WEIGHTS } from '../api/expansionApi';

const WEIGHT_FIELDS = [
  { key: 'demand', label: 'Potensi Permintaan' },
  { key: 'competitorPressure', label: 'Tekanan Kompetitor' },
  { key: 'accessibility', label: 'Aksesibilitas' },
  { key: 'demographicMatch', label: 'Demografi' },
  { key: 'marketGap', label: 'Celah Pasar' },
];

export default function WeightEditor({ weights, onChange }) {
  const [open, setOpen] = useState(false);
  const current = weights || DEFAULT_WEIGHTS;
  const totalPct = Math.round(
    Object.values(current).reduce((sum, val) => sum + val, 0) * 100
  );

  const handleSliderChange = (key, pctValue) => {
    const updated = {
      ...current,
      [key]: Number(pctValue) / 100,
    };
    onChange(updated);
  };

  const handleReset = () => {
    onChange(null);
  };

  return (
    <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4 shadow-sm transition-colors">
      <button
        type="button"
        onClick={() => setOpen((p) => !p)}
        aria-expanded={open}
        className="w-full flex items-center justify-between text-xs font-bold text-slate-600 dark:text-slate-300 uppercase tracking-wider"
      >
        <span className="flex items-center gap-1.5">
          <FiSliders className="text-indigo-500" />
          Bobot Penilaian
        </span>
        <span className="flex items-center gap-1 text-[10px] font-semibold text-indigo-600 dark:text-indigo-400 normal-case">
          {weights ? 'Kustom' : 'Default'}
          {open ? <FiChevronUp /> : <FiChevronDown />}
        </span>
      </button>

      {open && (
        <div className="mt-4 space-y-3 pt-3 border-t border-slate-100 dark:border-slate-800">
          {WEIGHT_FIELDS.map((field) => {
            const valPct = Math.round((current[field.key] ?? 0) * 100);
            const normalizedPct = totalPct > 0 ? Math.round((valPct / totalPct) * 100) : 0;
            return (
              <div key={field.key}>
                <div className="flex justify-between text-[11px] mb-1">
                  <label htmlFor={`weight-${field.key}`} className="text-slate-600 dark:text-slate-300 font-medium">
                    {field.label}
                  </label>
                  <span className="font-bold text-slate-800 dark:text-slate-100">
                    {normalizedPct}%
                  </span>
                </div>
                <input
                  id={`weight-${field.key}`}
                  type="range"
                  min="5"
                  max="60"
                  step="5"
                  value={valPct}
                  onChange={(e) => handleSliderChange(field.key, e.target.value)}
                  className="w-full accent-indigo-600 h-1.5 bg-slate-100 dark:bg-slate-800 rounded-lg cursor-pointer"
                />
              </div>
            );
          })}

          <div className="flex items-center justify-between pt-2">
            <span className="text-[10px] text-slate-400 dark:text-slate-500">Otomatis dinormalisasi ke 100%</span>
            {weights && (
              <button
                type="button"
                onClick={handleReset}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300"
              >
                <FiRotateCcw className="text-xs" /> Reset
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

WeightEditor.propTypes = {
  weights: PropTypes.object,
  onChange: PropTypes.func.isRequired,
};
