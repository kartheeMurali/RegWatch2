"""FAISS vector store + hybrid dense/lexical retrieval for policies, controls, and clauses."""
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple
import faiss
import numpy as np
from sqlalchemy.orm import Session
from api.config import settings
from api.embeddings import bytes_to_vec, embed_texts, vec_to_bytes
from api.models import Clause, Control, Policy

logger = logging.getLogger("regwatch.vector_store")

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "shall", "must",
    "will", "all", "any", "are", "not", "within", "every", "under", "such", "their",
    "other", "than", "using", "across", "least", "have", "been", "prior", "where",
}


def _tokenize(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9]+", text.lower())
        if len(tok) > 2 and tok not in STOPWORDS
    }


class VectorIndexManager:
    """Manages persistent FAISS index on disk alongside item metadata."""

    def __init__(self, index_path: str | None = None):
        self.index_path = Path(index_path or settings.faiss_index_path)
        self.meta_path = self.index_path.with_suffix(".meta.json")
        self.index: faiss.IndexFlatIP | None = None
        self.metadata: List[Dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        if self.index_path.exists() and self.meta_path.exists():
            try:
                self.index = faiss.read_index(str(self.index_path))
                self.metadata = json.loads(self.meta_path.read_text(encoding="utf-8"))
                return
            except Exception as exc:
                logger.warning("Failed to load FAISS index (%s); rebuilding", exc)
        self.index = None
        self.metadata = []

    def _save(self) -> None:
        if self.index is None:
            return
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(self.index_path))
        self.meta_path.write_text(json.dumps(self.metadata), encoding="utf-8")

    def rebuild_from_db(self, db: Session) -> None:
        """Rebuild the unified FAISS index from all embedded policies, controls, and clauses."""
        vectors: List[np.ndarray] = []
        meta: List[Dict[str, Any]] = []

        policies = db.query(Policy).all()
        need_policy_embed = [p for p in policies if not p.embedding]
        if need_policy_embed:
            embs = embed_texts([f"{p.policy_code} {p.section} {p.title}: {p.text}" for p in need_policy_embed])
            for p, v in zip(need_policy_embed, embs):
                p.embedding = vec_to_bytes(v)
            db.flush()

        for p in policies:
            if p.embedding:
                vectors.append(bytes_to_vec(p.embedding))
                meta.append({
                    "kind": "policy",
                    "id": p.id,
                    "code": p.policy_code,
                    "section": p.section,
                    "title": p.title,
                    "owner": p.owner,
                    "text": f"{p.title}. {p.text}",
                })

        controls = db.query(Control).all()
        need_ctrl_embed = [c for c in controls if not c.embedding]
        if need_ctrl_embed:
            embs = embed_texts([f"{c.control_code} {c.system} {c.frequency}: {c.description}" for c in need_ctrl_embed])
            for c, v in zip(need_ctrl_embed, embs):
                c.embedding = vec_to_bytes(v)
            db.flush()

        for c in controls:
            if c.embedding:
                vectors.append(bytes_to_vec(c.embedding))
                meta.append({
                    "kind": "control",
                    "id": c.id,
                    "code": c.control_code,
                    "system": c.system,
                    "owner": c.owner,
                    "frequency": c.frequency,
                    "text": f"{c.description} (System: {c.system}, Frequency: {c.frequency})",
                })

        clauses = db.query(Clause).all()
        for cl in clauses:
            if cl.embedding:
                vectors.append(bytes_to_vec(cl.embedding))
                meta.append({
                    "kind": "clause",
                    "id": cl.id,
                    "doc_id": cl.doc_id,
                    "code": cl.clause_ref,
                    "text": cl.text,
                })

        if not vectors:
            self.index = faiss.IndexFlatIP(settings.embedding_dim)
            self.metadata = []
            self._save()
            return

        mat = np.stack(vectors, axis=0).astype(np.float32)
        dim = mat.shape[1]
        self.index = faiss.IndexFlatIP(dim)
        self.index.add(mat)
        self.metadata = meta
        self._save()
        logger.info("FAISS index rebuilt with %d vectors (dim=%d)", len(meta), dim)

    def hybrid_search_policies_controls(
        self,
        query_text: str,
        top_k: int | None = None,
        rerank_k: int | None = None,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Hybrid retrieval:
        1) FAISS top-k over policies and controls
        2) Token overlap filter + combined rerank to top rerank_k
        Returns (top_policies, top_controls).
        """
        top_k = top_k or settings.retrieval_top_k
        rerank_k = rerank_k or settings.rerank_top_k

        if self.index is None or not self.metadata:
            return [], []

        q_vec = embed_texts([query_text]).astype(np.float32)
        if q_vec.shape[1] != self.index.d:
            return [], []

        search_n = min(len(self.metadata), max(top_k * 4, 40))
        scores, indices = self.index.search(q_vec, search_n)

        q_tokens = _tokenize(query_text)
        policy_candidates: List[Dict[str, Any]] = []
        control_candidates: List[Dict[str, Any]] = []

        for raw_score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self.metadata):
                continue
            item = dict(self.metadata[idx])
            if item["kind"] not in ("policy", "control"):
                continue
            item_tokens = _tokenize(item["text"])
            overlap = len(q_tokens & item_tokens) / max(1, len(q_tokens))
            dense_norm = max(0.0, min(1.0, float((raw_score + 1.0) / 2.0) if raw_score < 0 else float(raw_score)))
            hybrid_score = round(0.65 * dense_norm + 0.35 * min(1.0, overlap * 1.8), 4)
            item["dense_score"] = round(dense_norm, 4)
            item["overlap_score"] = round(overlap, 4)
            item["hybrid_score"] = hybrid_score
            if item["kind"] == "policy":
                policy_candidates.append(item)
            else:
                control_candidates.append(item)

        policy_candidates = sorted(policy_candidates, key=lambda x: x["dense_score"], reverse=True)[:top_k]
        control_candidates = sorted(control_candidates, key=lambda x: x["dense_score"], reverse=True)[:top_k]

        top_policies = sorted(policy_candidates, key=lambda x: x["hybrid_score"], reverse=True)[:rerank_k]
        top_controls = sorted(control_candidates, key=lambda x: x["hybrid_score"], reverse=True)[:rerank_k]
        return top_policies, top_controls
