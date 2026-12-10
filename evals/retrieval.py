import json
import statistics
import time
from dataclasses import dataclass
from functools import partial
from typing import Callable

from rag.search import connect, search_fulltext, search_vector, search_hybrid
from rag.rerank import search_hybrid_rerank

SearchFn = Callable[[str, int], list[str]]


@dataclass
class Result:
    method: str
    recall_1: float
    recall_5: float
    mrr: float
    p50_ms: float
    misses: list[str]


def load_questions(path: str = "data/rag_questions.jsonl") -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f]


def evaluate(method: str, search: SearchFn, questions: list[dict], k: int = 5) -> Result:
    ranks: list[int | None] = []
    latencies: list[float] = []
    misses: list[str] = []
    for q in questions:
        t0 = time.perf_counter()
        titles = search(q["question"], k)
        latencies.append(time.perf_counter() - t0)
        gold = q["gold_title"]
        rank = titles.index(gold) + 1 if gold in titles else None
        ranks.append(rank)
        if rank is None:
            misses.append(f"{q['question']} | gold: {gold} | got: {titles}")
    recall_1 = len([r for r in ranks if r == 1]) / len(ranks)
    recall_5 = len([r for r in ranks if r is not None]) / len(ranks)
    mrr = sum([1/r for r in ranks if r is not None]) / len(ranks)
    p50_ms = statistics.median(latencies) * 1000
    return Result(method, recall_1, recall_5, mrr, p50_ms, misses)


def print_broken_at_1(conn, questions) -> None:
    for item in questions:
        q, gold = item["question"], item["gold_title"]
        vec = search_vector(conn, q, 5, strategy="para")
        hyb = search_hybrid_rerank(conn, q, 5)
        if vec[0] == gold and hyb[0] != gold:
            print(q, gold, hyb[:3], search_fulltext(conn, q, 5)[:3])


if __name__ == "__main__":
    questions = load_questions()
    with connect() as conn:
        methods: dict[str, SearchFn] = {
            "full-text": partial(search_fulltext, conn),
            "vector · doc": partial(search_vector, conn, strategy="doc"),
            "vector · para": partial(search_vector, conn, strategy="para"),
            "hybrid (RRF)": partial(search_hybrid, conn),
            "hybrid + rerank": partial(search_hybrid_rerank, conn)
        }
        results = [evaluate(name, fn, questions)
                   for name, fn in methods.items()]

    print("| Method | recall@1 | recall@5 | MRR | p50, ms |")
    print("|---|---|---|---|---|")
    for r in results:
        print(
            f"| {r.method} | {r.recall_1:.2f} | {r.recall_5:.2f} | {r.mrr:.2f} | {r.p50_ms:.0f} |")

    for r in results:
        print(f"\n{r.method} misses ({len(r.misses)}):")
        for m in r.misses:
            print("  -", m)
