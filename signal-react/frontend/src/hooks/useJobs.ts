import { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import type { Job, JobListResponse } from '@shared/index';

interface UseJobsOptions {
  status?: string;
  limit?: number;
  pollInterval?: number;
}

interface UseJobsReturn {
  jobs: Job[];
  total: number;
  loading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
  retryJob: (jobId: string) => Promise<void>;
}

export function useJobs(options: UseJobsOptions = {}): UseJobsReturn {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchJobs = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data: JobListResponse = await api.getJobs({
        status: options.status,
        limit: options.limit || 50,
      });
      setJobs(data.jobs ?? []);
      setTotal(data.total ?? 0);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch jobs');
    } finally {
      setLoading(false);
    }
  }, [options.status, options.limit]);

  useEffect(() => {
    fetchJobs();
    
    if (options.pollInterval && options.pollInterval > 0) {
      const interval = setInterval(fetchJobs, options.pollInterval);
      return () => clearInterval(interval);
    }
  }, [fetchJobs, options.pollInterval]);

  const retryJob = async (jobId: string) => {
    try {
      const updatedJob = await api.retryJob(jobId);
      setJobs((prev) => prev.map((j) => (j.id === jobId ? updatedJob : j)));
    } catch (err) {
      throw err;
    }
  };

  return { jobs, total, loading, error, refetch: fetchJobs, retryJob };
}