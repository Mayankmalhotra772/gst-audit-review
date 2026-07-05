"use client";
import * as React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeHighlight from "rehype-highlight";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import { Check, Copy } from "lucide-react";

function CodeBlock({ children, className, ...props }: React.HTMLAttributes<HTMLElement>) {
  const [copied, setCopied] = React.useState(false);
  const ref = React.useRef<HTMLElement>(null);
  const copy = () => {
    navigator.clipboard.writeText(ref.current?.textContent ?? "");
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  const lang = /language-(\w+)/.exec(className || "")?.[1];
  return (
    <div className="group/code relative my-3 overflow-hidden rounded-lg border border-border bg-zinc-950 dark:bg-zinc-900/80">
      <div className="flex items-center justify-between border-b border-white/5 px-3 py-1.5">
        <span className="text-[11px] uppercase tracking-wider text-zinc-400">{lang || "code"}</span>
        <button onClick={copy} className="flex items-center gap-1 text-[11px] text-zinc-400 hover:text-zinc-100">
          {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />} {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="overflow-x-auto p-3 text-[13px] leading-relaxed">
        <code ref={ref} className={className} {...props}>{children}</code>
      </pre>
    </div>
  );
}

/** ChatGPT-style markdown: GFM tables/lists, highlighted code, tight prose. */
export function Markdown({ content }: { content: string }) {
  return (
    <div className="chat-md text-[15px] leading-7">
      <ReactMarkdown
        remarkPlugins={[remarkGfm, [remarkMath, { singleDollarTextMath: false }]]}
        rehypePlugins={[rehypeHighlight, rehypeKatex]}
        components={{
          h1: (p) => <h1 className="mb-2 mt-4 text-xl font-semibold" {...p} />,
          h2: (p) => <h2 className="mb-2 mt-4 text-lg font-semibold" {...p} />,
          h3: (p) => <h3 className="mb-1.5 mt-3 text-base font-semibold" {...p} />,
          p: (p) => <p className="my-2" {...p} />,
          ul: (p) => <ul className="my-2 list-disc space-y-1 pl-6" {...p} />,
          ol: (p) => <ol className="my-2 list-decimal space-y-1 pl-6" {...p} />,
          a: (p) => <a className="text-primary underline underline-offset-2" target="_blank" rel="noreferrer" {...p} />,
          blockquote: (p) => (
            <blockquote className="my-2 border-l-2 border-primary/50 pl-3 italic text-muted-foreground" {...p} />
          ),
          table: (p) => (
            <div className="my-3 overflow-x-auto rounded-lg border border-border">
              <table className="w-full border-collapse text-sm" {...p} />
            </div>
          ),
          th: (p) => <th className="border-b border-border bg-muted/60 px-3 py-2 text-left font-semibold" {...p} />,
          td: (p) => <td className="border-b border-border/50 px-3 py-2 align-top" {...p} />,
          pre: ({ children }) => <>{children}</>,
          code: ({ className, children, ...props }) => {
            const inline = !/language-/.test(className || "") && typeof children === "string" && !String(children).includes("\n");
            return inline ? (
              <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-[13px]" {...props}>{children}</code>
            ) : (
              <CodeBlock className={className} {...props}>{children}</CodeBlock>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
