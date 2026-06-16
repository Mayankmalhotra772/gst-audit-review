export type ParagraphStatus = "pending" | "accepted" | "reported";

export interface Paragraph {
  id: number;
  document_id: number;
  idx: number;
  original_text: string;
  remark: string;
  gst_reference: string;
  status: ParagraphStatus;
  report_note: string;
  created_at: string;
  updated_at: string;
}

export interface Counts {
  total: number;
  accepted: number;
  reported: number;
  pending: number;
}

export interface DocumentMeta {
  id: number;
  original_name: string;
  stored_name: string;
  extraction_method: string;
  page_count: number;
  status: string;
  export_path?: string | null;
  tax_period_start?: string | null;
  tax_period_end?: string | null;
  created_at: string;
  updated_at: string;
  counts: Counts;
}

export interface DocumentDetail {
  document: DocumentMeta;
  paragraphs: Paragraph[];
}

export interface AuditEvent {
  id: number;
  document_id: number;
  paragraph_id: number | null;
  action: string;
  detail: string;
  created_at: string;
}

export interface RagStatus {
  indexed_chunks: number;
  dataset_dir: string;
  dataset_present: boolean;
  index_type: string;
}
