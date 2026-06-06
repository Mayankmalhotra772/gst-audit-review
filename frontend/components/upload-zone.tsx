"use client";
import * as React from "react";
import { motion } from "framer-motion";
import { CalendarRange, FileUp, Loader2, Paperclip, UploadCloud, X } from "lucide-react";
import { cn } from "@/lib/utils";

export type TaxPeriod = { start?: string; end?: string };

// Indian financial year runs 1 Apr → 31 Mar. "2020-21" → {2020-04-01, 2021-03-31}.
function financialYears(count = 9): { label: string; start: string; end: string }[] {
  const now = new Date();
  // FY in progress started in April of (year) if month >= April (idx 3), else prev year.
  const startYear = now.getMonth() >= 3 ? now.getFullYear() : now.getFullYear() - 1;
  const out: { label: string; start: string; end: string }[] = [];
  for (let y = startYear; y > startYear - count; y--) {
    out.push({
      label: `FY ${y}-${String((y + 1) % 100).padStart(2, "0")}`,
      start: `${y}-04-01`,
      end: `${y + 1}-03-31`,
    });
  }
  return out;
}

export function UploadZone({
  onFile,
  busy,
}: {
  onFile: (file: File, period: TaxPeriod, context: File[]) => void;
  busy?: boolean;
}) {
  const [drag, setDrag] = React.useState(false);
  const [fy, setFy] = React.useState(""); // "" = not specified (latest law)
  const [ctxFiles, setCtxFiles] = React.useState<File[]>([]);
  const inputRef = React.useRef<HTMLInputElement>(null);
  const ctxRef = React.useRef<HTMLInputElement>(null);
  const years = React.useMemo(() => financialYears(), []);

  function periodFor(value: string): TaxPeriod {
    const y = years.find((o) => o.label === value);
    return y ? { start: y.start, end: y.end } : {};
  }

  function handleFiles(files: FileList | null) {
    const file = files?.[0];
    if (file) onFile(file, periodFor(fy), ctxFiles);
  }

  function addCtx(files: FileList | null) {
    if (!files) return;
    const pdfs = Array.from(files).filter((f) => f.type === "application/pdf");
    setCtxFiles((prev) => [...prev, ...pdfs]);
  }

  return (
    <div className="flex flex-col gap-3">
      {/* Tax period selector — scopes remarks to the law in force then. */}
      <label className="flex items-center gap-2 text-sm">
        <CalendarRange className="size-4 text-muted-foreground" />
        <span className="text-muted-foreground">Audit tax period:</span>
        <select
          value={fy}
          disabled={busy}
          onChange={(e) => setFy(e.target.value)}
          className="rounded-md border border-border bg-background px-2 py-1 text-sm outline-none focus:border-primary"
        >
          <option value="">Not specified (latest law)</option>
          {years.map((o) => (
            <option key={o.label} value={o.label}>
              {o.label}
            </option>
          ))}
        </select>
      </label>

      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          if (!busy) handleFiles(e.dataTransfer.files);
        }}
        onClick={() => !busy && inputRef.current?.click()}
        className={cn(
          "group relative flex cursor-pointer flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed px-6 py-12 text-center transition-all",
          drag ? "border-primary bg-accent" : "border-border hover:border-primary/60 hover:bg-accent/40",
          busy && "pointer-events-none opacity-70"
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <div className="flex size-14 items-center justify-center rounded-2xl bg-primary/10 text-primary transition-transform group-hover:scale-105">
          {busy ? <Loader2 className="size-7 animate-spin" /> : <UploadCloud className="size-7" />}
        </div>
        <div>
          <p className="font-semibold">
            {busy ? "Extracting & segmenting…" : "Upload audit-response PDF"}
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
            Drag & drop or click to browse. Scanned PDFs are OCR’d automatically.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-muted px-3 py-1 text-xs text-muted-foreground">
          <FileUp className="size-3" /> PDF only
          {fy && <span className="ml-1 text-primary">· {fy}</span>}
          {ctxFiles.length > 0 && <span className="ml-1 text-primary">· {ctxFiles.length} context</span>}
        </span>
      </motion.div>

      {/* Optional case context — attached BEFORE the first generation so remarks
          use it from the start (state laws / notifications for this case only). */}
      <div className="flex flex-col gap-2 rounded-xl border border-border/70 bg-background/40 px-4 py-3">
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-2 text-sm text-muted-foreground">
            <Paperclip className="size-4" /> Case context <span className="text-xs">(optional · this case only)</span>
          </span>
          <button
            type="button"
            disabled={busy}
            onClick={() => ctxRef.current?.click()}
            className="rounded-md border border-border px-2.5 py-1 text-xs text-foreground transition-colors hover:bg-accent disabled:opacity-50"
          >
            Attach PDFs
          </button>
          <input
            ref={ctxRef}
            type="file"
            accept="application/pdf"
            multiple
            className="hidden"
            onChange={(e) => addCtx(e.target.files)}
          />
        </div>
        {ctxFiles.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {ctxFiles.map((f, i) => (
              <span key={i} className="inline-flex items-center gap-1 rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground">
                {f.name}
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => setCtxFiles((prev) => prev.filter((_, j) => j !== i))}
                  className="text-muted-foreground hover:text-destructive"
                  aria-label={`Remove ${f.name}`}
                >
                  <X className="size-3" />
                </button>
              </span>
            ))}
          </div>
        )}
        <p className="text-xs text-muted-foreground/70">
          Attach state laws / notifications relevant to this case. Ingested + embedded before remarks generate.
        </p>
      </div>
    </div>
  );
}
