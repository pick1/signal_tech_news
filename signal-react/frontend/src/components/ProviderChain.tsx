import type { Provider } from '@shared/index';

interface ProviderChainProps {
  providers: Provider[];
  loading?: boolean;
}

export function ProviderChain({ providers, loading }: ProviderChainProps) {
  if (loading) {
    return (
      <div className="sidebar-section">
        <div className="loading" style={{ padding: 'var(--space-2)' }}>
          <div className="spinner" style={{ width: '16px', height: '16px' }} />
        </div>
      </div>
    );
  }

  return (
    <div style={{ marginTop: 'var(--space-2)', display: 'flex', flexDirection: 'column', gap: 'var(--space-1)' }}>
      {providers.map((provider, index) => (
        <div key={index} className="provider-item">
          <span className="provider-index">{index + 1}.</span>
          <span className="provider-label">{provider.label}</span>
          <span className="provider-model">{provider.model}</span>
        </div>
      ))}
    </div>
  );
}