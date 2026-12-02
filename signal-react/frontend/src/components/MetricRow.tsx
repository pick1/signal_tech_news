import type { Entry, Category } from '@shared/index';

interface MetricRowProps {
  entries: Entry[];
}

const CAT_LABELS: Record<Category, string> = {
  viable: 'Viable',
  work: 'Work',
  vaporware: 'Vaporware',
  redundant: 'Redundant',
  watch: 'Watch',
  mixed: 'Mixed',
};

export function MetricRow({ entries }: MetricRowProps) {
  const catCounts: Record<Category, number> = {
    viable: 0,
    work: 0,
    vaporware: 0,
    redundant: 0,
    watch: 0,
    mixed: 0,
  };

  entries.forEach(e => {
    const cat = (e.category as Category) || 'watch';
    catCounts[cat] = (catCounts[cat] || 0) + 1;
  });

  const metricCategories = (Object.keys(CAT_LABELS) as Category[]).filter(c => catCounts[c] > 0);

  return (
    <div className="metric-row" style={{ flexWrap: 'wrap', gap: 'var(--space-3)' }}>
      <div className="metric-box">
        <div className="metric-value">{entries.length}</div>
        <div className="metric-label">Total</div>
      </div>
      {metricCategories.map(cat => (
        <div key={cat} className="metric-box">
          <div className="metric-value">{catCounts[cat]}</div>
          <div className="metric-label">{CAT_LABELS[cat]}</div>
        </div>
      ))}
    </div>
  );
}