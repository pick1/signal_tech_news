import { format } from 'date-fns';
import type { Entry } from '@shared/index';

interface ExportButtonsProps {
  entries: Entry[];
}

export function ExportButtons({ entries }: ExportButtonsProps) {
  const generateMarkdown = () => {
    const lines = [
      '# SIGNAL — Tech Intelligence Digest',
      `_Exported ${format(new Date(), 'yyyy-MM-dd')}_`,
      '',
    ];

    const CAT_LABELS: Record<string, string> = {
      viable: 'Viable',
      work: 'Work',
      vaporware: 'Vaporware',
      redundant: 'Redundant',
      watch: 'Watch',
      mixed: 'Mixed',
    };

    const categories = ['viable', 'work', 'vaporware', 'redundant', 'watch', 'mixed'] as const;

    categories.forEach((cat) => {
      const group = entries.filter((e) => e.category === cat);
      if (!group.length) return;

      lines.push(`## ${CAT_LABELS[cat]}`, '');

      group.forEach((e) => {
        const steps = (e.next_steps || []).map((s) => `- ${s}`).join('\n');
        const rawConf = typeof e.confidence === 'string' ? parseFloat(e.confidence) : e.confidence;
        const confPct = Math.round((rawConf || 0.8) * 100);

        lines.push(
          `### ${e.title || 'Untitled'}`,
          `**Tags:** ${(e.tags || []).join(', ')} | **Date:** ${(e.created_at || '').slice(0, 10)}`,
          '',
          e.summary || '',
          '',
          `**Implementability:** ${e.implementability || ''}`,
          `**Work Relevance:** ${e.work_relevance || ''}`,
          `**Verdict:** _${e.verdict || ''}_`,
          `**Next Steps:**\n${steps}`,
          `**OpenCode Fit:** ${e.opencode_fit || ''}`,
          `**Confidence:** ${confPct}%`,
          '',
          '---',
          ''
        );
      });
    });

    return lines.join('\n');
  };

  const downloadMarkdown = () => {
    const content = generateMarkdown();
    const blob = new Blob([content], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'signal-digest.md';
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadJSON = () => {
    const content = JSON.stringify(entries, null, 2);
    const blob = new Blob([content], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'signal-digest.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!entries.length) return null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
      <button className="btn btn-sm" onClick={downloadMarkdown} style={{ width: '100%' }}>
        Export Markdown
      </button>
      <button className="btn btn-sm" onClick={downloadJSON} style={{ width: '100%' }}>
        Export JSON
      </button>
    </div>
  );
}