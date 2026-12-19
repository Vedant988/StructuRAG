/**
 * Indra OCR Studio — Transient UI States
 * Processing, empty, and error presentations for the stage and output sheet.
 */

import { el } from './dom.js';
import { state } from './state.js';

let elapsedTimer = null;

function make(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function resetMetrics() {
  el.metricBlocks.textContent = '—';
  el.metricTables.textContent = '—';
  el.metricPages.textContent = '—';
  el.metricConfidence.textContent = '—';
  el.metricConfidence.dataset.level = '';
  el.metricReview.textContent = '—';
  el.btnReview.disabled = true;
  el.btnReview.classList.remove('has-items');
}

/** Drop any previous extraction so page changes don't redraw stale boxes. */
function clearExtraction() {
  state.extraction = null;
  el.stageSvg.innerHTML = '';
}

function setCodeViews(text) {
  el.codeMarkdown.textContent = text;
  el.codeText.textContent = text;
  el.codeJson.textContent = text;
}

/** Enable/disable Copy & Download depending on whether there is output to export. */
export function setExportEnabled(enabled) {
  el.btnCopy.disabled = !enabled;
  el.btnDownload.disabled = !enabled;
}

/** Replace the output sheet with a live "extracting" card + skeleton lines. */
export function showProcessingState(fileName) {
  stopProcessingTimer();
  clearExtraction();
  setExportEnabled(false);
  resetMetrics();
  setCodeViews('Extracting…');

  const card = make('div', 'status-card is-processing');
  card.setAttribute('role', 'status');

  const head = make('div', 'status-head');
  head.append(make('span', 'status-spinner'), make('span', 'status-title', 'Extracting text'));
  const elapsed = make('span', 'status-elapsed', '0.0 s');
  head.appendChild(elapsed);

  const pages = state.pageCount > 1 ? ` · ${state.pageCount} pages` : '';
  const meta = make('div', 'status-meta', `${fileName}${pages} · layout detection → line recognition`);
  const bar = make('div', 'status-bar');
  bar.appendChild(make('span'));
  card.append(head, meta, bar);

  const skeleton = make('div', 'skeleton-flow');
  [92, 64, 88, 76, 95, 58, 83, 70].forEach((width, i) => {
    const line = make('div', i === 0 ? 'skeleton-line is-heading' : 'skeleton-line');
    line.style.width = `${width}%`;
    line.style.animationDelay = `${i * 70}ms`;
    skeleton.appendChild(line);
  });

  el.renderedFlow.replaceChildren(card, skeleton);

  const t0 = performance.now();
  elapsedTimer = setInterval(() => {
    const secs = ((performance.now() - t0) / 1000).toFixed(1);
    elapsed.textContent = `${secs} s`;
    el.telemetryReadout.textContent = `Extracting · ${secs} s`;
  }, 100);
}

export function stopProcessingTimer() {
  if (elapsedTimer) clearInterval(elapsedTimer);
  elapsedTimer = null;
}

/** Show an inline error card in the output sheet with an optional retry action. */
export function showErrorState(title, detail, onRetry) {
  stopProcessingTimer();
  clearExtraction();
  setExportEnabled(false);
  resetMetrics();
  setCodeViews(`Extraction failed: ${detail}`);

  const card = make('div', 'status-card is-error');
  card.setAttribute('role', 'alert');
  card.append(make('div', 'status-title', title), make('div', 'status-meta', detail));
  if (onRetry) {
    const retry = make('button', 'action-btn secondary sm', 'Retry extraction');
    retry.type = 'button';
    retry.addEventListener('click', onRetry);
    card.appendChild(retry);
  }
  el.renderedFlow.replaceChildren(card);

  el.telemetryPill.classList.remove('running');
  el.telemetryPill.dataset.tone = 'error';
  el.telemetryReadout.textContent = 'Extraction failed';
}

/** Reset stage + sheet to the "no document" state. */
export function showEmptyState() {
  stopProcessingTimer();
  clearExtraction();
  el.toast.classList.remove('visible');
  state.docName = '';
  state.naturalWidth = 0;
  state.naturalHeight = 0;

  el.canvasPane.classList.add('is-empty');
  el.stageScroller.style.display = 'none';
  el.emptyDropzone.style.display = 'flex';
  el.docName.textContent = 'No document open';
  el.docDimensions.textContent = '';
  el.coordTicker.textContent = 'Open a scan to inspect geometry';
  el.presetBtns.forEach((b) => b.classList.remove('active'));

  const empty = make('div', 'sheet-empty');
  empty.append(
    make('div', 'sheet-empty-mark', '¶'),
    make('h3', 'sheet-empty-title', 'Nothing extracted yet'),
    make('p', 'sheet-empty-copy', 'Open a scan or pick a preset. Reading-ordered text, tables and line geometry will appear here.'),
  );
  el.renderedFlow.replaceChildren(empty);
  setCodeViews('Awaiting document…');
  resetMetrics();
  setExportEnabled(false);

  el.telemetryPill.classList.remove('running');
  el.telemetryPill.dataset.tone = '';
  el.telemetryReadout.textContent = 'Ready · CPU ONNX';
}
