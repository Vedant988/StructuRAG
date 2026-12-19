"""
Table Assembly
==============
Indra's layout head labels page regions (``page.blocks``) — including ``Table``
regions — but recognition still returns one text line per table *cell*.  This
module folds the lines inside each Table region into a single table block with:

* an HTML ``<table class="editorial-table">`` whose ``<tr data-row-id>`` hooks
  match the row blocks (so the UI can hover-sync rows with the scan), and
* one ``table-row`` child block per row with the row's union bounding box.

Rows are grouped by vertical centre, wrapped cells are merged, and columns are
anchored on the fullest rows — the same geometric approach Indra uses for its
Markdown tables.
"""

from __future__ import annotations

import html
from statistics import median

from .models import BoundingBox, TextBlock

TABLE_LABEL = "Table"
_REGION_PAD_PX = 4.0  # tolerance when testing whether a line centre lies in a region


# ── Geometry helpers ───────────────────────────────────────────────────────────

def _edges(b: BoundingBox) -> tuple[float, float, float, float]:
    return b.x, b.y, b.x + b.width, b.y + b.height


def _union(boxes: list[BoundingBox]) -> BoundingBox:
    x0 = min(b.x for b in boxes)
    y0 = min(b.y for b in boxes)
    x1 = max(b.x + b.width for b in boxes)
    y1 = max(b.y + b.height for b in boxes)
    ref = boxes[0]
    return BoundingBox(
        x=round(x0, 2),
        y=round(y0, 2),
        width=round(x1 - x0, 2),
        height=round(y1 - y0, 2),
        page_width=ref.page_width,
        page_height=ref.page_height,
    )


def _centre_inside(b: BoundingBox, region: list[float]) -> bool:
    cx, cy = b.x + b.width / 2, b.y + b.height / 2
    x0, y0, x1, y1 = region
    pad = _REGION_PAD_PX
    return x0 - pad <= cx <= x1 + pad and y0 - pad <= cy <= y1 + pad


# ── Row / column structure ─────────────────────────────────────────────────────

def _group_rows(lines: list[TextBlock]) -> list[list[int]]:
    """Cluster cell lines into rows by vertical centre (top→bottom, left→right)."""
    centres = [l.bbox.y + l.bbox.height / 2 for l in lines]
    h = median(l.bbox.height for l in lines) or 1.0
    rows: list[list[int]] = []
    for i in sorted(range(len(lines)), key=lambda k: centres[k]):
        if rows and abs(centres[i] - sum(centres[k] for k in rows[-1]) / len(rows[-1])) < 0.5 * h:
            rows[-1].append(i)
        else:
            rows.append([i])
    return [sorted(r, key=lambda k: lines[k].bbox.x) for r in rows]


def _merge_wrapped(rows: list[list[int]], lines: list[TextBlock]) -> list[list[int]]:
    """Join continuation lines of wrapped cells into the row above."""
    if len(rows) < 3:
        return rows
    h = median(l.bbox.height for l in lines)
    gaps = [
        min(lines[k].bbox.y for k in nxt) - max(lines[k].bbox.y + lines[k].bbox.height for k in cur)
        for cur, nxt in zip(rows[:-1], rows[1:])
    ]
    med = median(gaps)
    out = [list(rows[0])]
    prev = rows[0]
    for gap, row in zip(gaps, rows[1:]):
        if gap < 0.5 * med and gap < 0.6 * h and len(row) < len(prev):
            out[-1] += row
        else:
            out.append(list(row))
        prev = row
    return out


def _column_edges(rows: list[list[int]], lines: list[TextBlock], width: int):
    """Column bands from the rows with the most cells, widened to neighbour midpoints."""
    full = [r for r in rows if len(r) == width]
    bands = [
        (
            median(lines[r[c]].bbox.x for r in full),
            median(lines[r[c]].bbox.x + lines[r[c]].bbox.width for r in full),
        )
        for c in range(width)
    ]
    edges = (
        [float("-inf")]
        + [(bands[c][1] + bands[c + 1][0]) / 2 for c in range(width - 1)]
        + [float("inf")]
    )
    return bands, edges


def _row_cells(row: list[int], lines: list[TextBlock], bands, edges, width: int) -> dict[int, tuple[int, str]]:
    """Map a row's lines onto column bands → {first_col: (colspan, text)}."""
    cells: dict[int, tuple[int, str]] = {}
    for k in sorted(row, key=lambda k: (lines[k].bbox.y, lines[k].bbox.x)):
        x0, _, x1, _ = _edges(lines[k].bbox)
        first = max(0, sum(1 for e in edges[1:-1] if e <= x0))
        last = min(width - 1, sum(1 for e in edges[1:-1] if e <= x1))
        span = [
            c
            for c in range(first, last + 1)
            if min(x1, bands[c][1]) - max(x0, bands[c][0]) > 0.5 * (bands[c][1] - bands[c][0])
        ] or [first]
        c0 = span[0]
        prev = cells.get(c0)
        text = lines[k].text if prev is None else f"{prev[1]} {lines[k].text}"
        cells[c0] = (len(span) if prev is None else max(prev[0], len(span)), text)
    return cells


# ── Table block construction ───────────────────────────────────────────────────

def _build_table(lines: list[TextBlock], table_id: str, page: int) -> list[TextBlock]:
    """Return [optional title block, table block] for the lines of one table region."""
    rows = _group_rows(lines)
    out: list[TextBlock] = []

    # A first row that is one wide line above a multi-column grid is the table's title.
    span_x = max(l.bbox.x + l.bbox.width for l in lines) - min(l.bbox.x for l in lines)
    if (
        len(rows) > 2
        and len(rows[0]) == 1
        and max(len(r) for r in rows) > 1
        and lines[rows[0][0]].bbox.width > 0.6 * span_x
    ):
        title = lines[rows[0][0]]
        out.append(
            TextBlock(text=title.text, bbox=title.bbox, confidence=title.confidence,
                      block_type="heading", page=page)
        )
        lines = [l for i, l in enumerate(lines) if i != rows[0][0]]
        rows = _group_rows(lines)

    width = max(len(r) for r in rows)
    bands, edges = _column_edges(rows, lines, width)
    rows = _merge_wrapped(rows, lines)

    html_rows: list[str] = []
    row_blocks: list[TextBlock] = []
    for ri, row in enumerate(rows):
        row_id = f"{table_id}-r{ri}"
        tag = "th" if ri == 0 and len(rows) > 1 else "td"
        cells = _row_cells(row, lines, bands, edges, width)

        tds: list[str] = []
        c = 0
        while c < width:
            if c in cells:
                n, text = cells[c]
                attr = f' colspan="{n}"' if n > 1 else ""
                tds.append(f"<{tag}{attr}>{html.escape(text, quote=False)}</{tag}>")
                c += n
            else:
                tds.append(f"<{tag}></{tag}>")
                c += 1
        html_rows.append(f'<tr data-row-id="{row_id}">' + "".join(tds) + "</tr>")

        row_lines = [lines[k] for k in row]
        row_blocks.append(
            TextBlock(
                text=" | ".join(t for _, (_, t) in sorted(cells.items())),
                bbox=_union([l.bbox for l in row_lines]),
                confidence=min(l.confidence for l in row_lines),
                block_type="table-row",
                page=page,
                block_id=row_id,
            )
        )

    out.append(
        TextBlock(
            text="\n".join(r.text for r in row_blocks),
            bbox=_union([l.bbox for l in lines]),
            confidence=sum(l.confidence for l in lines) / len(lines),
            block_type="table",
            page=page,
            block_id=table_id,
            html='<table class="editorial-table">\n' + "\n".join(html_rows) + "\n</table>",
            rows=row_blocks,
        )
    )
    return out


def fold_table_regions(lines: list[TextBlock], layout_blocks: list[dict], page: int) -> list[TextBlock]:
    """
    Replace the cell lines inside every ``Table`` layout region with one table
    block (placed where the table's first line sat in reading order).
    Lines outside tables, and regions with fewer than two lines, are untouched.
    """
    regions = [
        b["bbox"] for b in (layout_blocks or [])
        if b.get("label") == TABLE_LABEL and len(b.get("bbox") or []) == 4
    ]
    if not regions or not lines:
        return lines

    owner: dict[int, int] = {}
    for li, line in enumerate(lines):
        for ri, region in enumerate(regions):
            if _centre_inside(line.bbox, region):
                owner[li] = ri
                break

    members: dict[int, list[int]] = {}
    for li, ri in owner.items():
        members.setdefault(ri, []).append(li)
    tables = {ri: idxs for ri, idxs in members.items() if len(idxs) >= 2}
    if not tables:
        return lines

    first_line = {min(idxs): ri for ri, idxs in tables.items()}
    folded = {li for idxs in tables.values() for li in idxs}

    out: list[TextBlock] = []
    for li, line in enumerate(lines):
        if li in first_line:
            ri = first_line[li]
            table_lines = [lines[k] for k in sorted(tables[ri])]
            out.extend(_build_table(table_lines, f"p{page}-t{ri}", page))
        elif li not in folded:
            out.append(line)
    return out
