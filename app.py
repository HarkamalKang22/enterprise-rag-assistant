import csv
import hashlib
import time
from io import BytesIO, StringIO

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from groq import Groq
from pypdf import PdfReader

from rag_pipeline import (
    bm25_available,
    build_knowledge_base,
    retrieve_chunks
)
from chat_engine import (
    generate_answer,
    generate_answer_stream,
    rewrite_query,
    verify_answer
)
from evaluation import (
    compare_retrieval_configs,
    run_evaluation
)
from styles import load_css


# --------------------------------------------------
# PAGE CONFIG
# --------------------------------------------------

st.set_page_config(
    page_title="DocuMind AI | Enterprise Intelligence",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown(load_css(), unsafe_allow_html=True)


# --------------------------------------------------
# CONSTANTS
# --------------------------------------------------

MAX_BATCH_LLM_CASES = 25


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

defaults = {
    "documents": {},
    "chats": {"Chat 1": []},
    "active_chat": "Chat 1",
    "chat_counter": 1,
    "analytics": {
        "queries": 0,
        "retrieval_times": [],
        "generation_times": [],
        "source_count": 0,
        "strict_removed": 0
    },
    "preset_prompt": None,
    "evaluation_results": [],
    "config_comparison": None
}

for key, value in defaults.items():

    if key not in st.session_state:
        st.session_state[key] = value

# Older sessions may not have the newer analytics key.
st.session_state.analytics.setdefault("strict_removed", 0)


# --------------------------------------------------
# GROQ CLIENT
# --------------------------------------------------

try:

    client = Groq(
        api_key=st.secrets["GROQ_API_KEY"]
    )

except Exception:

    st.error(
        "Groq API key not found. "
        "Check your .streamlit/secrets.toml file."
    )

    st.stop()


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def current_messages():

    return st.session_state.chats[
        st.session_state.active_chat
    ]


def add_new_chat():

    st.session_state.chat_counter += 1

    name = f"Chat {st.session_state.chat_counter}"

    st.session_state.chats[name] = []

    st.session_state.active_chat = name

    st.session_state.preset_prompt = None


def format_bytes(size):

    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"

    return f"{size / (1024 * 1024):.2f} MB"


def parse_page_numbers(raw_pages):
    """
    Convert comma-separated page numbers into a list of integers.
    Example: '2, 4, 8' -> [2, 4, 8]
    """

    if not raw_pages or not raw_pages.strip():
        raise ValueError("Enter at least one expected page number.")

    try:

        pages = [
            int(page.strip())
            for page in raw_pages.split(",")
            if page.strip()
        ]

    except ValueError:
        raise ValueError(
            "Page numbers must be integers separated by commas."
        )

    if not pages:
        raise ValueError("Enter at least one valid page number.")

    if any(page < 1 for page in pages):
        raise ValueError("PDF page numbers must start from 1.")

    return sorted(set(pages))


def average_metric(results, metric_name, section_name):

    values = []

    for result in results:

        section = result.get(section_name, {})

        value = section.get(metric_name)

        if isinstance(value, (int, float)):
            values.append(value)

    if not values:
        return 0

    return sum(values) / len(values)


def describe_config(config):
    """Short text describing the retrieval settings of one evaluation."""

    if not config:
        return "-"

    bm25_text = "on" if config.get("use_bm25") else "off"
    rerank_text = "on" if config.get("use_reranker") else "off"

    return f"BM25 {bm25_text} · Rerank {rerank_text}"


def parse_batch_csv(file_bytes, default_doc_name, valid_doc_names):
    """
    Parse a CSV of test cases.

    Required columns: question, pages
    Optional column:  document (falls back to default_doc_name)

    Returns (cases, errors).
    """

    text = file_bytes.decode("utf-8-sig", errors="replace")

    reader = csv.DictReader(StringIO(text))

    if not reader.fieldnames:
        raise ValueError("The CSV file is empty.")

    fields = {
        name.strip().lower(): name
        for name in reader.fieldnames
        if name
    }

    if "question" not in fields or "pages" not in fields:
        raise ValueError(
            "CSV must have 'question' and 'pages' columns "
            "(optional: 'document')."
        )

    cases = []
    errors = []

    for row_number, row in enumerate(reader, start=2):

        question = (
            row.get(fields["question"]) or ""
        ).strip()

        raw_pages = row.get(fields["pages"]) or ""

        if "document" in fields:
            document = (
                row.get(fields["document"]) or ""
            ).strip()
        else:
            document = ""

        if not question and not raw_pages.strip():
            continue

        document = document or default_doc_name

        if not question:
            errors.append(f"Row {row_number}: question is empty.")
            continue

        if document not in valid_doc_names:
            errors.append(
                f"Row {row_number}: document '{document}' "
                "is not among the selected documents."
            )
            continue

        try:

            normalized = (
                raw_pages
                .replace(";", ",")
                .replace("|", ",")
                .replace(" ", ",")
            )

            pages = parse_page_numbers(normalized)

        except ValueError as error:

            errors.append(f"Row {row_number}: {error}")
            continue

        cases.append({
            "question": question,
            "document": document,
            "expected_pages": [
                (document, page) for page in pages
            ]
        })

    return cases, errors


@st.cache_data(show_spinner=False)
def get_page_texts(pdf_bytes):
    """Extract text page by page (used for Page-wise Text preview)."""

    reader = PdfReader(BytesIO(pdf_bytes))

    texts = []

    for page in reader.pages:

        try:
            texts.append((page.extract_text() or "").strip())

        except Exception:
            texts.append("")

    return texts


@st.cache_resource(show_spinner=False)
def get_cached_knowledge_base(doc_key, _documents):
    """
    Build the knowledge base once per unique selection of documents.
    doc_key is hashed by Streamlit; _documents (underscore) is not.
    The disk cache inside rag_pipeline also avoids re-embedding
    after an app restart.
    """

    return build_knowledge_base(_documents)


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

with st.sidebar:

    st.markdown(
        """
        <div class="brand">
            <div class="brand-icon">✦</div>
            <div>
                <div class="brand-name">DocuMind AI</div>
                <div class="brand-subtitle">
                    Intelligence Workspace
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.markdown(
        '<span class="status-dot"></span> AI Engine Ready',
        unsafe_allow_html=True
    )

    st.divider()

    st.markdown("### 📁 Document Library")

    uploaded_files = st.file_uploader(
        "Upload PDF documents",
        type=["pdf"],
        accept_multiple_files=True
    )

    if uploaded_files:

        for file in uploaded_files:

            file_bytes = file.getvalue()

            file_id = hashlib.sha256(
                file_bytes
            ).hexdigest()

            st.session_state.documents[file_id] = {
                "name": file.name,
                "bytes": file_bytes,
                "size": len(file_bytes)
            }

    if st.session_state.documents:

        st.caption(
            f"{len(st.session_state.documents)} documents in library"
        )

        for doc_id, document in list(
            st.session_state.documents.items()
        ):

            col1, col2 = st.columns([5, 1])

            with col1:
                st.caption(f"📄 {document['name']}")

            with col2:

                if st.button(
                    "×",
                    key=f"remove_{doc_id}"
                ):

                    del st.session_state.documents[doc_id]

                    st.rerun()

    else:

        st.caption("Upload PDFs to get started.")

    st.divider()

    st.markdown("### 💬 Chat History")

    if st.button(
        "＋ New Conversation",
        use_container_width=True
    ):

        add_new_chat()
        st.rerun()

    for chat_name in list(st.session_state.chats.keys()):

        is_active = (
            chat_name == st.session_state.active_chat
        )

        label = (
            "● " if is_active else "○ "
        ) + chat_name

        if st.button(
            label,
            key=f"chat_{chat_name}",
            use_container_width=True
        ):

            st.session_state.active_chat = chat_name
            st.rerun()

    st.divider()

    st.markdown("### ⚙️ AI Configuration")

    st.caption("Embedding: all-MiniLM-L6-v2")
    st.caption("Vector DB: FAISS IndexFlatIP")
    st.caption("LLM: Groq · GPT-OSS-20B")

    st.markdown("**Retrieval settings**")

    bm25_ready = bm25_available()

    use_bm25 = st.toggle(
        "BM25 keyword ranking",
        value=bm25_ready,
        disabled=not bm25_ready,
        key="toggle_bm25",
        help=(
            "Proper keyword ranking (BM25) instead of simple "
            "word overlap. Needs: pip install rank-bm25"
        )
    )

    if not bm25_ready:
        st.caption("⚠️ rank-bm25 not installed. Using simple overlap.")

    use_reranker = st.toggle(
        "Cross-encoder reranker",
        value=False,
        key="toggle_reranker",
        help=(
            "Second, smarter pass that re-orders the top candidates. "
            "More accurate but slower. First use downloads ~80 MB."
        )
    )

    st.markdown("**Answer settings**")

    use_streaming = st.toggle(
        "Streaming answers",
        value=True,
        key="toggle_streaming",
        help="Show the answer word by word while it is generated."
    )

    use_strict = st.toggle(
        "Strict grounding check",
        value=False,
        key="toggle_strict",
        help=(
            "A second AI pass removes statements that are not written "
            "in the retrieved PDF text. Slower (one extra API call) "
            "and answers are not streamed."
        )
    )

    if use_strict:
        st.caption(
            "🛡️ Strict check ON: answers are verified before "
            "being shown (streaming paused)."
        )

    st.divider()

    st.caption("DocuMind AI · v5.1")


# --------------------------------------------------
# HERO SECTION
# --------------------------------------------------

hero_html = """
<!DOCTYPE html>
<html>
<head>
<style>

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    font-family: Inter, Arial, sans-serif;
    background: transparent;
}

.hero {
    position: relative;
    overflow: hidden;
    padding: 34px;
    min-height: 235px;
    border: 1px solid rgba(129,140,248,.35);
    border-radius: 24px;

    background:
        linear-gradient(
            120deg,
            rgba(79,70,229,.28),
            rgba(139,92,246,.17),
            rgba(14,165,233,.15)
        );

    animation: appear .8s ease both;
}

.hero::before {
    content: "";
    position: absolute;
    width: 250px;
    height: 250px;
    right: 5%;
    top: -120px;
    border-radius: 50%;
    background: rgba(99,102,241,.3);
    filter: blur(55px);
    animation: moveOrb 7s ease-in-out infinite alternate;
}

.hero-content {
    position: relative;
    z-index: 2;
}

.hero-tag {
    display: inline-block;
    padding: 7px 13px;
    border-radius: 30px;
    background: rgba(99,102,241,.2);
    border: 1px solid rgba(165,180,252,.4);
    color: #C7D2FE;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
    margin-bottom: 18px;
}

.hero-title {
    color: white;
    font-size: clamp(28px, 4vw, 43px);
    font-weight: 900;
    line-height: 1.15;
    letter-spacing: -1.5px;
    margin-bottom: 12px;
}

.gradient-text {
    background: linear-gradient(
        90deg,
        #A5B4FC,
        #C4B5FD,
        #67E8F9
    );

    background-size: 200% auto;
    color: transparent;
    background-clip: text;
    -webkit-background-clip: text;
    animation: gradientFlow 5s linear infinite;
}

.hero-description {
    max-width: 720px;
    color: #B8C5DC;
    font-size: 14px;
    line-height: 1.8;
}

.hero-orb {
    position: absolute;
    right: 9%;
    top: 50%;
    transform: translateY(-50%);
    width: 100px;
    height: 100px;
    border-radius: 50%;

    background: radial-gradient(
        circle at 35% 30%,
        #C4B5FD,
        #6366F1 45%,
        #312E81
    );

    box-shadow: 0 0 35px #6366F1,
                0 0 75px rgba(99,102,241,.45);

    animation: floatOrb 4s ease-in-out infinite;
}

@keyframes floatOrb {

    0%, 100% {
        transform: translateY(-50%);
    }

    50% {
        transform: translateY(calc(-50% - 12px));
    }
}

@keyframes moveOrb {

    from {
        transform: translate(0, 0);
    }

    to {
        transform: translate(-50px, 40px);
    }
}

@keyframes gradientFlow {

    to {
        background-position: 200% center;
    }
}

@keyframes appear {

    from {
        opacity: 0;
        transform: translateY(20px);
    }

    to {
        opacity: 1;
        transform: translateY(0);
    }
}

@media (max-width: 600px) {

    .hero {
        padding: 23px;
    }

    .hero-orb {
        opacity: .2;
        width: 65px;
        height: 65px;
    }

}

@media (prefers-reduced-motion: reduce) {

    * {
        animation: none !important;
        transition: none !important;
    }

}

</style>
</head>

<body>

<div class="hero">

    <div class="hero-content">

        <div class="hero-tag">
            ✦ GENERATIVE AI · RAG · NLP
        </div>

        <div class="hero-title">
            Your Documents.<br>
            <span class="gradient-text">
                Your Intelligence.
            </span>
        </div>

        <div class="hero-description">
            Transform your documents into an intelligent knowledge base.
            Ask questions, discover insights, and get grounded answers
            with transparent source citations.
        </div>

    </div>

    <div class="hero-orb"></div>

</div>

</body>
</html>
"""

components.html(
    hero_html,
    height=265,
    scrolling=False
)


# --------------------------------------------------
# DOCUMENT CHECK
# --------------------------------------------------

if not st.session_state.documents:

    st.markdown("### Welcome to your AI workspace")

    c1, c2, c3 = st.columns(3)

    features = [
        (
            "🧠",
            "Semantic Intelligence",
            "Understand questions using transformer embeddings."
        ),
        (
            "⚡",
            "High-Speed Retrieval",
            "Find relevant passages using FAISS."
        ),
        (
            "📚",
            "Grounded Answers",
            "Generate answers from PDF content with citations."
        )
    ]

    for col, feature in zip([c1, c2, c3], features):

        with col:

            st.markdown(
                f"""
                <div class="feature-card">
                    <div class="feature-icon">{feature[0]}</div>
                    <div class="feature-title">{feature[1]}</div>
                    <div class="feature-description">{feature[2]}</div>
                </div>
                """,
                unsafe_allow_html=True
            )

    st.info("Upload PDF documents from the sidebar to begin.")

    st.stop()


# --------------------------------------------------
# DOCUMENT SELECTION
# --------------------------------------------------

document_items = list(
    st.session_state.documents.items()
)

document_options = {
    doc_id: doc["name"]
    for doc_id, doc in document_items
}

selected_ids = st.multiselect(
    "Select documents for AI search",
    options=list(document_options.keys()),
    default=list(document_options.keys()),
    format_func=lambda doc_id: document_options[doc_id]
)

selected_documents = [
    (
        st.session_state.documents[doc_id]["name"],
        st.session_state.documents[doc_id]["bytes"]
    )
    for doc_id in selected_ids
]

if not selected_documents:

    st.warning("Select at least one PDF document.")

    st.stop()


# --------------------------------------------------
# BUILD KNOWLEDGE BASE (CACHED)
# --------------------------------------------------

try:

    doc_key = tuple(sorted(selected_ids))

    with st.spinner("Building your AI knowledge base..."):

        knowledge_base = get_cached_knowledge_base(
            doc_key,
            selected_documents
        )

except Exception as error:

    st.error(
        f"Document indexing failed: {error}"
    )

    st.stop()


# --------------------------------------------------
# DASHBOARD METRICS
# --------------------------------------------------

st.markdown("### Workspace Overview")

analytics = st.session_state.analytics

m1, m2, m3, m4 = st.columns(4)

m1.metric(
    "Documents",
    len(selected_documents)
)

m2.metric(
    "Indexed Chunks",
    len(knowledge_base["chunks"])
)

m3.metric(
    "Total Pages",
    knowledge_base["total_pages"]
)

m4.metric(
    "Questions Asked",
    analytics["queries"]
)

index_note = (
    "⚡ Index loaded from disk cache (no re-embedding needed)."
    if knowledge_base.get("from_cache")
    else "🧱 Fresh index built and saved to disk for faster next start."
)

filtered_count = knowledge_base.get("filtered_chunks", 0)

if filtered_count:

    index_note += (
        f" · 🧹 {filtered_count} boilerplate chunks "
        "(contents / question lists) excluded."
    )

st.caption(index_note)


# --------------------------------------------------
# SECTION NAVIGATION
# (st.tabs ki jagah: sirf active section render hota hai,
#  isse PDF viewer hidden-tab width 0 issue se bachta hai)
# --------------------------------------------------

SECTION_CHAT = "💬 AI Assistant"
SECTION_PREVIEW = "📂 Document Preview"
SECTION_ANALYTICS = "📊 Analytics"
SECTION_EVALUATION = "🧪 RAG Evaluation"

SECTIONS = [
    SECTION_CHAT,
    SECTION_PREVIEW,
    SECTION_ANALYTICS,
    SECTION_EVALUATION
]

if "active_section" not in st.session_state:
    st.session_state.active_section = SECTION_CHAT

selected_section = st.segmented_control(
    "Section",
    SECTIONS,
    default=st.session_state.active_section,
    label_visibility="collapsed",
    key="section_control"
)

# If user deselects, keep the previous section.
if selected_section:
    st.session_state.active_section = selected_section

active_section = st.session_state.active_section

st.divider()


# --------------------------------------------------
# CHAT SECTION
# --------------------------------------------------

if active_section == SECTION_CHAT:

    st.markdown("### Ask your documents")

    messages = current_messages()

    if not messages:

        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">✦</div>
                <div class="feature-title">
                    Start a conversation
                </div>
                <div class="feature-description">
                    Ask questions, summarize documents,
                    or extract important information.
                    Hindi / Hinglish mein bhi pooch sakte ho.
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

        st.markdown("#### Suggested prompts")

        p1, p2, p3 = st.columns(3)

        if p1.button("📋 Summarize documents"):

            st.session_state.preset_prompt = (
                "Summarize the selected documents and cite relevant pages."
            )

            st.rerun()

        if p2.button("🔑 Key takeaways"):

            st.session_state.preset_prompt = (
                "What are the most important takeaways from the selected documents?"
            )

            st.rerun()

        if p3.button("📊 Compare information"):

            st.session_state.preset_prompt = (
                "Compare the important information across the selected documents."
            )

            st.rerun()

    for message in messages:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

            if message["role"] == "assistant":

                if message.get("rewritten_query"):

                    st.caption(
                        f"🔄 Search query: {message['rewritten_query']}"
                    )

                if message.get("retrieval_time") is not None:

                    st.caption(
                        f"⚡ Retrieval: {message['retrieval_time']}s "
                        f"| Generation: {message['generation_time']}s"
                    )

                removed_claims = message.get("removed_claims")

                if message.get("strict_checked"):

                    if removed_claims:

                        with st.expander(
                            f"🛡️ Strict check removed "
                            f"{len(removed_claims)} unsupported statement(s)"
                        ):

                            for claim in removed_claims:
                                st.write(f"• {claim}")

                    else:

                        st.caption(
                            "🛡️ Strict check: all statements are "
                            "supported by the documents."
                        )

                sources = message.get("sources", [])

                if sources:

                    with st.expander(
                        f"📚 Source citations ({len(sources)} passages)"
                    ):

                        for source in sources:

                            rerank_text = ""

                            if source.get("rerank_score") is not None:

                                rerank_text = (
                                    f" · Rerank score: "
                                    f"{source['rerank_score']}"
                                )

                            st.markdown(
                                f"""
                                <div class="source-card">
                                    <b>📄 {source['document']}</b><br>
                                    <span class="small-muted">
                                        Page {source['page']} ·
                                        Similarity indicator:
                                        {source['match_percent']}%{rerank_text}
                                    </span>
                                </div>
                                """,
                                unsafe_allow_html=True
                            )

                            st.text(source["text"])

    chat_input = st.chat_input(
        "Ask anything about your documents... (Hinglish bhi chalega)"
    )

    question = (
        chat_input
        or st.session_state.preset_prompt
    )

    st.session_state.preset_prompt = None

    if question:

        with st.chat_message("user"):

            st.markdown(question)

        try:

            history = current_messages()

            # rewrite_query makes an LLM call only when needed:
            # a follow-up question (history exists) or Hindi/Hinglish.
            # Otherwise it returns the question unchanged, instantly.
            with st.spinner("Understanding your question..."):

                rewritten_query = rewrite_query(
                    client,
                    question,
                    history
                )

            retrieval_start = time.perf_counter()

            with st.spinner("Searching your documents..."):

                context, sources = retrieve_chunks(
                    rewritten_query,
                    knowledge_base,
                    top_k=5,
                    min_score=0.25,
                    use_bm25=use_bm25,
                    use_reranker=use_reranker
                )

            retrieval_time = round(
                time.perf_counter() - retrieval_start,
                3
            )

            generation_start = time.perf_counter()

            removed_claims = []
            strict_checked = False

            if use_strict:

                # Strict mode: generate, then verify, then show.
                # (No streaming, because the text can change.)
                with st.spinner("Generating your answer..."):

                    answer = generate_answer(
                        client,
                        question,
                        context,
                        history,
                        standalone_query=rewritten_query
                    )

                if context and context.strip():

                    with st.spinner(
                        "Verifying the answer against your documents..."
                    ):

                        answer, removed_claims = verify_answer(
                            client,
                            question,
                            context,
                            answer
                        )

                    strict_checked = True

            elif use_streaming:

                with st.chat_message("assistant"):

                    answer = st.write_stream(
                        generate_answer_stream(
                            client,
                            question,
                            context,
                            history,
                            standalone_query=rewritten_query
                        )
                    )

                if not isinstance(answer, str):
                    answer = "".join(str(part) for part in answer)

            else:

                with st.spinner("Generating your answer..."):

                    answer = generate_answer(
                        client,
                        question,
                        context,
                        history,
                        standalone_query=rewritten_query
                    )

            generation_time = round(
                time.perf_counter() - generation_start,
                3
            )

            history.append({
                "role": "user",
                "content": question
            })

            history.append({
                "role": "assistant",
                "content": answer,
                "sources": sources,
                "retrieval_time": retrieval_time,
                "generation_time": generation_time,
                "strict_checked": strict_checked,
                "removed_claims": removed_claims,
                "rewritten_query": (
                    rewritten_query
                    if rewritten_query != question
                    else None
                )
            })

            analytics["queries"] += 1

            analytics["retrieval_times"].append(
                retrieval_time
            )

            analytics["generation_times"].append(
                generation_time
            )

            analytics["source_count"] += len(sources)

            analytics["strict_removed"] += len(removed_claims)

            st.rerun()

        except Exception as error:

            st.error(
                f"Unable to process your question: {error}"
            )


# --------------------------------------------------
# DOCUMENT PREVIEW SECTION
# --------------------------------------------------

elif active_section == SECTION_PREVIEW:

    st.markdown("### Document Explorer")

    preview_options = {
        doc_id: st.session_state.documents[doc_id]["name"]
        for doc_id in selected_ids
    }

    if preview_options:

        preview_id = st.selectbox(
            "Choose a document",
            options=list(preview_options.keys()),
            format_func=lambda doc_id: preview_options[doc_id]
        )

        selected_doc = st.session_state.documents[preview_id]

        preview_bytes = selected_doc["bytes"]

        st.markdown(
            f"**📄 {selected_doc['name']}** · "
            f"{format_bytes(selected_doc['size'])}"
        )

        preview_mode = st.radio(
            "Preview mode",
            ["PDF Viewer", "Page-wise Text"],
            horizontal=True,
            key="preview_mode"
        )

        if preview_mode == "PDF Viewer":

            try:

                st.pdf(preview_bytes, height=720)

            except Exception as error:

                st.warning(
                    f"PDF viewer unavailable ({error}). "
                    "Use 'Page-wise Text' mode or download the PDF."
                )

        else:

            page_texts = get_page_texts(preview_bytes)

            page_no = st.number_input(
                f"Page (1 – {len(page_texts)})",
                min_value=1,
                max_value=max(1, len(page_texts)),
                value=1,
                step=1,
                key=f"preview_page_{preview_id}"
            )

            page_text = page_texts[int(page_no) - 1]

            if page_text:

                st.text(page_text)

            else:

                st.info(
                    "Is page par extractable text nahi mila."
                )

        st.download_button(
            "⬇ Download selected PDF",
            data=preview_bytes,
            file_name=selected_doc["name"],
            mime="application/pdf"
        )


# --------------------------------------------------
# ANALYTICS SECTION
# --------------------------------------------------

elif active_section == SECTION_ANALYTICS:

    st.markdown("### AI Performance Analytics")

    query_count = analytics["queries"]

    avg_retrieval = (
        sum(analytics["retrieval_times"])
        / len(analytics["retrieval_times"])
        if analytics["retrieval_times"]
        else 0
    )

    avg_generation = (
        sum(analytics["generation_times"])
        / len(analytics["generation_times"])
        if analytics["generation_times"]
        else 0
    )

    a1, a2, a3 = st.columns(3)

    a1.metric(
        "Total Queries",
        query_count
    )

    a2.metric(
        "Avg Retrieval",
        f"{avg_retrieval:.3f}s"
    )

    a3.metric(
        "Avg Generation",
        f"{avg_generation:.2f}s"
    )

    st.divider()

    st.markdown("#### Response Time Breakdown")

    max_time = max(
        avg_retrieval,
        avg_generation,
        0.001
    )

    retrieval_width = (
        avg_retrieval / max_time * 100
    )

    generation_width = (
        avg_generation / max_time * 100
    )

    st.markdown(
        f"""
        <p style="color:#A5B4CC;font-size:13px;">
            Retrieval · {avg_retrieval:.3f} seconds
        </p>

        <div class="bar-track">
            <div class="bar-fill"
                style="width:{retrieval_width:.1f}%">
            </div>
        </div>

        <br>

        <p style="color:#A5B4CC;font-size:13px;">
            Generation · {avg_generation:.2f} seconds
        </p>

        <div class="bar-track">
            <div class="bar-fill"
                style="width:{generation_width:.1f}%">
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.divider()

    st.markdown("#### Retrieval Activity")

    k1, k2 = st.columns(2)

    k1.metric(
        "Total Source Passages Retrieved",
        analytics["source_count"]
    )

    k2.metric(
        "Unsupported Statements Removed (Strict check)",
        analytics["strict_removed"]
    )

    if query_count:

        st.success(
            "Your AI assistant has processed queries successfully."
        )

    else:

        st.info(
            "Ask your first question to start generating analytics."
        )


# --------------------------------------------------
# RAG EVALUATION SECTION
# --------------------------------------------------

elif active_section == SECTION_EVALUATION:

    st.markdown("### 🧪 RAG Evaluation Lab")

    st.write(
        "Test your retrieval quality and evaluate generated answers "
        "against manually verified PDF ground truth."
    )

    st.info(
        "For reliable Precision and Recall, enter the actual PDF pages "
        "that contain information relevant to your test question. "
        "Retrieval settings (BM25, Reranker) come from the sidebar."
    )

    st.caption(
        f"Current retrieval settings: "
        f"{describe_config({'use_bm25': use_bm25, 'use_reranker': use_reranker})}"
    )

    st.divider()

    # ----------------------------------------------
    # 1. SINGLE TEST CASE
    # ----------------------------------------------

    st.markdown("#### 1. Create a single evaluation test case")

    evaluation_doc_options = {
        doc_id: st.session_state.documents[doc_id]["name"]
        for doc_id in selected_ids
    }

    with st.container(border=True):

        test_question = st.text_area(
            "Evaluation question",
            placeholder="Example: What is overfitting in machine learning?",
            height=100,
            key="evaluation_question"
        )

        expected_doc_id = st.selectbox(
            "Document containing the expected answer",
            options=list(evaluation_doc_options.keys()),
            format_func=lambda doc_id: evaluation_doc_options[doc_id],
            key="evaluation_document"
        )

        expected_doc_name = st.session_state.documents[
            expected_doc_id
        ]["name"]

        expected_page_input = st.text_input(
            "Expected relevant page numbers",
            placeholder="Example: 8, 9",
            help=(
                "Enter PDF page numbers separated by commas. "
                "Verify them using the Document Preview tab."
            ),
            key="expected_page_numbers"
        )

        evaluation_top_k = st.number_input(
            "Top-K retrieved passages",
            min_value=1,
            max_value=10,
            value=5,
            step=1,
            key="evaluation_top_k"
        )

        run_button = st.button(
            "🚀 Run RAG Evaluation",
            type="primary",
            use_container_width=True
        )

    if run_button:

        try:

            if not test_question.strip():
                raise ValueError(
                    "Enter an evaluation question."
                )

            expected_pages = parse_page_numbers(
                expected_page_input
            )

            expected_page_pairs = [
                (expected_doc_name, page)
                for page in expected_pages
            ]

            document_page_count = sum(
                1
                for metadata in knowledge_base["metadata"]
                if metadata["document"] == expected_doc_name
            )

            if not document_page_count:
                st.warning(
                    "No extracted text was found for the selected document."
                )

            with st.spinner(
                "Running retrieval, generating answer and evaluating quality..."
            ):

                evaluation_result = run_evaluation(
                    client=client,
                    question=test_question,
                    expected_pages=expected_page_pairs,
                    knowledge_base=knowledge_base,
                    top_k=int(evaluation_top_k),
                    use_bm25=use_bm25,
                    use_reranker=use_reranker
                )

            evaluation_result["expected_document"] = (
                expected_doc_name
            )

            evaluation_result["timestamp"] = time.strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            st.session_state.evaluation_results.append(
                evaluation_result
            )

            st.success(
                "Evaluation completed successfully!"
            )

        except Exception as error:

            st.error(
                f"Evaluation failed: {error}"
            )

    # ----------------------------------------------
    # 2. BATCH EVALUATION + CONFIG COMPARISON
    # ----------------------------------------------

    st.divider()

    st.markdown("#### 2. Batch evaluation and configuration comparison")

    st.write(
        "Upload a CSV with many test questions. Compare retrieval "
        "settings for free, or run the full evaluation with the LLM judge."
    )

    template_csv = (
        "question,document,pages\n"
        "What is overfitting in machine learning?,"
        "Machine_Learning_Knowledge_Base.pdf,\"8,9\"\n"
    )

    with st.container(border=True):

        batch_file = st.file_uploader(
            "Upload test cases (CSV)",
            type=["csv"],
            key="batch_csv_file",
            help=(
                "Columns: question, pages (comma separated, put in quotes), "
                "and optional document (exact PDF file name)."
            )
        )

        default_batch_doc_id = st.selectbox(
            "Default document (used when the CSV has no 'document' value)",
            options=list(evaluation_doc_options.keys()),
            format_func=lambda doc_id: evaluation_doc_options[doc_id],
            key="batch_default_document"
        )

        default_batch_doc_name = st.session_state.documents[
            default_batch_doc_id
        ]["name"]

        st.download_button(
            "⬇ Download CSV template",
            data=template_csv,
            file_name="evaluation_template.csv",
            mime="text/csv",
            key="download_csv_template"
        )

        batch_cases = []

        if batch_file is not None:

            try:

                batch_cases, batch_errors = parse_batch_csv(
                    batch_file.getvalue(),
                    default_batch_doc_name,
                    set(evaluation_doc_options.values())
                )

                st.caption(
                    f"✅ {len(batch_cases)} valid test cases loaded."
                )

                if batch_errors:

                    with st.expander(
                        f"⚠️ {len(batch_errors)} rows skipped"
                    ):

                        for item in batch_errors:
                            st.write(f"• {item}")

            except ValueError as error:

                st.error(f"CSV problem: {error}")

        b1, b2 = st.columns(2)

        compare_button = b1.button(
            "⚖️ Compare retrieval configs (free)",
            use_container_width=True,
            disabled=not batch_cases,
            key="compare_configs_button"
        )

        batch_llm_button = b2.button(
            "🚀 Run batch with LLM judge",
            use_container_width=True,
            disabled=not batch_cases,
            key="batch_llm_button"
        )

        st.caption(
            "Compare = retrieval only, no LLM calls, no API quota used. "
            f"Batch with LLM judge uses 2 API calls per question "
            f"(max {MAX_BATCH_LLM_CASES} questions)."
        )

    if compare_button and batch_cases:

        try:

            with st.spinner(
                "Comparing retrieval configurations "
                "(reranker may download on first use)..."
            ):

                comparison = compare_retrieval_configs(
                    knowledge_base,
                    batch_cases,
                    top_k=int(evaluation_top_k)
                )

            comparison["top_k"] = int(evaluation_top_k)
            comparison["cases"] = len(batch_cases)

            st.session_state.config_comparison = comparison

        except Exception as error:

            st.error(f"Comparison failed: {error}")

    if batch_llm_button and batch_cases:

        cases_to_run = batch_cases[:MAX_BATCH_LLM_CASES]

        if len(batch_cases) > MAX_BATCH_LLM_CASES:

            st.warning(
                f"Only the first {MAX_BATCH_LLM_CASES} questions "
                "will be evaluated to protect your API quota."
            )

        progress_bar = st.progress(0.0)
        status_text = st.empty()

        batch_failures = []
        completed = 0

        for position, case in enumerate(cases_to_run, start=1):

            status_text.caption(
                f"Evaluating {position}/{len(cases_to_run)}: "
                f"{case['question'][:80]}"
            )

            try:

                result = run_evaluation(
                    client=client,
                    question=case["question"],
                    expected_pages=case["expected_pages"],
                    knowledge_base=knowledge_base,
                    top_k=int(evaluation_top_k),
                    use_bm25=use_bm25,
                    use_reranker=use_reranker
                )

                result["expected_document"] = case["document"]

                result["timestamp"] = time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

                st.session_state.evaluation_results.append(result)

                completed += 1

            except Exception as error:

                batch_failures.append(
                    f"{case['question'][:60]}: {error}"
                )

            progress_bar.progress(position / len(cases_to_run))

        status_text.empty()

        st.success(
            f"Batch finished: {completed} of {len(cases_to_run)} "
            "test cases evaluated."
        )

        if batch_failures:

            with st.expander(
                f"⚠️ {len(batch_failures)} test cases failed"
            ):

                for item in batch_failures:
                    st.write(f"• {item}")

    comparison = st.session_state.config_comparison

    if comparison:

        st.markdown("##### Retrieval configuration comparison")

        st.caption(
            f"{comparison['cases']} test cases · "
            f"Top-K = {comparison['top_k']} · page-level metrics"
        )

        summary_rows = [
            {
                "Configuration": row["config"],
                "Avg Precision@K": f"{row['avg_precision'] * 100:.1f}%",
                "Avg Recall@K": f"{row['avg_recall'] * 100:.1f}%",
                "Test cases": row["cases"]
            }
            for row in comparison["summary"]
        ]

        st.dataframe(
            summary_rows,
            use_container_width=True,
            hide_index=True
        )

        chart_data = pd.DataFrame(
            {
                "Precision@K (%)": [
                    row["avg_precision"] * 100
                    for row in comparison["summary"]
                ],
                "Recall@K (%)": [
                    row["avg_recall"] * 100
                    for row in comparison["summary"]
                ]
            },
            index=[row["config"] for row in comparison["summary"]]
        )

        st.bar_chart(chart_data)

        best_recall = max(
            comparison["summary"],
            key=lambda row: row["avg_recall"]
        )

        st.caption(
            f"Highest average recall: {best_recall['config']}. "
            "With few test questions, small differences can be noise."
        )

        with st.expander("Per-question details"):

            detail_rows = [
                {
                    "Configuration": item["config"],
                    "Question": item["question"],
                    "Precision": f"{item['precision'] * 100:.1f}%",
                    "Recall": f"{item['recall'] * 100:.1f}%"
                }
                for item in comparison["details"]
            ]

            st.dataframe(
                detail_rows,
                use_container_width=True,
                hide_index=True
            )

        if st.button(
            "🗑 Clear comparison",
            key="clear_comparison"
        ):

            st.session_state.config_comparison = None

            st.rerun()

    # ----------------------------------------------
    # 3. LATEST EVALUATION RESULT
    # ----------------------------------------------

    evaluation_results = st.session_state.evaluation_results

    if evaluation_results:

        latest = evaluation_results[-1]

        retrieval_metrics = latest["retrieval_metrics"]
        answer_metrics = latest["answer_metrics"]

        st.divider()

        st.markdown("### 3. Latest Evaluation Result")

        st.caption(
            f"Question: {latest['question']}"
        )

        st.caption(
            f"Evaluated at: {latest['timestamp']} · "
            f"Settings: {describe_config(latest.get('config'))}"
        )

        r1, r2, r3, r4 = st.columns(4)

        r1.metric(
            "Precision@K",
            f"{retrieval_metrics['precision'] * 100:.1f}%"
        )

        r2.metric(
            "Recall@K",
            f"{retrieval_metrics['recall'] * 100:.1f}%"
        )

        r3.metric(
            "Faithfulness",
            f"{answer_metrics['faithfulness']}/5"
        )

        r4.metric(
            "Answer Relevancy",
            f"{answer_metrics['answer_relevancy']}/5"
        )

        st.caption(
            "Precision and Recall are page-level metrics. "
            "Faithfulness and Answer Relevancy are LLM-judge estimates."
        )

        st.divider()

        st.markdown("#### Generated Answer")

        st.markdown(latest["answer"])

        st.markdown("#### Retrieved Passages")

        if latest["sources"]:

            for index, source in enumerate(
                latest["sources"],
                start=1
            ):

                with st.expander(
                    f"Passage {index} · {source['document']} · Page {source['page']}"
                ):

                    score_line = (
                        f"Semantic similarity: "
                        f"{source['semantic_score']:.3f} | "
                        f"Keyword score: "
                        f"{source['keyword_score']:.3f}"
                    )

                    if source.get("rerank_score") is not None:

                        score_line += (
                            f" | Rerank score: "
                            f"{source['rerank_score']:.3f}"
                        )

                    st.caption(score_line)

                    st.write(source["text"])

        else:

            st.warning(
                "No relevant passages were retrieved."
            )

        st.divider()

        st.markdown("#### LLM Judge Feedback")

        j1, j2 = st.columns(2)

        with j1:

            st.markdown("**Faithfulness reasoning**")

            st.write(
                answer_metrics["faithfulness_reason"]
            )

        with j2:

            st.markdown("**Answer relevancy reasoning**")

            st.write(
                answer_metrics["relevancy_reason"]
            )

        st.divider()

        st.markdown("#### Retrieval Ground Truth Comparison")

        expected_display = [
            f"{document} · Page {page}"
            for document, page in retrieval_metrics["expected_pages"]
        ]

        retrieved_display = [
            f"{document} · Page {page}"
            for document, page in retrieval_metrics["retrieved_pages"]
        ]

        matching_display = [
            f"{document} · Page {page}"
            for document, page in retrieval_metrics["matching_pages"]
        ]

        g1, g2, g3 = st.columns(3)

        with g1:

            st.markdown("**Expected pages**")

            for item in expected_display:
                st.write(f"📌 {item}")

        with g2:

            st.markdown("**Retrieved pages**")

            if retrieved_display:

                for item in retrieved_display:
                    st.write(f"📄 {item}")

            else:
                st.write("No pages retrieved.")

        with g3:

            st.markdown("**Matching pages**")

            if matching_display:

                for item in matching_display:
                    st.write(f"✅ {item}")

            else:
                st.write("No matching pages.")

        # ------------------------------------------
        # 4. EVALUATION HISTORY
        # ------------------------------------------

        st.divider()

        st.markdown("### 4. Evaluation History")

        h1, h2, h3, h4 = st.columns(4)

        h1.metric(
            "Test Cases",
            len(evaluation_results)
        )

        h2.metric(
            "Avg Precision",
            f"{average_metric(evaluation_results, 'precision', 'retrieval_metrics') * 100:.1f}%"
        )

        h3.metric(
            "Avg Faithfulness",
            f"{average_metric(evaluation_results, 'faithfulness', 'answer_metrics'):.2f}/5"
        )

        h4.metric(
            "Avg Relevancy",
            f"{average_metric(evaluation_results, 'answer_relevancy', 'answer_metrics'):.2f}/5"
        )

        avg_recall_value = average_metric(
            evaluation_results,
            "recall",
            "retrieval_metrics"
        )

        st.caption(
            f"Average Recall@K across all test cases: "
            f"{avg_recall_value * 100:.1f}%"
        )

        history_rows = []

        for index, result in enumerate(
            evaluation_results,
            start=1
        ):

            history_rows.append({
                "Test": index,
                "Question": result["question"],
                "Settings": describe_config(result.get("config")),
                "Precision": (
                    f"{result['retrieval_metrics']['precision'] * 100:.1f}%"
                ),
                "Recall": (
                    f"{result['retrieval_metrics']['recall'] * 100:.1f}%"
                ),
                "Faithfulness": (
                    f"{result['answer_metrics']['faithfulness']}/5"
                ),
                "Relevancy": (
                    f"{result['answer_metrics']['answer_relevancy']}/5"
                )
            })

        st.dataframe(
            history_rows,
            use_container_width=True,
            hide_index=True
        )

        history_csv = pd.DataFrame(history_rows).to_csv(
            index=False
        )

        d1, d2 = st.columns(2)

        d1.download_button(
            "⬇ Download results (CSV)",
            data=history_csv,
            file_name="documind_evaluation_results.csv",
            mime="text/csv",
            use_container_width=True,
            key="download_eval_csv"
        )

        if d2.button(
            "🗑 Clear Evaluation History",
            key="clear_evaluation_history",
            use_container_width=True
        ):

            st.session_state.evaluation_results = []

            st.rerun()

    else:

        st.divider()

        st.info(
            "No evaluation tests yet. Create your first test case above."
        )

    st.divider()

    st.caption(
        "Evaluation results are stored in the current Streamlit session. "
        "They are not yet saved to a permanent database. "
        "Use the CSV download to keep your results."
    )


# --------------------------------------------------
# CHAT EXPORT
# --------------------------------------------------

with st.sidebar:

    st.divider()

    messages = current_messages()

    if messages:

        transcript = (
            f"# {st.session_state.active_chat}\n\n"
        )

        for message in messages:

            role = (
                "User"
                if message["role"] == "user"
                else "DocuMind AI"
            )

            transcript += (
                f"## {role}\n\n"
                f"{message['content']}\n\n"
            )

        st.download_button(
            "⬇ Export current chat",
            data=transcript,
            file_name="documind_conversation.md",
            mime="text/markdown",
            use_container_width=True
        )