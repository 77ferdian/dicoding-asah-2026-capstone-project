import React from 'react';
import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ThemeProvider } from '../../contexts/ThemeContext';
import { LocaleProvider } from '../../contexts/LocaleContext';
import LoginPage from '../LoginPage';
import { apiClient } from '../../utils/api';

describe('LoginPage & apiClient._mockLogin', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('tidak mengisi otomatis kolom username dan password saat halaman dibuka', () => {
    render(
      <ThemeProvider>
        <LocaleProvider>
          <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <LoginPage />
          </MemoryRouter>
        </LocaleProvider>
      </ThemeProvider>
    );

    const usernameInput = screen.getByPlaceholderText('Masukkan nama pengguna');
    const passwordInput = screen.getByPlaceholderText('••••••••');

    expect(usernameInput.value).toBe('');
    expect(passwordInput.value).toBe('');
  });

  it('menolak sandi yang salah pada _mockLogin', () => {
    expect(() =>
      apiClient._mockLogin({ username: 'owner_lintang', password: 'sandi_salah' })
    ).toThrow(/Nama pengguna atau kata sandi salah/i);
  });
});
