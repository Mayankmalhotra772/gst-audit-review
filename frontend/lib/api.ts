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
  refLookup: (ref: string, context = "") =>
    req<{ reference: string; mode: string; passages: { text: string; reference: string; source: string }[] }>(
      `/api/rag/reference?ref=${encodeURIComponent(ref)}&context=${encodeURIComponent(context.slice(0, 400))}`
    ),
  ragIngest: () => req<{ chunks: number; collection_count: number }>("/api/rag/ingest", { method: "POST" }),

  listDocuments: () => req<DocumentMeta[]>("/api/documents"),
  getDocument: (id: number) => req<DocumentDetail>(`/api/documents/${id}`),
  deleteDocument: (id: number) => req<void>(`/api/documents/${id}`, { method: "DELETE" }),

  upload: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<DocumentDetail>("/api/documents", { method: "POST", body: fd });
  },

  generate: (id: number) =>
    req<DocumentDetail>(`/api/documents/${id}/generate`, { method: "POST" }),

  submit: (id: number) =>
    req<{ document: DocumentMeta; export: string }>(`/api/documents/${id}/submit`, { method: "POST" }),

  exportUrl: (id: number) => `/api/documents/${id}/export`,
  audit: (id: number) => req<AuditEvent[]>(`/api/documents/${id}/audit`),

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
