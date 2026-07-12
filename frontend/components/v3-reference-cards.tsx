"use client";
// V3 typed reference cards — grouped by kind (Statute / Guidance / Case law),
// click → original PDF at the highlighted page; amendment timeline inline.
// No string parsing: everything comes from the typed V3Hit.

import { useState } from "react";
import { V3Hit, v3PdfUrl } from "@/lib/v3-api";

const KIND_META: Record<string, { title: string; badge: string }> = {
  statute: { title: "Statute", badge: "bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-200" },
  guidance: { title: "Guidance", badge: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200" },
  judgment: { title: "Case law", badge: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200" },
};

function Card({ h }: { h: V3Hit }) {
  const [open, setOpen] = useState(false);
  const meta = KIND_META[h.kind] ?? KIND_META.guidance;
  return (
    <div className="rounded-lg border border-neutral-200 dark:border-neutral-800 p-3 space-y-1.5 bg-white dark:bg-neutral-900">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-sm font-medium truncate" title={h.label}>{h.label}</div>
          {h.path && <div className="text-xs text-neutral-500 truncate" title={h.path}>{h.path}</div>}
        </div>
        <span className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold ${meta.badge}`}>
          {h.kind === "judgment" && h.court_level ? h.court_level : meta.title}
        </span>
      </div>

      {h.matched && h.matched !== h.label && (
        <div className="text-xs text-neutral-500">matched: {h.matched}</div>
      )}
      {h.version_note && (
        <div className="text-xs rounded bg-violet-50 dark:bg-violet-900/30 text-violet-800 dark:text-violet-200 px-2 py-1">
          {h.version_note}
        </div>
      )}

      {h.timeline.length > 0 && (
        <details className="text-xs">
          <summary className="cursor-pointer text-neutral-600 dark:text-neutral-300">
            Amendment timeline ({h.timeline.length})
          </summary>
          <ul className="mt-1 space-y-0.5">
            {h.timeline.map((t, i) => (
              <li key={i} className="flex flex-wrap gap-1 items-baseline">
                <span className="font-medium capitalize">{t.amend_type}</span>
                <span>w.e.f. {t.effective_from || "—"} by</span>
                {t.instrument_chunk_id ? (
                  <a className="underline text-blue-600 dark:text-blue-400"
                     href={v3PdfUrl(t.instrument_chunk_id)} target="_blank" rel="noreferrer">
                    {t.instrument_title || t.instrument}
                  </a>
                ) : (
                  <span>{t.instrument}</span>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}

      <div className="flex items-center gap-3 pt-0.5">
        <a href={`${v3PdfUrl(h.chunk_id)}#page=${h.page_start || 1}`}
           target="_blank" rel="noreferrer"
           className="text-xs underline text-blue-600 dark:text-blue-400">
          Open source{h.page_start ? ` (p. ${h.page_start})` : ""}
        </a>
        <button onClick={() => setOpen(!open)}
                className="text-xs text-neutral-500 hover:text-neutral-800 dark:hover:text-neutral-200">
          {open ? "Hide text" : "Show text"}
        </button>
      </div>
      {open && (
        <pre className="text-xs whitespace-pre-wrap max-h-64 overflow-y-auto rounded bg-neutral-50 dark:bg-neutral-800 p-2">
          {h.text.slice(0, 6000)}
        </pre>
      )}
    </div>
  );
}

export default function V3ReferenceCards({ hits }: { hits: V3Hit[] }) {
  if (!hits?.length) return null;
  const order: V3Hit["kind"][] = ["statute", "guidance", "judgment"];
  const groups = order
    .map((k) => ({ kind: k, items: hits.filter((h) => h.kind === k) }))
    .filter((g) => g.items.length > 0);
  return (
    <div className="space-y-3">
      {groups.map((g) => (
        <div key={g.kind}>
          <div className="text-xs font-semibold uppercase tracking-wide text-neutral-500 mb-1.5">
            {KIND_META[g.kind].title}
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {g.items.map((h) => <Card key={h.chunk_id} h={h} />)}
          </div>
        </div>
      ))}
    </div>
  );
}
