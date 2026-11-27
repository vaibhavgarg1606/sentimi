interface Props {
  role: "user" | "assistant";
  text: string;
  avatar: string;
}

function ChatMessage({ role, text, avatar }: Props) {
  const isUser = role === "user";
  const label = isUser ? "You" : "SENTIMI";
  return (
    <div
      data-testid="chat-message"
      data-role={role}
      className={`flex items-end ${isUser ? "justify-end" : "justify-start"}`}
    >
      {!isUser && <img src={avatar} alt={label} className="w-8 h-8 rounded-full mr-2" />}
      <div
        className={`max-w-md px-4 py-2 rounded-lg shadow text-sm ${
          isUser ? "bg-gray-100 text-black" : "bg-blue-500 text-white"
        }`}
      >
        {/* An empty assistant message means the reply has not started streaming yet. */}
        <div className="whitespace-pre-line">{text || <span aria-label="Typing">...</span>}</div>
      </div>
      {isUser && <img src={avatar} alt={label} className="w-8 h-8 rounded-full ml-2" />}
    </div>
  );
}

export default ChatMessage;
