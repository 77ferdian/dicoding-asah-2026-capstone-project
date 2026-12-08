/**
 * MapDataTable.jsx
 * Alternatif aksesibel dari peta: menampilkan daftar cabang, kandidat, dan kompetitor sekitar dalam format tabel.
 */
import React from 'react';
import PropTypes from 'prop-types';
import { FiMapPin } from 'react-icons/fi';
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
    <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-slate-800 flex items-center gap-2">
          <FiMapPin className="text-indigo-500" />
          Daftar Lokasi & Kompetitor Sekitar (Alternatif Teks Peta)
        </h3>
        <span className="text-[11px] text-slate-400">
          {selectedCandidateId
            ? `${competitors.length} kompetitor dalam radius kandidat terpilih`
            : `${competitors.length} kompetitor terpetakan`}
        </span>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200">
        <table className="min-w-full text-xs" aria-label="Tabel alternatif lokasi peta dan kompetitor">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200 text-slate-600">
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
              <tr className="border-b border-slate-100 bg-orange-50/40">
                <td className="px-4 py-2.5 font-semibold text-orange-700">🍜 {main.name}</td>
                <td className="px-4 py-2.5 text-slate-600">Cabang Utama</td>
                <td className="px-4 py-2.5 text-center font-bold text-slate-800">⭐ {main.rating}</td>
                <td className="px-4 py-2.5 text-center text-slate-600">{main.reviewCount}</td>
                <td className="px-4 py-2.5 text-center text-slate-400">0 m</td>
                <td className="px-4 py-2.5 text-slate-600">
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
                  className={`border-b border-slate-100 ${isSelected ? 'bg-indigo-50/70' : 'hover:bg-slate-50'}`}
                >
                  <td className="px-4 py-2.5 font-semibold text-indigo-700">
                    <button
                      type="button"
                      onClick={() => onSelectCandidate(cand.id)}
                      className="text-left hover:underline"
                    >
                      📍 {cand.label}
                    </button>
                  </td>
                  <td className="px-4 py-2.5 text-indigo-600 font-medium">
                    Kandidat {isSelected ? '(Terpilih)' : ''}
                  </td>
                  <td className="px-4 py-2.5 text-center text-slate-400">—</td>
                  <td className="px-4 py-2.5 text-center text-slate-400">—</td>
                  <td className="px-4 py-2.5 text-center text-slate-500">
                    {cand.lat.toFixed(4)}, {cand.lng.toFixed(4)}
                  </td>
                  <td className="px-4 py-2.5 text-slate-500">Klik untuk analisis</td>
                </tr>
              );
            })}

            {competitors.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                  Tidak ada kompetitor terdeteksi di dalam radius ini.
                </td>
              </tr>
            ) : (
              competitors.map((c) => (
                <tr key={c.id} className="border-b border-slate-100 hover:bg-slate-50">
                  <td className="px-4 py-2.5 font-medium text-slate-800">🏪 {c.name}</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        c.rating >= 4.3
                          ? 'bg-green-100 text-green-700'
                          : c.rating >= 3.8
                          ? 'bg-yellow-100 text-yellow-700'
                          : 'bg-red-100 text-red-700'
                      }`}
                    >
                      {c.rating >= 4.3 ? 'Kuat' : c.rating >= 3.8 ? 'Sedang' : 'Lemah'}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-center font-semibold text-slate-700">⭐ {c.rating}</td>
                  <td className="px-4 py-2.5 text-center text-slate-600">{c.reviewCount}</td>
                  <td className="px-4 py-2.5 text-center text-slate-600">
                    {c.distanceM != null ? formatDistance(c.distanceM) : '—'}
                  </td>
                  <td className="px-4 py-2.5 text-slate-600">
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
