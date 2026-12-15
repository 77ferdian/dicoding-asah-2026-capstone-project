import React, { useState, useRef, useEffect } from 'react';
import PropTypes from 'prop-types';
import {
  FiX,
  FiSend,
  FiMessageSquare,
  FiChevronDown,
  FiChevronUp,
  FiAlertCircle,
  FiThumbsUp,
  FiThumbsDown,
  FiCheck,
} from 'react-icons/fi';
import { apiClient } from '../../utils/api';

const STARTER_PROMPTS = [
  'Ringkas sentimen rasa Lintang Bakso',
  'Bandingkan dengan kompetitor sekitar',
  'Saran perbaikan pelayanan pelanggan',
];

const MAX_QUESTION_CHARS = 2000;

export default function AiChatSidebar({ isOpen, onClose }) {
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      text: 'Halo! Saya Asisten AI Lintang Bakso. Tanyakan ringkasan ulasan pelanggan, performa aspek (rasa, harga, pelayanan, tempat), atau perbandingan kompetitor.',
      recommendations: [],
      evidence: [],
      suggestedQuestions: [],
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [expandedEvidenceId, setExpandedEvidenceId] = useState(null);
  // feedbackMap[msgId] = { status: 'idle' | 'asking_reason' | 'submitting' | 'submitted', helpful: bool, reason: string }
  const [feedbackMap, setFeedbackMap] = useState({});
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
    if (question.length < 3) {
      setErrorMsg('Pertanyaan minimal 3 karakter.');
      return;
    }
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
        question,
        text: data.answer || data.executiveSummary || 'Tidak ada ringkasan yang tersedia.',
        recommendations: Array.isArray(data.actionableRecommendations)
          ? data.actionableRecommendations
          : [],
        evidence: Array.isArray(data.evidence) ? data.evidence : [],
        intent: data.intent || 'tanya_sentimen',
        evidenceSource: data.evidence_source || null,
        degraded: Boolean(data.degraded),
        fallbackUsed: Boolean(data.fallback_used),
        warnings: Array.isArray(data.warnings) ? data.warnings : [],
        suggestedQuestions: Array.isArray(data.suggested_questions)
          ? data.suggested_questions.slice(0, 4)
          : [],
        cached: Boolean(data.cached),
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      const status = err?.response?.status;
      if (status === 429) {
        const retrySec =
          err?.response?.data?.retryAfterSeconds ||
          Number(err?.response?.headers?.['retry-after']);
        if (retrySec && Number.isFinite(Number(retrySec))) {
          setErrorMsg(
            `Terlalu banyak permintaan AI. Silakan coba lagi dalam ${Math.ceil(Number(retrySec))} detik.`
          );
        } else {
          setErrorMsg('Terlalu banyak permintaan AI. Mohon tunggu sebentar.');
        }
      } else if (status === 503) {
        setErrorMsg(
          err?.response?.data?.message ||
            'Layanan AI sedang sibuk atau belum aktif. Coba lagi nanti.'
        );
      } else {
        setErrorMsg(err?.response?.data?.message || 'Gagal menghubungi Asisten AI.');
      }
    } finally {
      setLoading(false);
    }
  };

  const submitFeedback = async (msg, helpful, reason = '') => {
    if (!msg?.question) return;
    setFeedbackMap((prev) => ({
      ...prev,
      [msg.id]: { status: 'submitting', helpful, reason },
    }));

    try {
      await apiClient.sendChatFeedback({
        question: msg.question,
        intent: msg.intent || 'tanya_sentimen',
        helpful,
        reason,
        evidence_source: msg.evidenceSource,
        degraded: Boolean(msg.degraded),
        fallback_used: Boolean(msg.fallbackUsed),
      });
      setFeedbackMap((prev) => ({
        ...prev,
        [msg.id]: { status: 'submitted', helpful, reason },
      }));
    } catch {
      setFeedbackMap((prev) => ({
        ...prev,
        [msg.id]: { status: 'idle', helpful: null, reason: '' },
      }));
      setErrorMsg('Gagal mengirim feedback. Silakan coba lagi.');
    }
  };

  const handleThumbClick = (msg, helpful) => {
    const current = feedbackMap[msg.id];
    if (current?.status === 'submitted' || current?.status === 'submitting') return;

    if (helpful) {
      submitFeedback(msg, true, '');
    } else {
      setFeedbackMap((prev) => ({
        ...prev,
        [msg.id]: { status: 'asking_reason', helpful: false, reason: '' },
      }));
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
          const fb = feedbackMap[msg.id];
          const canFeedback = !isUser && msg.id !== 'welcome' && Boolean(msg.question);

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

                {!isUser && msg.warnings?.length > 0 && (
                  <div className="mt-2 px-2 py-1 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 text-[10px] text-amber-700 dark:text-amber-300">
                    {msg.warnings[0]}
                  </div>
                )}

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

                {canFeedback && (
                  <div className="mt-2.5 pt-2 border-t border-slate-200/80 dark:border-slate-700/80">
                    {fb?.status === 'submitted' ? (
                      <span className="inline-flex items-center gap-1 text-[10px] font-medium text-emerald-600 dark:text-emerald-400">
                        <FiCheck className="text-xs" /> Terima kasih atas feedback Anda!
                      </span>
                    ) : (
                      <div className="space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[10px] text-slate-500 dark:text-slate-400">
                            Apakah jawaban ini membantu?
                          </span>
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              disabled={fb?.status === 'submitting'}
                              onClick={() => handleThumbClick(msg, true)}
                              aria-label="Jawaban membantu"
                              title="Membantu"
                              className="p-1 rounded-md text-slate-500 hover:text-emerald-600 hover:bg-emerald-50 dark:text-slate-400 dark:hover:text-emerald-400 dark:hover:bg-emerald-950/50 transition"
                            >
                              <FiThumbsUp className="text-xs" />
                            </button>
                            <button
                              type="button"
                              disabled={fb?.status === 'submitting'}
                              onClick={() => handleThumbClick(msg, false)}
                              aria-label="Jawaban kurang membantu"
                              title="Kurang membantu"
                              className={`p-1 rounded-md transition ${
                                fb?.status === 'asking_reason'
                                  ? 'text-rose-600 bg-rose-50 dark:text-rose-400 dark:bg-rose-950/50'
                                  : 'text-slate-500 hover:text-rose-600 hover:bg-rose-50 dark:text-slate-400 dark:hover:text-rose-400 dark:hover:bg-rose-950/50'
                              }`}
                            >
                              <FiThumbsDown className="text-xs" />
                            </button>
                          </div>
                        </div>

                        {fb?.status === 'asking_reason' && (
                          <div className="flex items-center gap-1.5 pt-0.5">
                            <input
                              type="text"
                              value={fb.reason || ''}
                              onChange={(e) =>
                                setFeedbackMap((prev) => ({
                                  ...prev,
                                  [msg.id]: { ...prev[msg.id], reason: e.target.value },
                                }))
                              }
                              maxLength={500}
                              placeholder="Alasan singkat (opsional)…"
                              aria-label="Alasan feedback"
                              className="flex-1 px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-[11px] text-slate-800 dark:text-slate-100 focus:outline-none focus:border-indigo-500"
                            />
                            <button
                              type="button"
                              onClick={() => submitFeedback(msg, false, fb.reason)}
                              className="px-2 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-[10px] font-semibold transition"
                            >
                              Kirim
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {!isUser && msg.suggestedQuestions?.length > 0 && (
                <div className="mt-1.5 max-w-[90%] flex flex-wrap gap-1">
                  {msg.suggestedQuestions.map((sq, idx) => (
                    <button
                      key={idx}
                      type="button"
                      disabled={loading}
                      onClick={() => sendQuestion(sq)}
                      className="text-[10px] px-2 py-0.5 rounded-full bg-slate-50 dark:bg-slate-800/80 text-indigo-600 dark:text-indigo-300 border border-slate-200 dark:border-slate-700 hover:bg-indigo-50 dark:hover:bg-indigo-950/50 disabled:opacity-50 transition text-left"
                    >
                      {sq}
                    </button>
                  ))}
                </div>
              )}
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
