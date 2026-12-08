import React from 'react';

export default function DashboardPage() {
  const streamlitUrl =
    import.meta.env.VITE_STREAMLIT_URL || 'http://localhost:8501/?embed=true';

  return (
    <div className="w-full h-[calc(100vh-64px)] bg-slate-50">
      <iframe
        src={streamlitUrl}
        title="Lintang Bakso Analytics Dashboard (Streamlit)"
        className="w-full h-full border-0"
        allow="clipboard-write"
      />
    </div>
  );
}
