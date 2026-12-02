import { useState, useEffect, useRef } from 'react';
import { useEntries } from '@/hooks/useEntries';
import { useJobs } from '@/hooks/useJobs';
import { useProviders } from '@/hooks/useProviders';
import { IntelligenceCard } from '@/components/IntelligenceCard';
import { Wordmark } from '@/components/Wordmark';
import { AnalyzeForm } from '@/components/AnalyzeForm';
import { MetricRow } from '@/components/MetricRow';
import { JobsPanel } from '@/components/JobsPanel';
import { ProviderChain } from '@/components/ProviderChain';
import { api } from '@/services/api';
import { ErrorBoundary } from '@/ErrorBoundary';
import type { Category } from '@shared/index';

const CAT_LABELS: Record<Category, string> = {
  viable: 'Viable',
  work: 'Work',
  vaporware: 'Vaporware',
  redundant: 'Redundant',
  watch: 'Watch',
  mixed: 'Mixed',
};

function AuthScreen({ onAuthenticated }: { onAuthenticated: () => void }) {
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [mode, setMode] = useState<'login' | 'setup'>('login');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [passwordSet, setPasswordSet] = useState(false);

  useEffect(() => {
    api.getAuthStatus().then(({ password_set }) => setPasswordSet(password_set));
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (mode === 'setup' && password !== confirm) {
      setError('Passwords do not match');
      return;
    }
    setLoading(true);
    try {
      if (mode === 'setup') {
        await api.setupPassword(password);
      } else {
        await api.login(password);
      }
      onAuthenticated();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-screen">
      <Wordmark size="lg" />
      <h2>{passwordSet || mode === 'login' ? 'Sign In' : 'Set Password'}</h2>
      <p className="auth-sub">Tech Intelligence Digest</p>
      <form onSubmit={handleSubmit} className="auth-form">
        {error && <div className="auth-error">{error}</div>}
        <div className="auth-field">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            className="input"
            value={password}
            onChange={e => setPassword(e.target.value)}
            placeholder="Enter password"
            required
            autoFocus
            disabled={loading}
          />
        </div>
        {mode === 'setup' && (
          <div className="auth-field">
            <label htmlFor="confirm">Confirm Password</label>
            <input
              id="confirm"
              type="password"
              className="input"
              value={confirm}
              onChange={e => setConfirm(e.target.value)}
              placeholder="Confirm password"
              required
              disabled={loading}
            />
          </div>
        )}
        <button type="submit" className="btn btn-primary" disabled={loading} style={{ width: '100%', marginTop: 'var(--space-4)' }}>
          {loading ? '...' : mode === 'setup' ? 'Set Password' : 'Sign In'}
        </button>
        {!passwordSet && (
          <p className="auth-switch" onClick={() => { setMode(m => m === 'login' ? 'setup' : 'login'); setError(''); }}>
            {mode === 'login' ? 'No password set yet? Create one' : 'Already have a password? Sign in'}
          </p>
        )}
      </form>
    </div>
  );
}

export function AppContent() {
  const [authenticated, setAuthenticated] = useState(false);
  const [authChecked, setAuthChecked] = useState(false);

  // Check auth on mount
  useEffect(() => {
    api.getAuthStatus().then(({ authenticated: auth }) => {
      setAuthenticated(auth);
      setAuthChecked(true);
    }).catch(() => {
      // If auth check fails (e.g., no password set), treat as authenticated
      setAuthenticated(true);
      setAuthChecked(true);
    });
  }, []);

  if (!authChecked) {
    return (
      <div className="app">
        <div className="loading"><div className="spinner" /></div>
      </div>
    );
  }

  if (!authenticated) {
    return <AuthScreen onAuthenticated={() => setAuthenticated(true)} />;
  }

  return <Dashboard onLogout={() => setAuthenticated(false)} />;
}

function Dashboard({ onLogout }: { onLogout: () => void }) {
  const [showProviders, setShowProviders] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [catFilter, setCatFilter] = useState<Category[]>([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [analyzeOpen, setAnalyzeOpen] = useState(false);

  const { entries, loading, error, refetch: refetchEntries } = useEntries({
    search: searchQuery,
    category: catFilter[0],
    limit: 500,
  });


  const { jobs, loading: jobsLoading } = useJobs({ limit: 50 });


  const { providers, loading: providersLoading } = useProviders();

  // Refresh the feed when the newest completed job changes
  const latestDoneId = jobs.find(j => j.status === 'done')?.id ?? null;
  const prevDoneId = useRef<string | null | undefined>(undefined);
  useEffect(() => {
    if (prevDoneId.current !== undefined && latestDoneId !== prevDoneId.current) {
      refetchEntries();
    }
    prevDoneId.current = latestDoneId;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [latestDoneId]);


  const handleCategoryToggle = (cat: Category) => {
    setCatFilter(prev => prev.includes(cat)
      ? prev.filter(c => c !== cat)
      : [...prev, cat]);
  };

  const handleDelete = async (docId: string) => {
    if (!confirm('Delete this entry?')) return;
    try {
      await api.deleteEntry(docId);
    } catch (e) {
      alert('Delete failed: ' + (e instanceof Error ? e.message : String(e)));
    }
    refetchEntries();
  };

  const handleAnalyzeComplete = () => {
    refetchEntries();
  };

  const handleLogout = async () => {
    await api.logout();
    onLogout();
  };

  return (
    <div className="app">
      {/* Sidebar */}
      {drawerOpen && <div className="drawer-backdrop" onClick={() => setDrawerOpen(false)} />}
      <aside className={`sidebar${drawerOpen ? ' open' : ''}`}>
        <ErrorBoundary fallback={<div>Sidebar error</div>}>
          <div className="sidebar-wordmark"><Wordmark /></div>

          <div className="sidebar-divider" />

          <div className="sidebar-analyze"><AnalyzeForm onComplete={handleAnalyzeComplete} /></div>

          <div className="sidebar-divider" />

          <JobsPanel jobs={jobs} loading={jobsLoading} />

          <div className="sidebar-divider" />

          <div className="sidebar-section">
            <p className="sidebar-label">Categories</p>
            {Object.entries(CAT_LABELS).map(([key, label]) => (
              <label key={key} className="checkbox-label">
                <input
                  type="checkbox"
                  className="checkbox"
                  checked={catFilter.includes(key as Category)}
                  onChange={() => handleCategoryToggle(key as Category)}
                />
                <span style={{
                  borderLeft: `3px solid ${['#00ff88','#4488ff','#ff4466','#ffaa00','#aa66ff','#88ddff'][Object.keys(CAT_LABELS).indexOf(key)]}`,
                  paddingLeft: '8px'
                }}>
                  {label}
                </span>
              </label>
            ))}
          </div>

          <div className="sidebar-divider" />

          <div className="sidebar-section">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <p className="sidebar-label">Provider Chain</p>
              <button
                className="btn btn-sm"
                onClick={() => setShowProviders(!showProviders)}
              >
                {showProviders ? 'Hide' : 'Show'}
              </button>
            </div>
            {showProviders && (
              <ProviderChain providers={providers} loading={providersLoading} />
            )}
          </div>

          <div className="sidebar-divider" />

          <button className="btn btn-secondary" onClick={handleLogout} style={{ width: '100%' }}>
            Sign Out
          </button>
        </ErrorBoundary>
      </aside>

      {/* Header */}
      <header className="header">
        <ErrorBoundary fallback={<div>Header error</div>}>
          <div className="header-main">
            <button type="button" className="icon-btn mobile-only" aria-label="Menu" onClick={() => setDrawerOpen(true)}>☰</button>
            <Wordmark size="lg" />
            <MetricRow entries={entries} />
          </div>
          <div className="header-tools">
            <input
              type="search"
              className="input header-search"
              placeholder="Search entries..."
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
            />
          </div>
        </ErrorBoundary>
      </header>

      <button type="button" className="fab mobile-only" aria-label="Analyze" onClick={() => setAnalyzeOpen(true)}>+</button>
      {analyzeOpen && (
        <div className="sheet-backdrop" onClick={() => setAnalyzeOpen(false)}>
          <div className="sheet" onClick={e => e.stopPropagation()}>
            <AnalyzeForm onComplete={() => { handleAnalyzeComplete(); setTimeout(() => setAnalyzeOpen(false), 1200); }} />
          </div>
        </div>
      )}

      {/* Feed */}
      <main className="feed">
        {loading ? (
          <div className="loading"><div className="spinner" /></div>
        ) : error ? (
          <div className="empty-state">
            <p>Error: {error}</p>
            <button className="btn btn-primary" onClick={refetchEntries}>Retry</button>
          </div>
        ) : entries.length === 0 ? (
          <div className="empty-state">
            <div className="empty-state-icon">📡</div>
            <p>Feed is empty</p>
            <p style={{ fontSize: '12px', marginTop: 'var(--space-2)' }}>
              Paste an article, URL, or post in the sidebar and hit Analyze.
            </p>
          </div>
        ) : (
          <>
            <p className="feed-header">Intelligence Feed — {entries.length} {entries.length === 1 ? 'entry' : 'entries'}</p>
            <div style={{ maxWidth: '800px' }}>
              {entries.map((entry, index) => (
                <ErrorBoundary key={entry.doc_id || entry.id || index} fallback={<div>Card error</div>}>
                  <IntelligenceCard
                    entry={entry}
                    onDelete={handleDelete}
                  />
                </ErrorBoundary>
              ))}
            </div>
          </>
        )}
      </main>
    </div>
  );
}