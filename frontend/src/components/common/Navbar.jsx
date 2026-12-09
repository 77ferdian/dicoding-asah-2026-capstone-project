import React from 'react';
import PropTypes from 'prop-types';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  FiBarChart2,
  FiPieChart,
  FiLogOut,
  FiUser,
  FiMapPin,
  FiMessageSquare,
} from 'react-icons/fi';
import { useLocale } from '../../contexts/LocaleContext';
import ThemeToggle from '../ThemeToggle';
import { getUserInfo } from '../../utils/auth';
import { apiClient } from '../../utils/api';

export default function Navbar({ onToggleChat, chatOpen }) {
  const { t } = useLocale();
  const navigate = useNavigate();
  const user = getUserInfo();

  const handleLogout = async () => {
    if (window.confirm('Apakah Anda yakin ingin keluar?')) {
      await apiClient.logout();
      navigate('/login');
    }
  };

  const navClass = ({ isActive }) =>
    `flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-semibold transition-colors ${isActive
      ? 'bg-orange-50 text-orange-600 shadow-sm border border-orange-100 dark:bg-orange-950/50 dark:text-orange-400 dark:border-orange-800/60'
      : 'text-slate-600 hover:text-orange-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:text-orange-400 dark:hover:bg-slate-800'
    }`;

  return (
    <header className="sticky top-0 z-[9999] bg-white/95 dark:bg-slate-900/95 backdrop-blur-md border-b border-slate-200 dark:border-slate-800 shadow-xs transition-colors">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Brand */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-orange-600 to-amber-500 flex items-center justify-center text-white font-bold text-xl shadow-md shadow-orange-500/20">
            🍜
          </div>
          <div>
            <h1 className="text-base font-bold text-slate-900 dark:text-white leading-tight">Lintang Bakso</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 hidden sm:block font-medium">
              Customer Intelligence Dashboard
            </p>
          </div>
        </div>

        {/* Navigation Links */}
        <nav className="flex items-center gap-1.5 sm:gap-2">
          <NavLink to="/" end className={navClass}>
            <FiPieChart className="text-base" />
            <span className="hidden sm:inline">{t.dashboard}</span>
          </NavLink>
          <NavLink to="/benchmarking" className={navClass}>
            <FiBarChart2 className="text-base" />
            <span className="hidden sm:inline">{t.benchmarking}</span>
          </NavLink>
          <NavLink to="/expansion" className={navClass}>
            <FiMapPin className="text-base" />
            <span className="hidden sm:inline">Ekspansi Cabang</span>
          </NavLink>
        </nav>

        {/* Right Actions */}
        <div className="flex items-center gap-2 sm:gap-2.5">
          {/* AI Chat Sidebar Toggle */}
          {onToggleChat && (
            <button
              type="button"
              onClick={onToggleChat}
              aria-label={chatOpen ? 'Tutup asisten AI' : 'Buka asisten AI'}
              aria-pressed={chatOpen}
              title={chatOpen ? 'Tutup Asisten AI' : 'Tanya Asisten AI'}
              className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-bold transition ${chatOpen
                  ? 'bg-indigo-600 text-white border-indigo-600 shadow-sm'
                  : 'border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800'
                }`}
            >
              <FiMessageSquare className="text-sm" />
              <span className="hidden md:inline">AI Chat</span>
            </button>
          )}

          {/* Toggle Dark / Light Mode (menggantikan tombol bahasa) */}
          <ThemeToggle />

          {/* User Badge */}
          <div className="hidden md:flex items-center gap-2 pl-2 border-l border-slate-200 dark:border-slate-700">
            <div className="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 flex items-center justify-center text-sm font-semibold">
              <FiUser />
            </div>
            <div className="text-left">
              <p className="text-xs font-semibold text-slate-800 dark:text-slate-100 line-clamp-1">{user.fullName}</p>
              <span className="text-[10px] text-emerald-600 dark:text-emerald-400 font-medium">● Owner</span>
            </div>
          </div>

          {/* Logout Button */}
          <button
            type="button"
            onClick={handleLogout}
            title={t.logout}
            aria-label={t.logout}
            className="p-2 rounded-lg text-slate-500 dark:text-slate-400 hover:text-red-600 dark:hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/40 transition"
          >
            <FiLogOut className="text-lg" />
          </button>
        </div>
      </div>
    </header>
  );
}

Navbar.propTypes = {
  onToggleChat: PropTypes.func,
  chatOpen: PropTypes.bool,
};
