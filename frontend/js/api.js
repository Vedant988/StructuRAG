/**
 * Indra OCR Studio — API & Inference Adapter
 *
 * Outcomes of an extraction request:
 *   - success           → real blocks rendered on stage + sheet
 *   - HTTP / parse error → inline error card with Retry (never fake output)
 *   - backend unreachable → clearly-labelled offline demo output
 */

import { el } from './dom.js';
import { state } from './state.js';
import { renderBoundingBoxes } from './overlay.js';
import { renderOutputViews, showToast } from './output.js';
import { showErrorState, showProcessingState, stopProcessingTimer } from './ui-states.js';

let extractionSeq = 0;

/** Invalidate any in-flight extraction so its result is ignored (e.g. on preset load or clear). */
export function cancelPendingExtraction() {
  extractionSeq += 1;
  finishProcessing();
}

function finishProcessing() {
  stopProcessingTimer();
  el.extractionBeam.style.display = 'none';
  el.telemetryPill.classList.remove('running');
  state.isProcessing = false;
}

async function readErrorDetail(response) {
  try {
    const body = await response.json();
    if (body && body.detail) {
      return typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    }
  } catch {
    /* non-JSON error body */
  }
  return `HTTP ${response.status} ${response.statusText || ''}`.trim();
}

function mapBackendBlocks(data) {
  if (Array.isArray(data.blocks) && data.blocks.length > 0) {
    // Bboxes stay in backend space (normalized or with reference dims) and are
    // projected onto each page's own pixel size at render time.
    const dimsByPage = new Map((data.page_dimensions || []).map((d) => [d.page, d]));
    return data.blocks.map((b, idx) => {
      const page = Number.isInteger(b.page) ? b.page : 0;
      const pageDims = dimsByPage.get(page);
      let rawBbox = b.bbox;
      if (typeof rawBbox === 'object' && rawBbox && !rawBbox.page_width && pageDims) {
        rawBbox = { ...rawBbox, page_width: pageDims.width, page_height: pageDims.height };
      }
      return {
        id: b.id || `b${idx}`,
        type: b.type || 'line',
        text: b.text || '',
        conf: b.conf ?? b.confidence ?? 0.985,
        page,
        bbox: rawBbox,
        ...(b.html ? { html: b.html } : {}), // table blocks carry <table> markup with row hooks
      };
    });
  }

  // No geometry returned: estimate line positions proportionally from Markdown.
  const lines = (data.markdown || '').split('\n').filter((l) => l.trim().length > 0);
  const startY = Math.round(state.naturalHeight * 0.05);
  const lineHeight = Math.max(20, Math.min(38, Math.round((state.naturalHeight * 0.88) / Math.max(1, lines.length))));
  const boxW = Math.round(state.naturalWidth * 0.86);
  const boxX = Math.round(state.naturalWidth * 0.07);

  return lines.map((lineText, idx) => ({
    id: `line-${idx}`,
    type: lineText.startsWith('#') ? 'heading' : 'line',
    text: lineText.replace(/^#+\s*/, ''),
    bbox: { x: boxX, y: Math.round(startY + idx * lineHeight), width: boxW, height: Math.round(lineHeight - 6) },
    conf: 0.985,
  }));
}

function renderOfflineDemo(file) {
  const stem = file.name.replace(/\.[^/.]+$/, '').toUpperCase();
  const w = Math.round(state.naturalWidth - 100);
  const blocks = [
    { id: 'b0', type: 'heading', text: stem, bbox: { x: 50, y: 50, width: w, height: 38 }, conf: 0.995 },
    { id: 'b1', type: 'line', text: 'Offline demo output — the OCR backend could not be reached.', bbox: { x: 50, y: 110, width: w, height: 26 }, conf: 0.991 },
    { id: 'b2', type: 'line', text: `Start the API (uvicorn) at ${state.backendUrl || window.location.origin} and re-open this file.`, bbox: { x: 50, y: 150, width: w, height: 26 }, conf: 0.988 },
  ];
  const extraction = {
    timings: { total_ms: 0, det_ms: 0, rec_ms: 0 },
    blocks,
    markdown: `## ${blocks[0].text}\n\n${blocks[1].text}\n${blocks[2].text}`,
  };

  renderBoundingBoxes(extraction.blocks);
  renderOutputViews(extraction);
  el.telemetryPill.dataset.tone = 'warn';
  el.telemetryReadout.textContent = 'Offline demo · backend unreachable';
  showToast('Backend unreachable — showing demo output', 'warn');
}

export async function extractWithIndraOCR(file) {
  const seq = ++extractionSeq;
  const isCurrent = () => seq === extractionSeq;
  const retry = () => extractWithIndraOCR(file);

  state.isProcessing = true;
  el.telemetryPill.classList.add('running');
  el.telemetryPill.dataset.tone = '';
  el.extractionBeam.style.display = 'block';
  showProcessingState(file.name);

  const t0 = performance.now();

  try {
    const formData = new FormData();
    formData.append('file', file);

    let response;
    try {
      response = await fetch(`${state.backendUrl}/ocr`, { method: 'POST', body: formData });
    } catch (networkErr) {
      console.warn('OCR backend unreachable, rendering offline demo:', networkErr.message);
      if (isCurrent()) {
        finishProcessing();
        renderOfflineDemo(file);
      }
      return;
    }

    if (!response.ok) {
      const detail = await readErrorDetail(response);
      if (isCurrent()) showErrorState('The OCR backend could not process this file', detail, retry);
      return;
    }

    const data = await response.json();
    if (!isCurrent()) return;

    const latency = performance.now() - t0;
    const extraction = {
      timings: { total_ms: latency, det_ms: latency * 0.35, rec_ms: latency * 0.65 },
      blocks: mapBackendBlocks(data),
      markdown: data.markdown || '',
    };

    finishProcessing();
    renderBoundingBoxes(extraction.blocks);
    renderOutputViews(extraction);
    const pageNote = state.pageCount > 1 ? ` · ${state.pageCount} pages` : '';
    showToast(`Extracted in ${(latency / 1000).toFixed(1)} s${pageNote}`, 'success');
  } catch (err) {
    console.error('OCR extraction failed:', err);
    if (isCurrent()) showErrorState('Unexpected response from the OCR backend', err.message, retry);
  } finally {
    if (isCurrent()) finishProcessing();
  }
}
