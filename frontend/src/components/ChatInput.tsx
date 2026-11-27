import { useState, type FormEvent } from "react";

// Must match the backend limit (MAX_MESSAGE_LENGTH in backend/app/schemas.py).
const MAX_LENGTH = 2000;

interface Props {
  onSend: (text: string) => void;
  disabled?: boolean;
}

function ChatInput({ onSend, disabled = false }: Props) {
  const [message, setMessage] = useState("");
  const canSend = !disabled && message.trim() !== "";

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!canSend) return;
    onSend(message.trim());
    setMessage("");
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="mt-4 flex items-center border rounded-lg p-2 bg-gray-100"
    >
      <input
        type="text"
        aria-label="Message"
        placeholder={disabled ? "Waiting for the reply..." : "Type a message..."}
        className="flex-1 bg-gray-100 outline-none px-2 disabled:opacity-60"
        value={message}
        maxLength={MAX_LENGTH}
        disabled={disabled}
        onChange={(e) => setMessage(e.target.value)}
      />
      <button
        type="submit"
        aria-label="Send"
        disabled={!canSend}
        className="text-gray-500 hover:text-gray-700 disabled:opacity-40"
      >
        {"\u27A4"}
      </button>
    </form>
  );
}

export default ChatInput;
