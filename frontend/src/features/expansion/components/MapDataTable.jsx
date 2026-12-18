/**
 * MapDataTable.jsx
 * Alternatif aksesibel dari peta: menampilkan daftar cabang, kandidat, dan kompetitor sekitar dalam format tabel.
 */
import React from 'react';
import PropTypes from 'prop-types';
import { FiMapPin, FiHome, FiStar, FiShoppingBag } from 'react-icons/fi';
import { formatDistance } from '../utils/format';

export default function MapDataTable({
  mapData,
  candidates,
  nearbyCompetitors,
  selectedCandidateId,
  onSelectCandidate,
}) {
  const main = mapData?.mainBusiness;
  const competitors =
    selectedCandidateId && nearbyCompetitors
      ? nearbyCompetitors
      : mapData?.competitors ?? [];

  return (
    <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm space-y-4 transition-colors">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
          <FiMapPin className="text-indigo-500" />
          Daftar Lokasi & Kompetitor Sekitar (Alternatif Teks Peta)
        </h3>
        <span className="text-[11px] text-slate-400 dark:text-slate-500">
          {selectedCandidateId
            ? `${competitors.length} kompetitor dalam radius kandidat terpilih`
            : `${competitors.length} kompetitor terpetakan`}
        </span>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-700">
        <table className="min-w-full text-xs" aria-label="Tabel alternatif lokasi peta dan kompetitor">
          <thead>
            <tr className="bg-slate-50 dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300">
              <th className="text-left px-4 py-2.5 font-bold">Nama Lokasi</th>
              <th className="text-left px-4 py-2.5 font-bold">Kategori</th>
              <th className="text-center px-4 py-2.5 font-bold">Rating</th>
              <th className="text-center px-4 py-2.5 font-bold">Ulasan</th>
              <th className="text-center px-4 py-2.5 font-bold">Jarak</th>
              <th className="text-left px-4 py-2.5 font-bold">Skor Aspek Singkat</th>
            </tr>
          </thead>
          <tbody>
            {main && (
              <tr className="border-b border-slate-100 dark:border-slate-800 bg-orange-50/40 dark:bg-orange-950/20">
                <td className="px-4 py-2.5 font-semibold text-orange-700 dark:text-orange-400">
                  <span className="inline-flex items-center gap-1.5">
                    <FiHome className="w-3.5 h-3.5 text-orange-600 dark:text-orange-400 shrink-0" aria-hidden="true" />
                    <span>{main.name}</span>
                  </span>
                </td>
                <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">Cabang Utama</td>
                <td className="px-4 py-2.5 text-center font-bold text-slate-800 dark:text-slate-100">
                  <span className="inline-flex items-center justify-center gap-1">
                    <FiStar className="w-3.5 h-3.5 fill-amber-400 text-amber-500 shrink-0" aria-hidden="true" />
                    <span>{main.rating}</span>
                  </span>
                </td>
                <td className="px-4 py-2.5 text-center text-slate-600 dark:text-slate-300">{main.reviewCount}</td>
                <td className="px-4 py-2.5 text-center text-slate-400 dark:text-slate-500">0 m</td>
                <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">
                  {main.aspectScores
                    ? `Rasa ${main.aspectScores.rasa} · Layanan ${main.aspectScores.pelayanan}`
                    : '—'}
                </td>
              </tr>
            )}

            {candidates?.map((cand) => {
              const isSelected = cand.id === selectedCandidateId;
              return (
                <tr
                  key={`cand-${cand.id}`}
                  className={`border-b border-slate-100 dark:border-slate-800 ${
                    isSelected ? 'bg-indigo-50/70 dark:bg-indigo-950/40' : 'hover:bg-slate-50 dark:hover:bg-slate-800/50'
                  }`}
                >
                  <td className="px-4 py-2.5 font-semibold text-indigo-700 dark:text-indigo-400">
                    <button
                      type="button"
                      onClick={() => onSelectCandidate(cand.id)}
                      className="text-left hover:underline inline-flex items-center gap-1.5"
                    >
                      <FiMapPin className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                      <span>{cand.label}</span>
                    </button>
                  </td>
                  <td className="px-4 py-2.5 text-indigo-600 dark:text-indigo-400 font-medium">
                    Kandidat {isSelected ? '(Terpilih)' : ''}
                  </td>
                  <td className="px-4 py-2.5 text-center text-slate-400 dark:text-slate-500">—</td>
                  <td className="px-4 py-2.5 text-center text-slate-400 dark:text-slate-500">—</td>
                  <td className="px-4 py-2.5 text-center text-slate-500 dark:text-slate-400">
                    {cand.lat.toFixed(4)}, {cand.lng.toFixed(4)}
                  </td>
                  <td className="px-4 py-2.5 text-slate-500 dark:text-slate-400">Klik untuk analisis</td>
                </tr>
              );
            })}

            {competitors.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-400 dark:text-slate-500">
                  Tidak ada kompetitor terdeteksi di dalam radius ini.
                </td>
              </tr>
            ) : (
              competitors.map((c) => (
                <tr key={c.id} className="border-b border-slate-100 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50">
                  <td className="px-4 py-2.5 font-medium text-slate-800 dark:text-slate-100">
                    <span className="inline-flex items-center gap-1.5">
                      <FiShoppingBag className="w-3.5 h-3.5 text-slate-500 dark:text-slate-400 shrink-0" aria-hidden="true" />
                      <span>{c.name}</span>
                    </span>
                  </td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        c.rating >= 4.3
                          ? 'bg-green-100 dark:bg-green-950/60 text-green-700 dark:text-green-300'
                          : c.rating >= 3.8
                          ? 'bg-yellow-100 dark:bg-yellow-950/60 text-yellow-700 dark:text-yellow-300'
                          : 'bg-red-100 dark:bg-red-950/60 text-red-700 dark:text-red-300'
                      }`}
                    >
                      {c.rating >= 4.3 ? 'Kuat' : c.rating >= 3.8 ? 'Sedang' : 'Lemah'}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-center font-semibold text-slate-700 dark:text-slate-200">
                    <span className="inline-flex items-center justify-center gap-1">
                      <FiStar className="w-3.5 h-3.5 fill-amber-400 text-amber-500 shrink-0" aria-hidden="true" />
                      <span>{c.rating}</span>
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-center text-slate-600 dark:text-slate-300">{c.reviewCount}</td>
                  <td className="px-4 py-2.5 text-center text-slate-600 dark:text-slate-300">
                    {c.distanceM != null ? formatDistance(c.distanceM) : '—'}
                  </td>
                  <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">
                    {c.aspectScores
                      ? `Rasa ${c.aspectScores.rasa} · Layanan ${c.aspectScores.pelayanan}`
                      : '—'}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

MapDataTable.propTypes = {
  mapData: PropTypes.object,
  candidates: PropTypes.array,
  nearbyCompetitors: PropTypes.array,
  selectedCandidateId: PropTypes.oneOfType([PropTypes.number, PropTypes.string]),
  onSelectCandidate: PropTypes.func.isRequired,
};
