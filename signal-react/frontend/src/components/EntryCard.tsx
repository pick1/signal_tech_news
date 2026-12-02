import { useState } from 'react';
import type { Entry, Category } from '@shared/index';

const CAT_LABELS: Record<Category, string> = {
  viable: 'Viable',
  work: 'Work',
  vaporware: 'Vaporware',
  redundant: 'Redundant',
  watch: 'Watch',
  mixed: 'Mixed',
};

const CAT_COLORS: Record<Category, string> = {
  viable: '#00ff88',
  work: '#4488ff',
  vaporware: '#ff4466',
  redundant: '#ffaa00',
  watch: '#aa66ff',
  mixed: '#88ddff',
};

interface EntryCardProps {
  entry: Entry;
  onDelete: (docId: string) => void;
  onCopy: (text: string) => void;
}

function escapeHtml(text: string): string {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML.replace(/\$/g, '&#36;');
}

export function EntryCard({ entry, onDelete, onCopy }: EntryCardProps) {
  const [copied, setCopied] = useState(false);
  const cat = entry.category as Category;
  const color = CAT_COLORS[cat] || '#888';
  const label = CAT_LABELS[cat] || cat;
  const rawConf = typeof entry.confidence === 'string' ? parseFloat(entry.confidence) : entry.confidence;
  const conf = Math.round((rawConf || 0.8) * 100);
  const tags = entry.tags || [];

  // Build AI copy prompt
  const aiPrompt = [
    entry.title || 'Untitled',
    '',
    `Summary: ${entry.summary || ''}`,
    '',
    `Verdict: ${entry.verdict || ''}`,
    '',
    `Category: ${label}`,
    `Tags: ${tags.join(', ')}`,
    `Implementability: ${entry.implementability || ''}`,
    `Work Relevance: ${entry.work_relevance || ''}`,
    `Next Steps: ${(entry.next_steps || []).join(', ') || 'none'}`,
    `Source: ${entry.raw_url || entry.source_type}`,
  ].join('\n');

  const handleCopy = () => {
    navigator.clipboard.writeText(aiPrompt).then(
      () => setCopied(true),
      () => setCopied(true)
    );
    setTimeout(() => setCopied(false), 1500);
  };

  // Category tag
  const catTag = <span className="tag cat">{label}</span>;

  // Source type tag
  const srcTag = <span className="tag src">{entry.source_type}</span>;

  // Repo tags
  const repoTags = (entry.repos || []).map((r: any) => {
    const name = r.full_name || '';
    const url = r.url || '';
    if (!name) return null;
    return (
      <a key={name} href={url} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'none' }}>
        <span className="tag repo">{name}</span>
      </a>
    );
  });

  // Topic tags
  const topicTags = tags.map((t: string) => (
    <span key={t} className="tag topic">{t}</span>
  ));

  // LAYA badge
  const layaBadge = entry.laya_decision && entry.laya_confidence != null ? (
    <span className="tag laya">
      LAYA · {entry.laya_decision} · {Math.round(entry.laya_confidence * 100)}%
    </span>
  ) : null;

  // Next steps
  const nextStepsHtml = (entry.next_steps || []).length > 0 ? (
    (entry.next_steps || []).map((s: string, i: number) => (
      <div key={i} className="enrich-finding">{escapeHtml(s)}</div>
    ))
  ) : (
    <div className="section-text" style={{ color: 'var(--text-muted)' }}>none</div>
  );

  // Instagram meta
  let instagramHtml = null;
  const meta = entry.instagram_meta;
  if (meta) {
    const bits: (string | React.ReactElement)[] = [];
    if (meta.author) bits.push(`@${meta.author}`);
    if (meta.is_video) {
      bits.push(
        <span
          key="video"
          className="tag"
          style={{ color: 'var(--accent)', borderColor: 'var(--accent-dim)', background: 'var(--accent-dim)' }}
        >
          Reel
        </span>
      );
    }
    if (meta.likes) bits.push(`likes: ${meta.likes}`);
    if (meta.caption) {
      const cap = meta.caption.slice(0, 80);
      bits.push(
        <span key="caption" style={{ color: 'var(--text-muted)' }}>
          "{cap}{meta.caption.length > 80 ? '...' : ''}"
        </span>
      );
    }
    if (meta.transcript && !meta.transcript.startsWith('[transcription error')) {
      bits.push(
        <span
          key="transcript"
          className="tag"
          style={{
            color: 'var(--cat-watch)',
            borderColor: 'rgba(170,102,255,0.2)',
            background: 'rgba(170,102,255,0.1)',
          }}
        >
          Transcript
        </span>
      );
    }
    if (bits.length > 0) {
      instagramHtml = (
        <div className="instagram-meta" style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', alignItems: 'center' }}>
          {bits.map((bit, i) => (
            <span key={i}>{i > 0 ? ' · ' : ''}{bit}</span>
          ))}
        </div>
      );
    }
  }

  // Source link
  const sourceHtml = entry.raw_url ? (
    <a className="source-link" href={entry.raw_url} target="_blank" rel="noopener noreferrer">
      View source
    </a>
  ) : (
    <span style={{ color: 'var(--text-muted)', fontSize: '11px' }}>via {entry.source_type}</span>
  );

  // Model badge
  const modelBadge = entry.model_used && entry.model_used !== 'unknown' ? (
    <div className="model-badge">{entry.model_used}</div>
  ) : null;

  // Enrichment panel
  let enrichmentHtml = null;
  const enrichmentData = entry.enrichment;
  if (enrichmentData && enrichmentData.github_results?.length) {
    const gh = enrichmentData.github_results;
    const findings = enrichmentData.key_findings || [];
    const resources = enrichmentData.resources || [];
    const enrichTime = enrichmentData.enrichment_time || 0;

    const repoItems = gh.slice(0, 4).map((r: any) => {
      if (!r.name) return null;
      const stars = r.stars || 0;
      const desc = (r.description || '').slice(0, 120);
      const lang = r.language || '';
      return (
        <div key={r.name} className="enrich-repo">
          <a className="enrich-repo-name" href={r.url} target="_blank" rel="noopener noreferrer">
            {r.name}
          </a>
          <span className="enrich-repo-meta">
            {stars ? `${stars} stars` : ''}{lang ? ` · ${lang}` : ''}
          </span>
          {desc && <div className="enrich-repo-desc">{desc}</div>}
        </div>
      );
    }).filter(Boolean);

    enrichmentHtml = (
      <div className="enrichment-panel">
        <div className="enrich-header">Enrichment</div>
        {repoItems.length > 0 && (
          <>
            <div className="enrich-repo" style={{ marginTop: '8px' }}>
              <span className="enrich-header">GitHub Repos</span>
            </div>
            {repoItems}
          </>
        )}
        {findings.length > 0 && (
          <>
            <div className="enrich-header" style={{ marginTop: '8px' }}>Findings</div>
            {findings.slice(0, 3).map((f: string, i: number) => (
              <div key={i} className="enrich-finding">{escapeHtml(f)}</div>
            ))}
          </>
        )}
        {resources.length > 0 && (
          <>
            <div className="enrich-header" style={{ marginTop: '8px' }}>Resources</div>
            {resources.slice(0, 3).map((r: any, i: number) => (
              <div key={i} className="enrich-resource">
                <a href={r.url} target="_blank" rel="noopener noreferrer">{r.name || r.url}</a>
                <span> — {r.description}</span>
              </div>
            ))}
          </>
        )}
        <div className="enrich-time">enriched in {enrichTime}s</div>
      </div>
    );
  }

  // Confidence bar
  const confidenceBar = (
    <div className="confidence-wrap">
      <div className="confidence-bar-bg">
        <div className="confidence-bar-fill" style={{ width: `${conf}%` }} />
      </div>
      <span style={{ fontSize: '11px', color: 'var(--text-muted)', fontVariantNumeric: 'tabular-nums' }}>
        {conf}%
      </span>
    </div>
  );

  // Copy button
  const copyBtn = (
    <button
      className={`sl-copy-btn ${copied ? 'copied' : ''}`}
      onClick={handleCopy}
      style={{ height: '28px', padding: '0 10px', fontSize: '11px' }}
    >
      {copied ? 'Copied' : 'Copy'}
    </button>
  );

  return (
    <div
      className="card"
      style={{ borderLeftColor: color }}
      data-doc-id={entry.doc_id}
    >
      <div className="card-title">{escapeHtml(entry.title || 'Untitled')}</div>
      <div className="tag-row">
        {catTag}
        {srcTag}
        {repoTags}
        {topicTags}
        {layaBadge}
      </div>
      {instagramHtml}
      <div className="section-text" style={{ marginBottom: 'var(--space-3)' }}>
        {escapeHtml(entry.summary || '')}
      </div>
      <div style={{ display: 'flex', gap: 'var(--space-4)', marginBottom: 'var(--space-3)' }}>
        <div className="section-block dual">
          <div className="section-label">Implementability</div>
          <div className="section-text">{escapeHtml(entry.implementability || '')}</div>
        </div>
        <div className="section-block dual">
          <div className="section-label">Work Relevance</div>
          <div className="section-text">{escapeHtml(entry.work_relevance || '')}</div>
        </div>
      </div>
      <div className="section-block">
        <div className="section-label">Verdict</div>
        <div className="verdict-text">{escapeHtml(entry.verdict || '')}</div>
      </div>
      <div className="section-block">
        <div className="section-label">Next Steps</div>
        {nextStepsHtml}
      </div>
      <div className="section-block">
        <div className="section-label">OpenCode Fit</div>
        <div className="section-text">{escapeHtml(entry.opencode_fit || '')}</div>
      </div>
      {enrichmentHtml}
      <div style={{ borderTop: '1px solid var(--hairline)', paddingTop: 'var(--space-2)' }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: 'var(--space-3)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)' }}>
            {copyBtn}
            {sourceHtml}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)' }}>
            {confidenceBar}
            {modelBadge}
          </div>
        </div>
      </div>
      <div style={{ marginTop: 'var(--space-2)', textAlign: 'right' }}>
        <button
          className="btn btn-sm"
          onClick={() => onDelete(entry.doc_id)}
          style={{ color: 'var(--cat-vaporware)', borderColor: 'var(--cat-vaporware)' }}
        >
          Delete
        </button>
      </div>
    </div>
  );
}