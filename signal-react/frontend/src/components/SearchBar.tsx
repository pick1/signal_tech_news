interface SearchBarProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}

export function SearchBar({ value, onChange, placeholder = 'Search entries...' }: SearchBarProps) {
  return (
    <input
      type="text"
      className="input"
      placeholder={placeholder}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      style={{ width: '100%', maxWidth: '400px' }}
    />
  );
}