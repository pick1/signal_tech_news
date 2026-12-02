import type { Job } from '@shared/index';

interface JobsPanelProps {
  jobs: Job[];
  loading: boolean;
}

const STATUS_STYLES: Record<string, { bg: string; color: string; border: string }> = {
  queued: { bg: 'var(--accent-dim)', color: 'var(--accent)', border: 'var(--accent-dim)' },
  running: { bg: 'rgba(68, 136, 255, 0.15)', color: 'var(--cat-work)', border: 'rgba(68, 136, 255, 0.15)' },
  done: { bg: 'rgba(0, 255, 136, 0.15)', color: 'var(--cat-viable)', border: 'rgba(0, 255, 136, 0.15)' },
  failed: { bg: 'rgba(255, 68, 102, 0.15)', color: 'var(--cat-vaporware)', border: 'rgba(255, 68, 102, 0.15)' },
};

export function JobsPanel({ jobs, loading }: JobsPanelProps) {
  if (loading) {
    return (
      <div className="sidebar-section">
        <p className="sidebar-label">Processing</p>
        <div className="loading" style={{ padding: 'var(--space-4)' }}>
          <div className="spinner" />
        </div>
      </div>
    );
  }

  const active = jobs.filter(j => j.status === 'queued' || j.status === 'running');
  const failed = jobs.filter(j => j.status === 'failed').slice(0, 5);

  if (!active.length && !failed.length) {
    return null;
  }

  return (
    <div className="sidebar-section">
      <p className="sidebar-label">Processing</p>
      {active.map(job => {
        const status = STATUS_STYLES[job.status] || STATUS_STYLES.queued;
        return (
          <div key={job.id} className="job-item" style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', fontSize: '12px', color: 'var(--text-secondary)', margin: 'var(--space-1) 0' }}>
            <span 
              className="job-status" 
              style={{ 
                background: status.bg, 
                color: status.color, 
                border: `1px solid ${status.border}`,
                padding: '2px 6px',
                borderRadius: '4px',
                fontSize: '10px',
                fontWeight: 500,
                textTransform: 'uppercase',
                letterSpacing: '0.02em',
                width: '60px',
                textAlign: 'center'
              }}
            >
              {job.status}
            </span>
            <span style={{ flex: 1, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {(job.raw_input || '').slice(0, 48)}
            </span>
          </div>
        );
      })}
      {failed.map(job => (
        <div key={job.id} className="job-item job-error" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '12px', color: 'var(--cat-vaporware)', margin: 'var(--space-1) 0' }}>
          <span style={{ flex: 1, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
            failed · {(job.raw_input || '').slice(0, 40)} — {(job.error || '').slice(0, 80)}
          </span>
          <button 
            className="btn btn-sm"
            onClick={() => window.location.reload()} // TODO: implement retry via API
            style={{ padding: '2px 8px', fontSize: '11px' }}
          >
            Retry
          </button>
        </div>
      ))}
    </div>
  );
}