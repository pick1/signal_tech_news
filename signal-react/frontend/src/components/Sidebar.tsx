import { useState } from 'react';
import { useEntries } from '../hooks/useEntries';
import { useJobs } from '../hooks/useJobs';
import { useStats } from '../hooks/useStats';
import { useProviders } from '../hooks/useProviders';
import { SearchBar } from './SearchBar';
import { FilterPanel } from './FilterPanel';
import { NewEntryForm } from './NewEntryForm';
import { JobPanel } from './JobPanel';
import { ProviderChain } from './ProviderChain';
import { ExportButtons } from './ExportButtons';
import { ClearButton } from './ClearButton';
import type { Category, AnalyzeRequest } from '@shared/index';

const TIER_OPTIONS = [
  { value: null, label: 'Auto (per source type)' },
  { value: 'light', label: 'Light' },
  { value: 'default', label: 'Default' },
  { value: 'deep', label: 'Deep' },
] as const;

export function Sidebar({ onAnalyze }: { onAnalyze: (request: AnalyzeRequest) => void }) {
  const { entries: allEntries } = useEntries();
  const { jobs, loading: jobsLoading, retryJob } = useJobs({ pollInterval: 3000 });
  const { stats } = useStats();
  const { providers } = useProviders();
  const [tierOverride, setTierOverride] = useState<string | null>(null);
  const [runEnrich, setRunEnrich] = useState(true);
  const [sourceOverride, setSourceOverride] = useState('Auto-detect');
  const [showChain, setShowChain] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);

  // Build category counts for metrics
  const catCounts: Record<Category, number> = {
    viable: 0,
    work: 0,
    vaporware: 0,
    redundant: 0,
    watch: 0,
    mixed: 0,
  };
  allEntries.forEach((e) => {
    const cat = e.category as Category;
    if (cat in catCounts) catCounts[cat]++;
  });

  const metricCategories = (Object.keys(catCounts) as Category[]).filter((c) => catCounts[c] > 0);

  return (
    <aside className="sidebar" role="navigation" aria-label="Sidebar">
      {/* Wordmark */}
      <div className="sidebar-section" style={{ borderBottom: '1px solid var(--hairline)', paddingBottom: 'var(--space-4)' }}>
        <h1 className="signal-wordmark">
          <span className="accent-dot" aria-hidden="true"></span>
          SIGNAL
        </h1>
        <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '4px' }}>
          Tech Intelligence Digest
        </div>
      </div>

      {/* Provider Chain */}
      <div className="sidebar-section">
        <div className="sidebar-label">Provider</div>
        <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
          Auto-chain · {providers.length} providers · highest quality first
        </div>
        <button
          className="btn btn-sm"
          style={{ marginTop: 'var(--space-2)', width: '100%', justifyContent: 'space-between' }}
          onClick={() => setShowChain(!showChain)}
        >
          {showChain ? 'Hide Chain' : 'Show Chain'}
          <span style={{ fontSize: '10px' }}>{showChain ? '▲' : '▼'}</span>
        </button>
        {showChain && (
          <ProviderChain providers={providers} />
        )}
      </div>

      <div className="sidebar-divider" />

      {/* Analysis Depth */}
      <div className="sidebar-section">
        <div className="sidebar-label">Analysis Depth</div>
        <select
          className="select"
          value={tierOverride || ''}
          onChange={(e) => setTierOverride(e.target.value || null)}
        >
          {TIER_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value || ''}>
              {opt.label}
            </option>
          ))}
        </select>
      </div>

      <div className="sidebar-divider" />

      {/* Enrichment */}
      <div className="sidebar-section">
        <div className="sidebar-label">Enrichment</div>
        <label className="checkbox-label">
          <input
            type="checkbox"
            className="checkbox"
            checked={runEnrich}
            onChange={(e) => setRunEnrich(e.target.checked)}
          />
          Research entities + find repos
        </label>
        <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '4px' }}>
          After analysis, extracts tools/repos and searches GitHub for real resources
        </div>
      </div>

      <div className="sidebar-divider" />

      {/* New Entry */}
      <NewEntryForm
        onAnalyze={onAnalyze}
        tierOverride={tierOverride}
        runEnrich={runEnrich}
        sourceOverride={sourceOverride}
        setSourceOverride={setSourceOverride}
      />

      <div className="sidebar-divider" />

      {/* Filter Feed */}
      <FilterPanel entries={allEntries} catCounts={catCounts} />

      <div className="sidebar-divider" />

      {/* Export / Clear */}
      <div className="sidebar-section" style={{ gap: 'var(--space-2)' }}>
        <ExportButtons entries={allEntries} />
        <ClearButton
          confirmClear={confirmClear}
          setConfirmClear={setConfirmClear}
          onClear={() => {
            // This will be handled by the parent
          }}
        />
      </div>

      <div className="sidebar-divider" />

      {/* Jobs Panel */}
      <JobPanel jobs={jobs} loading={jobsLoading} onRetry={retryJob} />
    </aside>
  );
}