# DocuMind AI – Enterprise RAG PDF Assistant

DocuMind AI is a Streamlit-based PDF Question Answering application powered by Retrieval-Augmented Generation (RAG). It allows users to ask questions about uploaded PDF documents and receive context-based answers with source citations.

## Features

- PDF document upload and text extraction
- Text chunking and vector indexing
- Semantic search using Sentence Transformers and FAISS
- Hybrid retrieval with BM25
- Optional reranking
- Context-grounded answers using Groq LLM
- Source-based citations
- RAG evaluation with Precision@K, Recall@K, Faithfulness and Answer Relevancy
- Retrieval configuration comparison
- Batch evaluation using test cases

## Tech Stack

- Python
- Streamlit
- Groq
- Sentence Transformers
- FAISS
- PyPDF
- BM25
- NumPy
- Pandas

## Project Structure

```text
enterprise-rag-assistant/
├── .streamlit/
│   ├── config.toml
│   └── secrets.toml
├── app.py
├── chat_engine.py
├── evaluation.py
├── rag_pipeline.py
├── styles.py
├── test.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Installation

1. Clone the repository:

```bash
git clone <your-repository-url>
cd enterprise-rag-assistant
```

2. Create a virtual environment:

```bash
python -m venv venv
```

3. Activate the environment:

Windows:

```bash
venv\Scripts\activate
```

4. Install dependencies:

```bash
pip install -r requirements.txt
```

## API Configuration

Create `.streamlit/secrets.toml` and add your Groq API key:

```toml
GROQ_API_KEY = "your_actual_groq_api_key"
```

Never commit your actual API key to GitHub.

## Run the Application

```bash
streamlit run app.py
```

Open the local URL displayed in your terminal.

## RAG Evaluation

The application includes evaluation tools to assess retrieval and answer quality, including:

- Precision@K
- Recall@K
- Faithfulness
- Answer Relevancy
- Retrieval configuration comparison
- Batch evaluation

## Security

- Keep API keys private.
- Do not commit `.env` or `.streamlit/secrets.toml`.
- Keep sensitive documents and generated cache files out of the repository.

## License

Add a license before distributing this project publicly.
