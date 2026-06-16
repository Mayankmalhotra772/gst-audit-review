"use client";
import * as React from "react";
import { FileText, Loader2, Paperclip, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";

// Per-case context: extra PDFs (e.g. state notifications) scoped to THIS document
// only — they compete in retrieval for this case but never the global corpus.
export function CaseContext({ documentId }: { documentId: number }) {
  const [files, setFiles] = React.useState<{ source: string; chunks: number }[]>([]);
  const [busy, setBusy] = React.useState(false);
  const inputRef = React.useRef<HTMLInputElement>(null);

  const refresh = React.useCallback(async () => {
    try {
      setFiles(await api.listContext(documentId));
    } catch {
      /* ignore */
    }
  }, [documentId]);

  React.useEffect(() => {
    refresh();
  }, [refresh]);

  async function onPick(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    const t = toast.loading(`Adding context: ${file.name}…`);
    try {
      const r = await api.addContext(documentId, file);
      toast.success("Context added", { id: t, description: `${r.chunks} chunks from ${r.source}` });
      await refresh();
    } catch (e) {
      toast.error("Failed to add context", { id: t, description: String((e as Error).message) });
    } finally {
      setBusy(false);
    }
  }

  async function clearAll() {
    setBusy(true);
    try {
      await api.clearContext(documentId);
      await refresh();
      toast.success("Case context cleared");
    } catch (e) {
      toast.error("Failed to clear", { description: String((e as Error).message) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-xl border bg-card p-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-medium">
          <Paperclip className="size-4 text-primary" /> Case context
          <span className="text-xs font-normal text-muted-foreground">(this case only)</span>
        </div>
        <div className="flex items-center gap-1">
          <input
            ref={inputRef}
            type="file"
            accept="application/pdf"
            className="hidden"
            onChange={(e) => onPick(e.target.files?.[0])}
          />
          <Button size="sm" variant="outline" disabled={busy} onClick={() => inputRef.current?.click()}>
            {busy ? <Loader2 className="animate-spin" /> : <Paperclip />} Attach PDF
          </Button>
          {files.length > 0 && (
            <Button size="sm" variant="ghost" disabled={busy} onClick={clearAll} title="Remove all case context">
              <Trash2 className="size-4" />
            </Button>
          )}
        </div>
      </div>
      {files.length > 0 ? (
        <ul className="mt-2 space-y-1">
          {files.map((f) => (
            <li key={f.source} className="flex items-center gap-2 text-xs text-muted-foreground">
              <FileText className="size-3 shrink-0" />
              <span className="line-clamp-1">{f.source}</span>
              <span className="ml-auto shrink-0">{f.chunks} chunks</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-xs text-muted-foreground">
          Attach state laws / notifications relevant to this case. Used for its remarks only.
        </p>
      )}
    </div>
  );
}
