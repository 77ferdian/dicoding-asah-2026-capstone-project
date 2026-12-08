import { describe, it, expect } from 'vitest';
import { getScoreInfo } from '../utils/scoreLabel';

describe('getScoreInfo', () => {
  it('mengembalikan Sangat Potensial untuk skor >= 75', () => {
    expect(getScoreInfo(75).label).toBe('Sangat Potensial');
    expect(getScoreInfo(92).color).toBe('green');
  });

  it('mengembalikan Potensial untuk skor 60-74', () => {
    expect(getScoreInfo(60).label).toBe('Potensial');
    expect(getScoreInfo(74).color).toBe('lime');
  });

  it('mengembalikan Perlu Pertimbangan untuk skor 40-59', () => {
    expect(getScoreInfo(40).label).toBe('Perlu Pertimbangan');
    expect(getScoreInfo(59).color).toBe('yellow');
  });

  it('mengembalikan Kurang Disarankan untuk skor < 40', () => {
    expect(getScoreInfo(39).label).toBe('Kurang Disarankan');
    expect(getScoreInfo(0).color).toBe('red');
  });
});
