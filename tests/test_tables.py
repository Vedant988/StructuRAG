"""
Tests — Table assembly from Indra layout regions
================================================
Synthetic cell lines + a "Table" layout region, no OCR models required.
"""

from __future__ import annotations

from structurag.ocr.formatters import apply_layout_headings
from structurag.ocr.models import BoundingBox, TextBlock
from structurag.ocr.tables import fold_table_regions

PAGE_W, PAGE_H = 1600.0, 1100.0


def _line(text: str, x: float, y: float, w: float = 120.0, h: float = 30.0, conf: float = 0.99) -> TextBlock:
    return TextBlock(
        text=text,
        bbox=BoundingBox(x=x, y=y, width=w, height=h, page_width=PAGE_W, page_height=PAGE_H),
        confidence=conf,
    )


def _grid() -> list[TextBlock]:
    cols = [120, 440, 780]
    rows = [["Region", "Units", "Revenue"], ["North", "12,400", "$1.24M"], ["South", "9,870", "$0.98M"]]
    return [_line(t, cols[c], 280 + r * 70) for r, row in enumerate(rows) for c, t in enumerate(row)]


TABLE_REGION = {"label": "Table", "bbox": [110.0, 270.0, 920.0, 460.0]}


class TestFoldTableRegions:
    def test_cell_lines_become_one_table_with_rows(self) -> None:
        intro = _line("Intro paragraph", 100, 160, w=700)
        outro = _line("Footnote", 100, 600, w=400)
        blocks = fold_table_regions([intro, *_grid(), outro], [TABLE_REGION], page=0)

        assert [b.block_type for b in blocks] == ["line", "table", "line"]
        table = blocks[1]
        assert table.block_id == "p0-t0"
        assert [r.block_type for r in table.rows] == ["table-row"] * 3
        assert table.rows[1].text == "North | 12,400 | $1.24M"

    def test_html_has_header_and_row_hooks_matching_row_ids(self) -> None:
        table = fold_table_regions(_grid(), [TABLE_REGION], page=2)[0]
        assert table.html.startswith('<table class="editorial-table">')
        assert "<th>Region</th>" in table.html
        for row in table.rows:
            assert f'data-row-id="{row.block_id}"' in table.html
        assert table.rows[0].block_id == "p2-t0-r0"

    def test_cell_text_is_html_escaped(self) -> None:
        lines = _grid()
        lines[4].text = "<b>12,400</b> & more"
        table = fold_table_regions(lines, [TABLE_REGION], page=0)[0]
        assert "&lt;b&gt;12,400&lt;/b&gt; &amp; more" in table.html
        assert "<b>" not in table.html

    def test_table_bbox_is_union_of_cells(self) -> None:
        table = fold_table_regions(_grid(), [TABLE_REGION], page=0)[0]
        assert (table.bbox.x, table.bbox.y) == (120, 280)
        assert table.bbox.x + table.bbox.width == 900
        assert table.bbox.page_width == PAGE_W

    def test_no_table_regions_leaves_lines_untouched(self) -> None:
        lines = _grid()
        assert fold_table_regions(lines, [{"label": "Text", "bbox": [0, 0, 10, 10]}], page=0) == lines

    def test_single_line_region_is_not_a_table(self) -> None:
        lines = [_line("Lonely", 130, 290)]
        assert fold_table_regions(lines, [TABLE_REGION], page=0) == lines

    def test_wide_first_row_becomes_title_heading(self) -> None:
        title = _line("Quarterly Sales Summary", 120, 210, w=780)
        region = {"label": "Table", "bbox": [110.0, 200.0, 920.0, 460.0]}
        blocks = fold_table_regions([title, *_grid()], [region], page=0)
        assert [b.block_type for b in blocks] == ["heading", "table"]
        assert "Quarterly" not in blocks[1].html


class TestApplyLayoutHeadings:
    def test_section_header_region_promotes_line(self) -> None:
        title, body = _line("Summary", 100, 90), _line("Body text", 100, 200)
        apply_layout_headings([title, body], [{"label": "Section-Header", "bbox": [95, 85, 260, 125]}])
        assert title.block_type == "heading"
        assert body.block_type == "line"
