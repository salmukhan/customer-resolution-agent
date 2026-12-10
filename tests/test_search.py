from rag.search import rrf


def test_rrf_ranks_docs_found_by_both_lists_higher():
    assert rrf([["A", "B", "C"], ["C", "A", "D"]]) == ["A", "C", "B", "D"]
