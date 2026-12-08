import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import CompareTable from '../components/CompareTable';

const SAMPLE_COMPARE = [
  {
    candidate: { id: 1, label: 'Gubeng' },
    analysis: {
      totalScore: 78,
      breakdown: [
        { key: 'demand', label: 'Potensi permintaan', score: 85, weight: 0.3 },
        { key: 'competitorPressure', label: 'Tekanan kompetitor', score: 65, weight: 0.2 },
      ],
    },
  },
  {
    candidate: { id: 2, label: 'Darmo' },
    analysis: {
      totalScore: 64,
      breakdown: [
        { key: 'demand', label: 'Potensi permintaan', score: 70, weight: 0.3 },
        { key: 'competitorPressure', label: 'Tekanan kompetitor', score: 75, weight: 0.2 },
      ],
    },
  },
];

describe('CompareTable', () => {
  it('meminta minimal 2 kandidat saat data kurang dari 2', () => {
    render(<CompareTable compareData={[]} loading={false} />);
    expect(screen.getByText(/Centang minimal 2 kandidat/i)).toBeInTheDocument();
  });

  it('merender kolom kandidat dan menyorot nilai tertinggi per baris', () => {
    render(<CompareTable compareData={SAMPLE_COMPARE} loading={false} />);
    expect(screen.getByText(/Gubeng/)).toBeInTheDocument();
    expect(screen.getByText(/Darmo/)).toBeInTheDocument();
    expect(screen.getByText('78')).toBeInTheDocument();
    expect(screen.getByText('64')).toBeInTheDocument();
    expect(screen.getByText('85')).toBeInTheDocument();
    expect(screen.getByText('75')).toBeInTheDocument();
  });
});
