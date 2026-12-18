/**
 * ExpansionMap.jsx
 * Peta interaktif menggunakan Google Maps (@react-google-maps/api).
 * Menampilkan: cabang utama & cabang eksisting, kompetitor (warna rating), kandidat, lingkaran radius.
 * Mode klik peta → tambah kandidat sementara.
 * Popup InfoWindow: nama, rating, jumlah ulasan, skor aspek singkat.
 */
import React, { useState, useCallback, useRef, useEffect } from 'react';
import PropTypes from 'prop-types';
import {
  GoogleMap,
  useJsApiLoader,
  MarkerF,
  InfoWindowF,
  CircleF,
} from '@react-google-maps/api';
import { FiMap, FiHome, FiStar, FiMapPin } from 'react-icons/fi';
import { useTheme } from '../../../hooks/useTheme';

const DARK_MAP_STYLES = [
  { elementType: 'geometry', stylers: [{ color: '#1e293b' }] },
  { elementType: 'labels.text.stroke', stylers: [{ color: '#0f172a' }] },
  { elementType: 'labels.text.fill', stylers: [{ color: '#94a3b8' }] },
  { featureType: 'administrative.locality', elementType: 'labels.text.fill', stylers: [{ color: '#e2e8f0' }] },
  { featureType: 'poi', elementType: 'labels.text.fill', stylers: [{ color: '#94a3b8' }] },
  { featureType: 'poi.park', elementType: 'geometry', stylers: [{ color: '#1e3a2f' }] },
  { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#334155' }] },
  { featureType: 'road', elementType: 'geometry.stroke', stylers: [{ color: '#1e293b' }] },
  { featureType: 'road.highway', elementType: 'geometry', stylers: [{ color: '#475569' }] },
  { featureType: 'water', elementType: 'geometry', stylers: [{ color: '#0f172a' }] },
  { featureType: 'water', elementType: 'labels.text.fill', stylers: [{ color: '#64748b' }] },
];

const MAP_CONTAINER_STYLE = {
  width: '100%',
  height: '100%',
};

const DEFAULT_CENTER = {
  lat: -7.3175289,
  lng: 112.722269,
};

function createSvgPin(color) {
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="32" height="40" viewBox="0 0 32 40">
      <path d="M16 0C7.163 0 0 7.163 0 16c0 12 16 24 16 24s16-12 16-24C32 7.163 24.837 0 16 0z" fill="${color}" stroke="#ffffff" stroke-width="2.5"/>
      <circle cx="16" cy="15" r="6" fill="#ffffff"/>
    </svg>
  `.trim();
  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`;
}

const PIN_URLS = {
  main: createSvgPin('#f97316'),
  branch: createSvgPin('#ea580c'),
  candidatePending: createSvgPin('#6366f1'),
  candidateSelected: createSvgPin('#7c3aed'),
  candidateDefault: createSvgPin('#94a3b8'),
  competitorGreen: createSvgPin('#22c55e'),
  competitorYellow: createSvgPin('#eab308'),
  competitorRed: createSvgPin('#ef4444'),
};

function getCompetitorPin(rating) {
  if (rating >= 4.3) return PIN_URLS.competitorGreen;
  if (rating >= 3.8) return PIN_URLS.competitorYellow;
  return PIN_URLS.competitorRed;
}

function AspectMiniList({ aspectScores }) {
  if (!aspectScores) return null;
  const entries = [
    { key: 'rasa', label: 'Rasa' },
    { key: 'harga', label: 'Harga' },
    { key: 'pelayanan', label: 'Layanan' },
    { key: 'tempat', label: 'Tempat' },
  ];
  return (
    <div className="mt-1.5 pt-1.5 border-t border-slate-100 grid grid-cols-2 gap-x-3 gap-y-0.5 text-[10px] text-slate-600">
      {entries.map((e) =>
        aspectScores[e.key] != null ? (
          <div key={e.key} className="flex justify-between gap-1">
            <span>{e.label}:</span>
            <strong className="text-slate-800">{aspectScores[e.key]}</strong>
          </div>
        ) : null
      )}
    </div>
  );
}

AspectMiniList.propTypes = {
  aspectScores: PropTypes.object,
};

export default function ExpansionMap({
  mapData,
  candidates,
  selectedCandidateId,
  radius,
  addMode,
  pendingLatLng,
  onPick,
  onSelectCandidate,
}) {
  const { isLoaded, loadError } = useJsApiLoader({
    googleMapsApiKey: import.meta.env.VITE_GOOGLE_MAPS_API_KEY || '',
  });
  const { resolvedTheme } = useTheme();
  const isDark = resolvedTheme === 'dark';

  const [activeInfo, setActiveInfo] = useState(null);
  const mapRef = useRef(null);

  const main = mapData?.mainBusiness;
  const branches = mapData?.existingBranches ?? [];
  const competitors = mapData?.competitors ?? [];
  const selectedCandidate = candidates?.find((c) => c.id === selectedCandidateId);

  const onMapLoad = useCallback((map) => {
    mapRef.current = map;
  }, []);

  // Pindahkan pusat peta ketika kandidat dipilih, lokasi baru dipilih, atau data UMKM utama pertama kali dimuat
  useEffect(() => {
    if (!mapRef.current) return;
    if (pendingLatLng) {
      mapRef.current.panTo({ lat: pendingLatLng.lat, lng: pendingLatLng.lng });
    } else if (selectedCandidate) {
      mapRef.current.panTo({ lat: selectedCandidate.lat, lng: selectedCandidate.lng });
    } else if (main?.lat && main?.lng) {
      mapRef.current.panTo({ lat: main.lat, lng: main.lng });
    }
  }, [pendingLatLng, selectedCandidate, main?.lat, main?.lng]);

  const handleMapClick = useCallback(
    (e) => {
      if (addMode && e.latLng) {
        onPick({ lat: e.latLng.lat(), lng: e.latLng.lng() });
      } else {
        setActiveInfo(null);
      }
    },
    [addMode, onPick]
  );

  if (loadError) {
    return (
        <div className="h-full w-full flex items-center justify-center bg-slate-50 dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 text-sm text-red-600 dark:text-red-400 p-4 text-center">
          Gagal memuat Google Maps. Periksa koneksi atau VITE_GOOGLE_MAPS_API_KEY.
        </div>
        );
  }

        if (!isLoaded) {
    return (
          <div className="h-full w-full flex items-center justify-center bg-slate-50 dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 text-sm text-slate-500 dark:text-slate-400">
            Memuat Google Maps...
          </div>
          );
  }

          return (
            <div className="relative h-full w-full rounded-2xl overflow-hidden border border-slate-200 dark:border-slate-800 shadow-sm isolate">
              {addMode && (
                <div className="absolute top-3 left-1/2 -translate-x-1/2 z-10 bg-indigo-600 text-white text-xs font-semibold px-4 py-2 rounded-full shadow-lg pointer-events-none flex items-center gap-1.5">
                  <FiMap className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span>Klik lokasi di peta untuk menambah kandidat</span>
                </div>
              )}

              <GoogleMap
                mapContainerStyle={MAP_CONTAINER_STYLE}
                center={main ? { lat: main.lat, lng: main.lng } : DEFAULT_CENTER}
                zoom={14}
                onLoad={onMapLoad}
                onClick={handleMapClick}
                options={{
                  streetViewControl: false,
                  mapTypeControl: false,
                  fullscreenControl: true,
                  minZoom: 11,
                  maxZoom: 18,
                  draggableCursor: addMode ? 'crosshair' : 'grab',
                  styles: isDark ? DARK_MAP_STYLES : [],
                }}
              >
                {/* Cabang Utama */}
                {main && (
                  <MarkerF
                    position={{ lat: main.lat, lng: main.lng }}
                    icon={{ url: PIN_URLS.main }}
                    onClick={() => setActiveInfo({ type: 'main', data: main })}
                  />
                )}

                {/* Cabang Eksisting Lainnya */}
                {branches.map((b) => (
                  <MarkerF
                    key={b.id}
                    position={{ lat: b.lat, lng: b.lng }}
                    icon={{ url: PIN_URLS.branch }}
                    onClick={() => setActiveInfo({ type: 'branch', data: b })}
                  />
                ))}

                {/* Kompetitor */}
                {competitors.map((c) => (
                  <MarkerF
                    key={c.id}
                    position={{ lat: c.lat, lng: c.lng }}
                    icon={{ url: getCompetitorPin(c.rating) }}
                    onClick={() => setActiveInfo({ type: 'competitor', data: c })}
                  />
                ))}

                {/* Kandidat yang sudah tersimpan */}
                {candidates?.map((c) => {
                  const isSelected = c.id === selectedCandidateId;
                  return (
                    <MarkerF
                      key={c.id}
                      position={{ lat: c.lat, lng: c.lng }}
                      icon={{
                        url: isSelected ? PIN_URLS.candidateSelected : PIN_URLS.candidateDefault,
                      }}
                      onClick={() => {
                        onSelectCandidate(c.id);
                        setActiveInfo({ type: 'candidate', data: c });
                      }}
                    />
                  );
                })}

                {/* Lingkaran radius kandidat terpilih */}
                {selectedCandidate && (
                  <CircleF
                    center={{ lat: selectedCandidate.lat, lng: selectedCandidate.lng }}
                    radius={radius}
                    options={{
                      strokeColor: '#7c3aed',
                      strokeOpacity: 0.8,
                      strokeWeight: 2,
                      fillColor: '#a78bfa',
                      fillOpacity: 0.14,
                    }}
                  />
                )}

                {/* Pin sementara saat mode tambah */}
                {pendingLatLng && (
                  <MarkerF
                    position={{ lat: pendingLatLng.lat, lng: pendingLatLng.lng }}
                    icon={{ url: PIN_URLS.candidatePending }}
                  />
                )}

                {/* InfoWindow Cabang Utama / Eksisting */}
                {(activeInfo?.type === 'main' || activeInfo?.type === 'branch') && (
                  <InfoWindowF
                    position={{ lat: activeInfo.data.lat, lng: activeInfo.data.lng }}
                    onCloseClick={() => setActiveInfo(null)}
                  >
                    <div className="text-xs min-w-[180px] max-w-[230px]">
                      <div className="flex items-center gap-1 font-bold text-orange-600">
                        <FiHome className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                        <span>{activeInfo.data.name}</span>
                      </div>
                      <div className="flex items-center gap-1 mt-0.5">
                        <FiStar className="w-3 h-3 fill-amber-400 text-amber-500 shrink-0" aria-hidden="true" />
                        <span>{activeInfo.data.rating} · {activeInfo.data.reviewCount} ulasan</span>
                      </div>
                      {activeInfo.data.address && (
                        <div className="flex items-start gap-1 mt-0.5 text-[10px] text-slate-600 leading-snug">
                          <FiMapPin className="w-3 h-3 text-slate-500 shrink-0 mt-0.5" aria-hidden="true" />
                          <span>{activeInfo.data.address}</span>
                        </div>
                      )}
                      <div className="mt-0.5 text-slate-500">
                        {activeInfo.type === 'main' ? 'Cabang Utama' : 'Cabang Eksisting'}
                      </div>
                      <AspectMiniList aspectScores={activeInfo.data.aspectScores} />
                    </div>
                  </InfoWindowF>
                )}

                {/* InfoWindow Kompetitor */}
                {activeInfo?.type === 'competitor' && (
                  <InfoWindowF
                    position={{ lat: activeInfo.data.lat, lng: activeInfo.data.lng }}
                    onCloseClick={() => setActiveInfo(null)}
                  >
                    <div className="text-xs min-w-[170px]">
                      <strong>{activeInfo.data.name}</strong>
                      <div className="flex items-center gap-1 mt-0.5">
                        <FiStar className="w-3 h-3 fill-amber-400 text-amber-500 shrink-0" aria-hidden="true" />
                        <span>{activeInfo.data.rating} · {activeInfo.data.reviewCount} ulasan</span>
                      </div>
                      <span className="text-slate-400">
                        Jarak: ~{activeInfo.data.distanceM} m dari pusat
                      </span>
                      <br />
                      <span
                        className={`font-semibold ${activeInfo.data.rating >= 4.3
                          ? 'text-green-600'
                          : activeInfo.data.rating >= 3.8
                            ? 'text-yellow-600'
                            : 'text-red-600'
                          }`}
                      >
                        {activeInfo.data.rating >= 4.3
                          ? '● Kompetitor Kuat'
                          : activeInfo.data.rating >= 3.8
                            ? '● Kompetitor Sedang'
                            : '● Kompetitor Lemah'}
                      </span>
                      <AspectMiniList aspectScores={activeInfo.data.aspectScores} />
                    </div>
                  </InfoWindowF>
                )}

                {/* InfoWindow Kandidat */}
                {activeInfo?.type === 'candidate' && (
                  <InfoWindowF
                    position={{ lat: activeInfo.data.lat, lng: activeInfo.data.lng }}
                    onCloseClick={() => setActiveInfo(null)}
                  >
                    <div className="text-xs">
                      <div className="flex items-center gap-1 font-bold text-indigo-600">
                        <FiMapPin className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                        <span>{activeInfo.data.label}</span>
                      </div>
                      <span className="text-[10px] text-slate-400">
                        {activeInfo.data.lat.toFixed(4)}, {activeInfo.data.lng.toFixed(4)}
                      </span>
                      <br />
                      <button
                        type="button"
                        className="mt-1 text-indigo-600 underline"
                        onClick={() => onSelectCandidate(activeInfo.data.id)}
                      >
                        Pilih & Analisis
                      </button>
                    </div>
                  </InfoWindowF>
                )}
              </GoogleMap>

              {/* Legenda */}
                <div className="absolute bottom-3 left-3 z-10 bg-white/90 dark:bg-slate-900/90 backdrop-blur-sm rounded-xl px-3 py-2 text-[10px] text-slate-700 dark:text-slate-200 shadow border border-slate-100 dark:border-slate-700 space-y-0.5">
                  <div className="flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-orange-500 inline-block" /> Cabang Utama
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-green-500 inline-block" /> Kompetitor Kuat (≥4.3)
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-yellow-500 inline-block" /> Kompetitor Sedang (3.8-4.2)
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-red-500 inline-block" /> Kompetitor Lemah (&lt;3.8)
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-purple-600 inline-block" /> Kandidat Cabang
                  </div>
                </div>
              </div>
              );
}

              ExpansionMap.propTypes = {
                mapData: PropTypes.object,
              candidates: PropTypes.array,
              selectedCandidateId: PropTypes.oneOfType([PropTypes.number, PropTypes.string]),
              radius: PropTypes.number.isRequired,
              addMode: PropTypes.bool.isRequired,
              pendingLatLng: PropTypes.shape({lat: PropTypes.number, lng: PropTypes.number }),
              onPick: PropTypes.func.isRequired,
              onSelectCandidate: PropTypes.func.isRequired,
};
