/**
 * Indra OCR Studio — Coordinate Normalization Utility (Zero-Drift Geometry)
 * Normalizes any incoming bounding box geometry to exact image pixel coordinates.
 */

/**
 * Normalizes any incoming bounding box geometry to exact image pixel coordinates.
 * Handles:
 *   1. Pre-normalized coordinates: { x, y, width, height, _normalized: true }
 *   2. 0–1 normalized ratios: { x, y, width, height } or [a, b, c, d] where values <= 1.05
 *   3. Explicit reference dimensions: { x, y, width, height, page_width, page_height }
 *   4. 4-element arrays: [x1, y1, x2, y2] or [x, y, width, height]
 *   5. Pixel coordinates matching natural image dimensions
 */
export function normalizeBBox(rawBox, imgW, imgH) {
  if (!rawBox) return { x: 0, y: 0, width: 0, height: 0, _normalized: true };

  // Format 1: Object with explicit { x, y, width, height }
  if (typeof rawBox === 'object' && !Array.isArray(rawBox)) {
    if (rawBox._normalized) {
      return {
        x: Math.round(rawBox.x || 0),
        y: Math.round(rawBox.y || 0),
        width: Math.round(Math.max(0, rawBox.width || 0)),
        height: Math.round(Math.max(0, rawBox.height || 0)),
        _normalized: true,
      };
    }

    if ('x' in rawBox && 'width' in rawBox) {
      let x = Number(rawBox.x) || 0;
      let y = Number(rawBox.y) || 0;
      let w = Number(rawBox.width) || 0;
      let h = Number(rawBox.height) || 0;

      // Reference dimensions from backend (e.g. 200 DPI PDF render)
      const refW = Number(rawBox.page_width || rawBox.pageW || rawBox.image_width || 0);
      const refH = Number(rawBox.page_height || rawBox.pageH || rawBox.image_height || 0);
      if (refW > 0 && refH > 0 && (x > 1.05 || y > 1.05 || w > 1.05 || h > 1.05)) {
        x = (x / refW) * imgW;
        y = (y / refH) * imgH;
        w = (w / refW) * imgW;
        h = (h / refH) * imgH;
        return {
          x: Math.round(x),
          y: Math.round(y),
          width: Math.round(Math.max(0, w)),
          height: Math.round(Math.max(0, h)),
          _normalized: true,
        };
      }

      // Check if 0–1 normalized ratios (scales by imgW, imgH)
      if (x <= 1.05 && y <= 1.05 && w <= 1.05 && h <= 1.05 && (w > 0 || h > 0)) {
        x *= imgW;
        y *= imgH;
        w *= imgW;
        h *= imgH;
      }

      return {
        x: Math.round(x),
        y: Math.round(y),
        width: Math.round(Math.max(0, w)),
        height: Math.round(Math.max(0, h)),
        _normalized: true,
      };
    }

    // Format 2: Object with coordinate corners { x1, y1, x2, y2 } or { xmin, ymin, xmax, ymax }
    let x1 = Number(rawBox.x1 ?? rawBox.xmin ?? 0);
    let y1 = Number(rawBox.y1 ?? rawBox.ymin ?? 0);
    let x2 = Number(rawBox.x2 ?? rawBox.xmax ?? 0);
    let y2 = Number(rawBox.y2 ?? rawBox.ymax ?? 0);

    const refW = Number(rawBox.page_width || rawBox.pageW || 0);
    const refH = Number(rawBox.page_height || rawBox.pageH || 0);
    if (refW > 0 && refH > 0 && (x2 > 1.05 || y2 > 1.05)) {
      x1 = (x1 / refW) * imgW;
      x2 = (x2 / refW) * imgW;
      y1 = (y1 / refH) * imgH;
      y2 = (y2 / refH) * imgH;
      return {
        x: Math.round(x1),
        y: Math.round(y1),
        width: Math.round(Math.max(0, x2 - x1)),
        height: Math.round(Math.max(0, y2 - y1)),
        _normalized: true,
      };
    }

    if (x2 <= 1.05 && y2 <= 1.05 && (x2 > 0 || y2 > 0)) {
      x1 *= imgW;
      x2 *= imgW;
      y1 *= imgH;
      y2 *= imgH;
    }

    return {
      x: Math.round(x1),
      y: Math.round(y1),
      width: Math.round(Math.max(0, x2 - x1)),
      height: Math.round(Math.max(0, y2 - y1)),
      _normalized: true,
    };
  }

  // Format 3: Array [a, b, c, d]
  if (Array.isArray(rawBox) && rawBox.length >= 4) {
    let [a, b, c, d] = rawBox.map(Number);

    // Check if 0–1 normalized
    if (a <= 1.05 && b <= 1.05 && c <= 1.05 && d <= 1.05 && (c > 0 || d > 0)) {
      a *= imgW;
      c *= imgW;
      b *= imgH;
      d *= imgH;
    }

    // Disambiguation between [x, y, w, h] and [x1, y1, x2, y2]:
    // In [x1, y1, x2, y2], y2 MUST be greater than y1 (d > b) and x2 MUST be greater than x1 (c > a).
    if (d <= b || c <= a) {
      return {
        x: Math.round(a),
        y: Math.round(b),
        width: Math.round(Math.max(0, c)),
        height: Math.round(Math.max(0, d)),
        _normalized: true,
      };
    }

    return {
      x: Math.round(a),
      y: Math.round(b),
      width: Math.round(Math.max(0, c - a)),
      height: Math.round(Math.max(0, d - b)),
      _normalized: true,
    };
  }

  return { x: 0, y: 0, width: 0, height: 0, _normalized: true };
}
