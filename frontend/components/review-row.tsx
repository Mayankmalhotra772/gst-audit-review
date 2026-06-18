"use client";
import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Check,
  CheckCircle2,
  Flag,
  Loader2,
  Lock,
  Pencil,
  RotateCcw,
  Sparkles,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { GstReferenceCell } from "@/components/gst-reference-cell";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/status-badge";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { Paragraph } from "@/lib/types";
import { toast } from "sonner";

// Strip eval/test annotation tags baked into sample memos, e.g.
// "[paraphrased / vocab_gap -> Rule 36(4)]", "[exact_citation: S.17(5)]",
// "[semantic -> S.17(5)(d)]", "[notification]", "[judgment -> ...]".
// Display-only — the stored text is untouched.
const ANNOTATION_RE =
  /\s*\[[^\]]*(?:exact_citation|paraphrased|semantic|vocab_gap|corpus-gap|notification|judgment|multi_provision|circular|->)[^\]]*\]/gi;
function cleanParagraph(text: string): string {
  return (text || "").replace(ANNOTATION_RE, "").replace(/[ \t]+\n/g, "\n").trim();
}

export function ReviewRow({
  p,
  index,
  onChange,
  dimmed = false,
  asOf,
}: {
  p: Paragraph;
  index: number;
  onChange: (next: Paragraph) => void;
  dimmed?: boolean;
  asOf?: string | null;
}) {
  const [remark, setRemark] = React.useState(p.remark);
  const [ref, setRef] = React.useState(p.gst_reference);
  const [editing, setEditing] = React.useState(false);
  const [saving, setSaving] = React.useState(false);
  const [busy, setBusy] = React.useState(false);
  const [reportOpen, setReportOpen] = React.useState(false);
  const [reportNote, setReportNote] = React.useState(p.report_note || "");
  const dirty = remark !== p.remark || ref !== p.gst_reference;
  const accepted = p.status === "accepted";
  const reported = p.status === "reported";
  const editable = !accepted && !reported;

  // Keep local state in sync when parent refreshes (e.g. bulk generate).
  React.useEffect(() => {
    setRemark(p.remark);
    setRef(p.gst_reference);
  }, [p.remark, p.gst_reference]);

  // Debounced auto-save while editing.
  React.useEffect(() => {
    if (!editing || !dirty) return;
    const t = setTimeout(save, 900);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [remark, ref, editing]);

  async function save() {
    if (!dirty) return;
    setSaving(true);
    try {
      const next = await api.editRemark(p.id, remark, ref);
      onChange(next);
    } catch (e) {
      toast.error("Auto-save failed", { description: String((e as Error).message) });
    } finally {
      setSaving(false);
    }
  }

  async function accept() {
    if (dirty) await save();
    setBusy(true);
    try {
      onChange(await api.accept(p.id));
      setEditing(false);
      toast.success(`Paragraph ${index + 1} accepted`);
    } catch (e) {
      toast.error("Could not accept", { description: String((e as Error).message) });
    } finally {
      setBusy(false);
    }
  }

  async function reopen() {
    setBusy(true);
    try {
      onChange(await api.reopen(p.id));
      setReportNote("");
      toast("Paragraph reopened", { description: `#${index + 1} back to pending` });
    } finally {
      setBusy(false);
    }
  }

  async function submitReport() {
    setBusy(true);
    try {
      onChange(await api.report(p.id, reportNote.trim()));
      setReportOpen(false);
      setEditing(false);
      toast("Paragraph flagged", { description: `#${index + 1} marked for review` });
    } catch (e) {
      toast.error("Could not flag", { description: String((e as Error).message) });
    } finally {
      setBusy(false);
    }
  }

  async function regenerate() {
    setBusy(true);
    try {
      const next = await api.regenerate(p.id);
      onChange(next);
      setRemark(next.remark);
      setRef(next.gst_reference);
      toast.success(`Remark regenerated for #${index + 1}`);
    } catch (e) {
      toast.error("Regeneration failed", { description: String((e as Error).message) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <tr
      className={cn(
        "group border-b align-top transition-colors hover:bg-muted/40",
        accepted && "bg-success/[0.03]",
        reported && "bg-destructive/[0.04]",
        dimmed && "opacity-40 blur-[1px] pointer-events-none"
      )}
    >
      {/* Original paragraph */}
      <td className="w-[34%] p-4">
        <div className="flex gap-2">
          <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-md bg-muted text-[11px] font-medium text-muted-foreground tabular-nums">
            {index + 1}
          </span>
          <p className="text-sm leading-relaxed text-foreground/90">{cleanParagraph(p.original_text)}</p>
        </div>
      </td>

      {/* AI remark (editable) */}
      <td className="w-[34%] p-4">
        {reported && (
          <div className="mb-2 flex items-start gap-2 rounded-md border border-destructive/30 bg-destructive/5 px-2.5 py-2 text-xs text-destructive">
            <Flag className="mt-0.5 size-3 shrink-0" />
            <span>{p.report_note ? p.report_note : "Flagged for review (no reason given)"}</span>
          </div>
        )}
        <AnimatePresence mode="wait" initial={false}>
          {editing && editable ? (
            <motion.div
              key="edit"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
            >
              <Textarea
                value={remark}
                onChange={(e) => setRemark(e.target.value)}
                placeholder="AI-generated remark…"
                className="min-h-[110px] text-sm"
              />
              <div className="mt-2 flex items-center gap-2 text-xs text-muted-foreground">
                {saving ? (
                  <>
                    <Loader2 className="size-3 animate-spin" /> Saving…
                  </>
                ) : dirty ? (
                  "Unsaved — auto-saves shortly"
                ) : (
                  <>
                    <Check className="size-3 text-success" /> Saved
                  </>
                )}
              </div>
            </motion.div>
          ) : (
            <motion.div key="view" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              {remark ? (
                <p className="whitespace-pre-wrap text-sm leading-relaxed">{remark}</p>
              ) : dimmed ? (
                <span className="flex items-center gap-1.5 text-sm text-muted-foreground">
                  <Loader2 className="size-3 animate-spin" /> Generating…
                </span>
              ) : (
                <span className="text-sm italic text-muted-foreground">No remark yet</span>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </td>

      {/* GST reference */}
      <td className="w-[14%] p-4">
        {editing && editable ? (
          <Input value={ref} onChange={(e) => setRef(e.target.value)} placeholder="Section / Rule" className="text-xs" />
        ) : (
          <GstReferenceCell reference={ref} context={p.original_text} asOf={asOf} />
        )}
      </td>

      {/* Status */}
      <td className="w-[8%] p-4">
        <StatusBadge status={p.status} />
      </td>

      {/* Actions */}
      <td className="w-[10%] p-4">
        <div className="flex flex-col items-stretch gap-1.5">
          {accepted || reported ? (
            <Button variant="outline" size="sm" onClick={reopen} disabled={busy}>
              <RotateCcw /> Reopen
            </Button>
          ) : (
            <>
              <Button variant="success" size="sm" onClick={accept} disabled={busy || !remark}>
                {busy ? <Loader2 className="animate-spin" /> : <CheckCircle2 />} Accept
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setEditing((v) => !v)}
                disabled={busy}
              >
                {editing ? <Lock /> : <Pencil />} {editing ? "Done" : "Edit"}
              </Button>
              <Button variant="ghost" size="sm" onClick={regenerate} disabled={busy}>
                <Sparkles /> Regenerate
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setReportOpen(true)}
                disabled={busy}
                className="text-destructive hover:text-destructive"
              >
                <Flag /> Report
              </Button>
            </>
          )}
        </div>

        {/* Report modal — optional reason */}
        <AnimatePresence>
          {reportOpen && (
            <motion.div
              className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => !busy && setReportOpen(false)}
            >
              <motion.div
                role="dialog"
                aria-modal="true"
                initial={{ opacity: 0, scale: 0.96, y: 8 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.96, y: 8 }}
                transition={{ type: "spring", stiffness: 260, damping: 24 }}
                onClick={(e) => e.stopPropagation()}
                className="w-full max-w-md overflow-hidden rounded-2xl border bg-card text-left shadow-2xl"
              >
                <div className="flex items-center justify-between border-b px-5 py-4">
                  <div className="flex items-center gap-2">
                    <div className="flex size-9 items-center justify-center rounded-lg bg-destructive/10 text-destructive">
                      <Flag className="size-4" />
                    </div>
                    <div>
                      <h3 className="font-semibold leading-none">Flag paragraph #{index + 1}</h3>
                      <p className="mt-1 text-xs text-muted-foreground">
                        Saves this paragraph &amp; remark as flagged. Reason optional.
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => setReportOpen(false)}
                    className="rounded-md p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground"
                    aria-label="Close"
                  >
                    <X className="size-4" />
                  </button>
                </div>
                <div className="space-y-3 px-5 py-4">
                  <Textarea
                    autoFocus
                    value={reportNote}
                    onChange={(e) => setReportNote(e.target.value)}
                    placeholder="What's the problem? (optional) — e.g. wrong section cited, paragraph not relevant, needs manual review…"
                    className="min-h-[100px] text-sm"
                  />
                  <div className="flex justify-end gap-2">
                    <Button variant="ghost" size="sm" onClick={() => setReportOpen(false)} disabled={busy}>
                      Cancel
                    </Button>
                    <Button variant="destructive" size="sm" onClick={submitReport} disabled={busy}>
                      {busy ? <Loader2 className="animate-spin" /> : <Flag />} Flag it
                    </Button>
                  </div>
                </div>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
      </td>
    </tr>
  );
}
