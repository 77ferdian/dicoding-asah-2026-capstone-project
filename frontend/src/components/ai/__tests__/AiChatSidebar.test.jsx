import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AiChatSidebar from '../AiChatSidebar';
import ThemeToggle from '../../ThemeToggle';
import { ThemeProvider } from '../../../contexts/ThemeContext';
import { useTheme } from '../../../hooks/useTheme';
import { apiClient } from '../../../utils/api';

function ThemeToggleProbe() {
  const { theme, resolvedTheme } = useTheme();
  return (
    <div>
      <span>
        mode:{theme}|resolved:{resolvedTheme}
      </span>
      <ThemeToggle />
    </div>
  );
}

describe('ThemeProvider & ThemeToggle (Light / Dark Mode)', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.classList.remove('dark');
  });

  it('dapat beralih dari light ke dark lalu kembali dari dark ke light', () => {
    localStorage.setItem('theme', 'light');
    render(
      <ThemeProvider>
        <ThemeToggleProbe />
      </ThemeProvider>
    );

    expect(document.documentElement.classList.contains('dark')).toBe(false);
    expect(screen.getByText(/mode:light\|resolved:light/i)).toBeInTheDocument();

    // Klik toggle: light -> dark
    fireEvent.click(screen.getByRole('button', { name: /Ubah ke mode gelap/i }));
    expect(document.documentElement.classList.contains('dark')).toBe(true);
    expect(localStorage.getItem('theme')).toBe('dark');
    expect(screen.getByText(/mode:dark\|resolved:dark/i)).toBeInTheDocument();

    // Klik toggle lagi: dark -> light
    fireEvent.click(screen.getByRole('button', { name: /Ubah ke mode terang/i }));
    expect(document.documentElement.classList.contains('dark')).toBe(false);
    expect(localStorage.getItem('theme')).toBe('light');
    expect(screen.getByText(/mode:light\|resolved:light/i)).toBeInTheDocument();
  });

  it('dapat beralih ke light ketika awal dibuka dalam mode dark', () => {
    localStorage.setItem('theme', 'dark');
    render(
      <ThemeProvider>
        <ThemeToggleProbe />
      </ThemeProvider>
    );

    expect(document.documentElement.classList.contains('dark')).toBe(true);

    fireEvent.click(screen.getByRole('button', { name: /Ubah ke mode terang/i }));
    expect(document.documentElement.classList.contains('dark')).toBe(false);
    expect(localStorage.getItem('theme')).toBe('light');
  });
});

describe('AiChatSidebar', () => {
  beforeEach(() => {
    window.HTMLElement.prototype.scrollIntoView = vi.fn();
  });

  it('tidak merender panel saat isOpen=false', () => {
    render(<AiChatSidebar isOpen={false} onClose={vi.fn()} />);
    expect(screen.queryByLabelText('Panel Asisten AI')).not.toBeInTheDocument();
  });

  it('mengirim pertanyaan via starter prompt dan merender jawaban serta rekomendasi', async () => {
    const spy = vi.spyOn(apiClient, 'sendChatMessage').mockResolvedValueOnce({
      status: 'success',
      data: {
        answer: 'Ringkasan rasa sangat positif <script>alert(1)</script>',
        actionableRecommendations: ['Pertahankan kualitas kaldu'],
        evidence: [
          { usaha: 'Lintang Bakso', ulasan: 'Kuah mantap', sentimen: 'positive', aspek: ['rasa'] },
        ],
      },
    });

    render(<AiChatSidebar isOpen={true} onClose={vi.fn()} />);
    fireEvent.click(screen.getByText('Ringkas sentimen rasa Lintang Bakso'));

    await waitFor(() => {
      expect(screen.getByText(/Ringkasan rasa sangat positif/i)).toBeInTheDocument();
    });
    expect(screen.getByText('Pertahankan kualitas kaldu')).toBeInTheDocument();
    expect(spy).toHaveBeenCalledTimes(1);
    spy.mockRestore();
  });

  it('menampilkan pesan error ramah saat backend mengembalikan 429', async () => {
    const spy = vi.spyOn(apiClient, 'sendChatMessage').mockRejectedValueOnce({
      response: { status: 429, data: { retryAfterSeconds: 45 } },
    });

    render(<AiChatSidebar isOpen={true} onClose={vi.fn()} />);
    const input = screen.getByLabelText('Tulis pertanyaan untuk asisten AI');
    fireEvent.change(input, { target: { value: 'Bagaimana harga bakso?' } });
    fireEvent.submit(input.closest('form'));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/Terlalu banyak permintaan AI/i);
      expect(screen.getByRole('alert')).toHaveTextContent(/45 detik/i);
    });
    spy.mockRestore();
  });

  it('dapat mengirim feedback positif (helpful=true) dan klik suggested_questions', async () => {
    const chatSpy = vi.spyOn(apiClient, 'sendChatMessage').mockResolvedValue({
      status: 'success',
      data: {
        intent: 'tanya_sentimen',
        answer: 'Sentimen harga cenderung positif.',
        actionableRecommendations: [],
        evidence: [],
        evidence_source: 'semantic_chroma',
        suggested_questions: ['Apa keluhan utama soal tempat?'],
      },
    });
    const fbSpy = vi.spyOn(apiClient, 'sendChatFeedback').mockResolvedValueOnce({
      status: 'success',
      data: { ok: true, logged: true },
    });

    render(<AiChatSidebar isOpen={true} onClose={vi.fn()} />);
    fireEvent.click(screen.getByText('Ringkas sentimen rasa Lintang Bakso'));

    await waitFor(() => {
      expect(screen.getByText('Sentimen harga cenderung positif.')).toBeInTheDocument();
    });

    // Klik tombol feedback membantu
    fireEvent.click(screen.getByLabelText('Jawaban membantu'));

    await waitFor(() => {
      expect(fbSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          question: 'Ringkas sentimen rasa Lintang Bakso',
          intent: 'tanya_sentimen',
          helpful: true,
          evidence_source: 'semantic_chroma',
        })
      );
      expect(screen.getByText(/Terima kasih atas feedback Anda/i)).toBeInTheDocument();
    });

    // Klik suggested question chip
    fireEvent.click(screen.getByText('Apa keluhan utama soal tempat?'));
    await waitFor(() => {
      expect(chatSpy).toHaveBeenCalledTimes(2);
    });

    chatSpy.mockRestore();
    fbSpy.mockRestore();
  });
});
