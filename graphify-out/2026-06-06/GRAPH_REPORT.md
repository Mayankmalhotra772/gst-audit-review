# Graph Report - /Users/mayankmalhotra/Developer/thesis/gst-audit-review  (2026-06-06)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 430 nodes · 753 edges · 33 communities (23 shown, 10 thin omitted)
- Extraction: 99% EXTRACTED · 1% INFERRED · 0% AMBIGUOUS · INFERRED: 4 edges (avg confidence: 0.83)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `6227e677`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- [[_COMMUNITY_PDF Ingestion and Summarization|PDF Ingestion and Summarization]]
- [[_COMMUNITY_Frontend UI Components|Frontend UI Components]]
- [[_COMMUNITY_Document and Scope Management|Document and Scope Management]]
- [[_COMMUNITY_Embedding and LLM Providers|Embedding and LLM Providers]]
- [[_COMMUNITY_Database Migrations and Repository|Database Migrations and Repository]]
- [[_COMMUNITY_Frontend Dependencies|Frontend Dependencies]]
- [[_COMMUNITY_Remark Generation and Management|Remark Generation and Management]]
- [[_COMMUNITY_Hybrid Retrieval API|Hybrid Retrieval API]]
- [[_COMMUNITY_TypeScript Configuration|TypeScript Configuration]]
- [[_COMMUNITY_Application Settings and Paths|Application Settings and Paths]]
- [[_COMMUNITY_System Architecture Overview|System Architecture Overview]]
- [[_COMMUNITY_Cross-Encoder Reranking|Cross-Encoder Reranking]]
- [[_COMMUNITY_Root Layout and Theme|Root Layout and Theme]]
- [[_COMMUNITY_Test PDF Generation|Test PDF Generation]]
- [[_COMMUNITY_GST Legal References|GST Legal References]]
- [[_COMMUNITY_Editor and Tool Hooks|Editor and Tool Hooks]]
- [[_COMMUNITY_Vector Database and Embeddings|Vector Database and Embeddings]]
- [[_COMMUNITY_Environment Setup Script|Environment Setup Script]]
- [[_COMMUNITY_LLM Provider Abstraction|LLM Provider Abstraction]]
- [[_COMMUNITY_Tailwind CSS Configuration|Tailwind CSS Configuration]]
- [[_COMMUNITY_Provider Layer Initialization|Provider Layer Initialization]]
- [[_COMMUNITY_Application Run Script|Application Run Script]]
- [[_COMMUNITY_GST Ingestion CLI|GST Ingestion CLI]]
- [[_COMMUNITY_GST Instruction Document|GST Instruction Document]]

## God Nodes (most connected - your core abstractions)
1. `get_conn()` - 42 edges
2. `ingest_pdfs()` - 19 edges
3. `cn()` - 18 edges
4. `compilerOptions` - 16 edges
5. `_parse_one()` - 15 edges
6. `now()` - 12 edges
7. `generate_remark()` - 12 edges
8. `Settings` - 11 edges
9. `log_event()` - 10 edges
10. `_build_indexes()` - 10 edges

## Surprising Connections (you probably didn't know these)
- `Incremental Ingest Pipeline` --references--> `GST Acts and Rules Bare Law`  [EXTRACTED]
  DESIGN.md → dataset/GST-Acts-and-Rules-Bare-Law-11-04-2025.pdf
- `Incremental Ingest Pipeline` --references--> `GST Refunds Clarification Circular`  [EXTRACTED]
  DESIGN.md → dataset/GST-Refunds-Clarification-212020.pdf
- `Incremental Ingest Pipeline` --references--> `Taxmann Court Ruling (Ashish Tyagi vs. DGGI)`  [EXTRACTED]
  DESIGN.md → dataset/2026_05_30T12_43__2026__186_taxmann_com_1234__Allahabad__29_05_2026__Ashish_Tyagi_vs__Director_General_of_GST_Intelli.pdf
- `sqlite-vec==0.1.6` --references--> `Hybrid Retriever (FTS5 + sqlite-vec)`  [INFERRED]
  backend/requirements.txt → DESIGN.md
- `sentence-transformers==3.3.1` --references--> `all-MiniLM-L6-v2 Embeddings`  [INFERRED]
  backend/requirements.txt → README.md

## Import Cycles
- None detected.

## Communities (33 total, 10 thin omitted)

### Community 0 - "PDF Ingestion and Summarization"
Cohesion: 0.05
Nodes (70): Path, get_summarizer(), LLM for section summaries (role: summarizer → Cerebras in the demo)., backfill_summaries(), _build_indexes(), _chunk_section(), _chunk_unstructured(), _classify_source() (+62 more)

### Community 1 - "Frontend UI Components"
Cohesion: 0.09
Nodes (29): DocSidebar(), Passage, HEADERS, TaxPeriod, api, AuditEvent, Counts, DocumentDetail (+21 more)

### Community 2 - "Document and Scope Management"
Cohesion: 0.07
Nodes (37): Path, Path, count_scope(), delete_scope(), Remove all chunks for a scope (e.g. a case's context) from sections,     the vec, add_context(), clear_context(), delete_document() (+29 more)

### Community 3 - "Embedding and LLM Providers"
Cohesion: 0.07
Nodes (28): Local sentence-transformers embedder (default: bge-small-en-v1.5, ~130 MB).  Run, OpenAICompatGenerator, OpenAI-compatible text generator (DESIGN.md §3).  One implementation for every b, Fts5Index, Lexical search returning (chunk_id, score) ranked best-first., Vector search returning (chunk_id, distance) ranked nearest-first., SqliteVecIndex, get_embedder() (+20 more)

### Community 4 - "Database Migrations and Repository"
Cohesion: 0.12
Nodes (32): get_conn(), _load_sqlite_vec(), log_event(), _migrate(), _migrate_gst_versioned(), now(), Additive column migrations + the P2 versioning rebuild (DESIGN.md §5)., Load the sqlite-vec extension so vec0 virtual tables work on this conn.     Degr (+24 more)

### Community 5 - "Frontend Dependencies"
Cohesion: 0.07
Nodes (29): dependencies, class-variance-authority, clsx, framer-motion, lucide-react, next, next-themes, @radix-ui/react-slot (+21 more)

### Community 6 - "Remark Generation and Management"
Cohesion: 0.13
Nodes (21): BackgroundTasks, BaseModel, Hit, edit_remark(), regenerate(), RemarkUpdate, report(), ReportBody (+13 more)

### Community 7 - "Hybrid Retrieval API"
Cohesion: 0.13
Nodes (21): init_db(), _init_indexes(), Create the hybrid-retrieval virtual tables (DESIGN.md §4):     - gst_fts: FTS5 e, health(), _startup(), get_generator(), LLM for remark generation (role: generator → NVIDIA NIM in the demo)., retrieve() (+13 more)

### Community 8 - "TypeScript Configuration"
Cohesion: 0.10
Nodes (19): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+11 more)

### Community 9 - "Application Settings and Paths"
Cohesion: 0.24
Nodes (3): Settings, Path, BaseSettings

### Community 10 - "System Architecture Overview"
Cohesion: 0.22
Nodes (9): GST Acts and Rules Bare Law, GST Refunds Clarification Circular, Taxmann Court Ruling (Ashish Tyagi vs. DGGI), FastAPI App, Hybrid Retriever (FTS5 + sqlite-vec), Incremental Ingest Pipeline, SQLite Database, Temporal Versioning (Effective Dates) (+1 more)

### Community 13 - "Test PDF Generation"
Cohesion: 0.40
Nodes (3): Generate SAMPLE AUDIT-RESPONSE PDFs for testing OCR, segmentation, RAG & approva, Render the text to an image, then wrap the image in a PDF (no text layer)., _scanned_pdf()

### Community 14 - "GST Legal References"
Cohesion: 0.50
Nodes (4): Central Goods and Services Tax Act, 2017, Instruction No. 03/2025-GST, Letter F. No. CBIC-20016/11/2024-GST, Supreme Court Judgment in Union of India vs. Mohit Minerals

### Community 16 - "Vector Database and Embeddings"
Cohesion: 0.67
Nodes (3): ChromaDB, all-MiniLM-L6-v2 Embeddings, sentence-transformers==3.3.1

## Knowledge Gaps
- **70 isolated node(s):** `PreToolUse`, `BackgroundTasks`, `Path`, `inter`, `metadata` (+65 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **10 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_conn()` connect `Database Migrations and Repository` to `PDF Ingestion and Summarization`, `Document and Scope Management`, `Embedding and LLM Providers`, `Hybrid Retrieval API`?**
  _High betweenness centrality (0.056) - this node is a cross-community bridge._
- **Why does `Settings` connect `Application Settings and Paths` to `Document and Scope Management`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Why does `CrossEncoderReranker` connect `Cross-Encoder Reranking` to `Embedding and LLM Providers`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **What connects `PreToolUse`, `Create the hybrid-retrieval virtual tables (DESIGN.md §4):     - gst_fts: FTS5 e`, `Additive column migrations + the P2 versioning rebuild (DESIGN.md §5).` to the rest of the system?**
  _147 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `PDF Ingestion and Summarization` be split into smaller, more focused modules?**
  _Cohesion score 0.050078247261345854 - nodes in this community are weakly interconnected._
- **Should `Frontend UI Components` be split into smaller, more focused modules?**
  _Cohesion score 0.08521303258145363 - nodes in this community are weakly interconnected._
- **Should `Document and Scope Management` be split into smaller, more focused modules?**
  _Cohesion score 0.06956521739130435 - nodes in this community are weakly interconnected._