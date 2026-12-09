import React from 'react';
import { useLocale } from '../../contexts/LocaleContext';

export default function Footer() {
  const { t } = useLocale();

  return (
    <footer className="mt-16 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 py-6 transition-colors">
      <div className="max-w-7xl mx-auto px-4 text-center">
        <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">
          © 2026 <span className="font-semibold text-slate-700 dark:text-slate-200">Lintang Bakso Analytics</span> — Capstone Project Tim A26-CS065 (Asah 2026 by Dicoding & GoTo)
        </p>
        <p className="text-[11px] text-slate-400 dark:text-slate-500 mt-1">
          {t.tagline}
        </p>
      </div>
    </footer>
  );
}
