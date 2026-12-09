import React from 'react';
import { useTheme } from '../hooks/useTheme';

export default function DashboardPage() {
  const { resolvedTheme } = useTheme();
  const baseUrl =
    import.meta.env.VITE_STREAMLIT_URL || 'http://localhost:8501/?embed=true';

  const themeOption = resolvedTheme === 'dark' ? 'dark_theme' : 'light_theme';

  let iframeSrc = '';
  try {
    const parsed = new URL(baseUrl, window.location.origin);
    parsed.searchParams.set('embed', 'true');
    parsed.searchParams.set('embed_options', themeOption);
    iframeSrc = parsed.toString();
  } catch {
    const sep = baseUrl.includes('?') ? '&' : '?';
    iframeSrc = `${baseUrl}${sep}embed=true&embed_options=${themeOption}`;
  }

  return (
    <div className="w-full h-[calc(100vh-64px)] bg-slate-50 dark:bg-slate-950 transition-colors">
      <iframe
        key={themeOption}
        src={iframeSrc}
        title="Lintang Bakso Analytics Dashboard (Streamlit)"
        className="w-full h-full border-0"
        allow="clipboard-write"
      />
    </div>
  );
}
