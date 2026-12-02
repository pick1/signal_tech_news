import { ReactNode } from 'react';

interface WordmarkProps {
  size?: 'sm' | 'md' | 'lg';
  className?: string;
  children?: ReactNode;
}

export function Wordmark({ size = 'md', className = '', children }: WordmarkProps) {
  const sizes = {
    sm: 'text-[14px]',
    md: 'text-[16px]',
    lg: 'text-[20px]',
  };

  return (
    <div className={`signal-wordmark ${sizes[size]} ${className}`} style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
      <span className="accent-dot" style={{ 
        display: 'inline-block', 
        width: '6px', 
        height: '6px', 
        borderRadius: '50%', 
        background: 'var(--accent)',
        flexShrink: 0 
      }} />
      SIGNAL
      {children}
    </div>
  );
}