# Surya OCR Visual Debugger

A standalone tool to inspect every stage of the Surya OCR pipeline visually.

## Usage

```bash
python debug_ocr/visualize_pipeline.py path/to/your/image.jpg
```

With GPU:
```bash
python debug_ocr/visualize_pipeline.py path/to/your/image.jpg --device cuda
```

## What it produces

Each run creates a timestamped folder under `debug_ocr/output/<image_name>_<timestamp>/`:

| File | What it shows |
|---|---|
| `01_original.png` | Input image as loaded |
| `02_heatmap.png` | SegFormer heatmap — bright pixels = high text probability (jet colormap) |
| `02_affinity_map.png` | Affinity map — used to group characters into lines |
| `03_detected_boxes.png` | Image with detected polygon boxes + confidence scores drawn on top |
| `04_slices/` | Every individual line-crop that gets fed into the recognition model |
| `05_final_overlay.png` | Final image with recognized text overlaid (color = confidence: red→green) |
| `06_report.txt` | Full text dump: one line per detected region with confidence score |

## Pipeline stages visualized

```
01_original     →  02_heatmap         →  03_detected_boxes
(input)            (SegFormer output)     (polygon decoding)
                                               ↓
06_report  ←  05_final_overlay  ←  04_slices/
(text dump)   (text + boxes)       (line crops → recognition model)
```

## Tips for optimization

- If `02_heatmap.png` shows many false positives, tune `DETECTOR_TEXT_THRESHOLD` in `surya/settings.py`
- If `03_detected_boxes.png` misses lines, try reducing `DETECTOR_BLANK_THRESHOLD`
- If `04_slices/` has badly cropped lines, check the `DETECTOR_BOX_Y_EXPAND_MARGIN` setting
- Low confidence lines in `05_final_overlay.png` (red color) = recognition struggling — try `highres_images` mode
