import React from 'react';
import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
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

  it('menampilkan foto outlet di panel kiri dan toggle visibilitas kata sandi', () => {
    render(
      <ThemeProvider>
        <LocaleProvider>
          <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <LoginPage />
          </MemoryRouter>
        </LocaleProvider>
      </ThemeProvider>
    );

    const storefrontImg = screen.getByAltText('Outlet Lintang Bakso');
    expect(storefrontImg).toHaveAttribute('src', '/lintang-bakso-storefront.jpeg');

    const passwordInput = screen.getByPlaceholderText('••••••••');
    expect(passwordInput).toHaveAttribute('type', 'password');

    fireEvent.click(screen.getByRole('button', { name: 'Tampilkan kata sandi' }));
    expect(passwordInput).toHaveAttribute('type', 'text');

    fireEvent.click(screen.getByRole('button', { name: 'Sembunyikan kata sandi' }));
    expect(passwordInput).toHaveAttribute('type', 'password');
  });
});
