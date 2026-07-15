// Backend base URL. Default "" = same origin (backend serves this static app —
// the start.sh / single-tunnel setup). For split deploy set NEXT_PUBLIC_OCR_API
// to the backend's public URL at build time; for split dev use http://localhost:8000.
export const OCR_API = process.env.NEXT_PUBLIC_OCR_API ?? "";

export interface OCRLine {
  text: string;
  confidence: number;
  left: number;
  upper: number;
  right: number;
  lower: number;
}
export interface OCRPage {
  page_num: number;
  width: number;
  height: number;
  image_base64: string;
  lines: OCRLine[];
  full_text: string;
}
export interface OCRResponse {
  filename: string;
  pages: OCRPage[];
}

export async function runOcr(file: File): Promise<OCRResponse> {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(`${OCR_API}/api/ocr`, { method: "POST", body: fd });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(`OCR failed (${res.status}): ${detail}`);
  }
  return res.json();
}
