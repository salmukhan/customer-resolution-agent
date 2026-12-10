import json
import os

import psycopg
from openai import OpenAI

from evals.intent import SAMPLE, intent_accuracy
from evals.retrieval import recall_at_k
from evals.run_tasks import task_metrics

if __name__ == "__main__":
    questions = [json.loads(line) for line in open("data/rag_questions.jsonl")]
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        recall = recall_at_k(conn, questions)
    intent = intent_accuracy(OpenAI(), SAMPLE)
    tasks = task_metrics(20)

    print("\n=== Baseline: Custom evals based on τ-bench (retail) ===")
    print(f"intent accuracy (Bitext, n={len(SAMPLE)}): {intent:.2f}")
    print(f"recall@5 full-text (n={len(questions)}): {recall:.2f}")
    print(f"task success (train, n=20): {tasks['task_success']:.0%}")
    print(f"p50 latency per agent turn: {tasks['p50_latency_s']:.1f} s")
    print(f"cost per conversation: ${tasks['cost_per_conversation_usd']:.3f}")
