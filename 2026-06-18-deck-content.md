# GST Audit-Response Review — AI Remark Studio
### Deck content (refreshed: simplified language + fuller explanation)
M.Tech Thesis · IIT Hyderabad · Mayank Malhotra

Design: dark navy/teal theme (carried throughout). Georgia headers, Calibri body.
Palette — navy `#1E2761` / deep `#141B33`, panel `#1B2547`, teal `#14B8A6`, gold `#F5A623`, ice `#CADCFC`, muted `#8A97B8`, white `#FFFFFF`.

---

## Slide 1 — Title

**Eyebrow:** M.Tech THESIS · IIT HYDERABAD
**Title:** GST Audit-Response Review
**Subtitle:** AI Remark Studio — a RAG system that reviews GST audit responses against the actual law

**The problem (plain):** When a GST officer reviews a taxpayer's audit reply, they must, for every point raised, find the right section, rule, circular, or court ruling that applies — then write a remark. Doing this by hand is slow and easy to get wrong.

**What this does:** For each paragraph of the response, the tool drafts a short review remark and attaches the exact law it relied on. The officer stays in control — they accept, edit, or regenerate. No more manual statute hunting, and every remark can be traced back to its source.

Speaker note: Emphasise "auditor in the loop" and "every remark is traceable" — these are the two trust claims the whole thesis rests on.

---

## Slide 2 — Knowledge Base

**Section:** KNOWLEDGE BASE
**Title:** One knowledge base — every GST authority in one place
**Lead:** All the law an officer might cite — the Act, the rules, departmental guidance, and court judgments — pulled into a single searchable index.

**Stat cards (number → label → plain explanation):**
- **~1.2k** · Statute & rules · The GST Act and rules, broken down section by section.
- **17,662** · Case-law judgments · Court and tribunal decisions (from Taxmann), loaded without any LLM step so nothing is paraphrased or altered.
- **34** · Guidance documents · Circulars, instructions, notifications and guidelines — 4 document types.
- **59,417** · Vector embeddings · Each chunk turned into a 1024-number "meaning fingerprint" (bge-m3 model) so the system can match by meaning, not just keywords.

**Bottom panel — the connective tissue:**
**77,927 citation links tie it all together.**
Plain: Whenever one document refers to a provision (a remark or a judgment citing a section), we record that link. The result is a citation graph — the system can hop from a judgment straight to the section it relies on. This graph sits alongside two search methods: meaning-based search (Qdrant) and exact keyword search (SQLite full-text). All the bookkeeping lives in a simple SQLite database.

Speaker note: The point of this slide is breadth + trust. "Ingested LLM-free" matters for legal credibility.

---

## Slide 3 — System Pipeline

**Section:** SYSTEM PIPELINE
**Title:** End-to-end: from uploaded PDF to a cited remark
**Lead:** Six stages turn a raw audit-response document into reviewed, law-backed remarks.

1. **Ingest** — Read the PDF (or run OCR if it's a scan), then split it into clean paragraphs.
2. **Retrieve** — For each paragraph, search the knowledge base two ways at once: by keyword and by meaning. Merge the two ranked lists.
3. **Expand** — Follow citation links to pull in directly-related provisions, and pin any section the paragraph names outright.
4. **Rerank** — A second, more careful model re-scores the shortlist so the best few sources rise to the top.
5. **Compose** — Assemble the strongest context (about 8 sources), letting the most relevant judgment lead.
6. **Generate + review** — The LLM writes a grounded remark with its citations; the officer accepts, edits, or exports to PDF.

**Footer:** Runs offline · every step is logged for audit · any document can be re-processed from scratch.

Speaker note: This is the "what happens" slide; Slide 4 is the "how the retrieval actually works" deep dive.

---

## Slide 4 — Retrieval Deep Dive

**Section:** RAG RETRIEVAL — THE TECHNICAL CORE
**Title:** How one paragraph finds the right law
**Lead:** Retrieval is the heart of the system. Four steps, each correcting the blind spots of the last.

1. **Search two ways** — Keyword search (SQLite BM25) catches exact terms; meaning search (bge-m3 vectors on Qdrant) catches paraphrases. Their rankings are combined with Reciprocal Rank Fusion, so a source ranked well by either method survives.
2. **Expand via the citation graph** — One-hop joins (remark→law, judgment→law, law→judgment) and a direct pin for any provision named word-for-word in the paragraph.
3. **Rerank** — A cross-encoder (bge-reranker-v2-m3) reads each candidate together with the paragraph and scores the ~40-item pool. Its score is blended with the fused rank (weight 2.25) so neither signal is trusted alone.
4. **Compose + generate** — The top judgment leads by similarity margin; the best 8 sources become context; Qwen2.5-14B writes the remark, and citations are bound to the retrieved text — not invented.

Speaker note: The recurring theme — "never trust one signal alone" — is the defensible design choice. Mention RRF and the CE blend as the two places that principle shows up.

---

## Slide 5 — Model Serving

**Section:** MODEL SERVING
**Title:** Three models on a GPU box, reached over SSH
**Lead:** The app runs on a laptop; the heavy models run remotely and are reached through secure tunnels.

**Model cards:**
- **bge-m3** — Embeddings (1024-d, 8k context). Turns every chunk and every query into a vector for meaning-based search.
- **bge-reranker-v2-m3** — Cross-encoder reranker (GPU). Scores each query–candidate pair jointly during the rerank step.
- **Qwen2.5-14B-Instruct (AWQ)** — Generation, served with vLLM. Writes the grounded remark from the 8-source context.

**Serving path panel:**
All three models run on one GPU compute node. The app reaches them through SSH tunnels (Mac → login node → compute node). Vectors live in Qdrant; the citation graph, keyword index, and app state live in SQLite. Generation reads the live vLLM tunnel; the reranker reads the GPU rerank endpoint.

Speaker note: Architecture choice driven by offline-first + university GPU access. The SSH-tunnel hop is worth one sentence.

---

## Slides 6–9 — Demo (reuse existing screenshots)

**Slide 6 · DEMO 1 OF 4 — Upload the audit response**
Drag-and-drop an audit-response PDF. Scanned PDFs are OCR'd automatically, then split into paragraphs ready for review. (screenshot: image1.png)

**Slide 7 · DEMO 2 OF 4 — Generate remarks**
Remarks are produced paragraph by paragraph in real time — hybrid retrieval → rerank → grounded LLM — each one already carrying its citations. (screenshot: image2.png)

**Slide 8 · DEMO 3 OF 4 — Review & decide**
Every paragraph gets an AI remark plus a cited GST reference. The officer accepts, edits, or regenerates each one — this is the human-in-the-loop step. (screenshot: image3.png)

**Slide 9 · DEMO 4 OF 4 — Drill into the citation**
Click any reference to open the exact provision text retrieved from the knowledge base — the remark is verifiable against source law in one click. (screenshot: image4.png)
