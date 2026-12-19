/**
 * Indra OCR Studio — Multi-Page Document Controller
 * Owns the PDF.js document handle, lazily rasterizes pages on demand,
 * and keeps the stage, overlay, and page navigation in sync.
 */

import { el } from './dom.js';
import { state } from './state.js';
import { renderDocumentOnStage } from './stage.js';
import { renderBoundingBoxes } from './overlay.js';

const PDF_RENDER_SCALE = 1.5;
const PDF_WORKER_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';

let pdfDoc = null;
let renderToken = 0;
const pageImageCache = new Map(); // pageIdx -> Promise<{ url, width, height }>

function releaseCache() {
  pageImageCache.forEach((p) => p.then((img) => URL.revokeObjectURL(img.url)).catch(() => {}));
  pageImageCache.clear();
}

/** Reset to an empty document (used by Clear Canvas). */
export function resetPages() {
  renderToken += 1;
  releaseCache();
  if (pdfDoc) pdfDoc.destroy();
  pdfDoc = null;
  state.pageCount = 1;
  state.currentPage = 0;
  state.pageSizes = [];
  updatePageControls();
}

/** Register the document currently on stage as a single-page image. */
export function setSinglePageDocument() {
  resetPages();
  state.pageSizes = [{ width: state.naturalWidth, height: state.naturalHeight }];
  updatePageControls();
}

/** Pixel size of a page (falls back to the page currently on stage). */
export function pageSize(pageIdx = state.currentPage) {
  return state.pageSizes[pageIdx] || { width: state.naturalWidth, height: state.naturalHeight };
}

/**
 * Open a PDF, measure every page, and display the first one.
 * Throws if PDF.js is unavailable or the file cannot be parsed.
 */
export async function openPdfDocument(file) {
  if (!window.pdfjsLib) throw new Error('PDF.js not loaded');
  window.pdfjsLib.GlobalWorkerOptions.workerSrc = PDF_WORKER_SRC;

  const data = new Uint8Array(await file.arrayBuffer());
  const pdf = await window.pdfjsLib.getDocument({ data }).promise;

  resetPages();
  pdfDoc = pdf;
  state.docName = file.name;
  state.pageCount = pdf.numPages;

  // Viewport sizes are cheap (no rasterization) and let us map bboxes for any page synchronously.
  const sizes = [];
  for (let i = 1; i <= pdf.numPages; i += 1) {
    const page = await pdf.getPage(i);
    const vp = page.getViewport({ scale: PDF_RENDER_SCALE });
    sizes.push({ width: Math.round(vp.width), height: Math.round(vp.height) });
  }
  state.pageSizes = sizes;

  await showPage(0, { fit: true });
}

function renderPdfPage(pageIdx) {
  if (pageImageCache.has(pageIdx)) return pageImageCache.get(pageIdx);

  const job = (async () => {
    const page = await pdfDoc.getPage(pageIdx + 1);
    const viewport = page.getViewport({ scale: PDF_RENDER_SCALE });
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(viewport.width);
    canvas.height = Math.round(viewport.height);
    await page.render({ canvasContext: canvas.getContext('2d'), viewport }).promise;
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
    return { url: URL.createObjectURL(blob), width: canvas.width, height: canvas.height };
  })();

  pageImageCache.set(pageIdx, job);
  job.catch(() => pageImageCache.delete(pageIdx));
  return job;
}

/**
 * Display a page on the stage and redraw its bounding boxes.
 * Keeps the current zoom unless `fit` is requested.
 */
export async function showPage(pageIdx, { fit = false } = {}) {
  if (pageIdx < 0 || pageIdx >= state.pageCount) return false;

  state.currentPage = pageIdx;
  updatePageControls();

  if (pdfDoc) {
    const token = ++renderToken;
    const img = await renderPdfPage(pageIdx);
    if (token !== renderToken) return false; // a newer navigation superseded this one

    // Fresh documents fit to width; later page turns keep the active fit mode or manual zoom.
    renderDocumentOnStage(img.url, img.width, img.height, state.docName, fit ? 'width' : (state.fitMode || state.zoom));
    el.stageScroller.scrollTo({ top: 0, left: 0 });

    // Warm the next page so paging forward feels instant.
    if (pageIdx + 1 < state.pageCount) renderPdfPage(pageIdx + 1).catch(() => {});
  }

  renderBoundingBoxes(state.extraction?.blocks);
  return true;
}

export function nextPage() {
  return showPage(state.currentPage + 1);
}

export function prevPage() {
  return showPage(state.currentPage - 1);
}

/** Navigate to the page containing a block and center its box in the stage. */
export async function revealBlock(block) {
  const page = block.page ?? 0;
  if (page !== state.currentPage) {
    const shown = await showPage(page);
    if (!shown) return;
  }
  const rect = el.stageSvg.querySelector(`[data-id="${block.id}"]`);
  if (rect) {
    rect.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'center' });
    rect.classList.add('is-hovered');
    setTimeout(() => rect.classList.remove('is-hovered'), 1200);
  }
}

export function updatePageControls() {
  const total = Math.max(1, state.pageCount);
  el.pageTicker.textContent = `Page ${state.currentPage + 1} of ${total}`;
  el.pageNav.classList.toggle('is-multipage', total > 1);
  el.btnPagePrev.disabled = state.currentPage <= 0;
  el.btnPageNext.disabled = state.currentPage >= total - 1;
}
