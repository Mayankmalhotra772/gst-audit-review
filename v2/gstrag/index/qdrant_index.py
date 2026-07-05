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
        try:
            c.create_payload_index(self.collection, field_name="doc_type",
                                   field_schema=PayloadSchemaType.KEYWORD)
        except Exception:
            pass

    def _filter(self, judgments: bool | None):
        if judgments is None:
            return None
        from qdrant_client.models import FieldCondition, Filter, MatchValue
        cond = FieldCondition(key="doc_type", match=MatchValue(value="judgment"))
        return Filter(must=[cond]) if judgments else Filter(must_not=[cond])

    def search(self, query_vec: list[float], limit: int,
               judgments: bool | None = None) -> list[tuple[int, float]]:
        if not query_vec:
            return []
        try:
            res = self._c().query_points(
                collection_name=self.collection, query=query_vec,
                query_filter=self._filter(judgments), limit=limit * 2,
                with_payload=True)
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
        """items = [(point_id, vector, chunk_id, doc_type)]."""
        from qdrant_client.models import PointStruct
        self.ensure_collection()
        c = self._c()
        n = 0
        buf: list = []
        for pid, vec, cid, dt in items:
            buf.append(PointStruct(id=int(pid), vector=list(vec),
                                   payload={"chunk_id": int(cid), "doc_type": dt}))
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
