interface ClearButtonProps {
  confirmClear: boolean;
  setConfirmClear: (value: boolean) => void;
  onClear: () => void;
}

export function ClearButton({ confirmClear, setConfirmClear, onClear }: ClearButtonProps) {
  return (
    <button
      className={`btn ${confirmClear ? 'btn-primary' : ''}`}
      style={{ width: '100%' }}
      onClick={() => {
        if (confirmClear) {
          onClear();
          setConfirmClear(false);
        } else {
          setConfirmClear(true);
        }
      }}
    >
      {confirmClear ? 'Confirm Clear All' : 'Clear All'}
    </button>
  );
}