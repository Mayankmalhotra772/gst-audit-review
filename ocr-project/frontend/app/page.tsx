"use client";

import { useRef, useState } from "react";
import { runOcr, OCRResponse, OCRPage } from "@/lib/api";

export default function Home() {
  const [data, setData] = useState<OCRResponse | null>(null);
  const [pageIdx, setPageIdx] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<number | null>(null);
  const [edit, setEdit] = useState(false);
  const [texts, setTexts] = useState<string[][]>([]); // editable copy: [page][line]
  const fileRef = useRef<HTMLInputElement>(null);

  async function onFile(file: File) {
    setLoading(true);
    setError(null);
    setData(null);
    setActive(null);
    setEdit(false);
    try {
      const res = await runOcr(file);
      setData(res);
      setTexts(res.pages.map((p) => p.lines.map((l) => l.text)));
      setPageIdx(0);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  const page: OCRPage | undefined = data?.pages[pageIdx];
  const mock = page?.lines[0]?.text.startsWith("MOCK MODE");
  const lineText = (pi: number, i: number, fallback: string) => texts[pi]?.[i] ?? fallback;

  function updateText(i: number, val: string) {
    setTexts((prev) => {
      const next = prev.map((a) => a.slice());
      (next[pageIdx] ||= [])[i] = val;
      return next;
    });
  }

  function copyText() {
    if (!page) return;
    navigator.clipboard.writeText(page.lines.map((l, i) => lineText(pageIdx, i, l.text)).join("\n"));
  }

  // Layout-preserving PDF. Nemotron coords are normalized 0..1 of the page; map them
  // onto an A4-width page (height keeps source aspect). Each line placed at its bbox,
  // font sized to box height, shrunk to fit box width. Uses edited text.
  async function downloadPDF() {
    if (!data) return;
    const { jsPDF } = await import("jspdf");
    const PAGE_W = 595; // A4 width in pt
    let pdf: InstanceType<typeof jsPDF> | undefined;
    data.pages.forEach((p, pi) => {
      const PAGE_H = PAGE_W * (p.height / p.width);
      const fmt: [number, number] = [PAGE_W, PAGE_H];
      if (!pdf) pdf = new jsPDF({ unit: "pt", format: fmt });
      else pdf.addPage(fmt);
      pdf.setFont("times", "normal");
      p.lines.forEach((l, i) => {
        const t = lineText(pi, i, l.text).trim();
        if (!t) return;
        const bh = (l.lower - l.upper) * PAGE_H;
        const bw = (l.right - l.left) * PAGE_W;
        let fs = Math.max(bh * 1.15, 9); // fill box height; min 9pt (thin boxes stay readable)
        pdf!.setFontSize(fs);
        const w = pdf!.getTextWidth(t);
        if (w > bw * 1.03 && w > 0) {
          // only shrink when clearly overflowing; keep fonts big otherwise
          fs = Math.max(fs * ((bw * 1.03) / w), 6);
          pdf!.setFontSize(fs);
        }
        pdf!.text(t, l.left * PAGE_W, l.lower * PAGE_H - bh * 0.2); // baseline near box bottom
      });
    });
    const base = data.filename.replace(/\.[^.]+$/, "") || "ocr";
    pdf?.save(`${base}.pdf`);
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
                    // coords are normalized 0..1 of the page
                    style={{
                      left: `${l.left * 100}%`,
                      top: `${l.upper * 100}%`,
                      width: `${(l.right - l.left) * 100}%`,
                      height: `${(l.lower - l.upper) * 100}%`,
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
            {page && (
              <div className="head-actions">
                <button onClick={copyText}>Copy</button>
                <button className={edit ? "on" : ""} onClick={() => setEdit((e) => !e)}>
                  {edit ? "Done" : "Edit"}
                </button>
                <button onClick={downloadPDF}>PDF</button>
              </div>
            )}
          </div>
          <div className="pane-body">
            {page ? (
              <div className="lines">
                {page.lines.map((l, i) =>
                  edit ? (
                    <div
                      key={i}
                      className="line editing"
                      contentEditable
                      suppressContentEditableWarning
                      // set text only when not focused -> no caret jump while typing
                      ref={(el) => {
                        if (el && document.activeElement !== el) el.textContent = lineText(pageIdx, i, l.text);
                      }}
                      onInput={(e) => updateText(i, e.currentTarget.textContent ?? "")}
                    />
                  ) : (
                    <div
                      key={i}
                      className={`line ${active === i ? "active" : ""}`}
                      onMouseEnter={() => setActive(i)}
                      onMouseLeave={() => setActive(null)}
                    >
                      {lineText(pageIdx, i, l.text)}
                    </div>
                  )
                )}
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
