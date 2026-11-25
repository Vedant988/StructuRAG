/**
 * Indra OCR Studio — Bounding Box Overlay Renderer
 */

import { el } from './dom.js';
import { state } from './state.js';
import { normalizeBBox } from './geometry.js';
import { handleBlockHover } from './hover-sync.js';

export function renderBoundingBoxes(blocks) {
  el.stageSvg.innerHTML = '';
  if (!blocks || !blocks.length) return;

  blocks.forEach((block) => {
    const box = normalizeBBox(block.bbox, state.naturalWidth, state.naturalHeight);
    if (box.width <= 0 || box.height <= 0) return;

    const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    const isTablePerimeter = block.type === 'table';
    const isLowConf = typeof block.conf === 'number' && block.conf < 0.90;
    rect.setAttribute('class', `bbox-rect ${isTablePerimeter ? 'table-perimeter' : (block.type || 'line')}${isLowConf ? ' low-conf' : ''}`);
    rect.setAttribute('data-id', block.id);
    rect.setAttribute('x', box.x);
    rect.setAttribute('y', box.y);
    rect.setAttribute('width', box.width);
    rect.setAttribute('height', box.height);
    rect.setAttribute('rx', '2');

    if (!isTablePerimeter) {
      rect.addEventListener('mouseenter', () => handleBlockHover(block.id, true));
      rect.addEventListener('mouseleave', () => handleBlockHover(block.id, false));
    }

    el.stageSvg.appendChild(rect);
  });
}
