/**
 * Indra OCR Studio — Output Sheet Controller & Exporters
 */

import { el } from './dom.js';
import { state } from './state.js';
import { normalizeBBox } from './geometry.js';
import { handleBlockHover } from './hover-sync.js';

export function showToast(message) {
  el.toast.textContent = message;
  el.toast.classList.add('visible');
  clearTimeout(el.toast._timer);
  el.toast._timer = setTimeout(() => {
    el.toast.classList.remove('visible');
  }, 2200);
}

export function renderOutputViews(extraction) {
  state.extraction = extraction;

  // 1. True Rendered View
  el.renderedFlow.innerHTML = '';
  let tableCount = 0;
  let orderIndex = 0;

  extraction.blocks.forEach((block) => {
    // Table rows are already rendered inside the table structure
    if (block.type === 'table-row') {
      return;
    }

    orderIndex += 1;
    const orderLabel = `#${String(orderIndex).padStart(2, '0')}`;

    if (block.type === 'table' && block.html) {
      tableCount += 1;
      const tableWrap = document.createElement('div');
      tableWrap.className = 'editorial-table-wrap flow-block';
      tableWrap.setAttribute('data-id', block.id);
      tableWrap.innerHTML = block.html;

      const orderBadge = document.createElement('span');
      orderBadge.className = 'reading-order-pill';
      orderBadge.textContent = orderLabel;
      tableWrap.appendChild(orderBadge);

      // Container hover
      tableWrap.addEventListener('mouseenter', () => handleBlockHover(block.id, true));
      tableWrap.addEventListener('mouseleave', () => handleBlockHover(block.id, false));

      // Row-level hover binding
      const rows = tableWrap.querySelectorAll('tr[data-row-id]');
      rows.forEach((row) => {
        const rowId = row.getAttribute('data-row-id');
        row.addEventListener('mouseenter', (e) => {
          e.stopPropagation();
          handleBlockHover(rowId, true);
        });
        row.addEventListener('mouseleave', (e) => {
          e.stopPropagation();
          handleBlockHover(rowId, false);
        });
      });

      el.renderedFlow.appendChild(tableWrap);
    } else {
      const blockEl = document.createElement('div');
      blockEl.className = `flow-block ${block.type || 'line'}`;
      blockEl.setAttribute('data-id', block.id);

      const orderBadge = document.createElement('span');
      orderBadge.className = 'reading-order-pill';
      orderBadge.textContent = orderLabel;
      blockEl.appendChild(orderBadge);

      const conf = typeof block.conf === 'number' ? block.conf : 0.985;
      const confPercent = Math.round(conf * 100);

      // Hide confidence by default when confidence is high (>= 90%)
      // Only surface a subtle amber/vermilion indicator on low-confidence blocks (< 90%)
      if (conf < 0.90) {
        const badge = document.createElement('span');
        const isCritical = conf < 0.80;
        badge.className = `line-conf-badge low-confidence ${isCritical ? 'critical' : 'warning'}`;
        badge.textContent = `${confPercent}% · Review`;
        badge.title = `Low confidence (${confPercent}%). Double-check against scan.`;
        blockEl.appendChild(badge);
      }

      const textSpan = document.createElement('span');
      textSpan.textContent = block.text;

      blockEl.appendChild(textSpan);

      blockEl.addEventListener('mouseenter', () => handleBlockHover(block.id, true));
      blockEl.addEventListener('mouseleave', () => handleBlockHover(block.id, false));

      el.renderedFlow.appendChild(blockEl);
    }
  });

  // 2. Markdown View
  el.codeMarkdown.textContent = extraction.markdown || '';

  // 3. Plain Text View
  const plainText = extraction.blocks
    .filter((b) => b.type !== 'table')
    .map((b) => b.text)
    .filter(Boolean)
    .join('\n');
  el.codeText.textContent = plainText;

  // 4. JSON Schema View
  const jsonOutput = {
    engine: 'Indra OCR 1.1 (CPU ONNX)',
    timings_ms: extraction.timings,
    page_dimensions: { width: state.naturalWidth, height: state.naturalHeight },
    total_blocks: extraction.blocks.length,
    blocks: extraction.blocks.map((b) => ({
      id: b.id,
      type: b.type,
      text: b.text || null,
      confidence: b.conf,
      bbox: normalizeBBox(b.bbox, state.naturalWidth, state.naturalHeight),
    })),
  };
  el.codeJson.textContent = JSON.stringify(jsonOutput, null, 2);

  // 5. Sheet Footer Metrics
  const displayableBlocks = extraction.blocks.filter((b) => b.type !== 'table-row');
  el.metricBlocks.textContent = displayableBlocks.length;
  el.metricTables.textContent = tableCount;
  const avgConf =
    extraction.blocks.reduce((acc, b) => acc + (b.conf || 1.0), 0) / (extraction.blocks.length || 1);
  el.metricConfidence.textContent = `${(avgConf * 100).toFixed(1)}%`;

  // 6. Header Latency Readout
  const ms = extraction.timings ? extraction.timings.total_ms || 214 : 214;
  el.telemetryReadout.textContent = `${Math.round(ms)} ms · CPU ONNX`;
  el.telemetryPill.classList.remove('running');
}

export function copyActiveContent() {
  let content = '';
  if (state.activeTab === 'rendered' || state.activeTab === 'markdown') {
    content = el.codeMarkdown.textContent;
  } else if (state.activeTab === 'text') {
    content = el.codeText.textContent;
  } else if (state.activeTab === 'json') {
    content = el.codeJson.textContent;
  }

  navigator.clipboard.writeText(content).then(() => {
    el.copyText.textContent = 'Copied';
    showToast('Copied to clipboard');
    setTimeout(() => {
      el.copyText.textContent = 'Copy';
    }, 1600);
  });
}

export function downloadActiveContent() {
  let content = '';
  let ext = 'md';
  let mime = 'text/markdown';

  if (state.activeTab === 'rendered' || state.activeTab === 'markdown') {
    content = el.codeMarkdown.textContent;
    ext = 'md';
    mime = 'text/markdown';
  } else if (state.activeTab === 'text') {
    content = el.codeText.textContent;
    ext = 'txt';
    mime = 'text/plain';
  } else if (state.activeTab === 'json') {
    content = el.codeJson.textContent;
    ext = 'json';
    mime = 'application/json';
  }

  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${(state.docName || 'indra_extraction').replace(/\.[^/.]+$/, '')}.${ext}`;
  a.click();
  URL.revokeObjectURL(url);
  showToast(`Downloaded .${ext}`);
}
