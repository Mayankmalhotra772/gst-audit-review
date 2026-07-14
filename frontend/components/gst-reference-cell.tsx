"use client";
import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { BookOpen, Loader2, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { v3Provision, v3Search } from "@/lib/v3-api";

type Passage = { text: string; reference: string; source: string; page?: number };

// 'Section 73' / 'Rule 36(4)' / 'Section 7, IGST Act' → V3 hierarchy node id.
function v3NodeFor(ref: string): string | null {
  const m = ref.match(/^(Section|Rule)\s+(\d+[A-Z]*)/i);
  if (!m) return null;
  const num = m[2].toLowerCase();
  const r = ref.toLowerCase();
  const act = r.includes("igst") ? "igst" : r.includes("utgst") ? "utgst_act" : "cgst";
  if (act === "utgst_act") return `utgst_act/s-${num}`;
  const isRule = m[1].toLowerCase() === "rule";
  return `${act}_${isRule ? "rules" : "act"}/${isRule ? "r" : "s"}-${num}`;
}

export function RefChip({
  reference,
  context,
  asOf,
}: {
  reference: string;
  context: string;
  asOf?: string | null;
}) {
  const [open, setOpen] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  const [passages, setPassages] = React.useState<Passage[]>([]);
  const [mode, setMode] = React.useState<string>("");
  const [error, setError] = React.useState<string | null>(null);

  const invalid = !reference || reference.toLowerCase() === "none" || reference.toLowerCase() === "manual review" || reference.toLowerCase() === "n/a";
  if (invalid) return <span className="text-xs text-muted-foreground">—</span>;

  // "(unverified)" chips: the remark prose cites this provision but it was not
  // in the retrieved context. Shown amber; the tag is stripped for the lookup.
  const isUnverified = /\(unverified\)\s*$/i.test(reference);
  const lookupRef = reference.replace(/\s*\(unverified\)\s*$/i, "").trim();

  async function openPopover() {
    setOpen(true);
    setLoading(true);
    setError(null);
    setPassages([]);
    try {
      // V3 ONLY (2026-07-12: V2 decommissioned from the reference path).
      // Statute refs → exact hierarchy node; anything else (judgments,
      // notifications, circulars) → V3 search, best hit's expanded text.
      // act-labelled chips can be WRONG (LLM mislabels 'Section 37, IGST
      // Act'); if the named act lacks the node, retry CGST before searching.
      const node = v3NodeFor(lookupRef);
      const candidates: string[] = [];
      if (node) {
        candidates.push(node);
        if (!node.startsWith("cgst")) {         // e.g. igst_act/s-37 (no such
          const m2 = node.match(/\/(s|r)-(.+)$/); // node) → try CGST twin
          if (m2) candidates.push(
            `${m2[1] === "r" ? "cgst_rules" : "cgst_act"}/${m2[1]}-${m2[2]}`);
        }
      }
      for (const nd of candidates) {
        try {
          const j = await v3Provision(nd, asOf ?? undefined);
          setPassages([{
            text: (j.version_note ? j.version_note + "\n\n" : "") + j.text,
            reference: j.label + (j.heading ? " — " + j.heading : ""),
            source: "Bare Law",
            page: j.page_start || undefined,
          }]);
          setMode("exact");
          return;
        } catch { /* node absent → search below */ }
      }
      // CASE-NAME chips (2026-07-13): a judgment reference must resolve to the
      // JUDGMENT itself, not a context-polluted search. Appending the answer
      // context (here all about Section 17) dragged the search onto the statute,
      // so the card showed bare law under a case title with a 'closest related'
      // warning — even though the judgment IS in the corpus. Search the case
      // name ALONE and prefer a judgment hit sharing a distinctive party token.
      const isCaseName = /\sv\.?\s|taxmann\.com|\((?:high court|supreme court|authority for advance|appellate|itat|tribunal)/i.test(lookupRef);
      const caseKeys = isCaseName
        ? (lookupRef.toLowerCase().split(/\s*\(|…|,/)[0]   // cut forum/citation tail (paren, ellipsis, comma)
            .match(/[a-z]{4,}/g) || [])
            .filter((w) => !["union", "india", "state", "commissioner", "others",
              "limited", "private", "court", "high", "supreme", "tribunal",
              "appellate", "authority", "advance", "ruling"].includes(w))
        : [];
      const searchQuery = isCaseName ? lookupRef : `${lookupRef} ${context || ""}`.trim();
      const hits = await v3Search(searchQuery, isCaseName ? 6 : 3, asOf ?? undefined);
      const isExact = (lbl: string) => lbl.toLowerCase().includes(lookupRef.toLowerCase().slice(0, 24));
      const caseHit = (h: { label: string; kind?: string }) =>
        caseKeys.length > 0 && caseKeys.some((k) => h.label.toLowerCase().includes(k));
      const best = isCaseName
        ? (hits.find((h) => h.kind === "judgment" && caseHit(h))
            ?? hits.find((h) => caseHit(h))
            ?? hits.find((h) => isExact(h.label))
            ?? hits[0])
        : (hits.find((h) => isExact(h.label)) ?? hits[0]);
      if (!best) { setPassages([]); setMode("none"); return; }

      const exactMatch = isCaseName ? caseHit(best) : isExact(best.label);
      const isStatuteOrArticle = /^(section|rule|article|sched)/i.test(lookupRef);
      if (isStatuteOrArticle && !exactMatch) {
        setPassages([]);
        setMode("none");
        return;
      }

      setPassages([{
        text: (best.version_note ? best.version_note + "\n\n" : "") + best.text,
        reference: best.label,
        source: best.source || best.kind,
        page: best.page_start || undefined,
      }]);
      setMode(exactMatch ? "exact" : "related");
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
        <Badge
          variant="default"
          className={
            "cursor-pointer font-mono text-[11px]" +
            (isUnverified
              ? " border-amber-500/50 bg-amber-500/15 text-amber-700 dark:text-amber-400"
              : "")
          }
          title={isUnverified ? "Cited in the remark but not found in retrieved context — verify manually" : undefined}
        >
          <BookOpen className="size-3" />
          {lookupRef}
          {isUnverified && <span className="ml-1 opacity-80">⚠</span>}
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
                      {mode === "exact"
                        ? "Exact match from the GST knowledge base"
                        : "⚠ No exact match in corpus — closest related passages (verify against the bare act)"}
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
                  <div className="py-6 text-sm text-muted-foreground space-y-2">
                    <p>No stored passage found for <strong>{reference}</strong>.</p>
                    <p className="text-xs opacity-80 leading-relaxed">
                      This provision is not present in the active bare-law corpus. 
                      (The active database contains the CGST, IGST, UTGST Acts, GST Rules, and related Circulars/Judgments).
                    </p>
                  </div>
                )}
                {(() => {
                  // Deduplicate passages by source filename and reference title
                  const uniquePassages = passages.filter(
                    (p, idx, self) =>
                      idx === self.findIndex((t) => t.source === p.source && t.reference === p.reference)
                  );

                  return uniquePassages.map((p, i) => {
                    let displayText = p.text;

                    // Strip footnote tail blocks: "1 Substituted vide Notification...",
                    // "2. Inserted vide...", "Prior to its substitution, it was read as: ..."
                    // (the quoted pre-amendment text carries its own (1)..(5) sub-rules
                    // that would otherwise hijack the sub-provision anchor below).
                    const footnoteRes = [
                      /\n\s*\d+\.?\s+(?:Substituted|Inserted|Omitted|Amended)\s+(?:vide|by)/i,
                      /\bPrior to (?:its|their) (?:substitution|omission|amendment)\b/i,
                    ];
                    // V3 text is footnote-clean at ingestion — the V2-era
                    // cutter mangled it (cut Rule 60 at an inline
                    // 'Substituted vide…' note, hiding sub-rules (4)-(8)).
                    const isV3 = p.source === "Bare Law";
                    const cuts = isV3 ? [] : footnoteRes.map((re) => displayText.search(re)).filter((i) => i > 0);
                    const footnoteIdx = cuts.length ? Math.min(...cuts) : -1;
                    const mainBodyText = footnoteIdx > 0 ? displayText.slice(0, footnoteIdx) : displayText;

                    let sliced = false;
                    const subMatch = lookupRef.match(/\((\d+)\)/);
                    if (subMatch) {
                      const subNum = subMatch[1];
                      // FIRST anchor only (a chunk can carry a neighbouring
                      // provision's identically-numbered sub-rules further
                      // down), and slice is BOUNDED to the next sub-provision
                      // anchor — never to end-of-chunk.
                      // Bare-act text prefixes amended sub-rules with footnote
                      // markers ("1[(4) Input tax…") — allow them, and accept
                      // any letter/quote after the anchor (2026-07-05 fix:
                      // Rule 36(4) popup opened at the top of Rule 36).
                      const lineAnchorRegex = new RegExp(
                        `(?:^|\\n)\\s*(?:\\d+\\s*\\[)?\\s*\\(${subNum}\\)\\s*(?:\\d+\\s*\\[)?\\s*["'A-Za-z]`);
                      const matchIdx = mainBodyText.search(lineAnchorRegex);
                      if (matchIdx >= 0) {
                        const rest = mainBodyText.slice(matchIdx);
                        const next = rest.slice(6).search(/(?:^|\n)\s*(?:\d+\s*\[)?\s*\(\d+[a-z]?\)\s*(?:\d+\s*\[)?\s*["'A-Za-z]/);
                        displayText = (next >= 0 ? rest.slice(0, next + 6) : rest).trim();
                        sliced = true;
                      } else {
                        displayText = mainBodyText.trim();
                      }
                    } else {
                      displayText = mainBodyText.trim();
                    }

                    // Format judgment text: strip UTF-8 blocks (■■■), clean HTML filenames, collapse writ petition lists
                    const isJudgment = /taxmann\.com|v\./i.test(p.reference || p.source || lookupRef);
                    if (isJudgment) {
                      displayText = displayText
                        .replace(/■+/g, "")
                        .replace(/\b\d{10,}\.html\b/gi, "")
                        .replace(/(W\.P\.\s*Nos?\.[^FEBRUARY\n]{60,})/gi, (m) => {
                          const firstNum = m.match(/\d+/)?.[0] || "";
                          return `W.P. Nos. ${firstNum} et al.`;
                        })
                        .replace(/(W\.M\.P\.\s*Nos?\.[^FEBRUARY\n]{60,})/gi, "")
                        .replace(/\n{3,}/g, "\n\n")
                        .trim();
                    }

                    const showSource = p.source && !/\.html$/i.test(p.source) && !/^\d+$/.test(p.source);


                    return (
                      <div key={i} className="rounded-lg border bg-background p-4 shadow-sm">
                        <div className="mb-2 flex items-center gap-2">
                          <Badge variant="muted" className="font-mono text-[10px]">
                            {p.reference}
                          </Badge>
                          {showSource && (
                            <span className="truncate text-[11px] text-muted-foreground">{p.source}</span>
                          )}
                          {p.page ? (
                            <span className="shrink-0 rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                              p. {p.page}
                            </span>
                          ) : null}
                        </div>
                        <div className="max-h-[60vh] overflow-y-auto pr-2">
                          <p className="whitespace-pre-wrap text-sm leading-relaxed text-foreground/90">
                            {displayText}
                          </p>
                          {sliced && (
                            <details className="mt-3">
                              <summary className="cursor-pointer text-[11px] font-medium text-primary hover:underline">
                                Show full provision
                              </summary>
                              <p className="mt-2 whitespace-pre-wrap border-t pt-2 text-sm leading-relaxed text-foreground/80">
                                {mainBodyText.trim()}
                              </p>
                            </details>
                          )}
                        </div>

                      </div>
                    );
                  });
                })()}



              </div>

              <div className="border-t px-5 py-3 text-[11px] text-muted-foreground">
                Retrieved via the V3 GST knowledge base (hierarchical bare-law corpus). Verify against the official bare act.
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}

// A remark can rely on several provisions — render each as its own clickable chip.
// The backend emits them comma-separated (e.g. "Section 17(2), Rule 42, Rule 43").
export function GstReferenceCell({
  reference,
  context,
  asOf,
}: {
  reference: string;
  context: string;
  asOf?: string | null;
}) {
  const parts = (reference || "")
    .split(/,|\band\b/i)
    .map((s) => s.trim())
    .filter((s) => s && !["none", "manual review", "n/a"].includes(s.toLowerCase()));

  if (parts.length === 0) return <span className="text-xs text-muted-foreground">—</span>;

  return (
    <div className="flex flex-wrap gap-1.5">
      {parts.map((p, i) => (
        <RefChip key={i} reference={p} context={context} asOf={asOf} />
      ))}
    </div>
  );
}
