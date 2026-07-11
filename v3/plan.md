# V3 — GST Legal RAG: Implementation Plan

Production-grade redesign. Own folder (`v3/`), own DB (`v3/data/app_v3.db`), own
Qdrant collection (`gst_chunks_v3`). Zero imports from `backend/` or `v2/`.
This document is the complete roadmap: every stage has WHY, HOW, code, and a QA
gate. It is written so any capable LLM (Gemini etc.) can resume implementation
mid-way — each stage is independent and states its inputs/outputs precisely.

---

## 0. Objectives (acceptance criteria)

1. **Act-scoped retrieval.** "CGST Section 17" returns ONLY CGST provisions.
   IGST/UTGST same-numbered sections appear only if the query names them or
   names no act (then CGST is soft-preferred, others still reachable).
2. **Intent-scoped retrieval.** "judgments on blocked credit" → case law only.
   "Section 17(5) and judgments on it" → statute + judgments, nothing else.
3. **Whole-provision context.** Any child chunk hit → LLM receives the FULL
   parent section (all children, ordered), never an isolated paragraph.
4. **Time-travel.** "Rule 36(4) as in FY 2020-21" → the version in force then,
   with its amendment title note. No year → current version.
5. **Structured citations.** Every retrieval result carries typed metadata the
   UI can render as grouped, clickable reference cards.
6. Passes V2's golden gate (R@5 ≥ 0.925, MRR ≥ 0.764, exact_citation = 1.000)
   before V2 is decommissioned.

## 0.1 What to REUSE from V2 (do not rewrite — copy and adapt)

| V2 asset | Path | Why keep |
|---|---|---|
| Eval sets + harness | `eval/golden.json`, `eval/holdout.json`, `v2/scripts/run_eval_v2.py` | gate every change; queries are stack-independent |
| Retrieval knobs (locked values) | `v2/gstrag/config.py` | RRF k=60, CE_W=2.25, pools, caps — eval-proven |
| Act-segment statute parsing | `v2/gstrag/parsers/statute.py` (2026-07-10 version) | act dividers, `N[`-prefix substituted headings, read-as filter, dedupe — all debugged on the real book |
| Masthead classifiers | `v2/gstrag/parsers/taxmann_html.py` | instrument_type/notif_subtype/court_level/tax_family — survey-validated on 19.5k files |
| Metadata schema | `2026-07-10-corpus-survey-metadata-schema.md` | column set + survey ground-truth counts |
| Citation regex + act-qualified keys | `v2/gstrag/citations.py` | `CGST:S:17` / `IGST:S:17` pins, query_act_filter |
| Anti-invention validation | `v2/gstrag/enrich.py::validate_no_invention` | LLM guardrail enforced in code |
| Qdrant payload-filter pattern | `v2/gstrag/index/qdrant_index.py` | typed lanes + act/tax_family filters |
| bge-m3 embed recipe discipline | `v2/gstrag/embed.py` | same-model invariant, body-window children idea |
| Reference viewer | `v2/gstrag/reference.py` | PDF-at-page + highlight, works |

What V3 REPLACES: flat whole-provision chunks → hierarchy tree; footnotes as
inline noise → structured amendment timeline + versions; single-shot retrieval
→ query-understanding router; string references → typed reference objects.

---

## 1. Architecture

```
                    ┌──────────── INGESTION (offline) ────────────┐
 PDFs/HTML ─► S1 structure parse (footnote zones separated)
           ─► S2 metadata (regex-owned identity)
           ─► S3 amendment timeline + version materialization
           ─► S4 hierarchy chunks (parent=section-version, children=subunits)
           ─► S5 store SQLite (+ incremental FTS5)
           ─► S6 LLM enrichment (Qwen3.6-27B, guided_json, validated)
           ─► S7 embeddings (bge-m3) ─► Qdrant (payload = full metadata)
                    └──────────────────────────────────────────────┘
                    ┌──────────── RETRIEVAL (online) ─────────────┐
 query ─► S8a query understanding (intent, act filter, doc-type filter, as_of,
          cited-provision pins)
       ─► S8b candidate generation: FTS5 BM25 leg ⊕ dense typed lanes (Qdrant
          payload-filtered) ─► RRF fuse ─► pin injection
       ─► S8c version select (as_of) ─► parent expansion (child→whole section)
       ─► S8d CE rerank (statute lane only) ⊕ fused blend + act-match bonus
       ─► S8e compose (typed slots, caps) ─► typed Hit objects
                    └──────────────────────────────────────────────┘
```

---

## 2. Data model (SQLite DDL — create exactly this)

```sql
-- v3/gstrag3/db.py SCHEMA
CREATE TABLE sources (            -- one row per ingested file+generation
  id INTEGER PRIMARY KEY, filename TEXT NOT NULL, path TEXT NOT NULL,
  corpus TEXT NOT NULL,           -- statute_pdf|guidance_pdf|guidance_html|judgment_html
  sha256 TEXT NOT NULL, doc_type TEXT NOT NULL, label TEXT DEFAULT '',
  edition TEXT DEFAULT '',        -- statute book edition, e.g. '2025-04-11'
  generation INTEGER NOT NULL DEFAULT 1, pages INTEGER DEFAULT 0,
  ingested_at TEXT, UNIQUE(filename, generation));

CREATE TABLE nodes (              -- the LEGAL HIERARCHY TREE (not chunks!)
  id INTEGER PRIMARY KEY,
  node_id TEXT NOT NULL UNIQUE,   -- 'cgst_act/ch-5/s-17/ss-5/cl-d'
  parent_id INTEGER REFERENCES nodes(id),
  kind TEXT NOT NULL,             -- act|chapter|section|rule|schedule|subsection|clause|proviso|explanation|illustration
  act TEXT NOT NULL DEFAULT '',   -- cgst_act|cgst_rules|igst_act|igst_rules|utgst_act|compensation_act|constitution_amendment
  num TEXT DEFAULT '',            -- '17', '5', 'd', '74A'
  label TEXT DEFAULT '',          -- 'Section 17(5)(d)'  (canonical citation)
  heading TEXT DEFAULT '',        -- 'Apportionment of credit and blocked credits'
  seq INTEGER DEFAULT 0,          -- order under parent
  source_id INTEGER REFERENCES sources(id),
  char_start INTEGER, char_end INTEGER, page_start INTEGER, page_end INTEGER);
CREATE INDEX idx_nodes_parent ON nodes(parent_id);
CREATE INDEX idx_nodes_act ON nodes(act, kind, num);

CREATE TABLE amendments (         -- STRUCTURED TIMELINE (S3)
  id INTEGER PRIMARY KEY,
  node_id INTEGER NOT NULL REFERENCES nodes(id),  -- section/rule-level parent
  target_label TEXT DEFAULT '',   -- what inside the section changed ('proviso', 'sub-section (4)') if stated
  amend_type TEXT NOT NULL,       -- inserted|substituted|omitted|renumbered|enforced
  instrument TEXT DEFAULT '',     -- 'Notification No. 35/2021-CT' | 'Finance Act, 2022 s.107'
  instrument_date TEXT DEFAULT '',-- ISO, date of the instrument
  effective_from TEXT DEFAULT '', -- ISO w.e.f. date (may differ from instrument_date)
  prev_text TEXT DEFAULT '',      -- pre-amendment text when the footnote quotes it ('read as: ...')
  description TEXT DEFAULT '',    -- raw footnote text (provenance)
  footnote_marker TEXT DEFAULT '',-- '12', '34' — the superscript that anchored it
  version_from INTEGER DEFAULT 0, version_to INTEGER DEFAULT 0);
CREATE INDEX idx_amend_node ON amendments(node_id, effective_from);

CREATE TABLE versions (           -- MATERIALIZED section/rule versions (SCD-2)
  id INTEGER PRIMARY KEY,
  node_id INTEGER NOT NULL REFERENCES nodes(id),   -- section/rule node
  version INTEGER NOT NULL,       -- 1 = original, +1 per amendment event date
  effective_from TEXT NOT NULL,   -- '2017-07-01' for originals
  effective_to TEXT,              -- NULL = current
  text TEXT NOT NULL,             -- full section text AS OF this version (current version = book text; older = reconstructed where prev_text allows, else current text + timeline note)
  reconstruction TEXT NOT NULL DEFAULT 'exact',    -- exact|partial|note_only
  title_note TEXT DEFAULT '',     -- '[as amended by Ntf 35/2021-CT w.e.f. 01-01-2022]'
  UNIQUE(node_id, version));

CREATE TABLE chunks (             -- RETRIEVAL UNITS (S4) — children + parents
  id INTEGER PRIMARY KEY,
  node_id INTEGER REFERENCES nodes(id),      -- the hierarchy node this chunk covers
  version_id INTEGER REFERENCES versions(id),-- statute only; NULL for guidance/judgments
  parent_chunk_id INTEGER REFERENCES chunks(id), -- NULL for parents
  role TEXT NOT NULL,             -- parent|child
  title TEXT NOT NULL,            -- 'Section 17(5)(d), CGST Act'
  path TEXT DEFAULT '',           -- 'CGST Act > Ch V > S 17 > (5) > (d)'
  text TEXT NOT NULL,
  doc_type TEXT NOT NULL, scope TEXT DEFAULT 'global',
  -- flat metadata (denormalized for filter speed; same values as V2 schema):
  act TEXT DEFAULT '', provision_type TEXT DEFAULT '', provision_num TEXT DEFAULT '',
  edition TEXT DEFAULT '', instrument_type TEXT DEFAULT '', instrument_no TEXT DEFAULT '',
  notif_subtype TEXT DEFAULT '', issued_date TEXT DEFAULT '', year INTEGER DEFAULT 0,
  court_level TEXT DEFAULT '', court_place TEXT DEFAULT '', tax_family TEXT DEFAULT '',
  effective_from TEXT, effective_to TEXT,
  page_start INTEGER DEFAULT 0, page_end INTEGER DEFAULT 0,
  summary TEXT DEFAULT '', keywords TEXT DEFAULT '', questions TEXT DEFAULT '',
  resolved_refs TEXT DEFAULT '',  -- NEW: 'This is Section 17(2) CGST Act; "the said sub-section" = Section 17(1)...'
  aliases TEXT DEFAULT '',        -- NEW: search aliases ('blocked credit', 'ITC restriction 50%')
  enriched_at TEXT, excluded INTEGER DEFAULT 0);
CREATE INDEX idx_chunks_node ON chunks(node_id);
CREATE INDEX idx_chunks_parent ON chunks(parent_chunk_id);
CREATE INDEX idx_chunks_act ON chunks(act, provision_type, provision_num);
CREATE INDEX idx_chunks_doctype ON chunks(doc_type);

CREATE VIRTUAL TABLE chunks_fts USING fts5(
  title, path, summary, keywords, questions, resolved_refs, aliases, text,
  content='chunks', content_rowid='id');

-- citation_edges + judgment_meta: copy V2 tables verbatim.
```

Key separation: **nodes** = legal structure (permanent identity), **versions**
= time dimension, **chunks** = retrieval units pointing at both. V2 conflated
all three into one table — that is why versions/hierarchy were impossible.

---

## 3. Pipeline stages

### S0 — Eval harness FIRST (½ day)

WHY: every later stage is gated; without the gate you ship silent corruption
(V2's `ection 22` bug lived for weeks).
HOW: copy `eval/golden.json`, `eval/holdout.json`; port `run_eval_v2.py` to
call `gstrag3.retriever.retrieve`. Add a NEW `eval/timeline.json` (~20 queries)
of the form `{"q": "rule 36(4) as on 2020-06-01", "expect_version_from": "2019-10-09"}`
and `eval/intent.json` (~20) `{"q": "judgments on refund of unutilised ITC", "expect_doc_types": ["judgment"]}`.
GATE: harness runs end-to-end against an empty DB without crashing.

### S1 — Structure parse (statute) (2-3 days, the core)

WHY: chunk boundaries must be LEGAL boundaries. Token-count chunking splits
provisos from their sub-section; the LLM then reasons on half a rule.

HOW (bare-law book):
1. **Act segmentation** — reuse V2's `_find_act_segments` verbatim (divider
   regexes + same-line page-range TOC rejection + Constitution Amendment as
   its own segment). Survey ground truth: 6 acts + constitution_amendment.
2. **Footnote-zone separation (do this BEFORE anything else per page).**
   pdfplumber gives per-char font size and y-position. Footnote lines are
   smaller font at page bottom; body superscript markers are tiny digits with
   raised baseline.
   ```python
   def split_page(page):
       chars = page.chars
       body_size = statistics.mode(round(c["size"]) for c in chars)
       lines = group_by_line(chars)                     # cluster by y
       body, feet = [], []
       for ln in lines:
           sz = statistics.mode(round(c["size"]) for c in ln)
           (feet if sz < body_size - 0.5 else body).append(ln)
       # superscript markers in body: size < body_size and baseline raised
       marks = [(c["text"], c["x0"], c["top"]) for c in chars
                if c["size"] < body_size - 0.5 and in_body_region(c, body)]
       return body_text(body), footnote_entries(feet), marks
   ```
   Output per page: clean body text (footnotes REMOVED — V2 never did this,
   its chunks carry footnote noise), footnote entries `{marker, text}`, and
   marker positions in the body (char offsets after joining).
3. **Hierarchy parse of clean body text.** Reuse V2 heading regex (with the
   `N[`-prefix + ■-bullet fixes) for section/rule level. Below section level,
   parse with these patterns (anchored, ordered):
   ```
   subsection:   ^\((\d+[A-Z]?)\)\s          → kind=subsection num=1,2,4A
   clause:       ^\(([a-z]{1,3})\)\s         → kind=clause num=a,b,aa
   subclause:    ^\(([ivxlc]+)\)\s           → kind=subclause num=i,ii   (roman, only under a clause)
   proviso:      ^\s*(\d+\[)?Provided (that|further|also)   → kind=proviso
   explanation:  ^\s*(\d+\[)?Explanation(\s*\d*| [—.-])     → kind=explanation
   illustration: ^\s*Illustration                            → kind=illustration
   ```
   Build a tree: act → chapter → section → subsection → clause → subclause,
   with proviso/explanation/illustration attached to the nearest enclosing
   unit. Ambiguity rule: roman `(i)` vs clause `(i)` — roman only valid while
   inside a clause list; else it is a clause. Track char offsets throughout
   (they map footnote markers to nodes in S3 and pages for the viewer).
4. **node_id**: `{act}/s-{sec}` `.../ss-{n}` `.../cl-{a}` `.../prov-{k}` etc.
   Label: canonical citation ('Section 17(5)(d)'). Heading: from the heading
   line ('Apportionment of credit and blocked credits').
5. Guidance PDFs/HTML and judgments: NO hierarchy parse (V1 lesson — guidance
   quotes statute; heading-splitting manufactures fake provisions). They stay
   flat documents with the V2 masthead metadata. Judgments keep headnote +
   order windows (reuse V2 parser).

GATE (script `qa_s1.py`): per-act node counts within survey tolerances
(CGST Act 180-195 sections, CGST Rules 185-205, IGST 24-30, IGST Rules 2-10,
UTGST 24-31, Compensation 13-22, ConstAmdt 18-25); zero nodes with two section
headings in their span; every section's children concatenated ≡ section body
text (offset closure — this catches parse drift exactly); sample 10 sections,
eyeball tree structure printed as indented outline.

### S2 — Metadata (½ day)

WHY: identity metadata is regex-owned (V2 doctrine: one hallucinated date
corrupts as-of filtering forever).
HOW: copy V2's classifiers unchanged — `classify_instrument` (instrument_type,
instrument_no, notif_subtype, date-adjacent heuristic), `court_level_tag`,
`tax_family_tag`, edition detection. Populate `chunks` flat columns + Qdrant
payloads from them. The ~19 unclassifiable guidance files + 7 uncited cases go
through LLM extraction WITH literal-substring validation (S6 endpoint), stored
only if every extracted token appears verbatim in the source header.
GATE: classification rate ≥97% guidance, ≥99% judgments (survey numbers).

### S3 — Amendment timeline (2 days, high thesis value)

WHY: the user asks "Rule 36(4) in FY 2020-21"; the answer differs across three
notifications (20%→10%→5%). Plain-text footnotes cannot answer this; a
structured timeline can. Also fixes "why are versions merged" permanently.

HOW:
1. **Link markers to nodes.** From S1 you have footnote entries {marker, text}
   per page and marker char-positions in body text. A marker's node = the
   deepest node whose [char_start, char_end) contains the marker position.
   Attach to that node; also record section-level ancestor (timeline hangs on
   sections/rules; target_label records the deeper unit, e.g. 'sub-section (4)').
2. **Parse footnote text into events.** Patterns (from the actual book, all
   observed variants):
   ```
   (Inserted|Substituted|Omitted|Renumbered|Enforced)\s+(?:vide|by)\s+
   (?:s\.?\s*\d+ of )?(The [^,]+ Act, \d{4}|Notification No\.?\s*[\d/]+[-\s]*[A-Za-z .()]*|Finance Act[^,]*)
   [^.]*?(?:dated\s+(\d{2}[.\-/]\d{2}[.\-/]\d{4}))?
   [^.]*?(?:w\.e\.f\.?\s+(\d{2}[.\-/]\d{2}[.\-/]\d{4}))?
   ```
   plus prior text: `(?:prior to its (?:substitution|omission)[^:]*read as:?\s*[“"\[]?(.+))`
   → amend_type, instrument, instrument_date, effective_from, prev_text.
   Effective-from fallback order: explicit w.e.f. → notification date → Act
   enforcement date. Store the raw footnote in `description` always
   (provenance; parse failures degrade to note-only, never lost).
3. **Materialize versions.** For each section/rule node: sort its amendment
   events by effective_from. version 1 = original (effective_from = act
   commencement, usually 2017-07-01). Each event date closes the previous
   version (`effective_to = date - 1 day`) and opens the next. Version TEXT:
   - current version = clean book body text (`reconstruction='exact'`).
   - older version where the event carries `prev_text` for the changed unit:
     splice prev_text over that unit in the current text
     (`reconstruction='partial'`) — mark clearly.
   - older version without prev_text: current text + title_note
     (`reconstruction='note_only'`). NEVER silently present current text as
     historical — `title_note` must always say what changed and when.
   - Extra source: the 2022-edition PDFs (`download (1)/(2).pdf`) are full
     historical snapshots — diff their section text against 2025 to fill
     `prev_text` for amendments between editions (upgrade note_only→exact for
     the 2022-era versions).
4. **Chunks reference versions.** Current-version chunks are the default
   retrieval set (`excluded=0`); historical versions get chunks with
   `excluded=1` + effective ranges — reachable ONLY via as_of retrieval.

GATE (`qa_s3.py`): every footnote entry either parsed into an event or stored
note-only (zero dropped); spot-check Rule 36(4) timeline == known truth
(20% w.e.f. 09-10-2019 → 10% w.e.f. 01-01-2020 → 5% w.e.f. 01-01-2022);
Section 38 substitution (Ntf 29/2021? verify from book) present; version date
ranges non-overlapping and gap-free per node.

### S4 — Hierarchy chunks (1 day)

WHY: retrieval granularity ≠ LLM context granularity. Search wants small,
specific units (a clause about "motor vehicles" should match precisely); the
LLM wants the whole provision.

HOW:
- **Parent chunk** per section/rule/schedule VERSION: full text, role='parent'.
- **Child chunk** per subsection (and per clause when a subsection exceeds
  ~1200 chars; provisos/explanations ride with their unit unless themselves
  long). role='child', parent_chunk_id set, `path` filled
  ('CGST Act > Ch V > S 17 > (5) > (d)').
- Child TEXT = `"{label} — {section heading}. {unit text}"` — the label/header
  prefix is what makes a bare clause embeddable ("(d)..." alone is meaningless;
  this is your 'proposition needs its citation' requirement, solved
  structurally, without an LLM rewriting legal text).
- Tiny sections (< ~800 chars): parent only, no children.
- Guidance/judgments: keep V2 chunking (size-bounded windows; judgment
  headnote+order). Their "parent" = the document; `parent_chunk_id` links
  windows to the head chunk — enables the same expansion path.

GATE: children-of-parent concatenation covers parent text (≥95% chars, order
preserved); no child > 2000 chars; every child has parent_chunk_id.

### S5 — Store + FTS (½ day)

SQLite insert + incremental FTS (copy V2's fts_add_rows/fts_delete_rows).
Index children AND parents in FTS, but retrieval dedupes to the parent
(children win on precision, parent on recall — RRF handles both being present;
dedupe key = parent_chunk_id or self id).
GATE: FTS rowcount == chunks rowcount; `qa_metadata.py` (port from V2) ALL PASS.

### S6 — LLM enrichment (1 day code + GPU hours)

WHY: summary/keywords/questions bridge officer vocabulary ("ITC mismatch
2B vs 3B") to statutory language; `resolved_refs` spells out what pronouns and
"the said sub-section" mean; `aliases` catches colloquial names ("e-way bill
rule" → Rule 138). All are ADDITIVE retrieval surfaces — legal text itself is
never rewritten.

Endpoint (no rate limit, H100):
```python
import openai, json, asyncio
client = openai.OpenAI(
    base_url="https://api.jaypokale.me/v1",
    api_key="sk-gst-9otLBxFVjoXkLZ18xDt8Vnf5AmwU4oob")
MODEL = "Qwen/Qwen3.6-27B-FP8"

SCHEMA = {"type": "object", "properties": {
    "summary":   {"type": "string", "maxLength": 1200},
    "keywords":  {"type": "array", "items": {"type": "string"}, "maxItems": 12},
    "questions": {"type": "array", "items": {"type": "string"}, "maxItems": 2},
    "resolved_refs": {"type": "string", "maxLength": 600},
    "aliases":   {"type": "array", "items": {"type": "string"}, "maxItems": 6}},
 "required": ["summary", "keywords", "questions", "resolved_refs", "aliases"]}

def enrich(node_label, act_name, path, text):
    r = client.chat.completions.create(
        model=MODEL, temperature=0.2, max_tokens=700,
        response_format={"type": "json_schema",
                         "json_schema": {"name": "enrich", "schema": SCHEMA}},
        messages=[
          {"role": "system", "content":
           "You index ONE provision of Indian GST law for retrieval. "
           "resolved_refs: one or two sentences stating exactly which provision "
           "this is (use the provided path) and resolving any 'the said "
           "sub-section / this Act / said entry' style internal references to "
           "explicit citations. aliases: colloquial names tax officers use. "
           "STRICT: never mention a section/rule/notification number not "
           "literally present in the provided text or path."},
          {"role": "user", "content":
           f"PATH: {path}\nLABEL: {node_label}, {act_name}\nTEXT:\n{text[:6000]}"}])
    return json.loads(r.choices[0].message.content)
```
Rules (V2-proven, keep all):
- Enrich per SECTION for statute (children inherit parent enrichment fields;
  child `resolved_refs` generated per-child — it is the per-child value that
  matters), per CASE for judgments (~10k calls not 52k), per document for guidance.
- `validate_no_invention` (copy from V2, extend to the two new fields; allow
  refs present in `path`/`label` too) — reject → store un-enriched. Track
  rejection rate; expect LOWER than Qwen2.5-14B's.
- Idempotent + resumable: `WHERE enriched_at IS NULL` batches; concurrency
  8-16 (async or thread pool); checkpoint every 500.
- Pilot 100 → eyeball → full run.
GATE: rejection rate < 5%; spot-read 20 enrichments; zero invented citations
in a 200-sample `extract_refs` audit.

### S7 — Embeddings + Qdrant (½ day code + GPU hours)

Same-model invariant: bge-m3 (1024-dim, normalized) both sides.
Embed text per chunk:
```
"{title}. {path}. {resolved_refs} {summary} {keywords} {aliases} {questions} {text[:1500]}"
```
Children are the primary dense units (precise); parents also embedded (recall).
Export/import JSONL exactly like V2 (`export-embed` → GPU → `import-vectors`),
carrying `meta` (act, doc_type, tax_family, instrument_type, year, role,
version_current) into Qdrant payload. GPU embed script = V2's `gpu_embed.py`
(already forwards `meta`). If the H100 endpoint later exposes an embeddings
route, use it; until then bge-m3 via sentence-transformers on the GPU box.
GATE: vector count == exported line count; 10 sample cosine sanity queries.

### S8 — Retrieval (2-3 days)

**S8a Query understanding** (deterministic first, LLM only as fallback):
```python
@dataclass
class QueryPlan:
    acts: set[str]        # from query_act_filter (V2, reuse) — hard filter iff non-empty
    doc_types: set[str]   # intent: {'judgment'} | {'act','rule','schedule'} | {} = default mix
    as_of: str | None     # parsed year/date/FY ('FY 2020-21' → '2021-03-31')
    pins: list[str]       # act-qualified citation keys from extract_refs
    text: str             # cleaned query for BM25/dense
```
Intent rules: `judgments?|case law|precedent|ruling` → judgment-seeking;
`section|rule|provision|act` without case words → statute-seeking; both words →
both; neither → default (statute-led, judgments capped at 2 — V2 behavior).
`as on|as it existed|in FY|during 20xx` → as_of. This answers objective 2
exactly: asked for sections+judgments → only those doc_types retrieved.
Fallback for ambiguous phrasing: one Qwen call with guided_json
{intent, acts, as_of} — cache it; log disagreements with the rules to grow the
rule set.

**S8b Candidates:** FTS5 leg (denoised OR-bag, copy V2 `fts_query`) + dense
lanes (Qdrant payload-filtered by QueryPlan: acts, doc_types, tax_family;
statute lane pool 250 / judgment lane 100). RRF fuse (k=60). Pin rows injected
mid-pool (never forced rank-1 — V2 tested and reverted forcing).

**S8c Version select + parent expansion (the V3 signature moves):**
```python
def select_version(node, as_of):     # as_of None → current
    v = db.version_for(node, as_of or today())
    return v          # v.title_note carries '[as amended by ... w.e.f. ...]'

def expand(hit_chunk, plan):
    if hit_chunk.role == 'child':
        parent = db.chunk(hit_chunk.parent_chunk_id)
    else:
        parent = hit_chunk
    children = db.children(parent.id)          # ordered by seq
    text = parent.text if len(parent.text) < 12000 else \
           stitch(parent, children, around=hit_chunk, budget=12000)
    return Provision(label=parent.title, path=parent.path,
                     text=text, matched=hit_chunk.title,
                     timeline=db.timeline(parent.node_id),   # amendment events
                     version_note=parent_version.title_note)
```
Dedupe rule: multiple child hits of one section collapse to ONE provision
(best child rank wins the slot). Token budget: whole section if <12k chars,
else matched child ± siblings + always sub-section (1) (definitional head).
As_of set → expansion pulls the VERSION row's text instead of current, and the
answer title carries `title_note` (your "Titian containing amendment" ask).

**S8d Rerank:** CE (bge-reranker-v2-m3 remote; MiniLM fallback) on the statute
lane only, scored on CHILD text (precise), ordered blend CE⊕fused with
CE_W=2.25 + statute_blend_bonus + act_match_bonus — all V2 locked values.

**S8e Compose:** typed slots (guidance cap 2, judgment cap 2 default /
judgment-only intent → judgments fill all slots), pin-first seeding (V2 fix),
graph backfill for empty judgment slots. Output: typed `Hit` objects
```python
@dataclass
class Hit:
    kind: str                 # statute|guidance|judgment
    label: str; path: str     # display + grouping
    act: str; provision_num: str; instrument_no: str; court_level: str
    year: int; chunk_id: int; page_start: int
    version_note: str; text: str; expanded_text: str
    score: float
```
— the UI renders grouped reference cards from these; NO string-mashing
(fixes the citation-display mess structurally).

GATE: golden + holdout + new timeline.json + intent.json. Adopt only on:
golden R@5 ≥ 0.925, MRR ≥ 0.764, exact_citation = 1.000, timeline ≥ 0.9,
intent ≥ 0.95.

### S9 — Ongoing QA

`qa_all.py` runs qa_s1..s3 + qa_metadata + eval gates; run after EVERY ingest.
Log every retrieval (query, plan, hits) to a table — production telemetry =
future eval queries.

---

## 4. Ingestion order — user's proposal, corrected

User proposed: structure → metadata → timelines → chunks → enrichment →
embeddings → BM25 → store. Verdict: right spine, three corrections:

1. **Footnote extraction is INSIDE structure parsing (S1), not a later stage.**
   Footnotes must leave the body text before chunk boundaries are drawn, or
   they pollute chunks (V2's current state). Timeline PARSING (S3) then reads
   the already-separated entries.
2. **SQLite store is not last — it is the working store from S4 on.** FTS is
   built incrementally at insert (S5). Enrichment (S6) reads chunks from the
   DB and writes back. Only embeddings/Qdrant are genuinely last, because the
   embed text includes enrichment fields (enrich-after-embed would force a
   full re-embed).
3. **Eval harness comes zeroth, QA gate after every stage.** A pipeline
   without gates ships silent corruption.

Final order: S0 eval → S1 parse(+footnote split) → S2 metadata → S3 timeline +
versions → S4 chunks → S5 store+FTS → S6 enrich → S7 embed+Qdrant → S8
retrieval → S9 gates. Each stage idempotent + resumable (sha-skip per file,
`enriched_at IS NULL` batches).

---

## 5. Additional V3 improvements (ranked by value/effort)

1. **Query logging + weekly eval mining** (S9) — the only component that
   improves with use. Trivial to add, do it day one.
2. **Structured Hit objects end-to-end** — kills the reference-chip regex
   layer-cake in V1 chat (`_used_refs`) — the LLM cites `[chunk_id]`, the UI
   resolves labels from the Hit.
3. **Notification cross-linking**: amendments table stores instrument →
   resolve to the ingested notification chunk (citation_edges) — "what did
   Ntf 35/2021 change?" becomes answerable by graph hop.
4. **Definition-aware retrieval**: Section 2 definitions as individual child
   chunks (`s-2/def-'agent'`) with the defined term as the label — definitional
   queries ("who is an agent under GST") hit the exact clause.
5. **Multi-query expansion at search time** (cheap with the H100): rewrite the
   audit paragraph into 2-3 focused sub-queries (facts→provision phrasing),
   union candidates before RRF. Gate it — V2's doc2query at ingest already
   covers part of this.
6. **Colbert-style late-interaction or bge-m3 multi-vector** — only if the CE
   remains the latency bottleneck; not before gates pass.
7. **Guidance supersession chains**: corrigendum/amended circular links
   (masthead 'AS CORRECTED BY' regex) so superseded guidance is demoted, and
   the corrigendum shows as a sub-card of its parent.
8. **Snapshot diff harness**: any two editions of the bare law diffed at node
   level → auto-generates amendment events even where footnotes are silent.

## 6. Milestones / resume checklist (for Gemini or any successor)

- [ ] M0 `v3/gstrag3/` skeleton: config.py (copy V2 knobs, V3_ prefix,
      db `v3/data/app_v3.db`, collection `gst_chunks_v3`), db.py (DDL §2), S0 eval harness
- [ ] M1 S1 statute structure parse + qa_s1 green (offset closure!)
- [ ] M2 S2 metadata (copy V2 classifiers) + qa green
- [ ] M3 S3 amendments + versions + qa_s3 green (Rule 36(4) truth-check)
- [ ] M4 S4-S5 chunks + FTS + qa_metadata green
- [ ] M5 S6 enrichment pilot 100 → full (endpoint above) + validation audit
- [ ] M6 S7 embed export → GPU → Qdrant import (counts match)
- [ ] M7 S8 retriever + query planner; golden/holdout/timeline/intent gates
- [ ] M8 API (`/api/v3/search`, `/api/v3/provision/{node}?as_of=`), wire
      frontend reference cards from typed Hits
- [ ] M9 side-by-side V2 vs V3 on holdout; decommission V2 only on green

Estimated effort: ~2 weeks focused. Highest-risk stage: S1 footnote-zone
separation (PDF layout quirks — budget eyeball time; the s.44 page-flow
artifact shows extraction can lose text: verify offset closure per section).
