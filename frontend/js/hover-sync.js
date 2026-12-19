/**
 * Indra OCR Studio — Bidirectional Hover Synchronisation
 */

import { el } from './dom.js';
import { state } from './state.js';
import { normalizeBBox } from './geometry.js';
import { pageSize } from './pages.js';

export function handleBlockHover(blockId, isHovered) {
  if (isHovered) {
    state.hoveredBlockId = blockId;

    // 1. Highlight SVG Bounding Box
    const svgRect = el.stageSvg.querySelector(`[data-id="${blockId}"]`);
    if (svgRect) svgRect.classList.add('is-hovered');

    // 2. Highlight Right Output Flow Block
    const flowEl = el.renderedFlow.querySelector(`[data-id="${blockId}"]`);
    if (flowEl) {
      flowEl.classList.add('is-hovered');
      if (state.activeTab === 'rendered') {
        flowEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    }

    // 3. Highlight specific Table Row if this matches a row ID
    const tableRow = el.renderedFlow.querySelector(`tr[data-row-id="${blockId}"]`);
    if (tableRow) {
      tableRow.classList.add('is-hovered');
      if (state.activeTab === 'rendered') {
        tableRow.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    }

    // 4. Update Coordinate Ticker
    const block = state.extraction?.blocks.find((b) => b.id === blockId);
    if (block) {
      const page = block.page ?? 0;
      const size = pageSize(page);
      const box = normalizeBBox(block.bbox, size.width, size.height);
      const title = block.text ? `"${block.text.slice(0, 32)}${block.text.length > 32 ? '…' : ''}"` : (block.label || block.type);
      const pagePrefix = state.pageCount > 1 ? `p.${page + 1} · ` : '';
      const offPage = page !== state.currentPage ? ' · click to view' : '';
      el.coordTicker.textContent = `${pagePrefix}Block #${block.id} · ${(block.conf * 100).toFixed(1)}% · [x:${box.x}, y:${box.y}, w:${box.width}, h:${box.height} px] · ${title}${offPage}`;
    }
  } else {
    state.hoveredBlockId = null;

    const svgRect = el.stageSvg.querySelector(`[data-id="${blockId}"]`);
    if (svgRect) svgRect.classList.remove('is-hovered');

    const flowEl = el.renderedFlow.querySelector(`[data-id="${blockId}"]`);
    if (flowEl) flowEl.classList.remove('is-hovered');

    const tableRow = el.renderedFlow.querySelector(`tr[data-row-id="${blockId}"]`);
    if (tableRow) tableRow.classList.remove('is-hovered');

    el.coordTicker.textContent = 'Hover bounding box or text block to inspect geometry';
  }
}
