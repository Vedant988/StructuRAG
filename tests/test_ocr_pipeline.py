"""
Tests — OCR Pipeline
====================
These tests use a synthetic PIL image so they run without real Surya models.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from structurag.ocr.pipeline import (
    BoundingBox,
    OcrResult,
    SuryaOcrEngine,
    TextBlock,
    _classify_block,
    markdown_with_bboxes,
)


# ── BoundingBox ────────────────────────────────────────────────────────────────

class TestBoundingBox:
    def test_from_surya_conversion(self) -> None:
        bbox = BoundingBox.from_surya([10.0, 20.0, 110.0, 45.0])
        assert bbox.x == 10.0
        assert bbox.y == 20.0
        assert bbox.width == 100.0
        assert bbox.height == 25.0

    def test_to_dict_keys(self) -> None:
        bbox = BoundingBox(x=5, y=5, width=50, height=10)
        d = bbox.to_dict()
        assert set(d.keys()) == {"x", "y", "width", "height"}


# ── _classify_block ────────────────────────────────────────────────────────────

class TestClassifyBlock:
    def test_empty_string_is_line(self) -> None:
        assert _classify_block("") == "line"

    def test_all_caps_short_is_heading(self) -> None:
        assert _classify_block("TITLE OF DOCUMENT") == "heading"

    def test_colon_ending_is_heading(self) -> None:
        assert _classify_block("Section 3:") == "heading"

    def test_long_uppercase_is_line(self) -> None:
        long_text = "A" * 61
        assert _classify_block(long_text) == "line"

    def test_normal_sentence_is_line(self) -> None:
        assert _classify_block("This is a normal legal clause text.") == "line"


# ── OcrResult ─────────────────────────────────────────────────────────────────

class TestOcrResult:
    def _make_result(self) -> OcrResult:
        bbox = BoundingBox(x=0, y=0, width=100, height=20)
        blocks = [
            TextBlock(text="HEADING ONE:", bbox=bbox, confidence=0.95, block_type="heading"),
            TextBlock(text="First line of text.", bbox=bbox, confidence=0.92, block_type="line"),
        ]
        return OcrResult(source_path="/tmp/test.png", pages=[blocks])

    def test_markdown_contains_heading(self) -> None:
        md = self._make_result().markdown
        assert "### HEADING ONE:" in md

    def test_markdown_contains_text(self) -> None:
        md = self._make_result().markdown
        assert "First line of text." in md

    def test_flat_blocks_count(self) -> None:
        result = self._make_result()
        assert len(result.flat_blocks()) == 2


# ── markdown_with_bboxes ───────────────────────────────────────────────────────

class TestMarkdownWithBboxes:
    def test_contains_data_bbox_attribute(self) -> None:
        bbox = BoundingBox(x=10, y=20, width=200, height=30)
        block = TextBlock(text="Kerala land record", bbox=bbox, confidence=0.9)
        result = OcrResult(source_path="/tmp/x.png", pages=[[block]])
        html_md = markdown_with_bboxes(result)
        assert "data-bbox=" in html_md
        assert "Kerala land record" in html_md

    def test_bbox_json_parseable(self) -> None:
        bbox = BoundingBox(x=5, y=15, width=80, height=25)
        block = TextBlock(text="Sample", bbox=bbox, confidence=0.88)
        result = OcrResult(source_path="/tmp/x.png", pages=[[block]])
        html_md = markdown_with_bboxes(result)
        # Extract JSON between data-bbox='...'
        import re
        match = re.search(r"data-bbox='({.*?})'", html_md)
        assert match, "data-bbox JSON not found"
        parsed = json.loads(match.group(1))
        assert parsed["x"] == 5
        assert parsed["width"] == 80


# ── Coordinate Normalization Pipeline ──────────────────────────────────────────

class TestCoordinateNormalization:
    def test_bounding_box_with_page_dimensions(self) -> None:
        # A4 page rendered at 200 DPI backend: 1653 x 2339 px
        pw, ph = 1653.0, 2339.0
        # Text line near top-left
        bbox = BoundingBox.from_box([96.0, 147.0, 1209.0, 243.0], page_width=pw, page_height=ph)
        assert bbox.x == 96.0
        assert bbox.y == 147.0
        assert bbox.width == 1113.0
        assert bbox.height == 96.0

        # Normalization [0, 1]
        norm = bbox.to_normalized_dict()
        assert 0.058 <= norm["x"] <= 0.059
        assert 0.062 <= norm["y"] <= 0.063
        assert 0.673 <= norm["width"] <= 0.674
        assert 0.041 <= norm["height"] <= 0.042

        # Verify mapping back onto frontend canvas (scale 1.5, 893 x 1263 px)
        frontend_w, frontend_h = 893.0, 1263.0
        fe_x = round(norm["x"] * frontend_w)
        fe_y = round(norm["y"] * frontend_h)
        fe_w = round(norm["width"] * frontend_w)
        fe_h = round(norm["height"] * frontend_h)

        assert fe_x == 52
        assert fe_y == 79
        assert fe_w == 601
        assert fe_h == 52
        # Bounds must never exceed page dimensions
        assert fe_x + fe_w <= frontend_w
        assert fe_y + fe_h <= frontend_h

    def test_ocr_result_page_dimensions_populated(self) -> None:
        result = OcrResult(
            source_path="/tmp/scan.pdf",
            page_dimensions=[{"page": 0, "width": 1653.0, "height": 2339.0}],
        )
        assert len(result.page_dimensions) == 1
        assert result.page_dimensions[0]["width"] == 1653.0
        assert result.page_dimensions[0]["height"] == 2339.0
