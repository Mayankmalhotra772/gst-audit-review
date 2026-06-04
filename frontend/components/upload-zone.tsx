"use client";
import * as React from "react";
import { motion } from "framer-motion";
import { FileUp, Loader2, UploadCloud } from "lucide-react";
import { cn } from "@/lib/utils";

export function UploadZone({
  onFile,
  busy,
}: {
  onFile: (file: File) => void;
  busy?: boolean;
}) {
  const [drag, setDrag] = React.useState(false);
  const inputRef = React.useRef<HTMLInputElement>(null);

  function handleFiles(files: FileList | null) {
    const file = files?.[0];
    if (file) onFile(file);
  }

  return (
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
      </span>
    </motion.div>
  );
}
