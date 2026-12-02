import { useState, useRef } from 'react';
import type { AnalyzeRequest } from '@shared/index';

interface NewEntryFormProps {
  onAnalyze: (request: AnalyzeRequest) => void;
  tierOverride: string | null;
  runEnrich: boolean;
  sourceOverride: string;
  setSourceOverride: (value: string) => void;
}

const SOURCE_OPTIONS = [
  'Auto-detect',
  'Article',
  'URL',
  'Instagram',
  'Tweet',
  'Newsletter',
  'Note',
] as const;

export function NewEntryForm({
  onAnalyze,
  tierOverride,
  runEnrich,
  sourceOverride,
  setSourceOverride,
}: NewEntryFormProps) {
  const [inputText, setInputText] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [runInline, setRunInline] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const handleAnalyze = async () => {
    if (!inputText.trim()) return;

    setAnalyzing(true);
    try {
      const request: AnalyzeRequest = {
        raw_input: inputText.trim(),
        source_type: sourceOverride === 'Auto-detect' ? undefined : sourceOverride.toLowerCase(),
        provider: 'openai',
        tier_override: tierOverride || undefined,
        base_url: undefined,
        model_override: undefined,
        run_enrich: runEnrich,
        api_key: undefined,
      };

      await onAnalyze(request);
      setInputText('');
      textareaRef.current?.focus();
    } catch (err) {
      console.error('Analyze failed:', err);
      alert(err instanceof Error ? err.message : 'Analysis failed');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
      handleAnalyze();
    }
  };

  return (
    <div className="sidebar-section">
      <div className="sidebar-label">New Entry</div>
      <textarea
        ref={textareaRef}
        className="textarea"
        placeholder="Paste article text, a URL, Instagram post, tweet thread...\n\nURLs are fetched and scraped automatically."
        value={inputText}
        onChange={(e) => setInputText(e.target.value)}
        onKeyDown={handleKeyDown}
        rows={8}
        style={{ marginBottom: 'var(--space-2)' }}
      />
      <div style={{ display: 'flex', gap: 'var(--space-2)', marginBottom: 'var(--space-2)' }}>
        <select
          className="select"
          style={{ flex: 1 }}
          value={sourceOverride}
          onChange={(e) => setSourceOverride(e.target.value)}
        >
          {SOURCE_OPTIONS.map((opt) => (
            <option key={opt} value={opt}>
              {opt}
            </option>
          ))}
        </select>
      </div>
      <label className="checkbox-label" style={{ marginBottom: 'var(--space-2)' }}>
        <input
          type="checkbox"
          className="checkbox"
          checked={runInline}
          onChange={(e) => setRunInline(e.target.checked)}
        />
        Run inline (debug)
      </label>
      <button
        className="btn btn-primary"
        style={{ width: '100%' }}
        onClick={handleAnalyze}
        disabled={analyzing || !inputText.trim()}
      >
        {analyzing ? 'Analyzing...' : 'ANALYZE'}
      </button>
    </div>
  );
}