import json
import os

import psycopg

SQL = """
SELECT title
FROM documents,
     to_tsquery('english', replace(plainto_tsquery('english', %(q)s)::text, '&', '|')) AS query
WHERE tsv @@ query
ORDER BY ts_rank(tsv, query) DESC
LIMIT %(k)s
"""


def search_fulltext(conn, question: str, k: int = 5) -> list[str]:
    return [row[0] for row in conn.execute(SQL, {"q": question, "k": k}).fetchall()]


def recall_at_k(conn, questions: list[dict], k: int = 5) -> float:
    counter = 0
    for q in questions:
        top = search_fulltext(conn, q["question"], k)
        if q["gold_title"] in top:
            counter += 1
        else:
            print(f"MISS: {q['question']}\n  gold: {q['gold_title']}\n  got:  {top}")
    return counter / len(questions)


if __name__ == "__main__":
    questions = [json.loads(line) for line in open("data/rag_questions.jsonl")]
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        print(f"recall@5 (full-text): {recall_at_k(conn, questions):.2f}")