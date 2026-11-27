import { parseSSE } from "./sse";

// The backend base URL. No API keys live in the frontend; the server talks to the LLM.
const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export type ChatEvent =
  | { type: "meta"; session_id: string; message_id: number }
  | { type: "token"; text: string }
  | { type: "done"; message_id: number; latency_ms: number }
  | { type: "error"; code: string; message: string };

export interface HistoryMessage {
  id: number;
  sender: "user" | "assistant";
  content: string;
  created_at: string;
}

/** Thrown for failures outside the event stream (network down, HTTP error status). */
export class ApiError extends Error {
  readonly status: number | null;
  constructor(message: string, status: number | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** POST /api/chat and yield typed events as they arrive. Throws ApiError on transport problems. */
export async function* streamChat(
  params: { sessionId: string | null; message: string; clientMessageId: string },
  signal?: AbortSignal,
): AsyncGenerator<ChatEvent> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: params.sessionId,
        client_message_id: params.clientMessageId,
        message: params.message,
      }),
      signal,
    });
  } catch (err) {
    if (signal?.aborted) throw err;
    throw new ApiError("Could not reach the server.");
  }

  if (!response.ok || !response.body) {
    throw new ApiError(`The server returned an error (${response.status}).`, response.status);
  }

  for await (const frame of parseSSE(response.body)) {
    try {
      yield { type: frame.event, ...JSON.parse(frame.data) } as ChatEvent;
    } catch {
      throw new ApiError("Received a malformed response from the server.");
    }
  }
}

export async function fetchHistory(sessionId: string): Promise<HistoryMessage[]> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/sessions/${encodeURIComponent(sessionId)}/messages`);
  } catch {
    throw new ApiError("Could not reach the server.");
  }
  if (!response.ok) {
    throw new ApiError(`Could not load history (${response.status}).`, response.status);
  }
  return (await response.json()) as HistoryMessage[];
}
