import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import CandidateList from '../components/CandidateList';

const SAMPLE_CANDIDATES = [
  { id: 1, label: 'Jl. Gubeng Raya No. 10', lat: -7.265, lng: 112.751 },
  { id: 2, label: 'Jl. Raya Darmo No. 45', lat: -7.270, lng: 112.734 },
];

describe('CandidateList', () => {
  it('menampilkan pesan kosong saat daftar kandidat kosong', () => {
    render(
      <CandidateList
        candidates={[]}
        selectedId={null}
        compareIds={[]}
        onSelect={vi.fn()}
        onDelete={vi.fn()}
        onToggleCompare={vi.fn()}
        loading={false}
      />
    );
    expect(screen.getByText(/Belum ada kandidat lokasi/i)).toBeInTheDocument();
  });

  it('menampilkan daftar kandidat dan memanggil handler pilih, bandingkan, dan hapus', () => {
    const onSelect = vi.fn();
    const onDelete = vi.fn();
    const onToggleCompare = vi.fn();

    render(
      <CandidateList
        candidates={SAMPLE_CANDIDATES}
        selectedId={1}
        compareIds={[1]}
        onSelect={onSelect}
        onDelete={onDelete}
        onToggleCompare={onToggleCompare}
        loading={false}
      />
    );

    expect(screen.getByText('Jl. Gubeng Raya No. 10')).toBeInTheDocument();
    expect(screen.getByText('Jl. Raya Darmo No. 45')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Jl. Raya Darmo No. 45'));
    expect(onSelect).toHaveBeenCalledWith(2);

    fireEvent.click(screen.getByLabelText('Tambah ke perbandingan'));
    expect(onToggleCompare).toHaveBeenCalledWith(2);

    fireEvent.click(screen.getByLabelText('Hapus kandidat Jl. Gubeng Raya No. 10'));
    expect(onDelete).toHaveBeenCalledWith(1);
  });
});
