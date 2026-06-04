"use client";
import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { BookOpen, Loader2, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { api } from "@/lib/api";

type Passage = { text: string; reference: string; source: string };

export function GstReferenceCell({
  reference,
  context,
}: {
  reference: string;
  context: string;
}) {
  const [open, setOpen] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  const [passages, setPassages] = React.useState<Passage[]>([]);
  const [mode, setMode] = React.useState<string>("");
  const [error, setError] = React.useState<string | null>(null);

  if (!reference) return <span className="text-xs text-muted-foreground">—</span>;

  async function openPopover() {
    setOpen(true);
    if (passages.length || loading) return;
    setLoading(true);
    setError(null);
    try {
      const r = await api.refLookup(reference, context);
      setPassages(r.passages);
      setMode(r.mode);
    } catch (e) {
      setError(String((e as Error).message));
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={openPopover}
        title="View the GST law text behind this reference"
        className="transition-transform hover:scale-105 focus:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-full"
      >
        <Badge variant="default" className="cursor-pointer font-mono text-[11px]">
          <BookOpen className="size-3" />
          {reference}
        </Badge>
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setOpen(false)}
          >
            <motion.div
              role="dialog"
              aria-modal="true"
              initial={{ opacity: 0, scale: 0.96, y: 8 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: 8 }}
              transition={{ type: "spring", stiffness: 260, damping: 24 }}
              onClick={(e) => e.stopPropagation()}
              className="flex max-h-[80vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border bg-card shadow-2xl"
            >
              <div className="flex items-center justify-between border-b px-5 py-4">
                <div className="flex items-center gap-2">
                  <div className="flex size-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <BookOpen className="size-4" />
                  </div>
                  <div>
                    <h3 className="font-semibold leading-none">{reference}</h3>
                    <p className="mt-1 text-xs text-muted-foreground">
                      From the GST Acts &amp; Rules knowledge base
                      {mode === "semantic" && " · closest matching passages"}
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setOpen(false)}
                  className="rounded-md p-1.5 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
                  aria-label="Close"
                >
                  <X className="size-4" />
                </button>
              </div>

              <div className="space-y-3 overflow-y-auto px-5 py-4">
                {loading && (
                  <div className="flex items-center gap-2 py-8 text-sm text-muted-foreground">
                    <Loader2 className="size-4 animate-spin" /> Fetching GST text…
                  </div>
                )}
                {error && <p className="py-6 text-sm text-destructive">{error}</p>}
                {!loading && !error && passages.length === 0 && (
                  <p className="py-6 text-sm text-muted-foreground">
                    No stored passage found for this reference.
                  </p>
                )}
                {passages.map((p, i) => (
                  <div key={i} className="rounded-lg border bg-background p-4">
                    <div className="mb-2 flex items-center gap-2">
                      <Badge variant="muted" className="font-mono text-[10px]">
                        {p.reference}
                      </Badge>
                      {p.source && (
                        <span className="truncate text-[11px] text-muted-foreground">{p.source}</span>
                      )}
                    </div>
                    <p className="whitespace-pre-wrap text-sm leading-relaxed text-foreground/90">
                      {p.text}
                    </p>
                  </div>
                ))}
              </div>

              <div className="border-t px-5 py-3 text-[11px] text-muted-foreground">
                Retrieved via RAG over your uploaded GST PDF. Verify against the official bare act.
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
