"use client";
import { useState } from "react";
import Link from "next/link";
import { ArrowLeft, BookOpen, BrainCircuit, Search, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { v3Search, V3Hit } from "@/lib/v3-api";
import V3ReferenceCards from "@/components/v3-reference-cards";
import { ThemeToggle } from "@/components/theme-toggle";

export default function SearchV3Page() {
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<V3Hit[]>([]);
  const [loading, setLoading] = useState(false);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = query.trim();
    if (!q) return;

    setLoading(true);
    try {
      const results = await v3Search(q);
      setHits(results);
      if (results.length === 0) {
        toast.info("No matching GST references found.");
      }
    } catch (err: any) {
      toast.error(err.message || "Failed to search the V3 retrieval engine.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="relative min-h-screen px-6 py-12 bg-background">
      <div className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(60%_50%_at_50%_0%,hsl(var(--primary)/0.06),transparent)]" />
      
      {/* Header Utilities */}
      <div className="absolute right-5 top-5 flex items-center gap-3">
        <ThemeToggle />
      </div>

      <div className="mx-auto max-w-4xl">
        {/* Navigation Back */}
        <Link href="/" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground mb-8 transition-colors">
          <ArrowLeft className="h-4 w-4" /> Back to Workspace
        </Link>

        {/* Title */}
        <div className="mb-8">
          <div className="inline-flex items-center gap-2 rounded-full border border-violet-500/20 bg-violet-500/10 px-3.5 py-1 text-xs font-semibold text-violet-400 mb-3 animate-pulse">
            <Sparkles className="h-3.5 w-3.5" /> GST V3 Retrieval Engine active
          </div>
          <h1 className="text-3xl font-bold tracking-tight">
            V3 Search <span className="bg-gradient-to-r from-indigo-400 to-violet-400 bg-clip-text text-transparent">Playground</span>
          </h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Test the V3 retrieval pipeline (hierarchical segments, child provision vocabulary enrichment, and Cross-Encoder reranking) side-by-side.
          </p>
        </div>

        {/* Search Input Box */}
        <form onSubmit={handleSearch} className="mb-10">
          <div className="flex gap-2 rounded-2xl border border-border bg-muted/30 p-2 focus-within:border-indigo-500/50 shadow-sm transition-all">
            <div className="flex items-center pl-3 pr-2 text-muted-foreground">
              <Search className="h-5 w-5" />
            </div>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Query statutes or precedents (e.g. 'personal hearing adverse decision', 'Section 17(5)')..."
              className="w-full bg-transparent py-2 text-[15px] outline-none placeholder:text-muted-foreground/60"
            />
            <button
              type="submit"
              disabled={loading || !query.trim()}
              className="flex items-center gap-1.5 rounded-xl bg-indigo-500 px-5 py-2 text-sm font-semibold text-white transition-all hover:bg-indigo-400 disabled:opacity-40"
            >
              {loading ? (
                <>
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
                  Searching...
                </>
              ) : (
                "Search"
              )}
            </button>
          </div>
        </form>

        {/* Results Container */}
        <div className="space-y-6">
          {loading ? (
            <div className="flex flex-col items-center justify-center py-20 space-y-3">
              <BrainCircuit className="h-10 w-10 text-violet-400 animate-bounce" />
              <p className="text-sm text-muted-foreground">Synthesizing semantic mappings and reranking results...</p>
            </div>
          ) : hits.length > 0 ? (
            <div className="rounded-2xl border border-border bg-muted/10 p-6 shadow-sm">
              <V3ReferenceCards hits={hits} />
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center py-20 border border-dashed border-border rounded-2xl bg-muted/5">
              <BookOpen className="h-10 w-10 text-muted-foreground/40 mb-3" />
              <h3 className="font-semibold text-muted-foreground">Ready for Query</h3>
              <p className="text-xs text-muted-foreground/80 mt-1 max-w-xs text-center">
                Enter a search term above to test the V3 retrieval accuracy and explore provisions, guidance files, and case law precedents.
              </p>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
