"""
Surya OCR Pipeline — Visual Debugger
=====================================
Run this script on any image file to see exactly what happens at every stage.

Usage:
    python debug_ocr/visualize_pipeline.py path/to/image.jpg

Output (saved to debug_ocr/output/<timestamp>/):
    01_original.png           — the input image as received
    02_heatmap.png            — raw SegFormer heatmap (bright = high text probability)
    02_affinity_map.png       — affinity map (line grouping signal)
    03_detected_boxes.png     — image with all detected polygon boxes drawn
    04_slices/                — each individual line-crop surya feeds to recognition
        slice_000.png
        slice_001.png
        ...
    05_final_overlay.png      — original image with recognized text overlaid on each box
    06_report.txt             — full text dump with confidence per line
"""

import sys
import os
import argparse
from datetime import datetime
from pathlib import Path

# ── Make sure project root is on path ─────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
from PIL import Image, ImageDraw, ImageFont


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def get_font(size: int = 14):
    """Try to load a decent font, fall back to default."""
    candidates = [
        "arial.ttf", "Arial.ttf",
        "DejaVuSans.ttf",
        "LiberationSans-Regular.ttf",
        "FreeSans.ttf",
    ]
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            pass
    return ImageFont.load_default()


def hex_to_rgba(hex_color: str, alpha: int = 255) -> tuple:
    """Convert a 6-char hex color string to an RGBA tuple."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (r, g, b, alpha)


def draw_polygons(image: Image.Image, polygons, color="00FF88", width=2, labels=None) -> Image.Image:
    """Draw polygon boxes on a copy of the image."""
    out = image.copy().convert("RGBA")
    overlay = Image.new("RGBA", out.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = get_font(12)

    outline = hex_to_rgba(color, 220)
    fill = hex_to_rgba(color, 48)

    for i, poly in enumerate(polygons):
        pts = [tuple(map(int, p)) for p in poly]
        draw.polygon(pts, outline=outline, fill=fill, width=width)
        if labels:
            draw.text((pts[0][0] + 3, pts[0][1] + 1), str(labels[i]), fill=(255, 255, 255, 200), font=font)

    out = Image.alpha_composite(out, overlay)
    return out.convert("RGB")


def heatmap_to_rgb(heatmap_array: np.ndarray) -> Image.Image:
    """Convert a float32 [0,1] heatmap to a colour image (jet colormap)."""
    h = np.clip(heatmap_array, 0, 1)
    # Jet-style: blue → cyan → green → yellow → red
    r = np.clip(1.5 - abs(4 * h - 3), 0, 1)
    g = np.clip(1.5 - abs(4 * h - 2), 0, 1)
    b = np.clip(1.5 - abs(4 * h - 1), 0, 1)
    rgb = np.stack([r, g, b], axis=-1)
    return Image.fromarray((rgb * 255).astype(np.uint8))


def overlay_text_on_image(image: Image.Image, text_lines) -> Image.Image:
    """
    Draw green polygons + recognized text on a copy of the image.
    text_lines: list of surya TextLine objects (have .polygon, .text, .confidence)
    """
    out = image.copy().convert("RGBA")
    overlay = Image.new("RGBA", out.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = get_font(13)
    small_font = get_font(10)

    for line in text_lines:
        poly = [tuple(map(int, p)) for p in line.polygon]
        conf = getattr(line, "confidence", 1.0)

        # Color by confidence: red (low) → yellow (mid) → green (high)
        r = int(255 * (1 - conf))
        g = int(255 * conf)
        fill_color = (r, g, 0, 50)
        outline_color = (r, g, 0, 220)

        draw.polygon(poly, fill=fill_color, outline=outline_color, width=2)

        # Place text above the box
        x = min(p[0] for p in poly)
        y = max(min(p[1] for p in poly) - 16, 0)
        label = f"{line.text[:60]}{'…' if len(line.text) > 60 else ''}"
        draw.text((x, y), label, fill=(255, 255, 255, 230), font=font)

        # Confidence badge
        cx = max(p[0] for p in poly) - 38
        cy = min(p[1] for p in poly)
        draw.rectangle([cx, cy, cx + 38, cy + 14], fill=(0, 0, 0, 160))
        draw.text((cx + 2, cy + 1), f"{conf:.2f}", fill=(255, 230, 0, 255), font=small_font)

    out = Image.alpha_composite(out, overlay)
    return out.convert("RGB")


# ─────────────────────────────────────────────────────────────────────────────
# Main Pipeline Visualizer
# ─────────────────────────────────────────────────────────────────────────────

def run(image_path: str, device: str = "cpu") -> tuple:
    image_path = Path(image_path).resolve()
    if not image_path.exists():
        print(f"[ERROR] File not found: {image_path}")
        sys.exit(1)

    # Output folder
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "debug_ocr" / "output" / f"{image_path.stem}_{ts}"
    slices_dir = out_dir / "04_slices"
    out_dir.mkdir(parents=True, exist_ok=True)
    slices_dir.mkdir(exist_ok=True)

    print("\n" + "="*60)
    print("  Surya OCR Visual Debugger")
    print(f"  Image : {image_path}")
    print(f"  Output: {out_dir}")
    print("="*60 + "\n")

    # ── Stage 1: Load image ───────────────────────────────────────────────────
    print("[1/5] Loading image…")
    image = Image.open(image_path).convert("RGB")
    image.save(out_dir / "01_original.png")
    print(f"      Size: {image.size[0]}x{image.size[1]} px  ->  saved 01_original.png")

    # ── Stage 2: Load only the two models we actually need ────────────────────
    print("\n[2/5] Loading Surya models (detection + recognition only)…")
    from surya.detection import DetectionPredictor
    from surya.recognition import RecognitionPredictor

    det_predictor = DetectionPredictor(device=device)
    rec_predictor = RecognitionPredictor(device=device)
    print("      Loaded: detection + recognition (layout/table_rec/ocr_error skipped)")

    # ── Stage 3: Detection ────────────────────────────────────────────────────
    print("\n[3/5] Running detection (SegFormer heatmap -> polygon boxes)...")
    det_results = det_predictor([image], include_maps=True)
    det_result = det_results[0]

    # Save heatmap
    if det_result.heatmap is not None:
        hm_arr = np.array(det_result.heatmap).astype(np.float32) / 255.0
        heatmap_rgb = hm_arr  # already PIL from surya
        colorized = heatmap_to_rgb(hm_arr)
        colorized_resized = colorized.resize(image.size, Image.BILINEAR)
        colorized_resized.save(out_dir / "02_heatmap.png")
        print("      Heatmap saved  ->  02_heatmap.png")

    if det_result.affinity_map is not None:
        aff_arr = np.array(det_result.affinity_map).astype(np.float32) / 255.0
        aff_colorized = heatmap_to_rgb(aff_arr)
        aff_colorized.resize(image.size, Image.BILINEAR).save(out_dir / "02_affinity_map.png")
        print("      Affinity map saved  ->  02_affinity_map.png")

    # Save boxes overlay
    polygons = [b.polygon for b in det_result.bboxes]
    confs = [f"{b.confidence:.2f}" for b in det_result.bboxes]
    boxes_img = draw_polygons(image, polygons, color="00FF88", width=2, labels=confs)
    boxes_img.save(out_dir / "03_detected_boxes.png")
    print(f"      {len(polygons)} text lines detected  ->  saved 03_detected_boxes.png")

    # ── Stage 4: Slicing ──────────────────────────────────────────────────────
    print("\n[4/5] Slicing line crops for recognition…")
    from surya.input.processing import convert_if_not_rgb, slice_polys_from_image

    proc_image = rec_predictor.processor.image_processor(image)
    slices = slice_polys_from_image(proc_image, polygons)

    for i, sl in enumerate(slices):
        if isinstance(sl, np.ndarray):
            # surya returns float32 arrays in [0,1] or [0,255] range - normalize to uint8
            arr = sl.squeeze()  # remove any leading dim e.g. (1, H, W, C) -> (H, W, C)
            if arr.dtype != np.uint8:
                # if float, assume [0,1] range
                if arr.max() <= 1.0:
                    arr = (arr * 255).astype(np.uint8)
                else:
                    arr = arr.astype(np.uint8)
            if arr.ndim == 3 and arr.shape[0] in (1, 3):
                # channel-first (C, H, W) -> channel-last (H, W, C)
                arr = np.transpose(arr, (1, 2, 0))
            sl_pil = Image.fromarray(arr)
        else:
            sl_pil = sl
        sl_pil.save(slices_dir / f"slice_{i:03d}.png")

    print(f"      {len(slices)} slices saved  ->  04_slices/slice_000.png ... slice_{len(slices)-1:03d}.png")

    # ── Stage 5: Recognition ──────────────────────────────────────────────────
    print("\n[5/5] Running recognition (Foundation encoder-decoder)…")
    ocr_results = rec_predictor(
        [image],
        det_predictor=det_predictor,
        sort_lines=True,
    )
    ocr_result = ocr_results[0]
    text_lines = ocr_result.text_lines
    print(f"      {len(text_lines)} text lines recognized")

    # Final overlay
    final_img = overlay_text_on_image(image, text_lines)
    final_img.save(out_dir / "05_final_overlay.png")
    print("      Saved  ->  05_final_overlay.png")

    # ── Stage 6: Text report ──────────────────────────────────────────────────
    report_lines = [
        f"Surya OCR Debug Report",
        f"Image: {image_path}",
        f"Size: {image.size[0]}x{image.size[1]}",
        f"Lines detected: {len(polygons)}",
        f"Lines recognized: {len(text_lines)}",
        "-" * 60,
        "",
    ]
    for i, line in enumerate(text_lines):
        conf = getattr(line, "confidence", 0.0)
        report_lines.append(f"[{i:03d}] conf={conf:.3f}  |  {line.text}")

    report_path = out_dir / "06_report.txt"
    report_path.write_text("\n".join(report_lines), encoding="utf-8")
    print("      Text report  ->  06_report.txt")

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "="*60)
    print("  Done! All outputs in:")
    print(f"  {out_dir}")
    print("="*60)
    print(f"\n  Files:")
    for f in sorted(out_dir.rglob("*")):
        if f.is_file():
            rel = f.relative_to(out_dir)
            size_kb = f.stat().st_size / 1024
            print(f"    {str(rel):<45} {size_kb:6.1f} KB")

    print("\n  Extracted text preview:")
    print("  " + "-"*56)
    for line in text_lines[:10]:
        conf = getattr(line, "confidence", 0.0)
        # encode safely for Windows terminal
        text_preview = line.text[:70].encode("ascii", errors="replace").decode("ascii")
        print(f"  [{conf:.2f}] {text_preview}")
    if len(text_lines) > 10:
        print(f"  ... and {len(text_lines) - 10} more lines (see 06_report.txt)")

    return out_dir, text_lines


# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import traceback
    parser = argparse.ArgumentParser(
        description="Visual debugger for the Surya OCR pipeline"
    )
    parser.add_argument("image", help="Path to the image file to process")
    parser.add_argument(
        "--device", default="cpu", choices=["cpu", "cuda", "mps"],
        help="Device to run models on (default: cpu)"
    )
    args = parser.parse_args()
    try:
        run(args.image, device=args.device)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
