/**
 * Indra OCR Studio — Output Sheet Controller & Exporters
 */

import { el } from './dom.js';
import { state } from './state.js';
import { normalizeBBox } from './geometry.js';
import { handleBlockHover } from './hover-sync.js';
import { pageSize, revealBlock, showPage } from './pages.js';
import { highlightJson, highlightMarkdown } from './highlight.js';
import { updateSheetMetrics } from './metrics.js';
import { setExportEnabled } from './ui-states.js';

/** tone: 'default' | 'success' | 'warn' | 'error' */
export function showToast(message, tone = 'default') {
  el.toast.textContent = message;
  el.toast.dataset.tone = tone;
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
  let lastPage = -1;
  const isMultiPage = state.pageCount > 1;

  extraction.blocks.forEach((block) => {
    // Table rows are already rendered inside the table structure
    if (block.type === 'table-row') {
      return;
    }

    const page = block.page ?? 0;
    if (isMultiPage && page !== lastPage) {
      el.renderedFlow.appendChild(createPageDivider(page));
      lastPage = page;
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
      tableWrap.addEventListener('click', () => revealBlock(block));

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
      blockEl.addEventListener('click', () => revealBlock(block));

      el.renderedFlow.appendChild(blockEl);
    }
  });

  if (!extraction.blocks.length) {
    el.renderedFlow.appendChild(createNoTextNotice());
  }

  // 2. Markdown View
  el.codeMarkdown.innerHTML = highlightMarkdown(extraction.markdown || '');

  // 3. Plain Text View
  const textBlocks = extraction.blocks.filter((b) => b.type !== 'table' && b.text);
  const plainText = isMultiPage
    ? groupByPage(textBlocks)
        .map(([page, blocks]) => `--- Page ${page + 1} ---\n${blocks.map((b) => b.text).join('\n')}`)
        .join('\n\n')
    : textBlocks.map((b) => b.text).join('\n');
  el.codeText.textContent = plainText;

  // 4. JSON Schema View
  const jsonOutput = {
    engine: 'Indra OCR 1.1 (CPU ONNX)',
    timings_ms: extraction.timings,
    page_count: state.pageCount,
    page_dimensions: state.pageSizes.map((s, i) => ({ page: i, width: s.width, height: s.height })),
    total_blocks: extraction.blocks.length,
    blocks: extraction.blocks.map((b) => {
      const size = pageSize(b.page ?? 0);
      const { _normalized, ...bbox } = normalizeBBox(b.bbox, size.width, size.height);
      return {
        id: b.id,
        page: b.page ?? 0,
        type: b.type,
        text: b.text || null,
        confidence: b.conf,
        bbox,
      };
    }),
  };
  el.codeJson.innerHTML = highlightJson(JSON.stringify(jsonOutput, null, 2));

  // 5. Sheet Footer Metrics & review queue
  updateSheetMetrics(extraction, tableCount);
  setExportEnabled(true);

  // 6. Header Latency Readout
  const ms = extraction.timings?.total_ms || 0;
  const latency = ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`;
  el.telemetryReadout.textContent = `${latency} · CPU ONNX`;
  el.telemetryPill.dataset.tone = '';
  el.telemetryPill.classList.remove('running');
}

function createNoTextNotice() {
  const notice = document.createElement('div');
  notice.className = 'sheet-empty';
  const title = document.createElement('h3');
  title.className = 'sheet-empty-title';
  title.textContent = 'No text detected';
  const copy = document.createElement('p');
  copy.className = 'sheet-empty-copy';
  copy.textContent = 'The engine found no readable lines. Try a higher-resolution scan or check that the page is not blank.';
  notice.append(title, copy);
  return notice;
}

function createPageDivider(page) {
  const divider = document.createElement('button');
  divider.type = 'button';
  divider.className = 'page-divider';
  divider.dataset.page = String(page);
  divider.textContent = `Page ${page + 1}`;
  divider.title = `Show page ${page + 1} on the stage`;
  divider.addEventListener('click', () => showPage(page));
  return divider;
}

function groupByPage(blocks) {
  const groups = new Map();
  blocks.forEach((b) => {
    const page = b.page ?? 0;
    if (!groups.has(page)) groups.set(page, []);
    groups.get(page).push(b);
  });
  return [...groups.entries()].sort((a, b) => a[0] - b[0]);
}

export function copyActiveContent() {
  if (el.btnCopy.disabled) return;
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
  if (el.btnDownload.disabled) return;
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
