/**
 * Indra OCR Studio — Sheet Footer Metrics & Review Queue
 * Summarises an extraction and lets reviewers step through low-confidence lines.
 */

import { el } from './dom.js';
import { state } from './state.js';
import { revealBlock } from './pages.js';

export const REVIEW_THRESHOLD = 0.9;

let reviewQueue = [];
let reviewCursor = -1;

function confidenceLevel(conf) {
  if (conf >= 0.95) return 'high';
  if (conf >= 0.85) return 'mid';
  return 'low';
}

export function updateSheetMetrics(extraction, tableCount) {
  const blocks = extraction.blocks;
  const displayable = blocks.filter((b) => b.type !== 'table-row');
  el.metricBlocks.textContent = displayable.length;
  el.metricTables.textContent = tableCount;
  el.metricPages.textContent = state.pageCount;

  if (blocks.length) {
    const avgConf = blocks.reduce((acc, b) => acc + (b.conf ?? 1.0), 0) / blocks.length;
    el.metricConfidence.textContent = `${(avgConf * 100).toFixed(1)}%`;
    el.metricConfidence.dataset.level = confidenceLevel(avgConf);
  } else {
    el.metricConfidence.textContent = '—';
    el.metricConfidence.dataset.level = '';
  }

  reviewQueue = displayable.filter((b) => typeof b.conf === 'number' && b.conf < REVIEW_THRESHOLD);
  reviewCursor = -1;
  el.metricReview.textContent = reviewQueue.length;
  el.btnReview.disabled = reviewQueue.length === 0;
  el.btnReview.classList.toggle('has-items', reviewQueue.length > 0);
  el.btnReview.title = reviewQueue.length
    ? `Step through ${reviewQueue.length} line(s) below ${Math.round(REVIEW_THRESHOLD * 100)}% confidence`
    : 'No low-confidence lines';
}

/** Jump to the next low-confidence block on both the stage and the output sheet. */
export async function reviewNext() {
  if (!reviewQueue.length) return;
  reviewCursor = (reviewCursor + 1) % reviewQueue.length;
  const block = reviewQueue[reviewCursor];

  el.metricReview.textContent = `${reviewCursor + 1}/${reviewQueue.length}`;
  await revealBlock(block);

  const flowEl = el.renderedFlow.querySelector(`[data-id="${block.id}"]`);
  if (flowEl) {
    flowEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
    flowEl.classList.add('is-flagged');
    setTimeout(() => flowEl.classList.remove('is-flagged'), 1400);
  }
}
