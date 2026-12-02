import { useState } from 'react';
import type { Entry } from '@shared/index';

interface IntelligenceCardProps {
  entry: Entry;
  onDelete?: (docId: string) => void;
}

const CAT_LABELS: Record<string, string> = {
  viable: 'Viable',
  work: 'Work',
  vaporware: 'Vaporware',
  redundant: 'Redundant',
  watch: 'Watch',
  mixed: 'Mixed',
};

const CAT_COLORS: Record<string, string> = {
  viable: '#00ff88',
  work: '#4488ff',
  vaporware: '#ff4466',
  redundant: '#ffaa00',
  watch: '#aa66ff',
  mixed: '#88ddff',
};

export function IntelligenceCard({ entry, onDelete }: IntelligenceCardProps) {
  const category = entry.category || 'watch';
  const color = CAT_COLORS[category] || '#888';
  const label = CAT_LABELS[category] || category;
  const confidence = Math.round((entry.confidence || 0.8) * 100);
  const tags = Array.isArray(entry.tags) ? entry.tags : [];
  const date = entry.created_at ? entry.created_at.slice(0, 10) : '';
  const modelUsed = entry.model_used || '';
  const rawUrl = entry.raw_url;
  const sourceType = entry.source_type || 'text';
  const [showRepos, setShowRepos] = useState(false);
  const repos = Array.isArray(entry.repos) ? entry.repos : [];

  // Build tag elements
  const tagElements = [
    <span key="cat" className="tag cat" style={{ borderLeft: `3px solid ${color}` }}>
      {label}
    </span>,
    <span key="src" className="tag src">{sourceType}</span>,
  ];

  if (entry.instagram_meta) {
    const meta = entry.instagram_meta;
    if (meta.is_video) {
      tagElements.push(<span key="reel" className="tag" style={{ color: 'var(--accent)', borderColor: 'var(--accent-dim)', background: 'var(--accent-dim)' }}>Reel</span>);
    }
    if (meta.is_carousel && meta.cards) {
      tagElements.push(<span key="carousel" className="tag" style={{ color: 'var(--cat-watch)', borderColor: 'rgba(170,102,255,0.2)', background: 'rgba(170,102,255,0.1)' }}>{meta.cards.length} cards</span>);
    }
    if (meta.transcript && !meta.transcript.startsWith('[transcription error')) {
      tagElements.push(<span key="transcript" className="tag" style={{ color: 'var(--cat-watch)', borderColor: 'rgba(170,102,255,0.2)', background: 'rgba(170,102,255,0.1)' }}>Transcript</span>);
    }
  }

  if (entry.repos && Array.isArray(entry.repos) && entry.repos.length > 0) {
    tagElements.push(
      <button
        key="repos"
        type="button"
        className="tag repo"
        aria-expanded={showRepos}
        onClick={() => setShowRepos(v => !v)}
        style={{ cursor: 'pointer', font: 'inherit' }}
        title={showRepos ? 'Hide repos' : 'Show repos'}
      >
        {showRepos ? '▾' : '▸'} {repos.length} repo{repos.length > 1 ? 's' : ''}
      </button>
    );
  }

  tags.forEach((tag, i) => {
    tagElements.push(<span key={`topic-${i}`} className="tag topic">{tag}</span>);
  });

  if (entry.laya_decision) {
    tagElements.push(<span key="laya" className="tag laya">{entry.laya_decision} {entry.laya_confidence ? `· ${Math.round(entry.laya_confidence * 100)}%` : ''}</span>);
  }

  tagElements.push(<span key="conf" className="tag confidence">{confidence}%</span>);

  const copyToClipboard = async (text: string, btn: HTMLButtonElement) => {
    await navigator.clipboard.writeText(text);
    btn.classList.add('copied');
    btn.textContent = 'Copied';
    setTimeout(() => {
      btn.classList.remove('copied');
      btn.textContent = 'Copy';
    }, 2000);
  };

  const buildFullText = () => {
    const enrichment = entry.enrichment && Object.keys(entry.enrichment).length > 0 ? entry.enrichment : null;
    const parts = [
      `# ${entry.title}`,
      '',
      `**Category:** ${label}  |  **Confidence:** ${confidence}%  |  **Source:** ${sourceType}  |  **Date:** ${date}`,
      '',
      `**Summary:** ${entry.summary}`,
      '',
      `**Implementability:** ${entry.implementability}`,
      '',
      `**Work Relevance:** ${entry.work_relevance}`,
      '',
      `**Verdict:** ${entry.verdict}`,
      '',
      `**Next Steps:**`,
      ...((Array.isArray(entry.next_steps) ? entry.next_steps : []).map(s => `- ${String(s)}`)),
      '',
      `**OpenCode Fit:** ${entry.opencode_fit}`,
      '',
      `---`,
      `*Analyzed by ${modelUsed}*`,
    ];
    if (rawUrl) parts.push(`*Source: ${rawUrl}*`);
    if (enrichment) {
      parts.push('', `**Enrichment:**`);
      if (Array.isArray(enrichment.github_results) && enrichment.github_results.length > 0) {
        parts.push(...enrichment.github_results.slice(0, 3).map(r => `- ${String(r.name)} (⭐ ${r.stars != null ? String(r.stars).toLocaleString() : '0'})`));
      }
      if (Array.isArray(enrichment.key_findings) && enrichment.key_findings.length > 0) {
        parts.push(...enrichment.key_findings.slice(0, 3).map(f => `- ${String(f)}`));
      }
      if (enrichment.enriched_at && enrichment.enrichment_time != null) {
        parts.push(`- Enriched ${new Date(enrichment.enriched_at).toLocaleString()} · ${enrichment.enrichment_time}s`);
      }
    }
    return parts.join('\n');
  };

  return (
    <div 
      className="card" 
      style={{ borderLeftColor: color }}
    >
      <h3 className="card-title">{entry.title || 'Untitled'}</h3>
      
      <div className="tag-row">
        {tagElements}
      </div>

      <div className="section-block">
        <p className="section-label">Summary</p>
        <p className="section-text">{entry.summary}</p>
      </div>

      <div className="section-block">
        <p className="section-label">Implementability</p>
        <p className="section-text">{entry.implementability}</p>
      </div>

      <div className="section-block">
        <p className="section-label">Work Relevance</p>
        <p className="section-text">{entry.work_relevance}</p>
      </div>

      <div className="section-block">
        <p className="section-label">Verdict</p>
        <p className="verdict-text">{entry.verdict}</p>
      </div>

      {entry.next_steps && Array.isArray(entry.next_steps) && entry.next_steps.length > 0 && (
        <div className="section-block">
          <p className="section-label">Next Steps</p>
          <ul style={{ margin: 0, paddingLeft: '20px', color: 'var(--text-secondary)', fontSize: '13px', lineHeight: '1.55' }}>
            {entry.next_steps.map((step, i) => (
              <li key={i}>{String(step)}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="section-block">
        <p className="section-label">OpenCode Fit</p>
        <p className="section-text">{entry.opencode_fit}</p>
      </div>

      {showRepos && repos.length > 0 && (
        <div className="enrichment-panel">
          <p className="enrich-header">Repos</p>
          {repos.map((repo, i) => {
            const r = repo as Record<string, any>;
            const name = String(r.full_name || r.name || r.url || 'repo');
            const meta = [
              r.stars != null ? `⭐ ${Number(r.stars).toLocaleString()}` : null,
              r.forks != null ? `⑂ ${Number(r.forks).toLocaleString()}` : null,
              r.language || null,
              r.license || 'no license',
            ].filter(Boolean).join(' · ');
            return (
              <div key={i} className="enrich-repo">
                <a href={r.url} target="_blank" rel="noopener noreferrer" className="enrich-repo-name">{name}</a>
                <span className="enrich-repo-meta"> {meta}</span>
                {r.description && <p className="enrich-repo-desc">{String(r.description)}</p>}
                {Array.isArray(r.topics) && r.topics.length > 0 && (
                  <p className="enrich-repo-meta">{r.topics.slice(0, 5).join(' · ')}</p>
                )}
              </div>
            );
          })}
        </div>
      )}
      {entry.enrichment && Object.keys(entry.enrichment).length > 0 && (
        <div className="enrichment-panel">
          <p className="enrich-header">Enrichment</p>
          {Array.isArray(entry.enrichment.github_results) && entry.enrichment.github_results.length > 0 && (
            <div>
              {entry.enrichment.github_results.slice(0, 3).map((repo, i) => (
                <div key={i} className="enrich-repo">
                  <a href={repo.url} target="_blank" rel="noopener noreferrer" className="enrich-repo-name">
                    {String(repo.name)}
                  </a>
                  <span className="enrich-repo-meta">
                    ⭐ {repo.stars != null ? String(repo.stars).toLocaleString() : '0'} · {String(repo.language || '')}
                  </span>
                  {repo.description && <p className="enrich-repo-desc">{String(repo.description)}</p>}
                </div>
              ))}
            </div>
          )}
          {Array.isArray(entry.enrichment.key_findings) && entry.enrichment.key_findings.length > 0 && (
            <div>
              {entry.enrichment.key_findings.slice(0, 3).map((finding, i) => (
                <p key={i} className="enrich-finding">{String(finding)}</p>
              ))}
            </div>
          )}
          {entry.enrichment.enriched_at && entry.enrichment.enrichment_time != null && (
            <p className="enrich-time">
              Enriched {new Date(entry.enrichment.enriched_at).toLocaleString()} · {entry.enrichment.enrichment_time}s
            </p>
          )}
        </div>
      )}

      <div className="confidence-wrap">
        <div className="confidence-bar-bg">
          <div 
            className="confidence-bar-fill" 
            style={{ width: `${confidence}%`, backgroundColor: color }}
          />
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 'var(--space-3)', paddingTop: 'var(--space-3)', borderTop: '1px solid var(--hairline)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)' }}>
          {rawUrl && (
            <a href={rawUrl} target="_blank" rel="noopener noreferrer" className="source-link">
              Source
            </a>
          )}
          <span className="model-badge">{modelUsed}</span>
        </div>
        <button 
          className="copy-btn"
          onClick={(e) => copyToClipboard(buildFullText(), e.currentTarget)}
          title="Copy full report"
        >
          Copy
        </button>
      </div>

      {onDelete && (
        <button
          className="btn btn-sm"
          style={{ marginTop: 'var(--space-3)', color: 'var(--cat-vaporware)', borderColor: 'var(--cat-vaporware)' }}
          onClick={() => onDelete(entry.doc_id)}
        >
          Delete
        </button>
      )}
    </div>
  );
}