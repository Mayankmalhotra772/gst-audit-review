"use client";

import { useRef, useState } from "react";
import { runOcr, OCRResponse, OCRPage } from "@/lib/api";

export default function Home() {
  const [data, setData] = useState<OCRResponse | null>(null);
  const [pageIdx, setPageIdx] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<number | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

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
        {/* Left: original source */}
        <div className="pane">
          <div className="pane-head"><span>Original Source</span></div>
          <div className="pane-body">
            {page ? (
              <div className="img-wrap">
                <img src={`data:image/png;base64,${page.image_base64}`} alt="source page" />
                {page.lines.map((l, i) => (
                  <div
                    key={i}
                    className={`box ${active === i ? "active" : ""}`}
                    style={{
                      left: `${(l.left / page.width) * 100}%`,
                      top: `${(l.upper / page.height) * 100}%`,
                      width: `${((l.right - l.left) / page.width) * 100}%`,
                      height: `${((l.lower - l.upper) / page.height) * 100}%`,
                    }}
                  />
                ))}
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
