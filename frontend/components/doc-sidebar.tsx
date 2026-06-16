"use client";
import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Database,
  FileText,
  Loader2,
  Plus,
  ScanLine,
  Trash2,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn, formatDate } from "@/lib/utils";
import type { DocumentMeta, RagStatus } from "@/lib/types";

export function DocSidebar({
  documents,
  activeId,
  rag,
  onSelect,
  onNew,
  onDelete,
  onIngest,
  ingesting,
}: {
  documents: DocumentMeta[];
  activeId: number | null;
  rag: RagStatus | null;
  onSelect: (id: number) => void;
  onNew: () => void;
  onDelete: (id: number) => void;
  onIngest: () => void;
  ingesting: boolean;
}) {
  const indexed = (rag?.indexed_chunks ?? 0) > 0;
  return (
    <aside className="flex h-full w-72 shrink-0 flex-col gap-4 border-r bg-card/40 p-4">
      <Button onClick={onNew} className="w-full">
        <Plus /> New review
      </Button>

      {/* RAG knowledge base status */}
      <div className="rounded-xl border bg-card p-3">
        <div className="flex items-center gap-2 text-sm font-medium">
          <Database className="size-4 text-primary" /> GST Knowledge Base
        </div>
        <p className="mt-1 line-clamp-1 text-xs text-muted-foreground" title={rag?.index_type}>
          {rag?.index_type ?? "—"}
        </p>
        <div className="mt-2 flex items-center justify-between">
          <Badge variant={indexed ? "success" : "warning"}>
            {indexed ? `${rag?.indexed_chunks} chunks` : "Not indexed"}
          </Badge>
          <Button size="sm" variant="outline" onClick={onIngest} disabled={ingesting}>
            {ingesting ? <Loader2 className="animate-spin" /> : <ScanLine />}
            {indexed ? "Re-index" : "Index"}
          </Button>
        </div>
      </div>

      {/* Document list */}
      <div className="flex items-center justify-between px-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
        <span>Documents</span>
        <span>{documents.length}</span>
      </div>
      <div className="-mx-1 flex-1 space-y-1 overflow-y-auto px-1">
        <AnimatePresence initial={false}>
          {documents.map((d) => (
            <motion.button
              key={d.id}
              layout
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -8 }}
              onClick={() => onSelect(d.id)}
              className={cn(
                "group flex w-full items-start gap-2 rounded-lg border border-transparent p-2.5 text-left transition-colors hover:bg-accent",
                activeId === d.id && "border-border bg-accent"
              )}
            >
              <FileText className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-medium" title={d.original_name}>
                  {d.original_name}
                </div>
                <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-muted-foreground">
                  <span className="tabular-nums">
                    {d.counts.accepted}/{d.counts.total}
                  </span>
                  <span>·</span>
                  <span>{formatDate(d.created_at)}</span>
                  {d.status === "reviewed" && (
                    <Badge variant="success" className="ml-1 px-1.5 py-0 text-[10px]">
                      done
                    </Badge>
                  )}
                </div>
              </div>
              <span
                role="button"
                tabIndex={0}
                onClick={(e) => {
                  e.stopPropagation();
                  onDelete(d.id);
                }}
                className="rounded p-1 text-muted-foreground opacity-0 transition-opacity hover:text-destructive group-hover:opacity-100"
              >
                <Trash2 className="size-3.5" />
              </span>
            </motion.button>
          ))}
        </AnimatePresence>
      </div>
    </aside>
  );
}
