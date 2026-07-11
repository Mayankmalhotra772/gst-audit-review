"""Qdrant dense index — V2 collection (gst_chunks_v2), typed-lane payload
filter on doc_type. point_id == chunks.id; multi-point-per-chunk collapses to
best score per chunk."""
from __future__ import annotations

from ..config import settings


class QdrantIndex:
    def __init__(self) -> None:
        self.collection = settings.qdrant_collection
        self.dim = settings.embed_dim
        self._client = None

    def _c(self):
        if self._client is None:
            from qdrant_client import QdrantClient
            if settings.qdrant_url.startswith("http"):
                self._client = QdrantClient(url=settings.qdrant_url, timeout=30.0)
            else:
                self._client = QdrantClient(path=settings.qdrant_url)
        return self._client


    def ensure_collection(self) -> None:
        from qdrant_client.models import Distance, PayloadSchemaType, VectorParams
        c = self._c()
        names = {col.name for col in c.get_collections().collections}
        if self.collection not in names:
            c.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=self.dim, distance=Distance.COSINE))
        for field in ("doc_type", "act", "tax_family", "instrument_type"):
            try:
                c.create_payload_index(self.collection, field_name=field,
                                       field_schema=PayloadSchemaType.KEYWORD)
            except Exception:
                pass

    def _filter(self, judgments: bool | None, acts: set[str] | None = None,
                exclude_legacy: bool = True):
        """2026-07-10 metadata filters: `acts` restricts the statute lane to
        explicitly-named act families; legacy (pre-GST) case law is excluded
        unless the query asks for it. Old points without the payload fields
        match `must_not` conditions vacuously — back-compatible."""
        from qdrant_client.models import (FieldCondition, Filter, MatchAny,
                                          MatchValue)
        must, must_not = [], []
        if judgments is not None:
            cond = FieldCondition(key="doc_type", match=MatchValue(value="judgment"))
            (must if judgments else must_not).append(cond)
        if acts:
            must.append(FieldCondition(key="act", match=MatchAny(any=sorted(acts))))
        if judgments and exclude_legacy:
            must_not.append(FieldCondition(
                key="tax_family", match=MatchValue(value="legacy")))
        if not must and not must_not:
            return None
        return Filter(must=must or None, must_not=must_not or None)

    def search(self, query_vec: list[float], limit: int,
               judgments: bool | None = None, acts: set[str] | None = None,
               exclude_legacy: bool = True) -> list[tuple[int, float]]:
        if not query_vec:
            return []
        try:
            res = self._c().query_points(
                collection_name=self.collection, query=query_vec,
                query_filter=self._filter(judgments, acts, exclude_legacy),
                limit=limit * 2, with_payload=True)
            hits = res.points
        except Exception as exc:
            print(f"[qdrant] search failed: {exc}")
            return []
        best: dict[int, float] = {}
        for h in hits:
            cid = int((h.payload or {}).get("chunk_id", h.id))
            if cid not in best or h.score > best[cid]:
                best[cid] = float(h.score)
        ranked = sorted(best.items(), key=lambda kv: kv[1], reverse=True)[:limit]
        return ranked

    def upsert(self, items: list[tuple], batch: int = 512) -> int:
        """items = [(point_id, vector, chunk_id, doc_type)] or
        [(point_id, vector, chunk_id, doc_type, extra_payload_dict)] — the
        5th element carries the 2026-07-10 metadata (act, tax_family,
        instrument_type, year, …)."""
        from qdrant_client.models import PointStruct
        self.ensure_collection()
        c = self._c()
        n = 0
        buf: list = []
        for item in items:
            pid, vec, cid, dt = item[0], item[1], item[2], item[3]
            payload = {"chunk_id": int(cid), "doc_type": dt}
            if len(item) > 4 and isinstance(item[4], dict):
                payload.update({k: v for k, v in item[4].items()
                                if v not in ("", None, 0)})
            buf.append(PointStruct(id=int(pid), vector=list(vec),
                                   payload=payload))
            if len(buf) >= batch:
                c.upsert(collection_name=self.collection, points=buf)
                n += len(buf); buf = []
        if buf:
            c.upsert(collection_name=self.collection, points=buf)
            n += len(buf)
        return n

    def count(self) -> int:
        try:
            return self._c().count(self.collection, exact=True).count
        except Exception:
            return 0
