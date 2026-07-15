"use client";

import { useEffect, useRef, useState } from "react";
import { runOcr, OCRResponse, OCRPage } from "@/lib/api";

export default function Home() {
  const [data, setData] = useState<OCRResponse | null>(null);
  const [pageIdx, setPageIdx] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<number | null>(null);
  const [view, setView] = useState<"original" | "overlay" | "reconstructed">("original");
  const fileRef = useRef<HTMLInputElement>(null);
  // Rendered stage width -> px scale for bbox text (works in all views, no container queries).
  const stageRef = useRef<HTMLDivElement>(null);
  const [stageW, setStageW] = useState(0);
  useEffect(() => {
    const el = stageRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setStageW(e.contentRect.width));
    ro.observe(el);
    return () => ro.disconnect();
  }, [data, view, pageIdx]);

  async function onFile(file: File) {
    setLoading(true);
    setError(null);
    setData(null);
    setActive(null);
    try {
      const res = await runOcr(file);
      setData(res);
      setPageIdx(0);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  const page: OCRPage | undefined = data?.pages[pageIdx];
  const mock = page?.lines[0]?.text.startsWith("MOCK MODE");

  function copyText() {
    if (page) navigator.clipboard.writeText(page.full_text);
  }

  return (
    <div className="app">
      <header>
        <div>
          <h1>Nemotron OCR</h1>
          <div className="sub">Layout-aware extraction · scanned PDF & images</div>
        </div>
        <div className="badge">
          <span className={`dot ${mock ? "mock" : ""}`} />
          {data ? (mock ? "Mock mode (no GPU)" : "Nemotron H100") : "Ready"}
        </div>
      </header>

      <div className="toolbar">
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg"
          className="hidden"
          onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])}
        />
        <button className="primary" onClick={() => fileRef.current?.click()} disabled={loading}>
          {loading ? "Extracting…" : "Upload PDF / Image"}
        </button>
        {data && <span className="filename">{data.filename}</span>}
        <div className="spacer" />
        {data && data.pages.length > 1 && (
          <div className="pager">
            <button onClick={() => setPageIdx((i) => Math.max(0, i - 1))} disabled={pageIdx === 0}>
              ‹
            </button>
            Page {pageIdx + 1} / {data.pages.length}
            <button
              onClick={() => setPageIdx((i) => Math.min(data.pages.length - 1, i + 1))}
              disabled={pageIdx === data.pages.length - 1}
            >
              ›
            </button>
          </div>
        )}
      </div>

      {error && <div className="error">⚠ {error}</div>}

      <div className="workspace">
        {/* Left: source / text overlaid on original / clean re-typeset */}
        <div className="pane">
          <div className="pane-head">
            <span>Source</span>
            {page && (
              <div className="seg">
                {(["original", "overlay", "reconstructed"] as const).map((v) => (
                  <button key={v} className={view === v ? "on" : ""} onClick={() => setView(v)}>
                    {v}
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className="pane-body">
            {page ? (
              <div
                ref={stageRef}
                className={`stage ${view}`}
                style={{ aspectRatio: `${page.width} / ${page.height}` }}
              >
                {view !== "reconstructed" && (
                  <img className="bg" src={`data:image/png;base64,${page.image_base64}`} alt="source page" />
                )}
                {page.lines.map((l, i) => {
                  const pos = {
                    left: `${(l.left / page.width) * 100}%`,
                    top: `${(l.upper / page.height) * 100}%`,
                    width: `${((l.right - l.left) / page.width) * 100}%`,
                    height: `${((l.lower - l.upper) / page.height) * 100}%`,
                  };
                  // original -> just a highlight box; overlay/reconstructed -> place the text.
                  if (view === "original") {
                    return <div key={i} className={`box ${active === i ? "active" : ""}`} style={pos} />;
                  }
                  // font sized to bbox height in px (scale = renderedWidth / sourceWidth).
                  const scale = stageW / page.width;
                  const fontPx = (l.lower - l.upper) * scale * 0.82;
                  return (
                    <div
                      key={i}
                      className={`ptext ${active === i ? "active" : ""}`}
                      // rdx: width fit approximate — no scaleX yet
                      style={{ ...pos, fontSize: `${fontPx}px` }}
                      onMouseEnter={() => setActive(i)}
                      onMouseLeave={() => setActive(null)}
                    >
                      {l.text}
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="placeholder">No document loaded</div>
            )}
          </div>
        </div>

        {/* Right: extracted text */}
        <div className="pane">
          <div className="pane-head">
            <span>Extracted Text</span>
            {page && <button onClick={copyText}>Copy</button>}
          </div>
          <div className="pane-body">
            {page ? (
              <div className="lines">
                {page.lines.map((l, i) => (
                  <div
                    key={i}
                    className={`line ${active === i ? "active" : ""}`}
                    onMouseEnter={() => setActive(i)}
                    onMouseLeave={() => setActive(null)}
                  >
                    {l.text}
                    <span className="conf">{(l.confidence * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="placeholder">Extracted lines will appear here</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
