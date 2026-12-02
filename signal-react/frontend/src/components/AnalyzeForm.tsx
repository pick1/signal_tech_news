import { useState } from 'react';
import { api } from '../services/api';
import { useProviders } from '../hooks/useProviders';
import type { Provider } from '@shared/index';

interface AnalyzeFormProps {
  onComplete: () => void;
}

const SOURCE_TYPES = ['Auto-detect', 'Article', 'Instagram', 'Twitter', 'YouTube', 'GitHub', 'ArXiv', 'Text'];

export function AnalyzeForm({ onComplete }: AnalyzeFormProps) {
  const { providers } = useProviders();
  const [input, setInput] = useState('');
  const [sourceType, setSourceType] = useState('Auto-detect');
  const [provider, setProvider] = useState<string>('');
  const [tierOverride, setTierOverride] = useState('');
  const [baseUrl, setBaseUrl] = useState('');
  const [modelOverride, setModelOverride] = useState('');
  const [runEnrich, setRunEnrich] = useState(true);
  const [apiKey, setApiKey] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [runInline, setRunInline] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const flash = (msg: string) => { setNotice(msg); setTimeout(() => setNotice(null), 2500); };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;

    setLoading(true);
    setError(null);

    try {
      const srcType = sourceType === 'Auto-detect' ? undefined : sourceType.toLowerCase();
      const result = await api.analyze({
        raw_input: input.trim(),
        source_type: srcType,
        provider: provider || undefined,
        tier_override: tierOverride || undefined,
        base_url: baseUrl || undefined,
        model_override: modelOverride || undefined,
        run_enrich: runEnrich,
        api_key: apiKey || undefined,
      });

      setInput('');
      flash('Added ✓');
      onComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis failed');
    } finally {
      setLoading(false);
    }
  };

  const handleQueueJob = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;

    setLoading(true);
    setError(null);

    try {
      const srcType = sourceType === 'Auto-detect' ? 'auto' : sourceType.toLowerCase();
      const prov = provider || providers[0]?.label || 'openai';
      
      await api.createJob({
        raw_input: input.trim(),
        source_type: srcType,
        provider: prov,
        tier_override: tierOverride || null,
        base_url: baseUrl || null,
        model_override: modelOverride || null,
        run_enrich: runEnrich ? 1 : 0,
      });

      setInput('');
      flash('Queued ✓');
      onComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to queue job');
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={runInline ? handleSubmit : handleQueueJob} className="sidebar-section">
      <p className="sidebar-label">Analyze</p>
      
      <textarea
        className="textarea"
        placeholder="Paste URL, article, or note..."
        value={input}
        onChange={e => setInput(e.target.value)}
        rows={4}
        disabled={loading}
      />

      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
        <select className="select" value={sourceType} onChange={e => setSourceType(e.target.value)}>
          {SOURCE_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
        </select>

        <select className="select" value={provider} onChange={e => setProvider(e.target.value)}>
          <option value="">Provider (auto)</option>
          {providers.map(p => <option key={p.label} value={p.label}>{p.label}</option>)}
        </select>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-1)' }}>
          <label className="checkbox-label">
            <input
              type="checkbox"
              className="checkbox"
              checked={runInline}
              onChange={e => setRunInline(e.target.checked)}
            />
            Run inline (wait for result)
          </label>
          <label className="checkbox-label">
            <input
              type="checkbox"
              className="checkbox"
              checked={runEnrich}
              onChange={e => setRunEnrich(e.target.checked)}
            />
            Run enrichment
          </label>
        </div>

        {error && (
          <p style={{ color: 'var(--cat-vaporware)', fontSize: '12px' }}>{error}</p>
        )}

        <button 
          type="submit" 
          className="btn btn-primary"
          disabled={loading || !input.trim()}
          style={{ width: '100%' }}
        >
          {loading ? 'Analyzing...' : (runInline ? 'Analyze' : 'Queue Job')}
        </button>
      </div>
      {notice && <div className="queued-notice">{notice}</div>}
    </form>
  );
}