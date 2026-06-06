import type {
  AuditEvent,
  DocumentDetail,
  DocumentMeta,
  Paragraph,
  RagStatus,
} from "./types";

// Requests go through the Next rewrite proxy to FastAPI (see next.config.mjs).
const BASE = "";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  // Only set JSON content-type for string bodies. FormData must keep its
  // browser-generated multipart boundary, or FastAPI can't parse the file (422).
  const isJson = typeof init?.body === "string";
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { ...(isJson ? { "Content-Type": "application/json" } : {}), ...init?.headers },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const j = await res.json();
      detail = j.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  health: () => req<Record<string, unknown>>("/api/health"),
  ragStatus: () => req<RagStatus>("/api/rag/status"),
  refLookup: (ref: string, context = "", asOf?: string) =>
    req<{ reference: string; mode: string; passages: { text: string; reference: string; source: string }[] }>(
      `/api/rag/reference?ref=${encodeURIComponent(ref)}&context=${encodeURIComponent(context.slice(0, 400))}` +
        (asOf ? `&as_of=${encodeURIComponent(asOf)}` : "")
    ),
  ragIngest: () =>
    req<{ processed: string[]; skipped: string[]; new_sections: number; total: number }>(
      "/api/rag/ingest",
      { method: "POST" }
    ),

  listDocuments: () => req<DocumentMeta[]>("/api/documents"),
  getDocument: (id: number) => req<DocumentDetail>(`/api/documents/${id}`),
  deleteDocument: (id: number) => req<void>(`/api/documents/${id}`, { method: "DELETE" }),

  upload: (file: File, taxPeriodStart?: string, taxPeriodEnd?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    // Tax period scopes remarks to the GST law in force in that audit period.
    if (taxPeriodStart) fd.append("tax_period_start", taxPeriodStart);
    if (taxPeriodEnd) fd.append("tax_period_end", taxPeriodEnd);
    return req<DocumentDetail>("/api/documents", { method: "POST", body: fd });
  },

  generate: (id: number, force = false) =>
    req<DocumentDetail>(`/api/documents/${id}/generate${force ? "?force=true" : ""}`, { method: "POST" }),

  submit: (id: number) =>
    req<{ document: DocumentMeta; export: string }>(`/api/documents/${id}/submit`, { method: "POST" }),

  exportUrl: (id: number) => `/api/documents/${id}/export`,
  audit: (id: number) => req<AuditEvent[]>(`/api/documents/${id}/audit`),

  listContext: (id: number) => req<{ source: string; chunks: number }[]>(`/api/documents/${id}/context`),
  addContext: (id: number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<{ document_id: number; source: string; chunks: number; context_chunks: number }>(
      `/api/documents/${id}/context`,
      { method: "POST", body: fd }
    );
  },
  clearContext: (id: number) => req<void>(`/api/documents/${id}/context`, { method: "DELETE" }),

  editRemark: (pid: number, remark: string, gst_reference: string) =>
    req<Paragraph>(`/api/paragraphs/${pid}`, {
      method: "PATCH",
      body: JSON.stringify({ remark, gst_reference }),
    }),
  accept: (pid: number) => req<Paragraph>(`/api/paragraphs/${pid}/accept`, { method: "POST" }),
  reopen: (pid: number) => req<Paragraph>(`/api/paragraphs/${pid}/reopen`, { method: "POST" }),
  report: (pid: number, note: string) =>
    req<Paragraph>(`/api/paragraphs/${pid}/report`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  regenerate: (pid: number) =>
    req<Paragraph & { sources: string[] }>(`/api/paragraphs/${pid}/regenerate`, { method: "POST" }),
};
