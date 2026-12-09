import React from 'react';
import { FiSun, FiMoon } from 'react-icons/fi';
import { useTheme } from '../hooks/useTheme';

export default function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  const isDark = resolvedTheme === 'dark';

  const handleToggle = () => {
    setTheme(isDark ? 'light' : 'dark');
  };

  return (
    <button
      type="button"
      onClick={handleToggle}
      aria-label={isDark ? 'Ubah ke mode terang' : 'Ubah ke mode gelap'}
      aria-pressed={isDark}
      title={isDark ? 'Mode Terang' : 'Mode Gelap'}
      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-bold text-slate-700 shadow-sm hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700 transition-colors"
    >
      {isDark ? (
        <>
          <FiSun className="text-amber-400 text-sm" />
          <span className="hidden sm:inline">Light</span>
        </>
      ) : (
        <>
          <FiMoon className="text-slate-600 text-sm" />
          <span className="hidden sm:inline">Dark</span>
        </>
      )}
    </button>
  );
}
