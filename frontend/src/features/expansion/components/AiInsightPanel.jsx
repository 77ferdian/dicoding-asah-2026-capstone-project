/**
 * AiInsightPanel.jsx
 * Tombol "Buat Rekomendasi" → useMutation.
 * Menampilkan: Ringkasan, Peluang, Risiko, Langkah verifikasi lapangan.
 * Cooldown 10 detik, tangani 429 dan fallback flag.
 */
import React, { useState, useEffect } from 'react';
import PropTypes from 'prop-types';
import {
  FiZap,
  FiRefreshCw,
  FiAlertCircle,
  FiCheck,
  FiBarChart2,
  FiStar,
  FiAlertTriangle,
  FiSearch,
} from 'react-icons/fi';
import { useInsight } from '../hooks/useInsight';

const COOLDOWN_S = 10;

export default function AiInsightPanel({ candidateId, radius = 1000, savedInsight = null }) {
  const mutation = useInsight();
  const [insight, setInsight] = useState(savedInsight);
  const [cooldown, setCooldown] = useState(0);
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    if (cooldown <= 0) return;
    const id = setTimeout(() => setCooldown((p) => p - 1), 1000);
    return () => clearTimeout(id);
  }, [cooldown]);

  useEffect(() => {
    setInsight(savedInsight || null);
    setErrorMsg('');
  }, [candidateId, radius, savedInsight]);

  const handleGenerate = async () => {
    if (!candidateId || cooldown > 0 || mutation.isPending) return;
    setErrorMsg('');
    try {
      const result = await mutation.mutateAsync({
        candidateId,
        payload: { radius, forceRefresh: Boolean(insight) },
      });
      setInsight(result);
      setCooldown(COOLDOWN_S);
    } catch (err) {
      const status = err?.response?.status;
      if (status === 429) {
        setErrorMsg('Terlalu banyak permintaan. Coba lagi beberapa saat.');
      } else if (status === 403) {
        setErrorMsg('Anda tidak punya akses ke fitur ini.');
      } else {
        setErrorMsg('Gagal menghasilkan rekomendasi. Silakan coba lagi.');
      }
      setCooldown(COOLDOWN_S);
    }
  };

  if (!candidateId) {
    return (
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 p-5 text-center text-xs text-slate-400 dark:text-slate-500">
          Pilih kandidat untuk mendapatkan rekomendasi AI.
        </div>
        );
  }

        return (
          <div className="rounded-2xl border border-indigo-200 dark:border-indigo-900 bg-gradient-to-br from-indigo-50 to-purple-50 dark:from-slate-900 dark:to-indigo-950/60 p-5 space-y-4">
            <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-indigo-800 dark:text-indigo-300 flex items-center gap-1.5">
                  <FiZap className="text-indigo-500" />
                  Rekomendasi AI
                </h3>
                <button
                  onClick={handleGenerate}
                  disabled={mutation.isPending || cooldown > 0}
                  aria-label="Buat rekomendasi AI"
                  className="flex items-center gap-1.5 bg-indigo-600 text-white text-xs font-semibold px-4 py-2 rounded-xl hover:bg-indigo-700 disabled:opacity-50 transition-all"
                >
                  {mutation.isPending ? (
                    <>
                      <div className="w-3 h-3 border-2 border-white border-t-transparent rounded-full animate-spin" />
                      Memproses…
                    </>
                  ) : cooldown > 0 ? (
                    <>
                      <FiRefreshCw className="text-sm" />
                      Tunggu {cooldown}s
                    </>
                  ) : insight ? (
                    <>
                      <FiRefreshCw className="text-sm" />
                      Buat Ulang
                    </>
                  ) : (
                    <>
                      <FiZap className="text-sm" />
                      Buat Rekomendasi
                    </>
                  )}
                </button>
            </div>

            {mutation.isPending && (
              <div className="space-y-3 animate-pulse">
                {[80, 60, 70, 50].map((w, i) => (
            <div key={i} className="h-3 bg-indigo-200 dark:bg-indigo-900 rounded" style={{ width: `${w}%` }} />
                ))}
              </div>
            )}

            {errorMsg && !mutation.isPending && (
                <div className="flex items-start gap-2 bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 rounded-xl p-3 text-xs text-red-700 dark:text-red-300">
                  <FiAlertCircle className="shrink-0 mt-0.5" />
                  {errorMsg}
                </div>
      )}

                {insight && !mutation.isPending && (
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {insight.cached && (
                        <span className="inline-flex items-center gap-1 text-[10px] bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 px-2 py-0.5 rounded-full font-semibold">
                          <FiCheck className="w-3 h-3 shrink-0" aria-hidden="true" />
                          <span>Tersimpan (tanpa potong kuota API)</span>
                        </span>
                      )}
                      {insight.fallback && (
                        <span className="inline-flex items-center gap-1 text-[10px] bg-yellow-100 dark:bg-yellow-950/60 text-yellow-700 dark:text-yellow-300 px-2 py-0.5 rounded-full font-semibold">
                          <FiZap className="w-3 h-3 shrink-0" aria-hidden="true" />
                          <span>Ringkasan otomatis (tanpa AI — kuota LLM penuh)</span>
                        </span>
                      )}
                    </div>
                        {[
                          { key: 'summary', Icon: FiBarChart2, iconClass: 'text-indigo-500', title: 'Ringkasan' },
                          { key: 'opportunities', Icon: FiStar, iconClass: 'text-emerald-500', title: 'Peluang' },
                          { key: 'risks', Icon: FiAlertTriangle, iconClass: 'text-amber-500', title: 'Risiko' },
                          { key: 'fieldVerification', Icon: FiSearch, iconClass: 'text-sky-500', title: 'Verifikasi Lapangan' },
                        ].map(({ key, Icon, iconClass, title }) =>
                          insight[key] ? (
                              <div key={key} className="bg-white dark:bg-slate-800/80 rounded-xl p-3 shadow-sm border border-transparent dark:border-slate-700">
                                <p className="text-xs font-bold text-slate-700 dark:text-slate-200 mb-1 flex items-center gap-1.5">
                                  <Icon className={`w-3.5 h-3.5 shrink-0 ${iconClass}`} aria-hidden="true" />
                                  <span>{title}</span>
                                </p>
                                <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed whitespace-pre-wrap">{insight[key]}</p>
                              </div>
                              ) : null
          )}
                            </div>
                          )}
                      </div>
                    );
}

                    AiInsightPanel.propTypes = {
                      candidateId: PropTypes.oneOfType([PropTypes.number, PropTypes.string]),
                    radius: PropTypes.number,
                    savedInsight: PropTypes.object,
};
