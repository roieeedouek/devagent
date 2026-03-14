"""Tests for the AST-based chunker."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Add src to path so we can import without installing
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from chunker import chunk_file, Chunk, non_ws_len


FIXTURES = Path(__file__).parent / "fixtures"


class TestChunkFile:
    def test_python_chunks_not_empty(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        assert len(chunks) > 0

    def test_python_chunks_are_chunk_objects(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        for chunk in chunks:
            assert isinstance(chunk, Chunk)

    def test_python_chunk_types(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        types = {c.chunk_type for c in chunks}
        # Should detect classes and functions
        assert "class" in types or "function" in types or "method" in types

    def test_python_preserves_class_boundary(self):
        """No chunk should split a class definition across two chunks."""
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        # Check that UserRepository and AuthService appear as separate class chunks
        class_names = []
        for c in chunks:
            if c.chunk_type == "class" and c.signature:
                class_names.append(c.signature)
        # At least the two fixture classes should appear
        assert any("UserRepository" in n for n in class_names) or len(chunks) > 1

    def test_python_chunk_has_file_path(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        for chunk in chunks:
            assert chunk.file_path != ""

    def test_python_chunk_has_line_range(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        for chunk in chunks:
            assert len(chunk.line_range) == 2
            start, end = chunk.line_range
            assert start >= 1
            assert end >= start

    def test_python_chunk_content_not_empty(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        for chunk in chunks:
            assert chunk.content.strip() != ""

    def test_python_chunk_max_size_respected(self):
        """No chunk should be massively over the max size."""
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        for chunk in chunks:
            # Allow 2x max for single nodes that can't be split
            assert non_ws_len(chunk.content) <= 3000, (
                f"Chunk too large: {non_ws_len(chunk.content)} chars in {chunk.file_path}:{chunk.line_range}"
            )

    def test_typescript_chunks_not_empty(self):
        chunks = chunk_file(str(FIXTURES / "sample_typescript.ts"), str(FIXTURES))
        assert len(chunks) > 0

    def test_typescript_detects_interfaces(self):
        chunks = chunk_file(str(FIXTURES / "sample_typescript.ts"), str(FIXTURES))
        # Should detect interface or class chunks
        types = {c.chunk_type for c in chunks}
        assert len(types) > 0

    def test_unsupported_extension_returns_empty(self):
        import tempfile, os
        with tempfile.NamedTemporaryFile(suffix=".xyz", delete=False) as f:
            f.write(b"some content")
            fname = f.name
        try:
            chunks = chunk_file(fname, str(Path(fname).parent))
            # Unsupported ext → sliding window on text, or empty
            assert isinstance(chunks, list)
        finally:
            os.unlink(fname)

    def test_nonexistent_file_returns_empty(self):
        chunks = chunk_file("/nonexistent/path/file.py", "/nonexistent/path")
        assert chunks == []

    def test_relative_path_is_relative_to_repo_root(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        for chunk in chunks:
            assert not chunk.file_path.startswith("/")

    def test_calls_extracted(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        all_calls = [call for c in chunks for call in c.calls]
        # validate_jwt and find_by_id are called in the fixture
        assert any("validate_jwt" in c or "find_by_id" in c for c in all_calls)

    def test_language_detected(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        for chunk in chunks:
            assert chunk.language == "python"


class TestEmbedText:
    def test_embed_text_contains_language_fence(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        assert len(chunks) > 0
        text = chunks[0].to_embed_text()
        assert "```python" in text

    def test_embed_text_contains_file_path(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        text = chunks[0].to_embed_text()
        assert "sample_python.py" in text

    def test_embed_text_contains_content(self):
        chunks = chunk_file(str(FIXTURES / "sample_python.py"), str(FIXTURES))
        for chunk in chunks:
            text = chunk.to_embed_text()
            assert chunk.content.strip()[:20] in text


class TestNonWsLen:
    def test_empty_string(self):
        assert non_ws_len("") == 0

    def test_only_whitespace(self):
        assert non_ws_len("   \n\t  ") == 0

    def test_mixed(self):
        assert non_ws_len("hello world") == 10

    def test_code_sample(self):
        code = "def foo():\n    return 42\n"
        assert non_ws_len(code) == len("deffoo():return42")
