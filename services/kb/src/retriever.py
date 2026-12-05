"""M6 Knowledge Base (RAG) — hybrid BM25 + vector cosine retrieval with reranking."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from jobs.ingestion.pipeline import chunk_card, ingest_cards, load_snapshot
from schemas.models import EvidenceItem, IdeaCard, SearchFilters

_WORD = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset(
    """a an and are as at be been before but by can could do does for from has have
    how in into is it its may might more most no not of on or other our over same
    should so some such than that the their them then there these they this those
    to too under up very was we were what when where which while who will with would
    you your""".split()
)


def _tokens(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in STOPWORDS and len(w) >= 2]


def _char_ngrams(text: str, n: int = 3) -> list[str]:
    clean = re.sub(r"\s+", " ", text.lower()).strip()
    if len(clean) < n:
        return [clean] if clean else []
    return [clean[i : i + n] for i in range(len(clean) - n + 1)]


@dataclass
class IndexedChunk:
    evidence_id: str
    card_id: str
    quote: str
    source: str
    url: str
    niche_tags: list[str]
    published_at: str | None
    fetched_at: str | None
    search_text: str
    tokens: list[str]
    tf: Counter[str]
    vec: dict[str, float]


class HybridKnowledgeBase:
    """In-memory hybrid BM25 + vector cosine retriever with reranking."""

    def __init__(self, snapshot_path: Path | None = None) -> None:
        self.snapshot_path = snapshot_path
        self._cards: dict[str, IdeaCard] = {}
        self._chunks: list[IndexedChunk] = []
        self._df: Counter[str] = Counter()
        self._ngram_df: Counter[str] = Counter()
        self._postings: dict[str, list[tuple[int, float]]] = {}
        self._avg_len: float = 1.0
        self._last_ingested_at: str | None = None
        if snapshot_path is not None and snapshot_path.exists():
            self.load_cards(load_snapshot(snapshot_path))

    @property
    def card_count(self) -> int:
        return len(self._cards)

    @property
    def chunk_count(self) -> int:
        return len(self._chunks)

    def get_card(self, card_id: str) -> IdeaCard | None:
        return self._cards.get(card_id)

    def get_card_chunks(self, card_id: str) -> list[dict[str, Any]]:
        return [
            {
                "evidence_id": c.evidence_id,
                "card_id": c.card_id,
                "quote": c.quote,
                "source": c.source,
                "url": c.url,
            }
            for c in self._chunks
            if c.card_id == card_id
        ]

    def ingest(self, cards: list[IdeaCard]) -> dict[str, int]:
        merged, _raw_chunks, stats = ingest_cards(cards, existing=list(self._cards.values()))
        self.load_cards(merged)
        return {
            "added": stats.added,
            "dropped_duplicates": stats.dropped_duplicates,
            "total_cards": stats.total_cards,
            "total_chunks": stats.total_chunks,
        }

    def load_cards(self, cards: list[IdeaCard]) -> None:
        self._cards = {card.id: card for card in cards}
        raw_items: list[tuple[IdeaCard, dict[str, Any]]] = []
        for card in cards:
            for chunk in chunk_card(card):
                raw_items.append((card, chunk))

        self._df = Counter()
        self._ngram_df = Counter()
        tokenized: list[tuple[IdeaCard, dict[str, Any], str, list[str], list[str]]] = []
        for card, chunk in raw_items:
            search_text = f"{card.name} {card.problem} {card.summary} {chunk['quote']}"
            toks = _tokens(search_text)
            grams = _char_ngrams(search_text, n=3)
            self._df.update(set(toks))
            self._ngram_df.update(set(grams))
            tokenized.append((card, chunk, search_text, toks, grams))

        total_docs = max(1, len(tokenized))
        self._avg_len = sum(len(item[3]) for item in tokenized) / total_docs

        chunks: list[IndexedChunk] = []
        postings: dict[str, list[tuple[int, float]]] = {}
        for idx, (_card, chunk, search_text, toks, grams) in enumerate(tokenized):
            tf = Counter(toks)
            # Vector representation blends sublinear word TF-IDF + char 3-gram TF-IDF
            weighted: dict[str, float] = {}
            for term, freq in tf.items():
                idf = math.log((1 + total_docs) / (1 + self._df[term])) + 1.0
                weighted[f"w:{term}"] = (1.0 + math.log(freq)) * idf
            for gram, freq in Counter(grams).items():
                idf = math.log((1 + total_docs) / (1 + self._ngram_df[gram])) + 1.0
                weighted[f"g:{gram}"] = 0.35 * (1.0 + math.log(freq)) * idf
            norm = math.sqrt(sum(v * v for v in weighted.values())) or 1.0
            vec = {k: v / norm for k, v in weighted.items()}
            for key, val in vec.items():
                postings.setdefault(key, []).append((idx, val))

            chunks.append(
                IndexedChunk(
                    evidence_id=str(chunk["evidence_id"]),
                    card_id=str(chunk["card_id"]),
                    quote=str(chunk["quote"]),
                    source=str(chunk["source"]),
                    url=str(chunk["url"]),
                    niche_tags=list(chunk["niche_tags"]),
                    published_at=chunk["published_at"],
                    fetched_at=chunk["fetched_at"],
                    search_text=search_text,
                    tokens=toks,
                    tf=tf,
                    vec=vec,
                )
            )
        self._chunks = chunks
        self._postings = postings
        self._last_ingested_at = datetime.now(timezone.utc).isoformat()

    def _query_vector(self, query: str) -> dict[str, float]:
        total_docs = max(1, len(self._chunks))
        q_toks = _tokens(query)
        q_grams = _char_ngrams(query, n=3)
        weighted: dict[str, float] = {}
        for term, freq in Counter(q_toks).items():
            idf = math.log((1 + total_docs) / (1 + self._df.get(term, 0))) + 1.0
            weighted[f"w:{term}"] = (1.0 + math.log(freq)) * idf
        for gram, freq in Counter(q_grams).items():
            idf = math.log((1 + total_docs) / (1 + self._ngram_df.get(gram, 0))) + 1.0
            weighted[f"g:{gram}"] = 0.35 * (1.0 + math.log(freq)) * idf
        norm = math.sqrt(sum(v * v for v in weighted.values())) or 1.0
        return {k: v / norm for k, v in weighted.items()}

    def _bm25(self, q_tokens: list[str], chunk: IndexedChunk, k1: float = 1.5, b: float = 0.75) -> float:
        total_docs = max(1, len(self._chunks))
        doc_len = len(chunk.tokens)
        score = 0.0
        for term in q_tokens:
            freq = chunk.tf.get(term, 0)
            if freq == 0:
                continue
            df = self._df.get(term, 0)
            idf = math.log((total_docs - df + 0.5) / (df + 0.5) + 1.0)
            denom = freq + k1 * (1.0 - b + b * (doc_len / max(1.0, self._avg_len)))
            score += idf * ((freq * (k1 + 1.0)) / denom)
        return score

    @staticmethod
    def _matches_filters(chunk: IndexedChunk, filters: SearchFilters) -> bool:
        if filters.source and chunk.source.lower() != filters.source.strip().lower():
            return False
        if filters.niche:
            wanted = filters.niche.strip().lower()
            if wanted not in {tag.lower() for tag in chunk.niche_tags}:
                return False
        date_val = chunk.published_at or chunk.fetched_at or ""
        if filters.after and (not date_val or date_val < filters.after):
            return False
        if filters.before and (not date_val or date_val > filters.before):
            return False
        return True

    def search(
        self,
        query: str,
        *,
        filters: SearchFilters | None = None,
        limit: int = 10,
        mode: Literal["bm25", "vector", "hybrid"] = "hybrid",
    ) -> list[EvidenceItem]:
        flt = filters or SearchFilters()
        has_filters = any((flt.source, flt.niche, flt.after, flt.before))
        q_tokens = _tokens(query)
        q_vec = self._query_vector(query)
        q_lower = query.strip().lower()

        vec_scores: dict[int, float] = {}
        for key, q_val in q_vec.items():
            for chunk_idx, doc_val in self._postings.get(key, ()):
                vec_scores[chunk_idx] = vec_scores.get(chunk_idx, 0.0) + q_val * doc_val

        candidate_indices = list(vec_scores.keys()) if vec_scores else list(range(len(self._chunks)))
        if has_filters:
            candidate_indices = [
                idx for idx in candidate_indices if self._matches_filters(self._chunks[idx], flt)
            ]
        if not candidate_indices:
            return []

        bm25_raw = [self._bm25(q_tokens, self._chunks[idx]) for idx in candidate_indices]
        max_bm25 = max(bm25_raw) if bm25_raw else 1.0
        if max_bm25 <= 0:
            max_bm25 = 1.0

        scored: list[tuple[float, IndexedChunk]] = []
        for pos, chunk_idx in enumerate(candidate_indices):
            chunk = self._chunks[chunk_idx]
            bm25_norm = bm25_raw[pos] / max_bm25
            vec_sim = vec_scores.get(chunk_idx, 0.0)
            if mode == "bm25":
                final = bm25_norm
            elif mode == "vector":
                final = vec_sim
            else:
                phrase_boost = 0.25 if q_lower and q_lower in chunk.search_text.lower() else 0.0
                coverage = (
                    len(set(q_tokens) & set(chunk.tokens)) / len(set(q_tokens))
                    if q_tokens
                    else 0.0
                )
                final = 0.50 * bm25_norm + 0.35 * vec_sim + 0.15 * coverage + phrase_boost
            scored.append((final, chunk))

        scored.sort(key=lambda pair: (-pair[0], pair[1].evidence_id))

        # Deduplicate by card_id at the top results so diverse cards surface first
        results: list[EvidenceItem] = []
        seen_cards: set[str] = set()
        for score_val, chunk in scored:
            if chunk.card_id in seen_cards:
                continue
            seen_cards.add(chunk.card_id)
            results.append(
                EvidenceItem(
                    evidence_id=chunk.evidence_id,
                    card_id=chunk.card_id,
                    quote=chunk.quote,
                    source=chunk.source,
                    url=chunk.url,
                    retrieved_at=chunk.fetched_at or chunk.published_at,
                    score=round(float(score_val), 4),
                )
            )
            if len(results) >= limit:
                break
        return results

    def freshness(self) -> dict[str, Any]:
        by_source: Counter[str] = Counter()
        by_niche: Counter[str] = Counter()
        dates: list[str] = []
        for card in self._cards.values():
            by_source[card.source] += 1
            for tag in card.niche_tags:
                by_niche[tag] += 1
            if card.published_at:
                dates.append(card.published_at)
        dates.sort()
        return {
            "status": "ok" if self._cards else "empty",
            "fixture": False,
            "cards": len(self._cards),
            "chunks": len(self._chunks),
            "sources": dict(sorted(by_source.items())),
            "niches": dict(sorted(by_niche.items())),
            "oldest_published_at": dates[0] if dates else None,
            "newest_published_at": dates[-1] if dates else None,
            "indexed_at": self._last_ingested_at,
        }
