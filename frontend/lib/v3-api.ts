// V3 API client — typed hits from /api/v3 (proxy or NEXT_PUBLIC_V3_API base).
const BASE = process.env.NEXT_PUBLIC_V3_API || "http://localhost:8300";

export interface V3TimelineEvent {
  amend_type: string;
  instrument: string;
  effective_from: string;
  instrument_chunk_id: number | null;
  instrument_title?: string | null;
}

export interface V3Hit {
  kind: "statute" | "guidance" | "judgment";
  label: string;
  path: string;
  act: string;
  provision_num: string;
  instrument_no: string;
  court_level: string;
  year: number;
  chunk_id: number;
  source: string;
  page_start: number;
  version_note: string;
  matched: string;
  text: string;
  score: number;
  timeline: V3TimelineEvent[];
}

export async function v3Search(q: string, topK = 5, asOf?: string):
    Promise<V3Hit[]> {
  const p = new URLSearchParams({ q, top_k: String(topK) });
  if (asOf) p.set("as_of", asOf);
  const r = await fetch(`${BASE}/api/v3/search?${p}`);
  if (!r.ok) throw new Error(`v3 search ${r.status}`);
  return (await r.json()).hits as V3Hit[];
}

export function v3PdfUrl(chunkId: number): string {
  return `${BASE}/api/v3/reference/${chunkId}/pdf`;
}

export async function v3Provision(nodeId: string, asOf?: string) {
  const p = asOf ? `?as_of=${asOf}` : "";
  const r = await fetch(`${BASE}/api/v3/provision/${nodeId}${p}`);
  if (!r.ok) throw new Error(`v3 provision ${r.status}`);
  return r.json();
}
