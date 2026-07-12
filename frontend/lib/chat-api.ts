// Chatbot API client — SSE streaming + chat CRUD (2026-07-05).
// Same-origin requests ride the existing Next rewrite proxy to FastAPI.

export type Chat = { id: number; title: string; created_at: string; updated_at: string };
export type ChatMessage = {
  id?: number;
  role: "user" | "assistant";
  content: string;
  refs?: string[];
  rag_used?: boolean | number;
  thinking?: boolean | number;
};

export type StreamHandlers = {
  onMeta?: (m: { chat_id: number; rag: boolean }) => void;
  onDelta?: (text: string) => void;
  onRefs?: (r: { references: string[]; rag: boolean; note: string | null }) => void;
  onDone?: () => void;
  onError?: (detail: string) => void;
};

async function j<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.statusText);
  return res.json();
}

export const chatApi = {
  list: (q = "") => j<{ chats: Chat[] }>(`/api/chat/list?q=${encodeURIComponent(q)}`),
  create: () => j<Chat>(`/api/chat/new`, { method: "POST" }),
  rename: (id: number, title: string) =>
    j(`/api/chat/${id}`, { method: "PATCH", body: JSON.stringify({ title }) }),
  remove: (id: number) => j(`/api/chat/${id}`, { method: "DELETE" }),
  messages: (id: number) => j<{ messages: ChatMessage[] }>(`/api/chat/${id}/messages`),
  exportUrl: (id: number) => `/api/chat/${id}/export`,

  /** POST /api/chat/stream and dispatch SSE events until done/abort. */
  async stream(
    body: { message: string; chat_id?: number | null; thinking?: boolean; regenerate?: boolean; v3?: boolean },
    h: StreamHandlers,
    signal?: AbortSignal,
  ): Promise<void> {
    const res = await fetch(`/api/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    });
    if (!res.ok || !res.body) {
      h.onError?.((await res.json().catch(() => ({}))).detail || res.statusText);
      return;
    }
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    // eslint-disable-next-line no-constant-condition
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const events = buf.split("\n\n");
      buf = events.pop() ?? "";
      for (const ev of events) {
        const line = ev.split("\n").find((l) => l.startsWith("data: "));
        if (!line) continue;
        let msg: any;
        try { msg = JSON.parse(line.slice(6)); } catch { continue; }
        if (msg.type === "meta") h.onMeta?.(msg);
        else if (msg.type === "delta") h.onDelta?.(msg.text);
        else if (msg.type === "refs") h.onRefs?.(msg);
        else if (msg.type === "done") h.onDone?.();
        else if (msg.type === "error") h.onError?.(msg.detail || "generation failed");
      }
    }
  },
};
