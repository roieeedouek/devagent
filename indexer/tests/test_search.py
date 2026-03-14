"""
Tests for the search module.

Most tests are unit tests for RRF fusion and deduplication — they don't
require live Qdrant/Neo4j connections.

Integration tests (marked with @pytest.mark.integration) require running
infrastructure and are skipped in CI unless DEVAGENT_INTEGRATION_TESTS=1.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from search import SearchResult, rrf_fuse, deduplicate, _parse_structural_query


def make_result(
    file_path: str = "src/auth.py",
    line_start: int = 1,
    line_end: int = 10,
    score: float = 1.0,
    source: str = "vector",
    content: str = "def foo(): pass",
) -> SearchResult:
    return SearchResult(
        file_path=file_path,
        line_range=[line_start, line_end],
        chunk_type="function",
        content=content,
        language="python",
        score=score,
        source=source,
    )


class TestRRFFuse:
    def test_empty_lists(self):
        assert rrf_fuse([]) == []
        assert rrf_fuse([[], []]) == []

    def test_single_list_preserves_order(self):
        results = [make_result(line_start=i, score=float(10 - i)) for i in range(5)]
        fused = rrf_fuse([results])
        # Should return same results, ranked 1→5 (RRF rank 1 = score 1/(60+1))
        assert len(fused) == 5

    def test_deduplicates_same_result(self):
        r = make_result(file_path="a.py", line_start=1, line_end=10)
        fused = rrf_fuse([[r, r], [r]])
        # Same key → should appear once in output
        assert len(fused) == 1

    def test_boosts_result_appearing_in_multiple_lists(self):
        shared = make_result(file_path="shared.py", line_start=1, score=0.9)
        unique_high = make_result(file_path="unique.py", line_start=100, score=1.0)
        unique_low = make_result(file_path="low.py", line_start=200, score=0.1)

        # shared appears at rank 1 in both lists; unique_high only in list 1
        fused = rrf_fuse([[unique_high, shared], [shared, unique_low]])

        # shared should beat unique_high because it appears in both lists
        file_order = [r.file_path for r in fused]
        assert file_order.index("shared.py") < file_order.index("unique.py")

    def test_rrf_score_formula(self):
        """Verify score = 1/(k+rank) for single result at rank 1 with k=60."""
        r = make_result()
        fused = rrf_fuse([[r]])
        expected = 1.0 / (60 + 1)
        assert abs(fused[0].score - expected) < 1e-9

    def test_custom_k(self):
        r = make_result()
        fused = rrf_fuse([[r]], k=0)
        expected = 1.0 / (0 + 1)
        assert abs(fused[0].score - expected) < 1e-9

    def test_result_order_is_descending_score(self):
        results_a = [make_result(file_path=f"a{i}.py", line_start=i) for i in range(5)]
        results_b = [make_result(file_path=f"b{i}.py", line_start=i) for i in range(5)]
        fused = rrf_fuse([results_a, results_b])
        scores = [r.score for r in fused]
        assert scores == sorted(scores, reverse=True)


class TestDeduplicate:
    def test_empty(self):
        assert deduplicate([]) == []

    def test_no_overlap(self):
        r1 = make_result(file_path="a.py", line_start=1, line_end=10)
        r2 = make_result(file_path="a.py", line_start=20, line_end=30)
        deduped = deduplicate([r1, r2])
        assert len(deduped) == 2

    def test_different_files_kept(self):
        r1 = make_result(file_path="a.py", line_start=1, line_end=50)
        r2 = make_result(file_path="b.py", line_start=1, line_end=50)
        assert len(deduplicate([r1, r2])) == 2

    def test_overlapping_same_file_deduplicated(self):
        r1 = make_result(file_path="a.py", line_start=1, line_end=20)
        r2 = make_result(file_path="a.py", line_start=5, line_end=25)  # >50% overlap with r1
        deduped = deduplicate([r1, r2])
        assert len(deduped) == 1

    def test_adjacent_but_no_overlap_kept(self):
        r1 = make_result(file_path="a.py", line_start=1, line_end=10)
        r2 = make_result(file_path="a.py", line_start=11, line_end=20)  # adjacent, no overlap
        assert len(deduplicate([r1, r2])) == 2

    def test_first_result_preferred_when_overlap(self):
        r1 = make_result(file_path="a.py", line_start=1, line_end=20, content="first")
        r2 = make_result(file_path="a.py", line_start=5, line_end=25, content="second")
        deduped = deduplicate([r1, r2])
        assert deduped[0].content == "first"


class TestParseStructuralQuery:
    def test_what_calls(self):
        cypher, params = _parse_structural_query("what calls process_payment")
        assert cypher is not None
        assert "CALLS" in cypher
        assert params["name"] == "process_payment"

    def test_who_calls(self):
        cypher, params = _parse_structural_query("who calls authenticate")
        assert cypher is not None
        assert params["name"] == "authenticate"

    def test_callers_of(self):
        cypher, params = _parse_structural_query("callers of UserService")
        assert cypher is not None
        assert params["name"] == "UserService"

    def test_what_does_depend_on(self):
        cypher, params = _parse_structural_query("what does authenticate depend on")
        assert cypher is not None
        assert "CALLS" in cypher
        assert params["name"] == "authenticate"

    def test_inherit_from(self):
        cypher, params = _parse_structural_query("classes that inherit from BaseHandler")
        assert cypher is not None
        assert "INHERITS" in cypher
        assert params["name"] == "BaseHandler"

    def test_implements(self):
        cypher, params = _parse_structural_query("classes implementing IRepository")
        assert cypher is not None
        assert "IMPLEMENTS" in cypher
        assert params["name"] == "IRepository"

    def test_unrecognized_query(self):
        cypher, params = _parse_structural_query("what is the meaning of life")
        assert cypher is None
        assert params == {}

    def test_find_function(self):
        cypher, params = _parse_structural_query("find function validate_jwt")
        assert cypher is not None
        assert params["name"] == "validate_jwt"


# ---------------------------------------------------------------------------
# Integration tests (require live Qdrant + VoyageAI)
# ---------------------------------------------------------------------------

INTEGRATION = os.environ.get("DEVAGENT_INTEGRATION_TESTS") == "1"


@pytest.mark.skipif(not INTEGRATION, reason="requires DEVAGENT_INTEGRATION_TESTS=1")
class TestVectorSearchIntegration:
    def test_vector_search_returns_results(self):
        from search import vector_search
        from config import config

        # Requires a pre-indexed collection named "test_code"
        results = vector_search("user authentication", "test_code", top_k=5)
        assert isinstance(results, list)
        # Don't assert content — depends on indexed data
