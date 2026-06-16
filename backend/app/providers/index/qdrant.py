"""Qdrant ANN index — semantic leg at corpus scale (idea.txt §1, T8).

sqlite-vec is a brute-force scan: fine at ~1k chunks, seconds-per-query at the
17,662-judgment corpus (~150k × 1024-dim). Qdrant serves the same vectors over
HNSW with bounded query latency. Adopted through the config seam built in P0
(vector_index="qdrant"); the retriever calls get_vector_index().search()
unchanged — same (section_id, score) contract as SqliteVecIndex.

Point identity: primary vectors use point_id == gst_sections.id and carry a
{"section_id": id} payload, so search resolves to the parent section exactly
like the sqlite-vec child→parent collapse. Distance = COSINE (bge-m3 vectors are
L2-normalized), so a higher score is better; the retriever fuses by RANK, so the
score scale is irrelevant as long as the list is best-first.
"""
from __future__ import annotations

from ...config import settings


class QdrantIndex:
    """Vector search returning (section_id, score) ranked best-first."""

    def __init__(self) -> None:
        self.url = settings.qdrant_url
        self.collection = settings.qdrant_collection
        self.dim = settings.embed_dim
        self._client = None

    def _c(self):
        if self._client is None:
            from qdrant_client import QdrantClient
            self._client = QdrantClient(url=self.url, timeout=30.0)
        return self._client

    def ensure_collection(self) -> None:
        from qdrant_client.models import Distance, PayloadSchemaType, VectorParams
        c = self._c()
        names = {col.name for col in c.get_collections().collections}
        if self.collection not in names:
            c.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=self.dim, distance=Distance.COSINE),
            )
        # Keyword index on doc_type powers the typed-lane filter (T8.5): a
        # statute query must not draw judgment vectors and vice versa.
        try:
            c.create_payload_index(self.collection, field_name="doc_type",
                                   field_schema=PayloadSchemaType.KEYWORD)
        except Exception:
            pass  # already indexed

    def _filter(self, judgments: bool | None):
        """judgments: None=all, True=only judgments, False=exclude judgments."""
        if judgments is None:
            return None
        from qdrant_client.models import (FieldCondition, Filter, MatchValue)
        cond = FieldCondition(key="doc_type", match=MatchValue(value="judgment"))
        return Filter(must=[cond]) if judgments else Filter(must_not=[cond])

    def search(self, query_vec: list[float], limit: int,
               judgments: bool | None = None) -> list[tuple[int, float]]:
        if not query_vec:
            return []
        try:
            # Over-fetch then collapse to the best hit per section (a section may
            # carry primary + body-window child vectors), mirroring sqlite_vec.
            res = self._c().query_points(
                collection_name=self.collection,
                query=query_vec,
                query_filter=self._filter(judgments),
                limit=limit * 4,
                with_payload=True,
            )
            hits = res.points
        except Exception as exc:
            print(f"[qdrant] search failed: {exc}")
            return []
        best: dict[int, float] = {}
        for h in hits:
            sid = int((h.payload or {}).get("section_id", h.id))
            if sid not in best or h.score > best[sid]:
                best[sid] = float(h.score)
        ranked = sorted(best.items(), key=lambda kv: kv[1], reverse=True)[:limit]
        return [(sid, score) for sid, score in ranked]

    def upsert(self, items: list[tuple], batch: int = 512) -> int:
        """items = [(point_id, vector, section_id[, doc_type])]. point_id ==
        section_id for primaries. doc_type (optional, default 'act') powers the
        typed-lane filter; pass it so statute/judgment queries stay separated."""
        from qdrant_client.models import PointStruct
        self.ensure_collection()
        c = self._c()
        n = 0
        buf: list = []
        for it in items:
            pid, vec, sid = it[0], it[1], it[2]
            dt = it[3] if len(it) > 3 else "act"
            buf.append(PointStruct(id=int(pid), vector=list(vec),
                                   payload={"section_id": int(sid), "doc_type": dt}))
            if len(buf) >= batch:
                c.upsert(collection_name=self.collection, points=buf)
                n += len(buf)
                buf = []
        if buf:
            c.upsert(collection_name=self.collection, points=buf)
            n += len(buf)
        return n

    def count(self) -> int:
        try:
            return self._c().count(self.collection, exact=True).count
        except Exception:
            return 0

    def reset(self) -> None:
        c = self._c()
        try:
            c.delete_collection(self.collection)
        except Exception:
            pass
        self.ensure_collection()
