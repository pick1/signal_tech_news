import { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import type { Entry, EntryListResponse } from '@shared/index';

interface UseEntriesOptions {
  search?: string;
  category?: string;
  limit?: number;
}

interface UseEntriesReturn {
  entries: Entry[];
  total: number;
  loading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useEntries(options: UseEntriesOptions = {}): UseEntriesReturn {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchEntries = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const params: Record<string, string | number> = {
        limit: options.limit || 100,
      };
      if (options.search) params.search = options.search;
      if (options.category) params.category = options.category;
      const data: EntryListResponse = await api.getEntries(params);
      setEntries(data.entries);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch entries');
    } finally {
      setLoading(false);
    }
  }, [options.search, options.category, options.limit]);

  useEffect(() => {
    fetchEntries();
  }, [fetchEntries]);

  return { entries, total, loading, error, refetch: fetchEntries };
}