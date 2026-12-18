import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { FiLock, FiUser, FiArrowRight, FiInfo, FiAlertTriangle } from 'react-icons/fi';
import { useLocale } from '../contexts/LocaleContext';
import ThemeToggle from '../components/ThemeToggle';
import { apiClient } from '../utils/api';
import { isAuthenticated } from '../utils/auth';

export default function LoginPage() {
  const { t } = useLocale();
  const navigate = useNavigate();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  useEffect(() => {
    if (isAuthenticated()) {
      navigate('/', { replace: true });
    }
  }, [navigate]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMessage('');
    if (!username.trim() || !password) {
      setErrorMessage('Nama pengguna dan kata sandi wajib diisi.');
      return;
    }

    setLoading(true);
    try {
      await apiClient.login({ username, password });
      navigate('/');
    } catch (err) {
      setErrorMessage(err.message || 'Login gagal. Periksa username dan password Anda.');
    } finally {
      setLoading(false);
    }
  };

  return (
      <div className="min-h-screen bg-gradient-to-br from-orange-50 via-slate-50 to-amber-50 dark:from-slate-950 dark:via-slate-900 dark:to-orange-950 flex items-center justify-center p-4 relative transition-colors">
        <div className="absolute top-4 right-4 z-10">
          <ThemeToggle />
        </div>
        <div className="w-full max-w-md bg-white dark:bg-slate-900 rounded-3xl p-8 sm:p-10 shadow-2xl border border-slate-100 dark:border-slate-800 relative overflow-hidden">
          {/* Decorative Top Accent */}
          <div className="absolute top-0 left-0 right-0 h-2 bg-gradient-to-r from-orange-500 via-amber-500 to-orange-600"></div>

          {/* Brand Header */}
          <div className="text-center mb-8">
            <img
              src="/lintang-bakso.jpg"
              alt="Logo Lintang Bakso"
              className="w-16 h-16 rounded-2xl object-cover mx-auto mb-4 shadow-lg shadow-orange-500/30"
            />
            <h2 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">Lintang Bakso</h2>
            <p className="text-xs font-semibold text-orange-600 dark:text-orange-400 uppercase tracking-wider mt-1">
              Customer Intelligence Platform
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-2">
              {t.loginSubtext}
            </p>
          </div>

          {/* Demo Hint Banner */}
          <div className="p-3 mb-6 rounded-xl bg-orange-50 dark:bg-orange-950/40 border border-orange-200/80 dark:border-orange-800/60 text-orange-900 dark:text-orange-200 text-xs flex items-start gap-2">
            <FiInfo className="text-base text-orange-600 dark:text-orange-400 shrink-0 mt-0.5" />
            <div className="text-[11px] leading-relaxed">
              <span className="font-bold">Akun Demo Default:</span>
              <br />
              Username: <code className="bg-orange-100 dark:bg-orange-900/60 px-1 py-0.5 rounded font-mono">owner_lintang</code> | Password: <code className="bg-orange-100 dark:bg-orange-900/60 px-1 py-0.5 rounded font-mono">secret_password123</code>
            </div>
          </div>

          {/* Error Alert */}
          {errorMessage && (
            <div className="p-3 mb-5 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs font-medium flex items-start gap-2">
              <FiAlertTriangle className="text-sm shrink-0 mt-0.5" aria-hidden="true" />
              <span>{errorMessage}</span>
            </div>
          )}

          {/* Login Form */}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                {t.username}
              </label>
              <div className="relative">
                <FiUser className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 text-base" />
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Masukkan nama pengguna"
                  autoComplete="username"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm font-medium text-slate-800 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-orange-500/20 focus:border-orange-500 transition"
                  required
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                {t.password}
              </label>
              <div className="relative">
                <FiLock className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 text-base" />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm font-medium text-slate-800 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-orange-500/20 focus:border-orange-500 transition"
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full mt-2 py-3 rounded-xl bg-gradient-to-r from-orange-600 to-amber-500 hover:from-orange-700 hover:to-amber-600 text-white font-bold text-sm shadow-lg shadow-orange-500/25 transition-all flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer"
            >
              <span>{loading ? 'Memverifikasi...' : t.signIn}</span>
              <FiArrowRight className="text-base" />
            </button>
          </form>

          <p className="text-center text-[11px] text-slate-400 mt-8">
            A26-CS065 Capstone Project · Asah 2026 Dicoding × GoTo
          </p>
        </div>
      </div>
      );
}
