import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FiLock,
  FiUser,
  FiArrowRight,
  FiInfo,
  FiAlertTriangle,
  FiEye,
  FiEyeOff,
} from 'react-icons/fi';
import { useLocale } from '../contexts/LocaleContext';
import ThemeToggle from '../components/ThemeToggle';
import { apiClient } from '../utils/api';
import { isAuthenticated } from '../utils/auth';

export default function LoginPage() {
  const { t } = useLocale();
  const navigate = useNavigate();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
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
    <div className="min-h-screen w-full flex flex-col lg:flex-row bg-white dark:bg-slate-950 transition-colors overflow-x-hidden">
      {/* Left Photo Panel */}
      <div className="relative w-full lg:w-[54%] h-60 sm:h-72 lg:h-auto lg:min-h-screen shrink-0 overflow-hidden bg-slate-900">
        <img
          src="/lintang-bakso-storefront.jpeg"
          alt="Outlet Lintang Bakso"
          className="w-full h-full object-cover object-[12%_35%]"
        />
        <div
          className="absolute inset-0 bg-gradient-to-t from-slate-950/85 via-slate-950/25 to-transparent pointer-events-none"
          aria-hidden="true"
        />

        <div className="absolute bottom-5 left-6 right-10 lg:bottom-12 lg:left-10 lg:right-24 z-10 text-white">
          <h2 className="text-xl sm:text-2xl lg:text-3xl font-extrabold tracking-tight drop-shadow-sm">
            Customer Intelligence Platform
          </h2>
          <p className="mt-1.5 text-xs sm:text-sm text-white/90 max-w-md leading-relaxed drop-shadow-sm">
            Pantau sentimen ulasan pelanggan, performa aspek kuliner, dan strategi ekspansi cabang secara menyeluruh.
          </p>
        </div>

        {/* Smooth Curved Divider */}
        <svg
          viewBox="0 0 80 1000"
          preserveAspectRatio="none"
          aria-hidden="true"
          className="hidden lg:block absolute top-0 -right-px h-full w-16 xl:w-20 pointer-events-none z-10 text-white dark:text-slate-950 drop-shadow-[-6px_0_14px_rgba(15,23,42,0.12)]"
        >
          <path d="M80,0 L80,1000 L48,1000 Q-8,500 48,0 Z" fill="currentColor" />
        </svg>
      </div>

      {/* Right Form Panel */}
      <div className="relative flex-1 flex flex-col justify-center bg-white dark:bg-slate-950 px-6 py-8 sm:px-12 lg:px-12 xl:px-16">
        <div className="absolute top-4 right-4 sm:top-6 sm:right-6 z-20">
          <ThemeToggle />
        </div>

        <div className="w-full max-w-md mx-auto">
          {/* Brand Header */}
          <div className="flex items-center gap-3 mb-6">
            <img
              src="/lintang-bakso.jpg"
              alt="Logo Lintang Bakso"
              className="w-10 h-10 rounded-xl object-cover shadow-md shadow-orange-500/20"
            />
            <div>
              <span className="block text-sm font-black text-slate-900 dark:text-white tracking-tight">
                Lintang Bakso
              </span>
              <span className="block text-[11px] font-bold text-orange-600 dark:text-orange-400 uppercase tracking-wider">
                Customer Intelligence Platform
              </span>
            </div>
          </div>

          <div className="mb-6">
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
              Masuk ke Akun
            </h1>
            <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-2 leading-relaxed">
              {t.loginSubtext}
            </p>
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
                <FiUser className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 text-base" aria-hidden="true" />
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Masukkan nama pengguna"
                  autoComplete="username"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-orange-200/80 dark:border-slate-700 bg-orange-50/30 dark:bg-slate-900 text-sm font-medium text-slate-800 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-orange-500/20 focus:border-orange-500 transition"
                  required
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                {t.password}
              </label>
              <div className="relative">
                <FiLock className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 text-base" aria-hidden="true" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  autoComplete="current-password"
                  className="w-full pl-10 pr-11 py-2.5 rounded-xl border border-orange-200/80 dark:border-slate-700 bg-orange-50/30 dark:bg-slate-900 text-sm font-medium text-slate-800 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-orange-500/20 focus:border-orange-500 transition"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi'}
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition cursor-pointer"
                >
                  {showPassword ? <FiEyeOff className="text-base" /> : <FiEye className="text-base" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full mt-2 py-3.5 rounded-xl bg-gradient-to-r from-orange-600 to-orange-500 hover:from-orange-700 hover:to-orange-600 text-white font-bold text-sm shadow-lg shadow-orange-500/30 transition-all flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer"
            >
              <span>{loading ? 'Memverifikasi...' : t.signIn}</span>
              <FiArrowRight className="text-base" aria-hidden="true" />
            </button>
          </form>

          <p className="text-center text-[11px] text-slate-400 mt-8">
            A26-CS065 Capstone Project · Asah 2026 Dicoding × GoTo
          </p>
        </div>
      </div>
    </div>
  );
}
