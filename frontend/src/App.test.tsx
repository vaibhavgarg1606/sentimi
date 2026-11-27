import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { DISCLAIMER_TEXT } from "./components/Disclaimer";

const encoder = new TextEncoder();
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

const frame = (event: string, data: object) =>
  `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;

const META = frame("meta", { session_id: "sess-1", message_id: 1 });
const DONE = frame("done", { message_id: 2, latency_ms: 5 });

function sseResponse(frames: string[]): Response {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      frames.forEach((f) => controller.enqueue(encoder.encode(f)));
      controller.close();
    },
  });
  return new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } });
}

/** A response whose stream the test controls, to observe the "while streaming" state. */
function controllableResponse() {
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({
    start(c) {
      controller = c;
    },
  });
  return {
    response: new Response(body, { status: 200 }),
    push: (text: string) => controller.enqueue(encoder.encode(text)),
    close: () => controller.close(),
  };
}

function renderChat() {
  return render(
    <MemoryRouter initialEntries={["/chatbot"]}>
      <App />
    </MemoryRouter>,
  );
}

const fetchMock = vi.fn();

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("chat page", () => {
  it("renders the chat, the greeting and the persistent disclaimer", () => {
    renderChat();

    expect(screen.getByLabelText("Message")).toBeInTheDocument();
    expect(screen.getByText(/How can I help you today/)).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent(DISCLAIMER_TEXT);
    expect(fetchMock).not.toHaveBeenCalled(); // no session stored, so nothing to load
  });

  it("sends a message and shows streamed tokens", async () => {
    // Tokens are split across network chunks mid-event to exercise the SSE parser.
    const tokens = [frame("token", { text: "Hello " }), frame("token", { text: "there" })];
    const all = META + tokens.join("") + DONE;
    fetchMock.mockResolvedValueOnce(sseResponse([all.slice(0, 40), all.slice(40)]));
    const user = userEvent.setup();
    renderChat();

    await user.type(screen.getByLabelText("Message"), "I feel low");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Hello there")).toBeInTheDocument();
    expect(screen.getByText("I feel low")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toMatch(/\/api\/chat$/);
    expect(JSON.parse(init.body)).toEqual({
      session_id: null,
      client_message_id: expect.stringMatching(UUID_RE),
      message: "I feel low",
    });
    expect(localStorage.getItem("sentimi.sessionId")).toBe("sess-1");
  });

  it("puts user messages on the right and assistant messages on the left", async () => {
    fetchMock.mockResolvedValueOnce(sseResponse([META, frame("token", { text: "Hi" }), DONE]));
    const user = userEvent.setup();
    renderChat();

    await user.type(screen.getByLabelText("Message"), "hello");
    await user.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Hi");

    const rows = screen.getAllByTestId("chat-message");
    const userRow = rows.find((r) => r.dataset.role === "user")!;
    const assistantRow = rows.find((r) => r.dataset.role === "assistant")!;
    expect(userRow).toHaveClass("justify-end");
    expect(assistantRow).toHaveClass("justify-start");
  });

  it("shows a distinct error state with retry when the stream sends an error event", async () => {
    fetchMock
      .mockResolvedValueOnce(
        sseResponse([
          META,
          frame("token", { text: "partial" }),
          frame("error", { code: "llm_error", message: "The assistant is unavailable." }),
        ]),
      )
      .mockResolvedValueOnce(sseResponse([META, frame("token", { text: "Recovered" }), DONE]));
    const user = userEvent.setup();
    renderChat();

    await user.type(screen.getByLabelText("Message"), "hello");
    await user.click(screen.getByRole("button", { name: "Send" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("The assistant is unavailable.");
    // The error is not an assistant message, and the half-streamed reply is discarded.
    const assistantMessages = screen
      .getAllByTestId("chat-message")
      .filter((m) => m.dataset.role === "assistant");
    expect(assistantMessages).toHaveLength(1); // only the static greeting
    expect(screen.queryByText("partial")).not.toBeInTheDocument();

    await user.click(within(alert).getByRole("button", { name: "Retry" }));

    expect(await screen.findByText("Recovered")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    // Retry resends the same text without adding a second user bubble.
    expect(screen.getAllByText("hello")).toHaveLength(1);
    // ...and reuses the same client_message_id so the server does not store it twice.
    const ids = fetchMock.mock.calls.map(([, init]) => JSON.parse(init.body).client_message_id);
    expect(ids).toHaveLength(2);
    expect(ids[0]).toMatch(UUID_RE);
    expect(ids[1]).toBe(ids[0]);
  });

  it("uses a new client_message_id for each new message", async () => {
    fetchMock
      .mockResolvedValueOnce(sseResponse([META, frame("token", { text: "One" }), DONE]))
      .mockResolvedValueOnce(sseResponse([META, frame("token", { text: "Two" }), DONE]));
    const user = userEvent.setup();
    renderChat();

    for (const text of ["first", "second"]) {
      await user.type(screen.getByLabelText("Message"), text);
      await user.click(screen.getByRole("button", { name: "Send" }));
      await waitFor(() => expect(screen.getByLabelText("Message")).toBeEnabled());
    }

    const ids = fetchMock.mock.calls.map(([, init]) => JSON.parse(init.body).client_message_id);
    expect(new Set(ids).size).toBe(2);
  });

  it("shows an error state when the server is unreachable", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    const user = userEvent.setup();
    renderChat();

    await user.type(screen.getByLabelText("Message"), "hello");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not reach the server.");
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });

  it("disables the input while a reply is streaming", async () => {
    const stream = controllableResponse();
    fetchMock.mockResolvedValueOnce(stream.response);
    const user = userEvent.setup();
    renderChat();
    const input = screen.getByLabelText("Message");

    await user.type(input, "hello");
    await user.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => expect(input).toBeDisabled());
    stream.push(META + frame("token", { text: "Hi" }));
    expect(await screen.findByText("Hi")).toBeInTheDocument();
    expect(input).toBeDisabled();

    stream.push(DONE);
    stream.close();
    await waitFor(() => expect(input).toBeEnabled());
  });

  it("restores the conversation from the stored session id on load", async () => {
    localStorage.setItem("sentimi.sessionId", "sess-9");
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify([
          { id: 1, sender: "user", content: "earlier question", created_at: "2026-01-01T00:00:00Z" },
          { id: 2, sender: "assistant", content: "earlier answer", created_at: "2026-01-01T00:00:01Z" },
        ]),
        { status: 200 },
      ),
    );
    renderChat();

    expect(await screen.findByText("earlier question")).toBeInTheDocument();
    expect(screen.getByText("earlier answer")).toBeInTheDocument();
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/sessions\/sess-9\/messages$/);
  });

  it("forgets the stored session id if the server does not know it", async () => {
    localStorage.setItem("sentimi.sessionId", "gone");
    fetchMock.mockResolvedValueOnce(new Response("{}", { status: 404 }));
    renderChat();

    await waitFor(() => expect(localStorage.getItem("sentimi.sessionId")).toBeNull());
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});

describe("navigation", () => {
  it("uses absolute links and shows coming-soon pages without forms", async () => {
    const user = userEvent.setup();
    renderChat();

    expect(screen.getByRole("link", { name: "Log in" })).toHaveAttribute("href", "/login");
    expect(screen.getByRole("link", { name: "Sign up" })).toHaveAttribute("href", "/signup");
    expect(screen.getByRole("link", { name: "SENTIMI" })).toHaveAttribute("href", "/");

    await user.click(screen.getByRole("link", { name: "Log in" }));

    expect(await screen.findByText("Coming soon")).toBeInTheDocument();
    expect(screen.queryByLabelText(/password/i)).not.toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent(DISCLAIMER_TEXT);
  });
});
