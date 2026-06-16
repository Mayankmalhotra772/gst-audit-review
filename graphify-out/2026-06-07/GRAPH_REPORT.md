# Graph Report - .  (2026-06-07)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 682 nodes · 1345 edges · 67 communities (48 shown, 19 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 26 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `abfa5c35`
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
- [[_COMMUNITY_Package Initialization|Package Initialization]]
- [[_COMMUNITY_Next.js Configuration|Next.js Configuration]]
- [[_COMMUNITY_PostCSS Configuration|PostCSS Configuration]]
- [[_COMMUNITY_Package Initialization|Package Initialization]]
- [[_COMMUNITY_Package Initialization|Package Initialization]]
- [[_COMMUNITY_GST Instruction Document|GST Instruction Document]]
- [[_COMMUNITY_Package Initialization|Package Initialization]]
- [[_COMMUNITY_Package Initialization|Package Initialization]]
- [[_COMMUNITY_Package Initialization|Package Initialization]]
- [[_COMMUNITY_Package Initialization|Package Initialization]]
- [[_COMMUNITY_Community 33|Community 33]]
- [[_COMMUNITY_Community 34|Community 34]]
- [[_COMMUNITY_Community 35|Community 35]]
- [[_COMMUNITY_Community 36|Community 36]]
- [[_COMMUNITY_Community 37|Community 37]]
- [[_COMMUNITY_Community 38|Community 38]]
- [[_COMMUNITY_Community 39|Community 39]]
- [[_COMMUNITY_Community 40|Community 40]]
- [[_COMMUNITY_Community 41|Community 41]]
- [[_COMMUNITY_Community 42|Community 42]]
- [[_COMMUNITY_Community 43|Community 43]]
- [[_COMMUNITY_Community 44|Community 44]]
- [[_COMMUNITY_Community 45|Community 45]]
- [[_COMMUNITY_Community 46|Community 46]]
- [[_COMMUNITY_Community 47|Community 47]]
- [[_COMMUNITY_Community 48|Community 48]]
- [[_COMMUNITY_Community 49|Community 49]]
- [[_COMMUNITY_Community 50|Community 50]]
- [[_COMMUNITY_Community 51|Community 51]]
- [[_COMMUNITY_Community 52|Community 52]]
- [[_COMMUNITY_Community 58|Community 58]]
- [[_COMMUNITY_Community 60|Community 60]]
- [[_COMMUNITY_Community 61|Community 61]]
- [[_COMMUNITY_Community 62|Community 62]]

## God Nodes (most connected - your core abstractions)
1. `get_conn()` - 42 edges
2. `ingest_pdfs()` - 19 edges
3. `cn()` - 18 edges
4. `compilerOptions` - 16 edges
5. `overall` - 16 edges
6. `overall` - 16 edges
7. `overall` - 16 edges
8. `_parse_one()` - 15 edges
9. `date_sensitive` - 15 edges
10. `exact_citation` - 15 edges

## Surprising Connections (you probably didn't know these)
- `Incremental Ingest Pipeline` --references--> `GST Acts and Rules Bare Law`  [EXTRACTED]
  DESIGN.md → dataset/GST-Acts-and-Rules-Bare-Law-11-04-2025.pdf
- `Incremental Ingest Pipeline` --references--> `GST Refunds Clarification Circular`  [EXTRACTED]
  DESIGN.md → dataset/GST-Refunds-Clarification-212020.pdf
- `Incremental Ingest Pipeline` --references--> `Taxmann Court Ruling (Ashish Tyagi vs. DGGI)`  [EXTRACTED]
  DESIGN.md → dataset/2026_05_30T12_43__2026__186_taxmann_com_1234__Allahabad__29_05_2026__Ashish_Tyagi_vs__Director_General_of_GST_Intelli.pdf
- `Phase 2 Bottleneck Analysis` --references--> `Evaluation Script`  [EXTRACTED]
  eval/PHASE2_BOTTLENECKS.md → backend/scripts/run_eval.py
- `sqlite-vec==0.1.6` --references--> `Hybrid Retriever (FTS5 + sqlite-vec)`  [INFERRED]
  backend/requirements.txt → DESIGN.md

## Import Cycles
- None detected.

## Communities (67 total, 19 thin omitted)

### Community 0 - "PDF Ingestion and Summarization"
Cohesion: 0.09
Nodes (29): DocSidebar(), Passage, HEADERS, TaxPeriod, api, AuditEvent, Counts, DocumentDetail (+21 more)

### Community 1 - "Frontend UI Components"
Cohesion: 0.05
Nodes (34): BAAI/bge-small-en-v1.5, Local sentence-transformers embedder (default: bge-small-en-v1.5, ~130 MB).  Run, OpenAICompatGenerator, OpenAI-compatible text generator (DESIGN.md §3).  One implementation for every b, gst_fts, gst_vec, Fts5Index, Lexical search returning (chunk_id, score) ranked best-first. (+26 more)

### Community 2 - "Document and Scope Management"
Cohesion: 0.07
Nodes (37): Path, Path, count_scope(), delete_scope(), Remove all chunks for a scope (e.g. a case's context) from sections,     the vec, add_context(), clear_context(), delete_document() (+29 more)

### Community 3 - "Embedding and LLM Providers"
Cohesion: 0.11
Nodes (36): get_conn(), init_db(), _init_indexes(), _load_sqlite_vec(), log_event(), _migrate(), _migrate_gst_versioned(), now() (+28 more)

### Community 4 - "Database Migrations and Repository"
Cohesion: 0.09
Nodes (29): BackgroundTasks, BaseModel, Hit, get_generator(), LLM for remark generation (role: generator → NVIDIA NIM in the demo)., Hit, retrieve(), edit_remark() (+21 more)

### Community 5 - "Frontend Dependencies"
Cohesion: 0.22
Nodes (32): Evaluation Script, Bottleneck A: Chunk Noise, Bottleneck B: Embedding Vocabulary, cross-encoder/ms-marco-MiniLM-L-6-v2, date_sensitive, exact_citation, judgment, notification (+24 more)

### Community 6 - "Remark Generation and Management"
Cohesion: 0.07
Nodes (32): Central Board of Indirect Taxes and Customs, Central Goods and Services Tax Act, 2017, Year 2023, Goods and Services Tax, Instruction, Interest Liability, Section 50, GST-Investigation Wing (+24 more)

### Community 7 - "Hybrid Retrieval API"
Cohesion: 0.07
Nodes (29): dependencies, class-variance-authority, clsx, framer-motion, lucide-react, next, next-themes, @radix-ui/react-slot (+21 more)

### Community 8 - "TypeScript Configuration"
Cohesion: 0.31
Nodes (27): date_sensitive, exact_citation, judgment, notification, paraphrased, semantic, cross_encoder, fused (+19 more)

### Community 9 - "Application Settings and Paths"
Cohesion: 0.31
Nodes (27): date_sensitive, exact_citation, judgment, notification, paraphrased, semantic, cross_encoder, fused (+19 more)

### Community 10 - "System Architecture Overview"
Cohesion: 0.31
Nodes (26): date_sensitive, exact_citation, judgment, notification, paraphrased, semantic, cross_encoder, by_category (+18 more)

### Community 11 - "Cross-Encoder Reranking"
Cohesion: 0.10
Nodes (19): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+11 more)

### Community 12 - "Root Layout and Theme"
Cohesion: 0.15
Nodes (19): gst_sections, pdfplumber, _chunk_section(), _chunk_unstructured(), _clean(), _doc_label(), _judgment_title(), _level() (+11 more)

### Community 13 - "Test PDF Generation"
Cohesion: 0.17
Nodes (15): Path, _day_before(), _file_sha256(), gather_dataset_pdfs(), ingest_context_pdf(), ingest_pdfs(), _judgment_citation(), All PDFs under the dataset folder, recursing into sub-folders (acts/, rules/, (+7 more)

### Community 14 - "GST Legal References"
Cohesion: 0.27
Nodes (10): health(), get_by_reference(), Find sections matching a reference label.      Tries progressively looser matche, section_count(), _dedupe(), reference(), _split_refs(), status() (+2 more)

### Community 15 - "Editor and Tool Hooks"
Cohesion: 0.24
Nodes (3): Settings, Path, BaseSettings

### Community 16 - "Vector Database and Embeddings"
Cohesion: 0.29
Nodes (10): eval_mode(), first_rank(), fmt_metrics(), hits_in_topk(), main(), matches(), _Passthrough, Phase 1 retrieval evaluation harness (evaluation-driven redesign).  Runs the gol (+2 more)

### Community 17 - "Environment Setup Script"
Cohesion: 0.20
Nodes (10): _build_indexes(), Populate the hybrid indexes from gst_sections: rebuild FTS5 and embed all     se, Re-summarize each judgment as a WHOLE case (not per-chunk), then apply that, resummarize_judgments(), Repopulate the FTS5 index from gst_sections (full rebuild — batch ingest)., Rows the vector index needs: id + the text we embed. With only_missing     (defa, Write (section_id, vector) pairs into the sqlite-vec index., rebuild_fts() (+2 more)

### Community 18 - "LLM Provider Abstraction"
Cohesion: 0.18
Nodes (10): citation_exists(), get_source(), SQLite-backed GST section store + hybrid index helpers.  Sections live in gst_se, Latest registry record for a source file (highest generation), or None., Close the in-force sections of a file's previous generation (set     effective_t, True if a judgment with this Taxmann neutral citation is already in the global, Clear sections, the source registry, and both hybrid indexes., record_source() (+2 more)

### Community 19 - "Tailwind CSS Configuration"
Cohesion: 0.20
Nodes (10): Instruction 02-19-20, Embedded Image, Page 1, Page 1, Page 2, XObject 11, XObject 8, Embedded Image (+2 more)

### Community 20 - "Provider Layer Initialization"
Cohesion: 0.22
Nodes (9): Sai Auto Mobiles vs. Commissioner Central Goods & Service Tax (2026), Bhushan Chandra Deka vs Union of India, Gauhati High Court, Bhushan Chandra Deka, Union of India, 2026 187 taxmann.com 74, Allahabad High Court, Commissioner Central Goods & Service Tax (+1 more)

### Community 21 - "Application Run Script"
Cohesion: 0.22
Nodes (9): GST Acts and Rules Bare Law, GST Refunds Clarification Circular, Taxmann Court Ruling (Ashish Tyagi vs. DGGI), FastAPI App, Hybrid Retriever (FTS5 + sqlite-vec), Incremental Ingest Pipeline, SQLite Database, Temporal Versioning (Effective Dates) (+1 more)

### Community 22 - "GST Ingestion CLI"
Cohesion: 0.20
Nodes (10): get_summarizer(), LLM for section summaries (role: summarizer → Cerebras in the demo)., backfill_summaries(), _generate_summaries(), One request for up to _SUMMARY_BATCH chunks → {node_id: summary}.     Asks for a, Summarize chunks lacking a summary, batched to respect a 15 RPM / unlimited-, Fill summaries for already-ingested chunks that lack one — no re-chunking.     S, _summarize_batch() (+2 more)

### Community 23 - "Package Initialization"
Cohesion: 0.25
Nodes (8): _classify_source(), _judgment_date(), _looks_like_judgment(), _parse_date_from_name(), A court ruling — distinct from an instruction/circular that merely *cites*     c, Content-aware (doc_type, effective_from) (DESIGN.md §6).      doc_type drives re, The decision date of a judgment (effective_from). Read only the head so     body, Pull an effective date from common filename patterns; None if none found.      C

### Community 24 - "Next.js Configuration"
Cohesion: 0.33
Nodes (5): ArialBold Font, Page 3, Pages Collection, PyPDF2, Resources Object 129

### Community 26 - "Package Initialization"
Cohesion: 0.40
Nodes (5): Central Board of Indirect Taxes and Customs, CGST Rules, 2017, Consumer Welfare Fund, Guidelines for CWF provided to Board under rule 97(7A) of CGST Rules, 2017, Rule 97(7A)

### Community 27 - "Package Initialization"
Cohesion: 0.50
Nodes (5): Graph JSON, Graph Report, Graphify Tool, Graphify Output Directory, Wiki Index

### Community 28 - "GST Instruction Document"
Cohesion: 0.50
Nodes (5): Soumya Ammaiappan, Taxability of Vouchers under GST, GST Policy Wing, Goods and Services Tax, Vouchers

### Community 29 - "Package Initialization"
Cohesion: 0.40
Nodes (3): Generate SAMPLE AUDIT-RESPONSE PDFs for testing OCR, segmentation, RAG & approva, Render the text to an image, then wrap the image in a PDF (no text layer)., _scanned_pdf()

### Community 30 - "Package Initialization"
Cohesion: 0.50
Nodes (4): ArialBold Font, Pages Collection, dataset/download (2).pdf, PyPDF2

### Community 31 - "Package Initialization"
Cohesion: 0.83
Nodes (4): CGST Act, 2017, Guidelines for recovery under section 79 for cases covered under explanation to section 75(12) of the CGST Act, 2017, Section 75(12), Section 79

### Community 32 - "Package Initialization"
Cohesion: 0.50
Nodes (4): INS GST 04 2024 Updated, Goods and Services Tax, Microsoft Word 2010, Raushan

### Community 33 - "Community 33"
Cohesion: 0.50
Nodes (4): DGS, Microsoft Word 2010, INS GST 05 2025 Document, Goods and Services Tax

### Community 34 - "Community 34"
Cohesion: 0.50
Nodes (4): Instruction 01-20-21 Corrigendum, ocrmypdf 13.2.0, pikepdf 4.3.1, Tesseract OCR-PDF v5.0.0

### Community 37 - "Community 37"
Cohesion: 0.67
Nodes (3): Instruction GST 06-2025, Goods and Services Tax, Microsoft Word 2010

### Community 38 - "Community 38"
Cohesion: 0.67
Nodes (3): INS GST No 02 2024, Goods and Services Tax, Identity

### Community 39 - "Community 39"
Cohesion: 0.67
Nodes (3): Embedded Font Resource R9, Embedded Image Resource R7, Instruction 01-19-20 PDF Document

### Community 40 - "Community 40"
Cohesion: 0.67
Nodes (3): ChromaDB, all-MiniLM-L6-v2 Embeddings, sentence-transformers==3.3.1

## Ambiguous Edges - Review These
- `Instruction Document Concept` → `Invoice or Inventory Process`  [AMBIGUOUS]
  dataset/Instructuon-No-02-2022-23-INV.pdf · relation: conceptually_related_to

## Knowledge Gaps
- **137 isolated node(s):** `PreToolUse`, `BackgroundTasks`, `Path`, `inter`, `metadata` (+132 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **What is the exact relationship between `Instruction Document Concept` and `Invoice or Inventory Process`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._
- **Why does `CrossEncoderReranker` connect `Frontend UI Components` to `Frontend Dependencies`?**
  _High betweenness centrality (0.048) - this node is a cross-community bridge._
- **Why does `get_conn()` connect `Embedding and LLM Providers` to `Frontend UI Components`, `Document and Scope Management`, `Root Layout and Theme`, `Test PDF Generation`, `GST Legal References`, `Environment Setup Script`, `LLM Provider Abstraction`, `GST Ingestion CLI`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **What connects `PreToolUse`, `Create the hybrid-retrieval virtual tables (DESIGN.md §4):     - gst_fts: FTS5 e`, `Additive column migrations + the P2 versioning rebuild (DESIGN.md §5).` to the rest of the system?**
  _217 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `PDF Ingestion and Summarization` be split into smaller, more focused modules?**
  _Cohesion score 0.08521303258145363 - nodes in this community are weakly interconnected._
- **Should `Frontend UI Components` be split into smaller, more focused modules?**
  _Cohesion score 0.05200501253132832 - nodes in this community are weakly interconnected._
- **Should `Document and Scope Management` be split into smaller, more focused modules?**
  _Cohesion score 0.06868686868686869 - nodes in this community are weakly interconnected._