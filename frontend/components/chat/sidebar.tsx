"use client";
import * as React from "react";
import Link from "next/link";
import { Check, Download, Home, MessageSquare, Pencil, Plus, Search, Trash2, X } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";
import { chatApi, type Chat } from "@/lib/chat-api";

export function ChatSidebar({
  chats, activeId, query, onQuery, onSelect, onNew, onDeleted, onRenamed, open, onClose,
}: {
  chats: Chat[];
  activeId: number | null;
  query: string;
  onQuery: (q: string) => void;
  onSelect: (id: number) => void;
  onNew: () => void;
  onDeleted: (id: number) => void;
  onRenamed: (id: number, title: string) => void;
  open: boolean;
  onClose: () => void;
}) {
  const [editing, setEditing] = React.useState<number | null>(null);
  const [draft, setDraft] = React.useState("");

  const commitRename = async (id: number) => {
    const t = draft.trim();
    setEditing(null);
    if (!t) return;
    await chatApi.rename(id, t);
    onRenamed(id, t);
  };

  return (
    <>
      {open && <div className="fixed inset-0 z-30 bg-black/50 md:hidden" onClick={onClose} />}
      <aside className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-border bg-background/95 backdrop-blur transition-transform md:static md:translate-x-0 ${
        open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="flex items-center gap-2 p-3">
          <button onClick={onNew}
            className="flex flex-1 items-center gap-2 rounded-xl border border-border bg-muted/40 px-3 py-2.5 text-sm font-medium transition-colors hover:bg-muted">
            <Plus className="h-4 w-4" /> New Chat
            <kbd className="ml-auto rounded border border-border px-1.5 text-[10px] text-muted-foreground">⌘K</kbd>
          </button>
          <ThemeToggle />
        </div>

        <div className="px-3 pb-2">
          <div className="flex items-center gap-2 rounded-lg border border-border bg-muted/30 px-2.5 py-2">
            <Search className="h-3.5 w-3.5 text-muted-foreground" />
            <input value={query} onChange={(e) => onQuery(e.target.value)} placeholder="Search conversations…"
              className="w-full bg-transparent text-sm outline-none placeholder:text-muted-foreground/70" />
            {query && <button onClick={() => onQuery("")}><X className="h-3.5 w-3.5 text-muted-foreground" /></button>}
          </div>
        </div>

        <nav className="flex-1 space-y-0.5 overflow-y-auto px-2 pb-2">
          {chats.length === 0 && (
            <p className="px-3 py-6 text-center text-xs text-muted-foreground">No conversations yet.</p>
          )}
          {chats.map((c) => (
            <div key={c.id}
              className={`group flex items-center gap-2 rounded-lg px-2.5 py-2 text-sm transition-colors ${
                c.id === activeId ? "bg-muted font-medium" : "hover:bg-muted/60"}`}>
              {editing === c.id ? (
                <>
                  <input autoFocus value={draft} onChange={(e) => setDraft(e.target.value)}
                    onKeyDown={(e) => { if (e.key === "Enter") commitRename(c.id); if (e.key === "Escape") setEditing(null); }}
                    className="w-full rounded border border-border bg-background px-1.5 py-0.5 text-sm outline-none" />
                  <button onClick={() => commitRename(c.id)}><Check className="h-3.5 w-3.5 text-emerald-500" /></button>
                </>
              ) : (
                <>
                  <button onClick={() => { onSelect(c.id); onClose(); }}
                    className="flex min-w-0 flex-1 items-center gap-2 text-left">
                    <MessageSquare className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                    <span className="truncate">{c.title}</span>
                  </button>
                  <span className="hidden shrink-0 items-center gap-0.5 group-hover:flex">
                    <button title="Rename" onClick={() => { setEditing(c.id); setDraft(c.title); }}
                      className="rounded p-1 text-muted-foreground hover:text-foreground"><Pencil className="h-3 w-3" /></button>
                    <a title="Export" href={chatApi.exportUrl(c.id)} download
                      className="rounded p-1 text-muted-foreground hover:text-foreground"><Download className="h-3 w-3" /></a>
                    <button title="Delete" onClick={async () => { await chatApi.remove(c.id); onDeleted(c.id); }}
                      className="rounded p-1 text-muted-foreground hover:text-red-400"><Trash2 className="h-3 w-3" /></button>
                  </span>
                </>
              )}
            </div>
          ))}
        </nav>

        <div className="border-t border-border p-3">
          <Link href="/" className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-sm text-muted-foreground transition-colors hover:bg-muted hover:text-foreground">
            <Home className="h-4 w-4" /> Home
          </Link>
        </div>
      </aside>
    </>
  );
}
