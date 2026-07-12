"use client";
import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowDown, Brain, Menu, MessagesSquare, Send, Sparkles, Square, Zap } from "lucide-react";
import { toast } from "sonner";
import "highlight.js/styles/github-dark.css";
import { ChatSidebar } from "@/components/chat/sidebar";
import { Message } from "@/components/chat/message";
import { chatApi, type Chat, type ChatMessage } from "@/lib/chat-api";

const NO_MATCH_NOTE =
  "No relevant match was found in the GST knowledge base. This response has been generated using the model's general knowledge and therefore does not include GST document citations.";

const SUGGESTIONS = [
  "What is blocked credit under Section 17(5)?",
  "Explain Rule 36(4) ITC restriction with an example",
  "What happens after FORM GST ADT-01 is issued?",
  "Difference between Section 73 and Section 74 demands",
];

export default function ChatPage() {
  const [chats, setChats] = React.useState<Chat[]>([]);
  const [query, setQuery] = React.useState("");
  const [activeId, setActiveId] = React.useState<number | null>(null);
  const [messages, setMessages] = React.useState<ChatMessage[]>([]);
  const [input, setInput] = React.useState("");
  const [thinking, setThinking] = React.useState(false);
  const [v3, setV3] = React.useState(true);
  const [busy, setBusy] = React.useState(false);          // request in flight
  const [reasoning, setReasoning] = React.useState(false); // thinking, no tokens yet
  const [sidebarOpen, setSidebarOpen] = React.useState(false);
  const [autoScroll, setAutoScroll] = React.useState(true);

  const abortRef = React.useRef<AbortController | null>(null);
  const scrollRef = React.useRef<HTMLDivElement>(null);
  const inputRef = React.useRef<HTMLTextAreaElement>(null);

  const refreshChats = React.useCallback(async (q = query) => {
    try { setChats((await chatApi.list(q)).chats); } catch { /* backend down */ }
  }, [query]);

  React.useEffect(() => { refreshChats(); }, [refreshChats]);

  React.useEffect(() => {
    if (autoScroll) scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [messages, reasoning, autoScroll]);

  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); newChat(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const onScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    setAutoScroll(el.scrollHeight - el.scrollTop - el.clientHeight < 80);
  };

  const selectChat = async (id: number) => {
    setActiveId(id);
    try { setMessages((await chatApi.messages(id)).messages); } catch { setMessages([]); }
  };

  const newChat = () => {
    abortRef.current?.abort();
    setActiveId(null);
    setMessages([]);
    setInput("");
    inputRef.current?.focus();
  };

  const run = async (text: string, regenerate = false) => {
    if (busy) return;
    setBusy(true);
    setReasoning(thinking);
    setAutoScroll(true);
    if (!regenerate) setMessages((ms) => [...ms, { role: "user", content: text }]);
    setMessages((ms) => [...ms, { role: "assistant", content: "", refs: [], rag_used: true }]);

    const ctl = new AbortController();
    abortRef.current = ctl;
    let gotChatId: number | null = activeId;

    try {
      await chatApi.stream(
        { message: text, chat_id: activeId, thinking, regenerate, v3 },
        {
          onMeta: (m) => { gotChatId = m.chat_id; },
          onDelta: (t) => {
            setReasoning(false);
            setMessages((ms) => {
              const next = [...ms];
              next[next.length - 1] = { ...next[next.length - 1], content: next[next.length - 1].content + t };
              return next;
            });
          },
          onRefs: (r) => {
            setMessages((ms) => {
              const next = [...ms];
              next[next.length - 1] = { ...next[next.length - 1], refs: r.references, rag_used: r.rag };
              return next;
            });
          },
          onError: (d) => toast.error(d),
        },
        ctl.signal,
      );
    } catch (e: any) {
      if (e?.name !== "AbortError") toast.error(String(e?.message || e));
    } finally {
      setBusy(false);
      setReasoning(false);
      abortRef.current = null;
      if (gotChatId && gotChatId !== activeId) setActiveId(gotChatId);
      refreshChats("");
      // Drop an empty assistant bubble if generation was stopped instantly.
      setMessages((ms) => (ms.length && ms[ms.length - 1].role === "assistant" && !ms[ms.length - 1].content
        ? ms.slice(0, -1) : ms));
    }
  };

  const send = () => {
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    run(text);
  };

  const regenerate = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    if (!lastUser || !activeId) return;
    setMessages((ms) => (ms[ms.length - 1]?.role === "assistant" ? ms.slice(0, -1) : ms));
    run(lastUser.content, true);
  };

  const stop = () => abortRef.current?.abort();

  const lastAssistantIdx = messages.map((m) => m.role).lastIndexOf("assistant");

  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <ChatSidebar
        chats={chats} activeId={activeId} query={query}
        onQuery={(q) => { setQuery(q); chatApi.list(q).then((r) => setChats(r.chats)); }}
        onSelect={selectChat} onNew={newChat}
        onDeleted={(id) => { if (id === activeId) newChat(); refreshChats(); }}
        onRenamed={(id, title) => setChats((cs) => cs.map((c) => (c.id === id ? { ...c, title } : c)))}
        open={sidebarOpen} onClose={() => setSidebarOpen(false)}
      />

      <main className="relative flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-border px-4 py-3">
          <button className="md:hidden" onClick={() => setSidebarOpen(true)}><Menu className="h-5 w-5" /></button>
          <MessagesSquare className="h-5 w-5 text-indigo-400" />
          <div className="min-w-0">
            <h1 className="truncate text-sm font-semibold">
              {chats.find((c) => c.id === activeId)?.title || "GST Chatbot"}
            </h1>
            <p className="text-[11px] text-muted-foreground">Grounded in your GST knowledge base · verify against the bare Act</p>
          </div>
        </header>

        <div ref={scrollRef} onScroll={onScroll} className="flex-1 overflow-y-auto">
          {messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center px-6">
              <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-500/15">
                <Sparkles className="h-7 w-7 text-indigo-400" />
              </div>
              <h2 className="text-xl font-semibold">How can I help with GST today?</h2>
              <p className="mt-1 text-sm text-muted-foreground">Acts · Rules · Notifications · Circulars · Audits · Procedures — or anything else.</p>
              <div className="mt-6 grid w-full max-w-2xl gap-2 sm:grid-cols-2">
                {SUGGESTIONS.map((s) => (
                  <button key={s} onClick={() => { setInput(s); inputRef.current?.focus(); }}
                    className="rounded-xl border border-border bg-muted/30 px-4 py-3 text-left text-sm transition-colors hover:border-indigo-500/40 hover:bg-muted/60">
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl divide-y divide-border/40 pb-6">
              {messages.map((m, i) => (
                <Message key={i} m={m}
                  streaming={busy && i === messages.length - 1 && m.role === "assistant"}
                  note={m.role === "assistant" && !m.rag_used ? NO_MATCH_NOTE : null}
                  isLast={i === lastAssistantIdx && !busy}
                  onRegenerate={regenerate} />
              ))}
              <AnimatePresence>
                {reasoning && (
                  <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
                    className="flex items-center gap-2 px-4 py-4 text-sm text-muted-foreground">
                    <Brain className="h-4 w-4 animate-pulse text-violet-400" />
                    Thinking
                    <span className="flex gap-0.5">
                      {[0, 1, 2].map((d) => (
                        <span key={d} className="h-1 w-1 animate-bounce rounded-full bg-violet-400" style={{ animationDelay: `${d * 150}ms` }} />
                      ))}
                    </span>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )}
        </div>

        {!autoScroll && messages.length > 0 && (
          <button onClick={() => { setAutoScroll(true); scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" }); }}
            className="absolute bottom-28 right-6 rounded-full border border-border bg-background p-2 shadow-md hover:bg-muted">
            <ArrowDown className="h-4 w-4" />
          </button>
        )}

        <div className="border-t border-border bg-background/80 px-4 pb-4 pt-3 backdrop-blur">
          <div className="mx-auto max-w-3xl">
            <div className="flex items-end gap-2 rounded-2xl border border-border bg-muted/30 p-2 focus-within:border-indigo-500/50">
              <button onClick={() => setV3((v) => !v)} title={v3 ? "Using V3 RAG engine" : "Using V2 RAG engine"}
                className={`flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-medium transition-colors ${
                  v3 ? "bg-indigo-500/20 text-indigo-400 border border-indigo-500/10" : "bg-muted text-muted-foreground hover:text-foreground"}`}>
                <Sparkles className="h-4 w-4" />
                {v3 ? "V3 Engine" : "V2 Engine"}
              </button>
              <button onClick={() => setThinking((t) => !t)} title={thinking ? "Thinking Mode: deeper reasoning" : "Fast Mode: quicker answers"}
                className={`flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-medium transition-colors ${
                  thinking ? "bg-violet-500/20 text-violet-400" : "bg-muted text-muted-foreground hover:text-foreground"}`}>
                {thinking ? <Brain className="h-4 w-4" /> : <Zap className="h-4 w-4" />}
                {thinking ? "Thinking" : "Fast"}
              </button>
              <textarea
                ref={inputRef} value={input} rows={1}
                onChange={(e) => {
                  setInput(e.target.value);
                  e.target.style.height = "auto";
                  e.target.style.height = Math.min(e.target.scrollHeight, 200) + "px";
                }}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
                placeholder="Ask about GST… (Enter to send, Shift+Enter for new line)"
                className="max-h-[200px] min-h-[40px] w-full resize-none bg-transparent px-1 py-2 text-[15px] outline-none placeholder:text-muted-foreground/60"
              />
              {busy ? (
                <button onClick={stop} title="Stop generation"
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-red-500/15 text-red-400 hover:bg-red-500/25">
                  <Square className="h-4 w-4 fill-current" />
                </button>
              ) : (
                <button onClick={send} disabled={!input.trim()} title="Send"
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-500 text-white transition-colors hover:bg-indigo-400 disabled:opacity-40">
                  <Send className="h-4 w-4" />
                </button>
              )}
            </div>
            <p className="mt-2 text-center text-[11px] text-muted-foreground/70">
              AI-generated — verify legal positions against official sources.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
