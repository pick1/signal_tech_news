import { useState } from 'react';
import type { Category } from '@shared/index';

interface FilterPanelProps {
  entries: any[];
  catCounts: Record<Category, number>;
}

export function FilterPanel({ entries, catCounts }: FilterPanelProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const [catFilter, setCatFilter] = useState<Category[]>([]);

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearchQuery(e.target.value);
  };

  const toggleCategory = (cat: Category) => {
    setCatFilter((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]
    );
  };

  // Note: The actual filtering is done in the parent component via useEntries hook
  // This component just provides the UI controls

  return (
    <div className="sidebar-section">
      <div className="sidebar-label">Filter Feed</div>
      <input
        type="text"
        className="input"
        placeholder="Search..."
        value={searchQuery}
        onChange={handleSearchChange}
        style={{ marginBottom: 'var(--space-2)' }}
      />
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-1)' }}>
        {Object.entries(catCounts).map(([cat, count]) => {
          if (count === 0) return null;
          const category = cat as Category;
          const isActive = catFilter.includes(category);
          return (
            <button
              key={category}
              className={`tag ${isActive ? 'cat' : 'topic'}`}
              style={{
                cursor: 'pointer',
                background: isActive ? 'var(--accent-dim)' : 'transparent',
                borderColor: isActive ? 'var(--accent)' : 'var(--hairline)',
                color: isActive ? 'var(--accent)' : 'var(--text-muted)',
              }}
              onClick={() => toggleCategory(category)}
            >
              {category} ({count})
            </button>
          );
        })}
      </div>
    </div>
  );
}