"""Embedding backend supporting local bge-small (fastembed), OpenAI, and deterministic offline fallback."""
import hashlib
import logging
import os
import re
from typing import List
import httpx
import numpy as np
from api.config import settings

logger = logging.getLogger("regwatch.embeddings")

_FASTEMBED_MODEL = None
_FASTEMBED_FAILED = False


def _deterministic_embed(text: str, dim: int = 384) -> np.ndarray:
    """Deterministic unit-normalized semantic hashing using word unigrams, bigrams, and char 4-grams."""
    vec = np.zeros(dim, dtype=np.float32)
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    features: List[str] = []
    for i, tok in enumerate(tokens):
        features.append(f"w:{tok}")
        if i + 1 < len(tokens):
            features.append(f"bg:{tok}_{tokens[i + 1]}")
        if len(tok) >= 4:
            for j in range(len(tok) - 3):
                features.append(f"c4:{tok[j:j + 4]}")

    if not features:
        vec[0] = 1.0
        return vec

    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, "little")
        idx = h % dim
        sign = 1.0 if ((h >> 63) & 1) == 0 else -1.0
        weight = 1.5 if feat.startswith("w:") else (1.2 if feat.startswith("bg:") else 0.5)
        vec[idx] += sign * weight

    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec


def _get_fastembed_model():
    global _FASTEMBED_MODEL, _FASTEMBED_FAILED
    if _FASTEMBED_FAILED or os.getenv("REGWATCH_OFFLINE_EMBEDDINGS") == "1":
        return None
    if _FASTEMBED_MODEL is None:
        try:
            from fastembed import TextEmbedding

            _FASTEMBED_MODEL = TextEmbedding(model_name=settings.local_embedding_model)
            logger.info("Loaded local fastembed model: %s", settings.local_embedding_model)
        except Exception as exc:
            logger.warning("Fastembed unavailable (%s); using deterministic local semantic-hash embeddings", exc)
            _FASTEMBED_FAILED = True
            return None
    return _FASTEMBED_MODEL


def embed_texts(texts: List[str]) -> np.ndarray:
    """Return L2-normalized float32 embeddings of shape (N, D)."""
    if not texts:
        return np.zeros((0, settings.embedding_dim), dtype=np.float32)

    if settings.embeddings == "openai" and settings.openai_api_key and not settings.openai_api_key.startswith("your-"):
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={"model": "text-embedding-3-small", "input": texts},
                )
                resp.raise_for_status()
                data = resp.json()["data"]
                arr = np.array([item["embedding"] for item in data], dtype=np.float32)
                norms = np.linalg.norm(arr, axis=1, keepdims=True)
                norms[norms == 0] = 1.0
                return arr / norms
        except Exception as exc:
            logger.warning("OpenAI embedding call failed (%s); falling back to local embeddings", exc)

    model = _get_fastembed_model()
    if model is not None:
        try:
            vecs = list(model.embed(texts))
            arr = np.array(vecs, dtype=np.float32)
            norms = np.linalg.norm(arr, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            return arr / norms
        except Exception as exc:
            logger.warning("Local fastembed inference failed (%s); using deterministic fallback", exc)

    arr = np.stack([_deterministic_embed(t, settings.embedding_dim) for t in texts], axis=0)
    return arr.astype(np.float32)


def vec_to_bytes(vec: np.ndarray) -> bytes:
    return vec.astype(np.float32).tobytes()


def bytes_to_vec(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)
