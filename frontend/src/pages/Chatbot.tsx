import { useEffect, useRef } from "react";
import Navbar from "../components/Navbar";
import ChatMessage from "../components/ChatMessage";
import ChatInput from "../components/ChatInput";
import ChatError from "../components/ChatError";
import FeatureCard from "../components/FeatureCard";
import HowItWorksStep from "../components/HowItWorksStep";
import { useChat } from "../hooks/useChat";

import headphones from "../assets/headphones.png";
import lock from "../assets/lock.png";
import leaf from "../assets/leaf.png";
import user from "../assets/user.png";
import chatbot from "../assets/chatbot.png";

const GREETING = "Hello! How can I help you today?";

function Chatbot() {
  const { messages, isStreaming, error, send, retry } = useChat();
  const chatContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = chatContainerRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, error]);

  return (
    <div className="bg-gray-50 h-[calc(100vh-4rem)] text-gray-800 font-sans">
      <Navbar />

      <div className="max-w-7xl mx-auto px-4 py-6 h-[calc(100%-4rem)] grid grid-cols-1 md:grid-cols-[1fr_4fr] gap-6">
        {/* Sidebar */}
        <div className="h-full overflow-y-auto pr-2">
          <h1 className="text-2xl font-bold mb-4">Chat with SENTIMI</h1>
          <p className="mb-6">A supportive wellness assistant. It is not a therapist.</p>

          <div className="grid grid-cols-1 gap-7">
            <FeatureCard
              title="Supportive conversation"
              description="Talk through what is on your mind."
              image={headphones}
            />
            <FeatureCard
              title="No account needed"
              description="Chat as a guest; your conversation is restored when you reload."
              image={lock}
            />
            <FeatureCard
              title="Live replies"
              description="Responses stream in as they are written."
              image={leaf}
            />

            <div className="mt-10">
              <h2 className="text-2xl font-semibold mb-4">How It Works</h2>
              <div className="space-y-4">
                <HowItWorksStep step="1" title="Write a message" />
                <HowItWorksStep step="2" title="Read the streamed reply" />
                <HowItWorksStep step="3" title="Keep the conversation going" />
              </div>
            </div>
          </div>
        </div>

        {/* Chat Area */}
        <div className="bg-white rounded-xl p-6 shadow-md flex flex-col h-full min-h-0">
          <div
            ref={chatContainerRef}
            aria-live="polite"
            className="flex-1 overflow-y-auto pr-2 space-y-4"
          >
            <ChatMessage role="assistant" text={GREETING} avatar={chatbot} />
            {messages.map((msg) => (
              <ChatMessage
                key={msg.id}
                role={msg.role}
                text={msg.text}
                avatar={msg.role === "user" ? user : chatbot}
              />
            ))}
            {error && (
              <ChatError message={error.message} onRetry={error.retry ? retry : undefined} />
            )}
          </div>

          <div className="pt-4 bg-white">
            <ChatInput onSend={(text) => void send(text)} disabled={isStreaming} />
          </div>
        </div>
      </div>
    </div>
  );
}

export default Chatbot;
