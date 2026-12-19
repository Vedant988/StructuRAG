"""
OCR Data Models
===============
Defines data structures representing document geometry, text blocks, and OCR outputs.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class BoundingBox:
    """Axis-aligned bounding box in pixel coordinates (origin = top-left)."""

    x: float
    y: float
    width: float
    height: float
    page_width: float = 0.0
    page_height: float = 0.0

    @classmethod
    def from_box(
        cls,
        box: list[float],
        page_width: float = 0.0,
        page_height: float = 0.0,
    ) -> "BoundingBox":
        """Convert an ``[x1, y1, x2, y2]`` box to this representation."""
        if len(box) >= 4:
            x1, y1, x2, y2 = box[:4]
            return cls(
                x=round(float(x1), 2),
                y=round(float(y1), 2),
                width=round(float(max(0.0, x2 - x1)), 2),
                height=round(float(max(0.0, y2 - y1)), 2),
                page_width=float(page_width),
                page_height=float(page_height),
            )
        return cls(
            x=0.0,
            y=0.0,
            width=0.0,
            height=0.0,
            page_width=float(page_width),
            page_height=float(page_height),
        )

    # Backward compatibility alias
    from_surya = from_box

    def to_dict(self, normalized: bool = False) -> dict[str, float]:
        """
        Return dict representation.
        If normalized=True and page dimensions are known, return [0, 1] relative coordinates.
        Default normalized=False maintains backward compatibility for existing callers.
        """
        if normalized and self.page_width > 0 and self.page_height > 0:
            return {
                "x": round(self.x / self.page_width, 6),
                "y": round(self.y / self.page_height, 6),
                "width": round(self.width / self.page_width, 6),
                "height": round(self.height / self.page_height, 6),
            }
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}

    def to_normalized_dict(self) -> dict[str, float]:
        """Always return [0, 1] coordinates if page dimensions are available."""
        if self.page_width > 0 and self.page_height > 0:
            return {
                "x": round(self.x / self.page_width, 6),
                "y": round(self.y / self.page_height, 6),
                "width": round(self.width / self.page_width, 6),
                "height": round(self.height / self.page_height, 6),
            }
        return self.to_dict(normalized=False)


@dataclass
class TextBlock:
    """A single recognised text segment with positional metadata."""

    text: str
    bbox: BoundingBox
    confidence: float
    block_type: str = "line"      # line | heading | table | table-row | list
    page: int = 0
    block_id: str = ""            # stable id (tables / rows); the API falls back to positional ids
    html: str = ""                # rendered HTML for table blocks
    rows: list["TextBlock"] = field(default_factory=list)  # table-row children of a table


@dataclass
class OcrResult:
    """Per-document OCR output."""

    source_path: str
    pages: list[list[TextBlock]] = field(default_factory=list)
    page_markdowns: list[str] = field(default_factory=list)
    page_dimensions: list[dict[str, float]] = field(default_factory=list)

    @property
    def markdown(self) -> str:
        """Render all pages to a single Markdown string."""
        if self.page_markdowns:
            parts: list[str] = []
            for page_idx, md in enumerate(self.page_markdowns):
                clean_md = md.strip()
                if clean_md:
                    parts.append(f"## Page {page_idx + 1}\n\n{clean_md}\n")
            if parts:
                return "\n".join(parts)

        # Fallback to block reconstruction
        parts = []
        for page_idx, page_blocks in enumerate(self.pages):
            parts.append(f"## Page {page_idx + 1}\n")
            for block in page_blocks:
                line = block.text.strip()
                if not line:
                    continue
                if block.block_type == "table" and block.html:
                    parts.append(f"{block.html}\n")
                elif block.block_type == "heading":
                    parts.append(f"### {line}\n")
                else:
                    parts.append(f"{line}\n")
            parts.append("\n")
        return "\n".join(parts)

    def flat_blocks(self) -> list[TextBlock]:
        """Return all blocks across all pages as a flat list."""
        return [b for page in self.pages for b in page]
