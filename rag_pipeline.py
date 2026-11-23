import hashlib
import json
import os
import re
from io import BytesIO

import faiss
import streamlit as st
import numpy as np
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer, CrossEncoder

try:
    from rank_bm25 import BM25Okapi
except ImportError:  # BM25 optional: app falls back to simple keyword overlap
    BM25Okapi = None


EMBEDDING_MODEL = "all-MiniLM-L6-v2"
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

MAX_CHUNK_SIZE = 500
CHUNK_OVERLAP = 60

DEFAULT_TOP_K = 5
DEFAULT_MIN_SCORE = 0.25

# Remove contents pages / practice-question lists from the index.
# Set to False to compare results with and without the filter.
FILTER_BOILERPLATE = True

# Cross-encoder scores below this are treated as irrelevant.
# Chosen from observed scores (relevant: > -1.5, irrelevant: < -2.5).
RERANK_MIN_SCORE = -2.0

# Neighbor chunk expansion (fixes lists broken across chunks).
EXPAND_TOP_N = 3
NEIGHBOR_WINDOW = 1

# Disk persistence
CACHE_VERSION = "v2"
CACHE_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    ".index_cache"
)


# --------------------------------------------------
# MODELS
# --------------------------------------------------

@st.cache_resource
def load_model():
    """Load and cache the sentence-transformer model."""
    return SentenceTransformer(EMBEDDING_MODEL)


@st.cache_resource
def load_reranker():
    """Load and cache the cross-encoder reranker (downloads ~80 MB once)."""
    return CrossEncoder(RERANKER_MODEL)


def bm25_available():
    return BM25Okapi is not None


# --------------------------------------------------
# PDF / TEXT HELPERS
# --------------------------------------------------

def normalize_pdf_bytes(value):
    """Convert supported PDF payload formats into bytes."""

    if isinstance(value, bytes):
        return value

    if isinstance(value, bytearray):
        return bytes(value)

    if isinstance(value, (list, tuple)):

        if len(value) == 1 and isinstance(
            value[0], (bytes, bytearray)
        ):
            return bytes(value[0])

        if value and all(
            isinstance(item, int) and 0 <= item <= 255
            for item in value
        ):
            return bytes(value)

    raise TypeError(
        f"Invalid PDF data format: {type(value).__name__}. "
        "Expected PDF bytes."
    )


def clean_text(text):
    """Normalize extracted PDF text."""
    if not text:
        return ""

    text = text.replace("\x00", " ")
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def split_long_sentence(sentence, max_chunk_size):
    """Split oversized sentences without losing their words."""

    words = sentence.split()
    pieces = []
    current = ""

    for word in words:

        # Handle a single unusually long word.
        if len(word) > max_chunk_size:

            if current:
                pieces.append(current)
                current = ""

            for start in range(0, len(word), max_chunk_size):
                pieces.append(
                    word[start:start + max_chunk_size]
                )

            continue

        candidate = f"{current} {word}".strip()

        if len(candidate) <= max_chunk_size:
            current = candidate
        else:
            if current:
                pieces.append(current)

            current = word

    if current:
        pieces.append(current)

    return pieces


def recursive_split_text(
    text,
    max_chunk_size=MAX_CHUNK_SIZE,
    overlap=CHUNK_OVERLAP
):
    """
    Split text into sentence-aware chunks with character overlap.
    """

    if not text:
        return []

    if max_chunk_size <= 0:
        raise ValueError("max_chunk_size must be positive.")

    overlap = max(0, min(overlap, max_chunk_size // 2))

    sentences = re.split(
        r"(?<=[.!?])\s+",
        text.strip()
    )

    segments = []

    for sentence in sentences:

        sentence = sentence.strip()

        if not sentence:
            continue

        if len(sentence) <= max_chunk_size:
            segments.append(sentence)
        else:
            segments.extend(
                split_long_sentence(
                    sentence,
                    max_chunk_size
                )
            )

    chunks = []
    current = ""

    for segment in segments:

        candidate = f"{current} {segment}".strip()

        if len(candidate) <= max_chunk_size:
            current = candidate
            continue

        if current:
            chunks.append(current)

        tail = ""

        if current and overlap > 0:
            tail = current[-overlap:]

            if " " in tail:
                tail = tail.split(" ", 1)[1]

        # Avoid creating an oversized chunk after overlap.
        if len(tail) + len(segment) + 1 > max_chunk_size:
            tail = ""

        current = f"{tail} {segment}".strip()

        if len(current) > max_chunk_size:
            current = segment[:max_chunk_size]

    if current:
        chunks.append(current)

    return chunks


# --------------------------------------------------
# BOILERPLATE DETECTION
# --------------------------------------------------

# "1. What", "12. Name" ... (number, dot, space, capital letter)
NUMBERED_ITEM = re.compile(r"(?<![\d.])\d{1,2}\.\s+(?=[A-Z])")


def is_boilerplate_chunk(text):
    """
    Heuristic: detect table-of-contents chunks and practice-question lists.

    These chunks repeat the wording of real topics, so they match many
    queries without containing any answer.

    1. Many numbered items AND several question marks  -> question list.
    2. Many numbered items AND a 'Contents' heading    -> contents list.

    Limitation: a document that is genuinely a numbered Q&A list could
    be filtered. Set FILTER_BOILERPLATE = False to disable.
    """

    markers = len(NUMBERED_ITEM.findall(text))

    if markers < 5:
        return False

    if text.count("?") >= 2:
        return True

    if re.search(r"\bcontents\b", text[:150], flags=re.IGNORECASE):
        return True

    return False


# --------------------------------------------------
# TOKENIZATION / BM25
# --------------------------------------------------

STOP_WORDS = {
    "the", "is", "are", "was", "were", "a", "an",
    "and", "or", "of", "to", "in", "on", "at",
    "for", "from", "with", "by", "what", "when",
    "where", "who", "how", "why", "which",
    "about", "does", "do", "did", "can",
    "could", "would", "should", "please",
    "tell", "me", "give", "show", "explain",
    "it", "its", "this", "that", "these",
    "those", "their", "there", "they"
}


def tokenize(text):
    """Extract useful lowercase terms (set) for lexical matching."""

    words = re.findall(
        r"[a-zA-Z0-9]+",
        text.lower()
    )

    return {
        word for word in words
        if word not in STOP_WORDS and len(word) > 1
    }


def bm25_tokens(text):
    """Token LIST (keeps repeats, needed for BM25 term frequency)."""

    words = re.findall(
        r"[a-zA-Z0-9]+",
        text.lower()
    )

    return [
        word for word in words
        if word not in STOP_WORDS and len(word) > 1
    ]


def build_bm25(chunks):
    """Build a BM25 index over chunks (None if unavailable)."""

    if BM25Okapi is None:
        return None

    tokenized = [bm25_tokens(chunk) for chunk in chunks]

    if not any(tokenized):
        return None

    return BM25Okapi(tokenized)


def calculate_keyword_score(question, chunk):
    """Simple lexical overlap between query and chunk (0 to 1)."""

    query_terms = tokenize(question)
    chunk_terms = tokenize(chunk)

    if not query_terms or not chunk_terms:
        return 0.0

    overlap = query_terms.intersection(chunk_terms)

    return len(overlap) / len(query_terms)


# --------------------------------------------------
# DISK PERSISTENCE
# --------------------------------------------------

def compute_cache_key(prepared_documents):
    """
    Stable key from PDF contents + filenames + chunk settings + model.
    Same PDFs and same settings give the same key, so the index is reused.
    """

    doc_digests = sorted(
        hashlib.sha256(
            filename.encode("utf-8") + b"|" + pdf_bytes
        ).hexdigest()
        for filename, pdf_bytes in prepared_documents
    )

    settings = (
        f"{CACHE_VERSION}|{EMBEDDING_MODEL}|"
        f"{MAX_CHUNK_SIZE}|{CHUNK_OVERLAP}|{FILTER_BOILERPLATE}"
    )

    combined = settings + "|" + "|".join(doc_digests)

    return hashlib.sha256(
        combined.encode("utf-8")
    ).hexdigest()[:32]


def _cache_paths(key):

    folder = os.path.join(CACHE_DIR, key)

    return (
        folder,
        os.path.join(folder, "meta.json"),
        os.path.join(folder, "index.faiss")
    )


def load_index_from_disk(key):
    """Return saved data or None if missing/corrupt."""

    folder, meta_path, index_path = _cache_paths(key)

    if not (
        os.path.exists(meta_path)
        and os.path.exists(index_path)
    ):
        return None

    try:

        with open(meta_path, "r", encoding="utf-8") as file:
            saved = json.load(file)

        index = faiss.read_index(index_path)

        chunks = saved["chunks"]
        metadata = []

        for item in saved["metadata"]:
            entry = dict(item)
            entry["text"] = chunks[entry["chunk_id"]]
            metadata.append(entry)

        if index.ntotal != len(chunks):
            return None

        return {
            "chunks": chunks,
            "metadata": metadata,
            "index": index,
            "total_pages": saved["total_pages"],
            "processed_documents": saved["processed_documents"],
            "failed_pages": saved["failed_pages"],
            "filtered_chunks": saved.get("filtered_chunks", 0)
        }

    except Exception:
        return None


def save_index_to_disk(key, chunks, metadata, index, stats):
    """Best-effort save. Never breaks the app if it fails."""

    folder, meta_path, index_path = _cache_paths(key)

    try:

        os.makedirs(folder, exist_ok=True)

        slim_metadata = []

        for chunk_id, item in enumerate(metadata):
            slim_metadata.append({
                "document": item["document"],
                "page": item["page"],
                "chunk_id": chunk_id
            })

        with open(meta_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "chunks": chunks,
                    "metadata": slim_metadata,
                    **stats
                },
                file
            )

        faiss.write_index(index, index_path)

    except Exception:
        pass


# --------------------------------------------------
# KNOWLEDGE BASE
# --------------------------------------------------

def build_knowledge_base(documents):
    """
    Build (or load from disk) a combined FAISS index from multiple PDFs.

    Expected format:
    [
        (filename, pdf_bytes),
        ...
    ]
    """

    if not isinstance(documents, (list, tuple)):
        raise TypeError(
            "Documents must be a list of (filename, PDF bytes) pairs."
        )

    # ---------- Validate and normalize inputs ----------

    prepared = []

    for document in documents:

        if not isinstance(document, (list, tuple)):
            raise ValueError(
                "Each document must be a filename and PDF data pair."
            )

        if len(document) != 2:
            raise ValueError(
                "Each document must contain exactly two values."
            )

        filename, pdf_data = document

        filename = str(filename).strip() or "Unnamed document"

        pdf_bytes = normalize_pdf_bytes(pdf_data)

        if not pdf_bytes.startswith(b"%PDF"):
            raise ValueError(
                f"{filename} does not appear to be a valid PDF file."
            )

        prepared.append((filename, pdf_bytes))

    model = load_model()

    # ---------- Try disk cache first ----------

    cache_key = compute_cache_key(prepared)

    cached = load_index_from_disk(cache_key)

    if cached is not None:

        return {
            "chunks": cached["chunks"],
            "metadata": cached["metadata"],
            "index": cached["index"],
            "bm25": build_bm25(cached["chunks"]),
            "model": model,
            "total_pages": cached["total_pages"],
            "processed_documents": cached["processed_documents"],
            "vector_dimensions": cached["index"].d,
            "failed_pages": cached["failed_pages"],
            "filtered_chunks": cached["filtered_chunks"],
            "total_chunks": len(cached["chunks"]),
            "from_cache": True
        }

    # ---------- Extract text and chunk ----------

    all_chunks = []
    all_metadata = []

    dropped_chunks = []
    dropped_metadata = []

    total_pages = 0
    processed_documents = 0
    failed_pages = 0

    for filename, pdf_bytes in prepared:

        try:
            reader = PdfReader(BytesIO(pdf_bytes))

        except Exception as exc:
            raise ValueError(
                f"Could not read {filename}: {exc}"
            ) from exc

        total_pages += len(reader.pages)

        document_has_text = False

        for page_number, page in enumerate(
            reader.pages,
            start=1
        ):

            try:
                raw_text = page.extract_text() or ""

            except Exception:
                failed_pages += 1
                continue

            cleaned = clean_text(raw_text)

            if not cleaned:
                continue

            document_has_text = True

            page_chunks = recursive_split_text(
                cleaned,
                max_chunk_size=MAX_CHUNK_SIZE,
                overlap=CHUNK_OVERLAP
            )

            for chunk in page_chunks:

                if len(chunk.strip()) < 20:
                    continue

                entry = {
                    "document": filename,
                    "page": page_number,
                    "text": chunk
                }

                if FILTER_BOILERPLATE and is_boilerplate_chunk(chunk):
                    dropped_chunks.append(chunk)
                    dropped_metadata.append(entry)
                    continue

                all_chunks.append(chunk)
                all_metadata.append(entry)

        if document_has_text:
            processed_documents += 1

    filtered_count = len(dropped_chunks)

    # Safety net: if the filter removed everything, keep everything.
    if not all_chunks and dropped_chunks:
        all_chunks = dropped_chunks
        all_metadata = dropped_metadata
        filtered_count = 0

    if not all_chunks:
        raise ValueError(
            "No readable text was found in the selected PDFs. "
            "Scanned PDFs may require OCR."
        )

    # ---------- Embeddings + FAISS ----------

    embeddings = model.encode(
        all_chunks,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
        batch_size=32
    ).astype("float32")

    if not np.isfinite(embeddings).all():
        raise ValueError(
            "Invalid embedding values were generated."
        )

    index = faiss.IndexFlatIP(
        embeddings.shape[1]
    )

    index.add(embeddings)

    save_index_to_disk(
        cache_key,
        all_chunks,
        all_metadata,
        index,
        {
            "total_pages": total_pages,
            "processed_documents": processed_documents,
            "failed_pages": failed_pages,
            "filtered_chunks": filtered_count
        }
    )

    return {
        "chunks": all_chunks,
        "metadata": all_metadata,
        "index": index,
        "bm25": build_bm25(all_chunks),
        "model": model,
        "total_pages": total_pages,
        "processed_documents": processed_documents,
        "vector_dimensions": embeddings.shape[1],
        "failed_pages": failed_pages,
        "filtered_chunks": filtered_count,
        "total_chunks": len(all_chunks),
        "from_cache": False
    }


# --------------------------------------------------
# CONTEXT BUILDING (neighbor chunk expansion)
# --------------------------------------------------

def merge_overlapping(first, second, max_overlap=CHUNK_OVERLAP + 40):
    """
    Join two consecutive chunks, removing the duplicated overlap text
    that chunking added between them.
    """

    limit = min(len(first), len(second), max_overlap)

    for size in range(limit, 9, -1):

        if first[-size:] == second[:size]:
            return first + second[size:]

    return first + " " + second


def _same_page(metadata, i, j):

    return (
        metadata[i]["document"] == metadata[j]["document"]
        and metadata[i]["page"] == metadata[j]["page"]
    )


def build_context(
    selected_sources,
    chunks,
    metadata,
    expand_top_n=EXPAND_TOP_N,
    window=NEIGHBOR_WINDOW
):
    """
    Build the LLM context from the selected chunks.

    For the best `expand_top_n` chunks, the neighboring chunks on the same
    page are added too, so lists and paragraphs that were cut at a chunk
    boundary arrive complete. Adjacent chunks are merged into one block.
    """

    total = len(chunks)

    wanted = {}  # chunk id -> best rank

    for rank, source in enumerate(selected_sources):

        idx = source["chunk_id"]

        ids = [idx]

        if window > 0 and rank < expand_top_n:

            for offset in range(1, window + 1):

                for neighbor in (idx - offset, idx + offset):

                    if (
                        0 <= neighbor < total
                        and _same_page(metadata, idx, neighbor)
                    ):
                        ids.append(neighbor)

        for chunk_id in ids:

            if chunk_id not in wanted or rank < wanted[chunk_id]:
                wanted[chunk_id] = rank

    sorted_ids = sorted(wanted)

    blocks = []
    current = [sorted_ids[0]]

    for chunk_id in sorted_ids[1:]:

        if (
            chunk_id == current[-1] + 1
            and _same_page(metadata, current[-1], chunk_id)
        ):
            current.append(chunk_id)

        else:
            blocks.append(current)
            current = [chunk_id]

    blocks.append(current)

    # Most relevant block first.
    blocks.sort(
        key=lambda block: min(wanted[chunk_id] for chunk_id in block)
    )

    parts = []

    for block in blocks:

        text = chunks[block[0]]

        for chunk_id in block[1:]:
            text = merge_overlapping(text, chunks[chunk_id])

        meta = metadata[block[0]]

        # The header is written exactly like the citation format
        # the LLM must use: [Document, Page X]
        parts.append(
            f"[{meta['document']}, Page {meta['page']}]\n{text}"
        )

    return "\n\n".join(parts)


# --------------------------------------------------
# RETRIEVAL
# --------------------------------------------------

def retrieve_chunks(
    question,
    knowledge_base,
    top_k=DEFAULT_TOP_K,
    min_score=DEFAULT_MIN_SCORE,
    use_bm25=True,
    use_reranker=False,
    expand_context=True,
    rerank_min_score=RERANK_MIN_SCORE
):
    """
    Hybrid retrieval:
    1. Semantic similarity (FAISS).
    2. Keyword relevance (BM25, or simple overlap if BM25 is off/missing).
    3. Duplicate reduction.
    4. Optional cross-encoder reranking with a relevance threshold.
    5. Neighbor chunk expansion when building the context.

    Returns:
        context_string, source_list
    """

    if not question or not question.strip():
        return "", []

    chunks = knowledge_base["chunks"]
    metadata = knowledge_base["metadata"]
    index = knowledge_base["index"]
    model = knowledge_base["model"]
    bm25 = knowledge_base.get("bm25")

    if not chunks or index.ntotal == 0:
        return "", []

    top_k = max(1, int(top_k))

    min_score = max(
        0.0,
        min(1.0, float(min_score))
    )

    query_embedding = model.encode(
        [question.strip()],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False
    ).astype("float32")

    candidate_k = min(
        max(top_k * 4, 12),
        len(chunks)
    )

    # ---------- Semantic candidates ----------

    scores, indices = index.search(
        query_embedding,
        candidate_k
    )

    semantic_scores = {}

    for score, idx in zip(scores[0], indices[0]):

        if idx != -1:
            semantic_scores[int(idx)] = float(score)

    # ---------- BM25 candidates ----------

    bm25_active = bool(use_bm25 and bm25 is not None)

    bm25_normalized = None
    candidate_ids = set(semantic_scores.keys())

    if bm25_active:

        query_tokens = bm25_tokens(question)

        if query_tokens:

            raw_scores = np.asarray(
                bm25.get_scores(query_tokens),
                dtype="float64"
            )

            max_raw = float(raw_scores.max()) if len(raw_scores) else 0.0

            if max_raw > 0:

                bm25_normalized = raw_scores / max_raw

                top_bm25 = np.argsort(raw_scores)[::-1][:candidate_k]

                for idx in top_bm25:

                    if raw_scores[idx] > 0:
                        candidate_ids.add(int(idx))

    # ---------- Hybrid scoring ----------

    candidates = []

    for idx in candidate_ids:

        chunk = chunks[idx]

        if idx in semantic_scores:
            semantic_score = semantic_scores[idx]
        else:
            # Chunk found only by BM25: compute its semantic score.
            semantic_score = float(
                np.dot(
                    index.reconstruct(int(idx)),
                    query_embedding[0]
                )
            )

        overlap_score = calculate_keyword_score(
            question,
            chunk
        )

        if bm25_normalized is not None:
            keyword_score = float(bm25_normalized[idx])
        else:
            keyword_score = overlap_score

        hybrid_score = (
            0.82 * semantic_score
            + 0.18 * keyword_score
        )

        # Relevance gate uses the simple overlap score, so an
        # unrelated question can never pass just because BM25
        # normalizes its best (irrelevant) chunk to 1.0.
        if (
            semantic_score < min_score
            and overlap_score < 0.50
        ):
            continue

        source = metadata[idx].copy()

        source["chunk_id"] = int(idx)
        source["semantic_score"] = round(semantic_score, 3)
        source["keyword_score"] = round(keyword_score, 3)
        source["score"] = round(hybrid_score, 3)

        # Relevance indicator, not calibrated confidence.
        source["match_percent"] = max(
            0,
            min(100, round(hybrid_score * 100))
        )

        candidates.append(source)

    candidates.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    # ---------- Duplicate reduction ----------

    pool_size = (
        max(top_k * 3, 15)
        if use_reranker
        else top_k
    )

    selected_sources = []
    selected_term_sets = []

    for candidate in candidates:

        candidate_terms = tokenize(candidate["text"])

        is_duplicate = False

        for selected_terms in selected_term_sets:

            union = candidate_terms.union(selected_terms)

            if not union:
                continue

            jaccard = (
                len(candidate_terms.intersection(selected_terms))
                / len(union)
            )

            if jaccard >= 0.85:
                is_duplicate = True
                break

        if not is_duplicate:
            selected_sources.append(candidate)
            selected_term_sets.append(candidate_terms)

        if len(selected_sources) >= pool_size:
            break

    if not selected_sources:
        return "", []

    # ---------- Optional cross-encoder reranking ----------

    if use_reranker and len(selected_sources) > 1:

        try:

            reranker = load_reranker()

            pairs = [
                (question, source["text"])
                for source in selected_sources
            ]

            rerank_scores = reranker.predict(
                pairs,
                show_progress_bar=False
            )

            for source, rerank_score in zip(
                selected_sources,
                rerank_scores
            ):
                source["rerank_score"] = round(
                    float(rerank_score),
                    3
                )

            selected_sources.sort(
                key=lambda item: item["rerank_score"],
                reverse=True
            )

            # Drop chunks the reranker clearly considers irrelevant,
            # but always keep the best one so the reranker alone
            # can never cause a "not found" answer.
            relevant = [
                source for source in selected_sources
                if source["rerank_score"] >= rerank_min_score
            ]

            selected_sources = relevant or selected_sources[:1]

        except Exception:
            # If the reranker fails, keep the hybrid ranking.
            pass

    selected_sources = selected_sources[:top_k]

    # ---------- Build context ----------

    if expand_context:

        context = build_context(
            selected_sources,
            chunks,
            metadata
        )

    else:

        context = "\n\n".join(
            f"[{source['document']}, Page {source['page']}]\n"
            f"{source['text']}"
            for source in selected_sources
        )

    return context, selected_sources