from rag import search
from rag.search import rrf
from tests.fakes import model_down


def test_rrf_ranks_docs_found_by_both_lists_higher():
    assert rrf([["A", "B", "C"], ["C", "A", "D"]]) == ["A", "C", "B", "D"]


def test_hybrid_falls_back_to_fulltext_when_embeddings_fail(monkeypatch):
    def embeddings_down(*args, **kwargs):
        raise model_down()

    monkeypatch.setattr(search, "search_vector", embeddings_down)
    monkeypatch.setattr(search, "search_fulltext", lambda conn, query, k: ["Returns", "Refunds"])
    assert search.search_hybrid(None, "refund", k=5) == ["Returns", "Refunds"]


def test_hybrid_uses_both_lists_when_embeddings_work(monkeypatch):
    monkeypatch.setattr(search, "search_vector", lambda conn, query, k, strategy: ["A", "B"])
    monkeypatch.setattr(search, "search_fulltext", lambda conn, query, k: ["B", "C"])
    assert search.search_hybrid(None, "q", k=5) == ["B", "A", "C"]
