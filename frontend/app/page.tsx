"use client";
import Link from "next/link";
import { motion } from "framer-motion";
import { ArrowRight, FileSearch, MessagesSquare, ScanSearch, Sparkles } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";

const cards = [
  {
    href: "/chat",
    icon: MessagesSquare,
    title: "Chatbot",
    tagline: "Ask anything — GST Acts, Rules, Notifications, Circulars, audits & procedures.",
    points: ["Grounded answers with GST references", "Fast & Thinking modes", "Full conversation history"],
    accent: "from-indigo-500/20 to-violet-500/5 border-indigo-500/30 hover:border-indigo-400",
    iconBg: "bg-indigo-500/15 text-indigo-400",
  },
  {
    href: "/remarks",
    icon: FileSearch,
    title: "AI Remarks (LLM)",
    tagline: "Upload GST audit documents and generate grounded reviewer remarks.",
    points: ["RAG-grounded legal observations", "GST references beside every remark", "Accept / edit / regenerate workflow"],
    accent: "from-emerald-500/20 to-teal-500/5 border-emerald-500/30 hover:border-emerald-400",
    iconBg: "bg-emerald-500/15 text-emerald-400",
  },
  {
    href: "/search-v3",
    icon: ScanSearch,
    title: "V3 Search Playground",
    tagline: "Test the V3 retrieval engine directly and inspect highlighted sources and timelines.",
    points: ["Grouped Statute/Guidance/Precedent cards", "Interactive amendment timelines", "Open-at-page highlighted source PDFs"],
    accent: "from-violet-500/20 to-fuchsia-500/5 border-violet-500/30 hover:border-violet-400",
    iconBg: "bg-violet-500/15 text-violet-400",
  },
];

export default function Home() {
  return (
    <main className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden px-6">
      <div className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(60%_50%_at_50%_0%,hsl(var(--primary)/0.08),transparent)]" />
      <div className="absolute right-5 top-5"><ThemeToggle /></div>

      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}
        className="mb-12 text-center">
        <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-border bg-muted/50 px-4 py-1.5 text-xs font-medium text-muted-foreground">
          <Sparkles className="h-3.5 w-3.5 text-primary" /> GST AI Suite — local, grounded, private
        </div>
        <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
          GST <span className="bg-gradient-to-r from-indigo-400 to-violet-400 bg-clip-text text-transparent">AI</span> Workspace
        </h1>
        <p className="mx-auto mt-3 max-w-xl text-muted-foreground">
          One place for conversational GST intelligence and AI-reviewed audit remarks — powered by your on-prem model and knowledge base.
        </p>
      </motion.div>

      <div className="grid w-full max-w-6xl gap-6 sm:grid-cols-3">
        {cards.map((c, i) => (
          <motion.div key={c.href} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, delay: 0.15 + i * 0.1 }}>
            <Link href={c.href}
              className={`group flex h-full flex-col rounded-2xl border bg-gradient-to-b ${c.accent} p-7 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-xl`}>
              <div className={`mb-5 flex h-12 w-12 items-center justify-center rounded-xl ${c.iconBg}`}>
                <c.icon className="h-6 w-6" />
              </div>
              <h2 className="text-xl font-semibold">{c.title}</h2>
              <p className="mt-2 text-sm text-muted-foreground">{c.tagline}</p>
              <ul className="mt-4 space-y-1.5 text-sm text-muted-foreground/90">
                {c.points.map((p) => (
                  <li key={p} className="flex items-center gap-2">
                    <ScanSearch className="h-3.5 w-3.5 shrink-0 opacity-60" /> {p}
                  </li>
                ))}
              </ul>
              <span className="mt-6 inline-flex items-center gap-1.5 text-sm font-medium text-primary transition-transform group-hover:translate-x-1">
                Open <ArrowRight className="h-4 w-4" />
              </span>
            </Link>
          </motion.div>
        ))}
      </div>

      <p className="mt-12 text-xs text-muted-foreground/70">
        Responses are AI-generated. Verify legal positions against the official bare Acts.
      </p>
    </main>
  );
}
