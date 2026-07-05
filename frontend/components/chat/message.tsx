"use client";
import * as React from "react";
import { motion } from "framer-motion";
import { BookOpenText, Bot, Check, Copy, Info, RotateCcw, User } from "lucide-react";
import { Markdown } from "./markdown";
import type { ChatMessage } from "@/lib/chat-api";

function CopyBtn({ text }: { text: string }) {
  const [ok, setOk] = React.useState(false);
  return (
    <button
      onClick={() => { navigator.clipboard.writeText(text); setOk(true); setTimeout(() => setOk(false), 1500); }}
      className="flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground"
      title="Copy response">
      {ok ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />} {ok ? "Copied" : "Copy"}
    </button>
  );
}

export function Message({
  m, streaming = false, note, isLast, onRegenerate,
}: {
  m: ChatMessage;
  streaming?: boolean;
  note?: string | null;
  isLast?: boolean;
  onRegenerate?: () => void;
}) {
  const user = m.role === "user";
  const refs = (m.refs || []).filter(Boolean);
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}
      className={`flex gap-3 px-4 py-5 ${user ? "" : "bg-muted/30"}`}>
      <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
        user ? "bg-primary/15 text-primary" : "bg-indigo-500/15 text-indigo-400"}`}>
        {user ? <User className="h-4.5 w-4.5" /> : <Bot className="h-5 w-5" />}
      </div>

      <div className="min-w-0 flex-1">
        <div className="mb-1 text-xs font-medium text-muted-foreground">
          {user ? "You" : "GST Assistant"}
        </div>

        {user ? (
          <p className="whitespace-pre-wrap text-[15px] leading-7">{m.content}</p>
        ) : (
          <>
            <Markdown content={m.content} />
            {streaming && (
              <span className="ml-0.5 inline-block h-4 w-2 animate-pulse rounded-sm bg-foreground/70 align-text-bottom" />
            )}

            {!streaming && refs.length > 0 && (
              <div className="mt-4 rounded-xl border border-indigo-500/25 bg-indigo-500/5 p-3.5">
                <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-indigo-400">
                  <BookOpenText className="h-3.5 w-3.5" /> GST References
                </div>
                <ul className="space-y-1 text-sm">
                  {refs.map((r) => (
                    <li key={r} className="flex items-start gap-1.5">
                      <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-indigo-400" /> {r}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {!streaming && refs.length === 0 && note && (
              <div className="mt-4 flex items-start gap-2 rounded-xl border border-border bg-muted/40 p-3 text-xs text-muted-foreground">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span><span className="font-semibold">Note:</span> {note}</span>
              </div>
            )}

            {!streaming && m.content && (
              <div className="mt-2 flex items-center gap-1">
                <CopyBtn text={m.content} />
                {isLast && onRegenerate && (
                  <button onClick={onRegenerate}
                    className="flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground"
                    title="Regenerate response">
                    <RotateCcw className="h-3.5 w-3.5" /> Regenerate
                  </button>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </motion.div>
  );
}
