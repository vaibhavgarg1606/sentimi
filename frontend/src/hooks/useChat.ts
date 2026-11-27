import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, fetchHistory, streamChat } from "../api/chatClient";
import { uuidv4 } from "../lib/uuid";

export interface ChatMessageModel {
  /** Client-side unique id; tokens are appended to the right message by this id. */
  id: string;
  role: "user" | "assistant";
  text: string;
}

export interface ChatError {
  message: string;
  /** What to resend when the user clicks Retry; null when there is nothing to retry. */
  retry: { text: string; clientMessageId: string } | null;
}

// Only the session id is stored in the browser; the conversation itself lives on the server.
const STORAGE_KEY = "sentimi.sessionId";

function readStoredSession(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null; // storage can be blocked (private mode); the chat still works for this page load
  }
}

function writeStoredSession(id: string | null): void {
  try {
    if (id) localStorage.setItem(STORAGE_KEY, id);
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* ignore */
  }
}

let counter = 0;
// Not crypto.randomUUID(): it is unavailable on plain-http pages that are not localhost.
const newId = () => `m-${Date.now().toString(36)}-${(counter++).toString(36)}`;

export function useChat() {
  const [messages, setMessages] = useState<ChatMessageModel[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<ChatError | null>(null);

  const sessionIdRef = useRef<string | null>(readStoredSession());
  const busyRef = useRef(false); // synchronous guard; state updates are async
  const abortRef = useRef<AbortController | null>(null);

  // Restore the conversation after a page refresh.
  useEffect(() => {
    const sessionId = sessionIdRef.current;
    if (!sessionId) return;
    let cancelled = false;
    fetchHistory(sessionId)
      .then((history) => {
        if (cancelled) return;
        setMessages(history.map((m) => ({ id: `srv-${m.id}`, role: m.sender, text: m.content })));
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 404) {
          // The server no longer knows this session; start fresh.
          sessionIdRef.current = null;
          writeStoredSession(null);
        } else {
          setError({ message: "Could not load your previous conversation.", retry: null });
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => () => abortRef.current?.abort(), []);

  // A retry reuses the original clientMessageId so the server does not store the message twice.
  const send = useCallback(async (text: string, retryId?: string) => {
    if (busyRef.current) return;
    busyRef.current = true;
    setIsStreaming(true);
    setError(null);

    const clientMessageId = retryId ?? uuidv4();
    const isRetry = retryId !== undefined;
    const assistantId = newId();
    setMessages((prev) => [
      ...prev,
      ...(isRetry ? [] : [{ id: newId(), role: "user" as const, text }]),
      { id: assistantId, role: "assistant", text: "" },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;
    let finished = false;
    let failure: string | null = null;

    try {
      for await (const event of streamChat(
        { sessionId: sessionIdRef.current, message: text, clientMessageId },
        controller.signal,
      )) {
        if (event.type === "meta") {
          sessionIdRef.current = event.session_id;
          writeStoredSession(event.session_id);
        } else if (event.type === "token") {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, text: m.text + event.text } : m)),
          );
        } else if (event.type === "done") {
          finished = true;
        } else {
          failure = event.message;
        }
      }
      if (!finished && !failure) failure = "The connection was interrupted. Please try again.";
    } catch (err) {
      if (controller.signal.aborted) return;
      failure = err instanceof ApiError ? err.message : "Something went wrong. Please try again.";
      if (err instanceof ApiError && err.status === 404) {
        sessionIdRef.current = null; // stale session id: the retry will start a new session
        writeStoredSession(null);
      }
    } finally {
      busyRef.current = false;
      if (!controller.signal.aborted) setIsStreaming(false);
    }

    if (failure) {
      // An error is shown as an error, never as an assistant message: drop the placeholder.
      setMessages((prev) => prev.filter((m) => m.id !== assistantId));
      setError({ message: failure, retry: { text, clientMessageId } });
    }
  }, []);

  const retry = useCallback(() => {
    if (error?.retry) void send(error.retry.text, error.retry.clientMessageId);
  }, [error, send]);

  return { messages, isStreaming, error, send, retry };
}
