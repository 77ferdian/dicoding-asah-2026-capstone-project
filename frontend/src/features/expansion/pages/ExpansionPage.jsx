/**
 * ExpansionPage.jsx
 * Desktop (lg+): Layout tiga kolom (Panel kiri | Peta | Panel kanan) + Tab Perbandingan & Tabel Lokasi.
 * Mobile (< lg): Peta di atas (~45% tinggi layar), drawer kandidat, dan bottom sheet skor yang dapat dibuka/tutup.
 */
import React, { useState } from 'react';
import {
  FiPlusCircle,
  FiXCircle,
  FiBarChart2,
  FiMap,
  FiList,
  FiChevronUp,
  FiChevronDown,
  FiInfo,
  FiSliders,
  FiMapPin,
  FiCheck,
  FiX,
  FiArrowRight,
} from 'react-icons/fi';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

import ExpansionMap from '../components/ExpansionMap';
import CandidateSearch from '../components/CandidateSearch';
import CandidateList from '../components/CandidateList';
import RadiusSelector from '../components/RadiusSelector';
import WeightEditor from '../components/WeightEditor';
import ScoreCard from '../components/ScoreCard';
import ScoreBreakdown from '../components/ScoreBreakdown';
import AspectGapChart from '../components/AspectGapChart';
import AiInsightPanel from '../components/AiInsightPanel';
import CompareTable from '../components/CompareTable';
import MapDataTable from '../components/MapDataTable';
import Disclaimer from '../components/Disclaimer';

import { useMapData } from '../hooks/useMapData';
import { useCandidates } from '../hooks/useCandidates';
import { useAnalyze } from '../hooks/useAnalyze';
import { useCompare } from '../hooks/useCompare';
import { getScoreInfo } from '../utils/scoreLabel';

const MAX_CANDIDATES = 5;

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function getFriendlyError(error) {
  const status = error?.response?.status;
  if (status === 403) return 'Anda tidak punya akses ke fitur ini.';
  if (status === 429) return 'Terlalu banyak permintaan. Coba lagi beberapa saat.';
  return 'Terjadi gangguan saat memuat data. Silakan coba lagi.';
}

function ExpansionPageInner() {
  const [selectedCandidateId, setSelectedCandidateId] = useState(null);
  const [radius, setRadius] = useState(1000);
  const [weights, setWeights] = useState(null);
  const [compareIds, setCompareIds] = useState([]);
  const [addMode, setAddMode] = useState(false);
  const [pendingLatLng, setPendingLatLng] = useState(null);
  const [pendingLabel, setPendingLabel] = useState('');
  const [activeTab, setActiveTab] = useState('map'); // 'map' | 'compare' | 'table'
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);
  const [mobileSheetExpanded, setMobileSheetExpanded] = useState(false);

  const mapDataQuery = useMapData();
  const candidatesQuery = useCandidates();
  const analysisQuery = useAnalyze(selectedCandidateId, radius, weights);
  const compareQuery = useCompare(compareIds, radius, weights);

  const candidates = candidatesQuery.data ?? [];
  const analysisData = analysisQuery.data;
  const selectedCandidate = candidates.find((c) => c.id === selectedCandidateId);

  // ─── Handlers ─────────────────────────────────────────────────────────────

  const handleMapPick = (latlng) => {
    if (candidates.length >= MAX_CANDIDATES) return;
    setPendingLatLng(latlng);
    setPendingLabel(`Lat ${latlng.lat.toFixed(4)}, Lng ${latlng.lng.toFixed(4)}`);
    setMobileDrawerOpen(true);
  };

  const handleSearchSelect = (item) => {
    if (candidates.length >= MAX_CANDIDATES) return;
    setPendingLatLng({ lat: item.lat, lng: item.lng });
    setPendingLabel(item.label);
    setMobileDrawerOpen(true);
  };

  const handleConfirmAdd = async () => {
    if (!pendingLatLng) return;
    const created = await candidatesQuery.add.mutateAsync({
      label: pendingLabel.trim() || `Kandidat ${candidates.length + 1}`,
      lat: pendingLatLng.lat,
      lng: pendingLatLng.lng,
    });
    if (created?.id != null) {
      setSelectedCandidateId(created.id);
    }
    setPendingLatLng(null);
    setPendingLabel('');
    setAddMode(false);
  };

  const handleCancelAdd = () => {
    setPendingLatLng(null);
    setPendingLabel('');
    setAddMode(false);
  };

  const handleSelectCandidate = (id) => {
    setSelectedCandidateId(id);
    setMobileDrawerOpen(false);
  };

  const handleDelete = (id) => {
    candidatesQuery.remove.mutate(id);
    if (selectedCandidateId === id) setSelectedCandidateId(null);
    setCompareIds((prev) => prev.filter((x) => x !== id));
  };

  const handleToggleCompare = (id) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < MAX_CANDIDATES ? [...prev, id] : prev
    );
  };

  // ─── Error State Global (403 / 5xx / Jaringan) ────────────────────────────

  if (mapDataQuery.isError || candidatesQuery.isError) {
    const err = mapDataQuery.error || candidatesQuery.error;
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center px-4">
        <p className="text-red-600 font-bold mb-2">Gagal Memuat Fitur Ekspansi</p>
        <p className="text-sm text-slate-500 mb-4">{getFriendlyError(err)}</p>
        {err?.response?.status !== 403 && (
          <button
            onClick={() => {
              mapDataQuery.refetch();
              candidatesQuery.refetch();
            }}
            className="px-4 py-2 bg-indigo-600 text-white text-xs font-bold rounded-xl hover:bg-indigo-700 transition"
          >
            Coba Lagi
          </button>
        )}
      </div>
    );
  }

  // Cek apakah data kompetitor di sekitar kandidat minim (< 2)
  const showLowCompetitorBanner =
    selectedCandidateId != null &&
    !analysisQuery.isFetching &&
    analysisData &&
    (analysisData.nearbyCompetitors?.length ?? 0) < 2;

  const scoreInfo = analysisData?.totalScore != null ? getScoreInfo(analysisData.totalScore) : null;

  // ─── Reusable Score Panel Content ─────────────────────────────────────────

  const scorePanelContent = (
    <div className="space-y-4">
      {analysisQuery.isError && (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-xs text-red-700 flex items-center justify-between gap-3">
          <span>{getFriendlyError(analysisQuery.error)}</span>
          <button
            onClick={() => analysisQuery.refetch()}
            className="shrink-0 px-3 py-1.5 bg-red-600 text-white font-bold rounded-lg hover:bg-red-700"
          >
            Coba Lagi
          </button>
        </div>
      )}

      {showLowCompetitorBanner && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-xl bg-sky-50 border border-sky-200 px-3.5 py-2.5 text-xs text-sky-800"
        >
          <FiInfo className="shrink-0 mt-0.5 text-sky-500" />
          <span>Data kompetitor terbatas, hasil bersifat indikatif.</span>
        </div>
      )}

      <ScoreCard score={analysisData?.totalScore} loading={analysisQuery.isFetching} />
      <ScoreBreakdown breakdown={analysisData?.breakdown} loading={analysisQuery.isFetching} />
      <AspectGapChart aspectGap={analysisData?.aspectGap} loading={analysisQuery.isFetching} />
      <AiInsightPanel
        candidateId={selectedCandidateId}
        radius={radius}
        savedInsight={analysisData?.savedInsight || null}
      />
      <Disclaimer />
    </div>
  );

  // ─── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 py-6 pb-28 lg:pb-8 space-y-4">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2">
          <span className="w-2.5 h-2.5 rounded-full bg-indigo-500" />
          <span className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider">Fitur Strategis</span>
        </div>
        <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight mt-1">
          Ekspansi Cabang
        </h2>
        <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1 font-medium">
          Analisis potensi lokasi cabang baru berdasarkan data ulasan digital dan kompetitor sekitar.
        </p>
      </div>

      {/* Tab switcher (Mobile & Desktop Bottom Tabs) */}
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Tampilan Ekspansi Cabang">
        {[
          { key: 'map', label: 'Peta & Analisis', icon: <FiMap /> },
          { key: 'compare', label: `Perbandingan (${compareIds.length})`, icon: <FiBarChart2 /> },
          { key: 'table', label: 'Daftar Lokasi (Tabel)', icon: <FiList /> },
        ].map((tab) => (
          <button
            key={tab.key}
            role="tab"
            aria-selected={activeTab === tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`flex items-center justify-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition-all ${
              activeTab === tab.key
                ? 'bg-indigo-600 text-white border-indigo-600 shadow-sm'
                : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-indigo-300'
            }`}
          >
            {tab.icon} {tab.label}
          </button>
        ))}
      </div>

      {/* ══ TAB UTAMA: PETA & ANALISIS ══ */}
      {activeTab === 'map' && (
        <div className="grid grid-cols-1 lg:grid-cols-[300px_1fr_330px] gap-5 items-start">
          {/* Mobile Drawer Trigger (hanya tampil di < lg) */}
          <div className="lg:hidden order-2 flex gap-2">
            <button
              type="button"
              onClick={() => setMobileDrawerOpen((o) => !o)}
              aria-expanded={mobileDrawerOpen}
              className="flex-1 flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-white border border-slate-200 text-xs font-bold text-slate-700 shadow-sm"
            >
              <FiSliders className="text-indigo-500" />
              {mobileDrawerOpen
                ? 'Tutup Drawer Kandidat & Radius'
                : `Kandidat (${candidates.length}/${MAX_CANDIDATES}) & Filter`}
            </button>
            <button
              type="button"
              onClick={() => setAddMode((p) => !p)}
              disabled={candidates.length >= MAX_CANDIDATES}
              className={`px-4 py-2.5 rounded-xl text-xs font-bold border transition ${
                addMode
                  ? 'bg-red-50 text-red-600 border-red-300'
                  : 'bg-indigo-600 text-white border-indigo-600 disabled:opacity-50'
              }`}
            >
              {addMode ? 'Batal' : '+ Titik Peta'}
            </button>
          </div>

          {/* ══ PANEL KIRI (Drawer di mobile, kolom kiri di desktop) ══ */}
          <div
            className={`order-3 lg:order-1 space-y-4 ${
              mobileDrawerOpen ? 'block' : 'hidden lg:block'
            }`}
          >
            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4 space-y-4 shadow-sm">
              <div className="flex items-center justify-between">
                <p className="text-xs font-black text-slate-700 dark:text-slate-200 uppercase tracking-wider flex items-center gap-1.5">
                  <FiMapPin className="w-3.5 h-3.5 text-indigo-500 shrink-0" aria-hidden="true" />
                  <span>Kandidat Lokasi</span>
                </p>
                <span className="text-[11px] font-semibold text-slate-400">
                  {candidates.length}/{MAX_CANDIDATES}
                </span>
              </div>

              {/* Tombol tambah via klik peta */}
              {!pendingLatLng ? (
                <button
                  onClick={() => setAddMode((p) => !p)}
                  disabled={candidates.length >= MAX_CANDIDATES}
                  className={`w-full flex items-center justify-center gap-2 py-2.5 rounded-xl text-xs font-semibold border transition-all ${
                    addMode
                      ? 'bg-red-50 text-red-600 border-red-300'
                      : 'bg-indigo-50 text-indigo-700 border-indigo-200 hover:bg-indigo-100 disabled:opacity-50 disabled:cursor-not-allowed'
                  }`}
                >
                  {addMode ? (
                    <>
                      <FiXCircle /> Batalkan Mode Tambah
                    </>
                  ) : (
                    <>
                      <FiPlusCircle /> Tambah via Klik Peta
                    </>
                  )}
                </button>
              ) : (
                /* Konfirmasi lokasi pending */
                <div className="rounded-xl bg-indigo-50 border border-indigo-200 p-3 space-y-2">
                  <p className="text-xs font-bold text-indigo-700 flex items-center gap-1.5">
                    <FiMapPin className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                    <span>Jadikan Kandidat Baru</span>
                  </p>
                  <input
                    type="text"
                    value={pendingLabel}
                    onChange={(e) => setPendingLabel(e.target.value)}
                    placeholder="Nama / keterangan lokasi"
                    aria-label="Nama lokasi kandidat baru"
                    maxLength={100}
                    className="w-full text-xs px-3 py-2 rounded-lg border border-indigo-200 focus:outline-none focus:ring-2 focus:ring-indigo-400/30"
                  />
                  <p className="text-[10px] text-indigo-500">
                    {pendingLatLng?.lat?.toFixed(5)}, {pendingLatLng?.lng?.toFixed(5)}
                  </p>
                  <div className="flex gap-2">
                    <button
                      onClick={handleConfirmAdd}
                      disabled={candidatesQuery.add.isPending}
                      className="flex-1 py-2 bg-indigo-600 text-white text-xs font-bold rounded-lg hover:bg-indigo-700 transition disabled:opacity-50 inline-flex items-center justify-center gap-1"
                    >
                      {candidatesQuery.add.isPending ? (
                        'Menyimpan…'
                      ) : (
                        <>
                          <FiCheck className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                          <span>Simpan</span>
                        </>
                      )}
                    </button>
                    <button
                      onClick={handleCancelAdd}
                      className="flex-1 py-2 bg-slate-100 text-slate-600 text-xs font-semibold rounded-lg hover:bg-slate-200 transition inline-flex items-center justify-center gap-1"
                    >
                      <FiX className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                      <span>Batal</span>
                    </button>
                  </div>
                </div>
              )}

              {/* Pencarian alamat */}
              <CandidateSearch
                onSelectLocation={handleSearchSelect}
                candidateCount={candidates.length}
                maxCandidates={MAX_CANDIDATES}
              />

              {/* Daftar kandidat */}
              <CandidateList
                candidates={candidates}
                selectedId={selectedCandidateId}
                compareIds={compareIds}
                onSelect={handleSelectCandidate}
                onDelete={handleDelete}
                onToggleCompare={handleToggleCompare}
                loading={candidatesQuery.isLoading}
              />

              {compareIds.length >= 2 && (
                <button
                  type="button"
                  onClick={() => setActiveTab('compare')}
                  className="w-full py-2 rounded-xl bg-indigo-50 text-indigo-700 text-[11px] font-bold hover:bg-indigo-100 transition flex items-center justify-center gap-1.5"
                >
                  <FiBarChart2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span>Bandingkan {compareIds.length} Kandidat Terpilih</span>
                  <FiArrowRight className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                </button>
              )}
            </div>

            {/* Radius */}
            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4 shadow-sm">
              <RadiusSelector radius={radius} onChange={setRadius} />
            </div>

            {/* Bobot Penilaian (Could) */}
            <WeightEditor weights={weights} onChange={setWeights} />
          </div>

          {/* ══ PETA (di atas pada mobile ~45% layar, tengah pada desktop) ══ */}
          <div className="order-1 lg:order-2 h-[45vh] min-h-[300px] lg:h-[660px]">
            {mapDataQuery.isLoading ? (
              <div className="h-full rounded-2xl bg-slate-100 animate-pulse flex items-center justify-center text-slate-400 text-sm">
                Memuat data lokasi…
              </div>
            ) : (
              <ExpansionMap
                mapData={mapDataQuery.data}
                candidates={candidates}
                selectedCandidateId={selectedCandidateId}
                radius={radius}
                addMode={addMode}
                pendingLatLng={pendingLatLng}
                onPick={handleMapPick}
                onSelectCandidate={handleSelectCandidate}
              />
            )}
          </div>

          {/* ══ PANEL KANAN (Desktop) ══ */}
          <div className="hidden lg:block lg:order-3">{scorePanelContent}</div>
        </div>
      )}

      {/* ══ MOBILE BOTTOM SHEET PANEL SKOR (< lg) ══ */}
      {activeTab === 'map' && (
        <div className="lg:hidden fixed bottom-0 left-0 right-0 z-30 bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 rounded-t-3xl shadow-2xl transition-all">
          <button
            type="button"
            onClick={() => setMobileSheetExpanded((p) => !p)}
            aria-expanded={mobileSheetExpanded}
            aria-label={mobileSheetExpanded ? 'Tutup panel skor' : 'Buka panel skor'}
            className="w-full px-5 py-3 flex items-center justify-between"
          >
            <div className="flex items-center gap-3 min-w-0">
              <span className="w-10 h-1.5 rounded-full bg-slate-300 dark:bg-slate-700 absolute top-1.5 left-1/2 -translate-x-1/2" />
              {selectedCandidate ? (
                <div className="text-left min-w-0">
                  <p className="text-xs font-bold text-slate-800 dark:text-slate-100 flex items-center gap-1.5 min-w-0">
                    <FiMapPin className="w-3.5 h-3.5 text-indigo-500 shrink-0" aria-hidden="true" />
                    <span className="truncate">{selectedCandidate.label}</span>
                  </p>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    {analysisQuery.isFetching
                      ? 'Menghitung skor…'
                      : scoreInfo
                      ? `Skor ${scoreInfo.score}/100 · ${scoreInfo.label}`
                      : 'Ketuk untuk lihat detail analisis'}
                  </p>
                </div>
              ) : (
                <p className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                  Pilih kandidat di peta/daftar untuk melihat skor
                </p>
              )}
            </div>
            <span className="shrink-0 p-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
              {mobileSheetExpanded ? <FiChevronDown /> : <FiChevronUp />}
            </span>
          </button>

          {mobileSheetExpanded && (
            <div className="max-h-[65vh] overflow-y-auto px-4 pb-6 pt-2 border-t border-slate-100 dark:border-slate-800">
              {scorePanelContent}
            </div>
          )}
        </div>
      )}

      {/* ══ TAB PERBANDINGAN ══ */}
      {activeTab === 'compare' && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
              <FiBarChart2 className="text-indigo-500" />
              Perbandingan Kandidat
            </h3>
            {compareIds.length < 2 && (
              <span className="text-xs text-slate-400">
                Centang minimal 2 kandidat di panel kiri pada tab Peta & Analisis
              </span>
            )}
          </div>
          <CompareTable compareData={compareQuery.data} loading={compareQuery.isFetching} />
        </div>
      )}

      {/* ══ TAB ALTERNATIF TEKS PETA (AKSESIBILITAS) ══ */}
      {activeTab === 'table' && (
        <MapDataTable
          mapData={mapDataQuery.data}
          candidates={candidates}
          nearbyCompetitors={analysisData?.nearbyCompetitors}
          selectedCandidateId={selectedCandidateId}
          onSelectCandidate={(id) => {
            setSelectedCandidateId(id);
            setActiveTab('map');
          }}
        />
      )}
    </div>
  );
}

export default function ExpansionPage() {
  return (
    <QueryClientProvider client={queryClient}>
      <ExpansionPageInner />
    </QueryClientProvider>
  );
}
