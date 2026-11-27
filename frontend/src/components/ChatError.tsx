interface Props {
  message: string;
  onRetry?: () => void;
}

/** Shown for failures. Deliberately not styled or placed like an assistant message. */
function ChatError({ message, onRetry }: Props) {
  return (
    <div
      role="alert"
      className="mt-3 flex items-center justify-between gap-3 rounded-lg border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-800"
    >
      <span>{message}</span>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-md bg-red-600 px-3 py-1 font-semibold text-white hover:bg-red-700"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export default ChatError;
