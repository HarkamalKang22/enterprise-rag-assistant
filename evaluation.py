import json
import re

from rag_pipeline import retrieve_chunks
from chat_engine import generate_answer


JUDGE_MODEL = "openai/gpt-oss-20b"

# Retrieval configurations that can be compared against each other.
# These are retrieval-only (no LLM call), so comparing is free and fast.
RETRIEVAL_CONFIGS = {
    "Hybrid (simple overlap)": {
        "use_bm25": False,
        "use_reranker": False
    },
    "Hybrid + BM25": {
        "use_bm25": True,
        "use_reranker": False
    },
    "Hybrid + BM25 + Reranker": {
        "use_bm25": True,
        "use_reranker": True
    }
}


def calculate_page_metrics(sources, expected_pages):
    """
    Calculate page-level Precision@K and Recall@K.

    expected_pages format:
    [
        ("Machine_Learning_Knowledge_Base.pdf", 2),
        ("Machine_Learning_Knowledge_Base.pdf", 4)
    ]
    """

    expected = {
        (str(document).strip(), int(page))
        for document, page in expected_pages
    }

    retrieved = {
        (
            str(source.get("document", "")).strip(),
            int(source.get("page", 0))
        )
        for source in sources
    }

    relevant_retrieved = retrieved.intersection(expected)

    precision = (
        len(relevant_retrieved) / len(retrieved)
        if retrieved else 0.0
    )

    recall = (
        len(relevant_retrieved) / len(expected)
        if expected else 0.0
    )

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "retrieved_pages": sorted(retrieved),
        "expected_pages": sorted(expected),
        "matching_pages": sorted(relevant_retrieved),
        "retrieved_page_count": len(retrieved),
        "expected_page_count": len(expected)
    }


def extract_json_response(text):
    """Safely extract a JSON object from an LLM response."""

    if not text:
        raise ValueError("The evaluation model returned an empty response.")

    cleaned = text.strip()

    cleaned = re.sub(
        r"^```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE
    )

    cleaned = re.sub(
        r"\s*```$",
        "",
        cleaned
    )

    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("The evaluation response did not contain valid JSON.")

    return json.loads(cleaned[start:end + 1])


def judge_answer(client, question, context, answer):
    """
    Use an LLM judge to estimate faithfulness and answer relevancy.

    Scores are model-based estimates, not objective ground truth.
    """

    if not context.strip():
        return {
            "faithfulness": 0,
            "answer_relevancy": 0,
            "faithfulness_reason": "No retrieved context was available.",
            "relevancy_reason": "No answer context was available."
        }

    prompt = f"""
You are an independent evaluator for a Retrieval-Augmented Generation system.

Evaluate the answer using ONLY the supplied question and retrieved context.

QUESTION:
{question}

RETRIEVED CONTEXT:
{context}

GENERATED ANSWER:
{answer}

Scoring rules:

1. faithfulness: integer from 1 to 5.
   5 = All factual claims are supported by the context.
   4 = Mostly supported, with only minor unsupported details.
   3 = A mixture of supported and unsupported claims.
   2 = Many claims are unsupported or contradict the context.
   1 = The answer is largely unsupported or contradictory.

2. answer_relevancy: integer from 1 to 5.
   5 = Directly and completely addresses the question.
   4 = Relevant, with minor omissions.
   3 = Partially answers the question.
   2 = Mostly off-topic.
   1 = Does not answer the question.

If the answer correctly says that information is unavailable because
the context does not contain it, give faithfulness 5 and judge relevancy
based on whether that refusal appropriately addresses the question.

Return ONLY a JSON object with this exact structure:
{{
  "faithfulness": 1,
  "answer_relevancy": 1,
  "faithfulness_reason": "Short explanation",
  "relevancy_reason": "Short explanation"
}}
"""

    completion = client.chat.completions.create(
        model=JUDGE_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a strict, impartial RAG evaluation judge. "
                    "Return valid JSON only."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0,
        # Reasoning models spend tokens on thinking too,
        # so keep enough room for the final JSON.
        max_completion_tokens=1000
    )

    raw_response = completion.choices[0].message.content
    result = extract_json_response(raw_response)

    faithfulness = max(
        1,
        min(5, int(result["faithfulness"]))
    )

    relevancy = max(
        1,
        min(5, int(result["answer_relevancy"]))
    )

    return {
        "faithfulness": faithfulness,
        "answer_relevancy": relevancy,
        "faithfulness_reason": str(
            result.get("faithfulness_reason", "")
        ),
        "relevancy_reason": str(
            result.get("relevancy_reason", "")
        )
    }


def run_evaluation(
    client,
    question,
    expected_pages,
    knowledge_base,
    top_k=5,
    use_bm25=True,
    use_reranker=False
):
    """
    Run retrieval, answer generation and evaluation for one test case.
    """

    if not question or not question.strip():
        raise ValueError("Enter an evaluation question.")

    if not expected_pages:
        raise ValueError(
            "Add at least one expected relevant PDF page."
        )

    context, sources = retrieve_chunks(
        question,
        knowledge_base,
        top_k=top_k,
        use_bm25=use_bm25,
        use_reranker=use_reranker
    )

    answer = generate_answer(
        client,
        question,
        context,
        []
    )

    retrieval_metrics = calculate_page_metrics(
        sources,
        expected_pages
    )

    answer_metrics = judge_answer(
        client,
        question,
        context,
        answer
    )

    return {
        "question": question,
        "answer": answer,
        "sources": sources,
        "context": context,
        "retrieval_metrics": retrieval_metrics,
        "answer_metrics": answer_metrics,
        "config": {
            "use_bm25": use_bm25,
            "use_reranker": use_reranker,
            "top_k": top_k
        }
    }


def compare_retrieval_configs(
    knowledge_base,
    test_cases,
    top_k=5,
    configs=None
):
    """
    Compare retrieval configurations on the same test cases.
    Retrieval-only: no LLM calls, so it is free and fast.

    test_cases format:
    [
        {
            "question": "...",
            "expected_pages": [("file.pdf", 2), ("file.pdf", 3)]
        },
        ...
    ]

    Returns:
        {
            "summary": [ {config, avg_precision, avg_recall, cases}, ... ],
            "details": [ {config, question, precision, recall}, ... ]
        }
    """

    if not test_cases:
        raise ValueError("Add at least one test case.")

    configs = configs or RETRIEVAL_CONFIGS

    summary = []
    details = []

    for config_name, settings in configs.items():

        precisions = []
        recalls = []

        for case in test_cases:

            _, sources = retrieve_chunks(
                case["question"],
                knowledge_base,
                top_k=top_k,
                use_bm25=settings.get("use_bm25", True),
                use_reranker=settings.get("use_reranker", False)
            )

            metrics = calculate_page_metrics(
                sources,
                case["expected_pages"]
            )

            precisions.append(metrics["precision"])
            recalls.append(metrics["recall"])

            details.append({
                "config": config_name,
                "question": case["question"],
                "precision": metrics["precision"],
                "recall": metrics["recall"]
            })

        count = len(test_cases)

        summary.append({
            "config": config_name,
            "avg_precision": sum(precisions) / count,
            "avg_recall": sum(recalls) / count,
            "cases": count
        })

    return {
        "summary": summary,
        "details": details
    }