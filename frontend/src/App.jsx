import React, { useState } from 'react';
import PropTypes from 'prop-types';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { LocaleProvider } from './contexts/LocaleContext';
import { ThemeProvider } from './contexts/ThemeContext';
import Navbar from './components/common/Navbar';
import Footer from './components/common/Footer';
import AiChatSidebar from './components/ai/AiChatSidebar';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import BenchmarkingPage from './pages/BenchmarkingPage';
import ExpansionPage from './features/expansion/pages/ExpansionPage';

function ProtectedRoute({ children }) {
  const accessToken =
    typeof window !== 'undefined' ? window.localStorage.getItem('accessToken') : null;

  if (!accessToken) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

ProtectedRoute.propTypes = {
  children: PropTypes.node.isRequired,
};

function AppLayout({ children }) {
  const [chatOpen, setChatOpen] = useState(false);

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 dark:bg-slate-950 text-slate-800 dark:text-slate-100 transition-colors">
      <Navbar onToggleChat={() => setChatOpen((prev) => !prev)} chatOpen={chatOpen} />
      <div className={`flex-1 flex flex-col transition-all ${chatOpen ? 'lg:pr-96' : ''}`}>
        <main className="flex-1">{children}</main>
        <Footer />
      </div>
      <AiChatSidebar isOpen={chatOpen} onClose={() => setChatOpen(false)} />
    </div>
  );
}

AppLayout.propTypes = {
  children: PropTypes.node.isRequired,
};

export default function App() {
  return (
    <ThemeProvider>
      <LocaleProvider>
        <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <Routes>
            {/* Public Route */}
            <Route path="/login" element={<LoginPage />} />

            {/* Protected Routes */}
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <DashboardPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route
              path="/benchmarking"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <BenchmarkingPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route
              path="/expansion"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <ExpansionPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route
              path="/dashboard/expansion"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <ExpansionPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />

            {/* Fallback */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </LocaleProvider>
    </ThemeProvider>
  );
}
