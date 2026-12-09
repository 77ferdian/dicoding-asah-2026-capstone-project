import React, { useState, useRef, useEffect } from 'react';
import PropTypes from 'prop-types';
import { FiX, FiSend, FiMessageSquare, FiChevronDown, FiChevronUp, FiAlertCircle } from 'react-icons/fi';
import { apiClient } from '../../utils/api';

const STARTER_PROMPTS = [
  'Ringkas sentimen rasa Lintang Bakso',
  'Bandingkan dengan kompetitor sekitar',
  'Saran perbaikan pelayanan pelanggan',
];

const MAX_QUESTION_CHARS = 1000;

export default function AiChatSidebar({ isOpen, onClose }) {
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      text: 'Halo! Saya Asisten AI Lintang Bakso. Tanyakan ringkasan ulasan pelanggan, performa aspek (rasa, harga, pelayanan, tempat), atau perbandingan kompetitor.',
      recommendations: [],
      evidence: [],
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [expandedEvidenceId, setExpandedEvidenceId] = useState(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    if (isOpen) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, isOpen]);

  if (!isOpen) return null;

  const sendQuestion = async (rawQuestion) => {
    const question = rawQuestion.trim();
    if (!question || loading) return;
    if (question.length > MAX_QUESTION_CHARS) {
      setErrorMsg(`Pertanyaan maksimal ${MAX_QUESTION_CHARS} karakter.`);
      return;
    }

    setErrorMsg('');
    const userMsg = {
      id: `user-${Date.now()}`,
      role: 'user',
      text: question,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      const res = await apiClient.sendChatMessage({ question });
      const data = res?.data ?? res ?? {};
      const assistantMsg = {
        id: `ai-${Date.now()}`,
        role: 'assistant',
        text: data.answer || data.executiveSummary || 'Tidak ada ringkasan yang tersedia.',
        recommendations: Array.isArray(data.actionableRecommendations)
          ? data.actionableRecommendations
          : [],
        evidence: Array.isArray(data.evidence) ? data.evidence : [],
        intent: data.intent,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      const status = err?.response?.status;
      if (status === 429) {
        setErrorMsg('Terlalu banyak permintaan AI. Mohon tunggu sebentar.');
      } else if (status === 503) {
        setErrorMsg('Layanan AI sedang sibuk atau belum aktif. Coba lagi nanti.');
      } else {
        setErrorMsg(err?.response?.data?.message || 'Gagal menghubungi Asisten AI.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendQuestion(input);
  };

  return (
    <aside
      aria-label="Panel Asisten AI"
      className="fixed top-16 right-0 bottom-0 z-[9990] w-full sm:w-96 bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 shadow-2xl flex flex-col transition-colors"
    >
      {/* Header */}
      <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50/80 dark:bg-slate-900">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 text-white flex items-center justify-center">
            <FiMessageSquare className="text-sm" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-900 dark:text-white leading-tight">Asisten AI Bisnis</h2>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">Ringkasan ulasan & saran strategi</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Tutup panel AI"
          className="p-1.5 rounded-lg text-slate-500 dark:text-slate-400 hover:bg-slate-200/70 dark:hover:bg-slate-800 transition"
        >
          <FiX className="text-lg" />
        </button>
      </div>

      {/* Starter Chips */}
      <div className="px-3 py-2 border-b border-slate-100 dark:border-slate-800 flex flex-wrap gap-1.5 bg-white dark:bg-slate-900">
        {STARTER_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            disabled={loading}
            onClick={() => sendQuestion(prompt)}
            className="text-[11px] px-2.5 py-1 rounded-full bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border border-indigo-200/70 dark:border-indigo-800 hover:bg-indigo-100 dark:hover:bg-indigo-900/60 disabled:opacity-50 transition text-left"
          >
            {prompt}
          </button>
        ))}
      </div>

      {/* Message List */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {messages.map((msg) => {
          const isUser = msg.role === 'user';
          const showEvidence = expandedEvidenceId === msg.id;

          return (
            <div key={msg.id} className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}>
              <div
                className={`max-w-[90%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed whitespace-pre-wrap ${
                  isUser
                    ? 'bg-indigo-600 text-white rounded-br-sm'
                    : 'bg-slate-100 dark:bg-slate-800 text-slate-800 dark:text-slate-100 rounded-bl-sm border border-slate-200/70 dark:border-slate-700'
                }`}
              >
                <p>{msg.text}</p>

                {!isUser && msg.recommendations?.length > 0 && (
                  <div className="mt-2.5 pt-2 border-t border-slate-200 dark:border-slate-700 space-y-1">
                    <p className="font-bold text-[11px] text-indigo-700 dark:text-indigo-400">
                      Rekomendasi Tindakan:
                    </p>
                    <ul className="list-disc pl-4 space-y-1 text-[11px] text-slate-700 dark:text-slate-300">
                      {msg.recommendations.map((rec, i) => (
                        <li key={i}>{rec}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {!isUser && msg.evidence?.length > 0 && (
                  <div className="mt-2 pt-2 border-t border-slate-200 dark:border-slate-700">
                    <button
                      type="button"
                      onClick={() => setExpandedEvidenceId(showEvidence ? null : msg.id)}
                      className="flex items-center gap-1 text-[11px] font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
                    >
                      {showEvidence ? <FiChevronUp /> : <FiChevronDown />}
                      Bukti Ulasan ({msg.evidence.length})
                    </button>
                    {showEvidence && (
                      <div className="mt-2 space-y-1.5">
                        {msg.evidence.slice(0, 4).map((ev, idx) => (
                          <div
                            key={idx}
                            className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-[11px]"
                          >
                            <span className="font-semibold text-slate-700 dark:text-slate-200">
                              {ev.usaha || 'Pelanggan'}
                            </span>
                            <p className="text-slate-600 dark:text-slate-400 mt-0.5">&ldquo;{ev.ulasan}&rdquo;</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {loading && (
          <div className="flex items-start">
            <div className="bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-2xl px-3.5 py-2.5 text-xs text-slate-500 dark:text-slate-400 flex items-center gap-2">
              <div className="w-3 h-3 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" />
              Menganalisis ulasan…
            </div>
          </div>
        )}

        {errorMsg && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-xl bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 p-3 text-xs text-red-700 dark:text-red-300"
          >
            <FiAlertCircle className="shrink-0 mt-0.5" />
            <span>{errorMsg}</span>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input Form */}
      <form
        onSubmit={handleSubmit}
        className="p-3 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex items-center gap-2"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Tanya tentang ulasan atau kompetitor…"
          maxLength={MAX_QUESTION_CHARS}
          aria-label="Tulis pertanyaan untuk asisten AI"
          className="flex-1 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs text-slate-800 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          aria-label="Kirim pertanyaan"
          className="p-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50 transition"
        >
          <FiSend className="text-sm" />
        </button>
      </form>
    </aside>
  );
}

AiChatSidebar.propTypes = {
  isOpen: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
};
