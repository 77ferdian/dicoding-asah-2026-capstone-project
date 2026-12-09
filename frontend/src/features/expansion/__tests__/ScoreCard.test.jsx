import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import ScoreCard from '../components/ScoreCard';

describe('ScoreCard', () => {
  it('menampilkan placeholder saat skor belum dipilih', () => {
    render(<ScoreCard score={null} loading={false} />);
    expect(screen.getByText(/Pilih kandidat/i)).toBeInTheDocument();
  });

  it('menampilkan angka skor dan teks label untuk skor potensial', () => {
    render(<ScoreCard score={82} loading={false} />);
    expect(screen.getByText('82')).toBeInTheDocument();
    expect(screen.getByText('Sangat Potensial')).toBeInTheDocument();
  });

  it('menampilkan label Kurang Disarankan saat skor di bawah 40', () => {
    render(<ScoreCard score={32} loading={false} />);
    expect(screen.getByText('32')).toBeInTheDocument();
    expect(screen.getByText('Kurang Disarankan')).toBeInTheDocument();
  });
});
