import { useQuery } from '@tanstack/react-query';
import * as api from '../api/expansionApi';

export function useCompare(ids, radius = 1000, weights = null) {
  return useQuery({
    queryKey: ['expansion-compare', ids, radius, weights],
    queryFn: () => api.compareCandidates(ids, radius, weights),
    enabled: ids && ids.length >= 2,
    staleTime: 5 * 60 * 1000,
  });
}
