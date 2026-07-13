"use client";
import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Brain,
  CheckCheck,
  Download,
  FileSearch,
  Loader2,
  Lock,
  Send,
  ShieldCheck,
  Sparkles,
  User,
} from "lucide-react";
import { toast } from "sonner";
import { DocSidebar } from "@/components/doc-sidebar";
import { EmptyState } from "@/components/empty-state";
import { ProgressTracker } from "@/components/progress-tracker";
import { ReviewTable } from "@/components/review-table";
import { CaseContext } from "@/components/case-context";
import { TableSkeleton } from "@/components/table-skeleton";
import { ThemeToggle } from "@/components/theme-toggle";
import { UploadZone } from "@/components/upload-zone";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { Counts, DocumentDetail, DocumentMeta, Paragraph, RagStatus } from "@/lib/types";

export default function Page() {
  const [authorized, setAuthorized] = React.useState(false);
  const [username, setUsername] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [authError, setAuthError] = React.useState("");

  const [documents, setDocuments] = React.useState<DocumentMeta[]>([]);
  const [rag, setRag] = React.useState<RagStatus | null>(null);
  const [groqReady, setGroqReady] = React.useState<boolean | null>(null);
  const [groqModel, setGroqModel] = React.useState<string>("");

  const [detail, setDetail] = React.useState<DocumentDetail | null>(null);
  const [paras, setParas] = React.useState<Paragraph[]>([]);
  const [activeId, setActiveId] = React.useState<number | null>(null);

  const [uploading, setUploading] = React.useState(false);
  const [loadingDoc, setLoadingDoc] = React.useState(false);
  const [generating, setGenerating] = React.useState(false);
  const [genProgress, setGenProgress] = React.useState(0);
  const [submitting, setSubmitting] = React.useState(false);
  const [accepting, setAccepting] = React.useState(false);
  const [ingesting, setIngesting] = React.useState(false);

  const counts: Counts = React.useMemo(() => {
    const total = paras.length;
    const accepted = paras.filter((p) => p.status === "accepted").length;
    const reported = paras.filter((p) => p.status === "reported").length;
    // Flagged (reported) rows count as resolved — they don't block submit.
    return { total, accepted, reported, pending: total - accepted - reported };
  }, [paras]);

  const allAccepted = counts.total > 0 && counts.pending === 0;
  const hasRemarks = paras.some((p) => p.remark);

  React.useEffect(() => {
    if (typeof window !== "undefined") {
      const isAuth = localStorage.getItem("gst_authorized") === "true";
      setAuthorized(isAuth);
    }
  }, []);

  React.useEffect(() => {
    if (!authorized) return;
    void refreshMeta();
    api
      .health()
      .then((h) => {
        setGroqReady(Boolean(h.llm_configured));
        setGroqModel(String(h.llm_model ?? ""));
      })
      .catch(() => setGroqReady(false));
  }, [authorized]);

  function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    const correctUsername = process.env.NEXT_PUBLIC_DEMO_USERNAME || "admin";
    const correctPassword = process.env.NEXT_PUBLIC_DEMO_PASSWORD || "DEMO_2026_1";
    if (username === correctUsername && password === correctPassword) {
      localStorage.setItem("gst_authorized", "true");
      setAuthorized(true);
      setAuthError("");
    } else {
      setAuthError("Incorrect username or password");
    }
  }

  async function refreshMeta() {
    try {
      const [docs, ragStatus] = await Promise.all([api.listDocuments(), api.ragStatus()]);
      setDocuments(docs);
      setRag(ragStatus);
    } catch {
      toast.error("Backend unreachable", { description: "Is FastAPI running on :8000?" });
    }
  }

  async function openDocument(id: number) {
    setActiveId(id);
    setLoadingDoc(true);
    setDetail(null);
    try {
      const d = await api.getDocument(id);
      setDetail(d);
      setParas(d.paragraphs);
    } catch (e) {
      toast.error("Failed to open document", { description: String((e as Error).message) });
    } finally {
      setLoadingDoc(false);
    }
  }

  function newReview() {
    setActiveId(null);
    setDetail(null);
    setParas([]);
  }

  async function handleUpload(
    file: File,
    period: { start?: string; end?: string } = {},
    contextFiles: File[] = []
  ) {
    setUploading(true);
    try {
      const d = await api.upload(file, period.start, period.end);
      setActiveId(d.document.id);
      setDetail(d);
      setParas(d.paragraphs);

      // Ingest case-context PDFs BEFORE generation so the first remarks use them.
      if (contextFiles.length) {
        const ct = toast.loading(`Attaching ${contextFiles.length} context PDF(s)…`);
        try {
          for (const f of contextFiles) await api.addContext(d.document.id, f);
          toast.success("Case context attached", { id: ct });
        } catch (e) {
          toast.error("Context attach failed", { id: ct, description: String((e as Error).message) });
        }
      }

      await refreshMeta();
      const periodNote = d.document.tax_period_end
        ? ` · period ${d.document.tax_period_start} → ${d.document.tax_period_end}`
        : "";
      toast.success("PDF processed", {
        description: `${d.paragraphs.length} paragraphs · extraction: ${d.document.extraction_method}${periodNote}`,
      });
      if ((rag?.indexed_chunks ?? 0) === 0) {
        toast.warning("GST knowledge base not indexed", {
          description: "Click ‘Index’ in the sidebar for grounded remarks.",
        });
      } else {
        void generateRemarks(d.document.id, false, d.paragraphs.length);
      }
    } catch (e) {
      toast.error("Upload failed", { description: String((e as Error).message) });
    } finally {
      setUploading(false);
    }
  }

  async function generateRemarks(id?: number, force = false, knownTotal?: number) {
    const docId = id ?? activeId;
    if (!docId) return;

    setParas((prev) => prev.map((p) => ({ ...p, remark: force ? "" : p.remark, gst_reference: force ? "" : p.gst_reference })));
    setGenerating(true);
    setGenProgress(0);
    const t = toast.loading("Generating RAG-grounded remarks…");
    const genTotal = Math.max(knownTotal ?? paras.length, 1);

    // Kick off generation (now returns immediately — runs in background on server).
    try {
      await api.generate(docId, force);
    } catch (e) {
      toast.error("Generation failed", { id: t, description: String((e as Error).message) });
      setGenerating(false);
      setGenProgress(0);
      return;
    }

    // Safety timeout: stop polling after 6 min regardless. Always RESOLVE the
    // loading toast (otherwise the spinner hangs forever) and show latest state —
    // remarks may have finished server-side after we stopped polling.
    const timeout = setTimeout(async () => {
      clearInterval(poll);
      try {
        const final = await api.getDocument(docId);
        setDetail(final);
        setParas(final.paragraphs);
        const done = final.paragraphs.filter((p: Paragraph) => p.remark).length;
        if (done >= genTotal) toast.success("Remarks generated", { id: t });
        else toast.message("Still generating in background", {
          id: t, description: "Showing latest — refresh shortly for the rest.",
        });
      } catch {
        toast.dismiss(t);
      }
      setGenerating(false);
      setGenProgress(0);
    }, 360000);

    // Poll until all remarks are filled.
    const poll = setInterval(async () => {
      try {
        const d = await api.getDocument(docId);
        const done = d.paragraphs.filter((p: Paragraph) => p.remark).length;
        setGenProgress(Math.min(Math.round((done / genTotal) * 100), 99));
        setParas((prev) =>
          prev.map((p) => {
            const next = d.paragraphs.find((np: Paragraph) => np.id === p.id);
            if (!next) return p;
            if (p.remark && !next.remark) return p;
            return next;
          })
        );
        if (done >= genTotal) {
          clearInterval(poll);
          clearTimeout(timeout);
          // One final fetch to guarantee latest state is shown.
          const final = await api.getDocument(docId);
          setDetail(final);
          setParas(final.paragraphs);
          setGenProgress(100);
          setTimeout(() => {
            setGenerating(false);
            setGenProgress(0);
          }, 500);
          toast.success("Remarks generated", { id: t });
        }
      } catch { /* ignore transient poll errors */ }
    }, 1500);
  }

  function onParaChange(next: Paragraph) {
    setParas((prev) => prev.map((p) => (p.id === next.id ? next : p)));
    setDocuments((prev) =>
      prev.map((d) => {
        if (d.id !== next.document_id) return d;
        const updated = paras.map((p) => (p.id === next.id ? next : p));
        const accepted = updated.filter((p) => p.status === "accepted").length;
        const reported = updated.filter((p) => p.status === "reported").length;
        return {
          ...d,
          counts: { total: updated.length, accepted, reported, pending: updated.length - accepted - reported },
        };
      })
    );
  }

  async function acceptAll() {
    // Accept every pending paragraph that already has a remark (skip ones still
    // generating / blank). Each call updates state via onParaChange.
    // Skip blank or error remarks ("[Remark generation failed…]") — don't auto-accept failures.
    const pending = paras.filter((p) => p.status === "pending" && p.remark && !p.remark.startsWith("["));
    if (!pending.length) return;
    setAccepting(true);
    const t = toast.loading(`Accepting ${pending.length} paragraph(s)…`);
    let ok = 0;
    try {
      for (const p of pending) {
        try {
          const updated = await api.accept(p.id);
          onParaChange(updated);
          ok++;
        } catch { /* skip individual failures, keep going */ }
      }
      toast.success(`Accepted ${ok} paragraph(s)`, { id: t });
    } finally {
      setAccepting(false);
    }
  }

  async function ingest() {
    setIngesting(true);
    const t = toast.loading("Indexing GST dataset (hybrid: FTS5 + vectors)…");
    try {
      const r = await api.ragIngest();
      await refreshMeta();
      toast.success("GST knowledge base ready", {
        id: t,
        description: `${r.total} chunks · ${r.processed.length} processed, ${r.skipped.length} unchanged`,
      });
    } catch (e) {
      toast.error("Indexing failed", { id: t, description: String((e as Error).message) });
    } finally {
      setIngesting(false);
    }
  }

  async function submit() {
    if (!activeId) return;
    setSubmitting(true);
    try {
      const r = await api.submit(activeId);
      await refreshMeta();
      if (detail) setDetail({ ...detail, document: r.document });
      toast.success("Review submitted", {
        description: "Final reviewed PDF generated.",
        action: { label: "Download", onClick: () => window.open(api.exportUrl(activeId), "_blank") },
      });
    } catch (e) {
      toast.error("Submit blocked", { description: String((e as Error).message) });
    } finally {
      setSubmitting(false);
    }
  }

  async function removeDoc(id: number) {
    try {
      await api.deleteDocument(id);
      if (activeId === id) newReview();
      await refreshMeta();
      toast("Document deleted");
    } catch (e) {
      toast.error("Delete failed", { description: String((e as Error).message) });
    }
  }

  const reviewed = detail?.document.status === "reviewed";

  if (!authorized) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-950 p-4">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="w-full max-w-md overflow-hidden rounded-2xl border border-zinc-800 bg-zinc-900/60 p-8 shadow-2xl backdrop-blur-md"
        >
          <div className="flex flex-col items-center text-center space-y-6">
            <div className="flex size-12 items-center justify-center rounded-2xl bg-primary text-primary-foreground shadow-lg shadow-primary/20">
              <ShieldCheck className="size-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-white">GST Audit Review</h1>
              <p className="mt-1 text-sm text-zinc-400">AI Remark Studio · RAG-grounded</p>
            </div>

            <form onSubmit={handleLogin} className="w-full space-y-4">
              <div className="relative">
                <User className="absolute left-3 top-3 size-4 text-zinc-500" />
                <input
                  type="text"
                  placeholder="Username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="flex h-10 w-full rounded-lg border border-zinc-800 bg-zinc-950/80 pl-10 pr-3 py-2 text-sm text-white placeholder:text-zinc-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:border-transparent"
                  required
                />
              </div>

              <div className="relative">
                <Lock className="absolute left-3 top-3 size-4 text-zinc-500" />
                <input
                  type="password"
                  placeholder="Password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="flex h-10 w-full rounded-lg border border-zinc-800 bg-zinc-950/80 pl-10 pr-3 py-2 text-sm text-white placeholder:text-zinc-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:border-transparent"
                  required
                />
              </div>

              {authError && (
                <p className="text-xs text-red-500 font-medium">{authError}</p>
              )}

              <Button type="submit" className="w-full font-medium">
                Unlock Studio
              </Button>
            </form>
          </div>
        </motion.div>
      </div>
    );
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      {/* Header */}
      <header className="flex h-16 shrink-0 items-center justify-between border-b bg-card/60 px-5 backdrop-blur">
        <div className="flex items-center gap-3">
          <div className="flex size-9 items-center justify-center rounded-xl bg-primary text-primary-foreground">
            <ShieldCheck className="size-5" />
          </div>
          <div>
            <h1 className="text-sm font-semibold leading-none">GST Audit Review</h1>
            <p className="mt-1 text-xs text-muted-foreground">AI Remark Studio · RAG-grounded</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={groqReady ? "success" : "warning"} className="hidden sm:inline-flex">
            <Brain className="size-3" /> {groqReady ? (groqModel || "LLM").replace(/:free$/, "") : "LLM not configured"}
          </Badge>
          <ThemeToggle />
        </div>
      </header>

      <div className="flex min-h-0 flex-1">
        <DocSidebar
          documents={documents}
          activeId={activeId}
          rag={rag}
          onSelect={openDocument}
          onNew={newReview}
          onDelete={removeDoc}
          onIngest={ingest}
          ingesting={ingesting}
        />

        <main className="min-w-0 flex-1 overflow-y-auto">
          <div className="mx-auto max-w-7xl space-y-5 p-6">
            {/* Upload / empty view */}
            {!activeId && (
              <div className="space-y-6">
                <UploadZone onFile={handleUpload} busy={uploading} />
                {documents.length === 0 ? (
                  <EmptyState
                    icon={FileSearch}
                    title="No reviews yet"
                    description="Upload an audit-response PDF to extract paragraphs and generate GST-grounded remarks. Use the sample PDFs in backend/data/samples to try the flow."
                  />
                ) : (
                  <EmptyState
                    icon={Sparkles}
                    title="Pick up where you left off"
                    description="Select a document from the sidebar, or upload a new audit response above."
                  />
                )}
              </div>
            )}

            {/* Active document */}
            {activeId && (
              <AnimatePresence mode="wait">
                {loadingDoc ? (
                  <motion.div key="sk" exit={{ opacity: 0 }}>
                    <TableSkeleton />
                  </motion.div>
                ) : (
                  detail && (
                    <motion.div
                      key="doc"
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="space-y-5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <h2 className="text-lg font-semibold">{detail.document.original_name}</h2>
                          <p className="text-xs text-muted-foreground">
                            {detail.document.page_count} pages · extraction:{" "}
                            <span className="font-medium">{detail.document.extraction_method}</span>
                            {detail.document.tax_period_end && (
                              <>
                                {" · law as of "}
                                <span className="font-medium text-primary">
                                  {detail.document.tax_period_end}
                                </span>
                              </>
                            )}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <Button
                            variant="outline"
                            onClick={() => generateRemarks(undefined, hasRemarks)}
                            disabled={generating || reviewed}
                          >
                            {generating ? <Loader2 className="animate-spin" /> : <Sparkles />}
                            {hasRemarks ? "Regenerate all" : "Generate remarks"}
                          </Button>
                          {!reviewed && (
                            <Button
                              variant="outline"
                              onClick={acceptAll}
                              disabled={accepting || generating || counts.pending === 0 || !paras.some((p) => p.status === "pending" && p.remark)}
                            >
                              {accepting ? <Loader2 className="animate-spin" /> : <CheckCheck />}
                              Accept all
                            </Button>
                          )}
                          {reviewed && (
                            <Button variant="outline" onClick={() => window.open(api.exportUrl(activeId), "_blank")}>
                              <Download /> Download PDF
                            </Button>
                          )}
                          <Button onClick={submit} disabled={!allAccepted || submitting || reviewed}>
                            {submitting ? <Loader2 className="animate-spin" /> : <Send />}
                            {reviewed ? "Submitted" : "Submit review"}
                          </Button>
                        </div>
                      </div>

                      <ProgressTracker counts={counts} />

                      <CaseContext documentId={detail.document.id} />

                      {generating && (
                        <div className="space-y-1.5">
                          <div className="flex items-center justify-between text-xs text-muted-foreground">
                            <span className="flex items-center gap-1.5">
                              <Loader2 className="size-3 animate-spin" />
                              Generating remarks…
                            </span>
                            <span>{genProgress}%</span>
                          </div>
                          <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                            <div
                              className="h-full rounded-full bg-primary transition-all duration-500"
                              style={{ width: `${genProgress}%` }}
                            />
                          </div>
                        </div>
                      )}

                      {!allAccepted && counts.total > 0 && (
                        <p className="text-xs text-muted-foreground">
                          Submit unlocks when every paragraph is accepted or flagged ({counts.pending} of{" "}
                          {counts.total} still pending).
                        </p>
                      )}

                      {generating && !hasRemarks ? (
                        <TableSkeleton />
                      ) : (
                        <ReviewTable paragraphs={paras} onChange={onParaChange} generating={generating} asOf={detail.document.tax_period_end} />
                      )}
                    </motion.div>
                  )
                )}
              </AnimatePresence>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
