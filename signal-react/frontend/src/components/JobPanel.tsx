import type { Job } from '@shared/index';

interface JobPanelProps {
  jobs: Job[];
  loading: boolean;
  onRetry: (jobId: string) => Promise<void>;
}

const STATUS_LABELS: Record<string, string> = {
  queued: 'queued',
  running: 'running',
  done: 'done',
  failed: 'failed',
};

const STATUS_CLASSES: Record<string, string> = {
  queued: 'job-status queued',
  running: 'job-status running',
  done: 'job-status done',
  failed: 'job-status failed',
};

export function JobPanel({ jobs, loading, onRetry }: JobPanelProps) {
  const activeJobs = jobs.filter((j) => j.status === 'queued' || j.status === 'running');
  const failedJobs = jobs.filter((j) => j.status === 'failed').slice(0, 5);

  if (!activeJobs.length && !failedJobs.length) {
    return null;
  }

  return (
    <div className="sidebar-section">
      <div className="sidebar-label">Processing</div>
      {loading && <div className="loading"><div className="spinner" /></div>}
      {activeJobs.map((job) => (
        <div key={job.id} className="job-item">
          <span className={STATUS_CLASSES[job.status]}>
            {STATUS_LABELS[job.status] || job.status}
          </span>
          <span style={{ flex: 1, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
            {(job.raw_input || '').slice(0, 48)}
          </span>
        </div>
      ))}
      {failedJobs.map((job) => (
        <div key={job.id} className="job-item" style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
          <span className={STATUS_CLASSES[job.status]}>
            {STATUS_LABELS[job.status] || job.status}
          </span>
          <span style={{ flex: 1, color: 'var(--cat-vaporware)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
            {(job.raw_input || '').slice(0, 40)} — {(job.error || '').slice(0, 80)}
          </span>
          <button
            className="btn btn-sm"
            onClick={() => onRetry(job.id)}
            style={{ padding: '2px 8px', fontSize: '11px' }}
          >
            Retry
          </button>
        </div>
      ))}
    </div>
  );
}