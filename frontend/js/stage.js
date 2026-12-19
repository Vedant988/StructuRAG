/**
 * Indra OCR Studio — Mathematical 1:1 Stage Geometry & Viewport Controller
 */

import { el } from './dom.js';
import { state } from './state.js';
import { showToast } from './output.js';


/**
 * Sets up stage container with exact dimensions:
 *   stageFrame.style.width  = naturalWidth * zoom + 'px'
 *   stageFrame.style.height = naturalHeight * zoom + 'px'
 *   stageSvg.viewBox        = 0 0 naturalWidth naturalHeight
 * This guarantees 1:1 mathematical lock between document pixels and SVG overlays.
 */
export function applyStageDimensions() {
  if (!state.naturalWidth || !state.naturalHeight) return;

  const scaledW = Math.round(state.naturalWidth * state.zoom);
  const scaledH = Math.round(state.naturalHeight * state.zoom);

  el.stageFrame.style.width = `${scaledW}px`;
  el.stageFrame.style.height = `${scaledH}px`;
  el.zoomValue.textContent = `${Math.round(state.zoom * 100)}%`;

  const isAt100 = Math.abs(state.zoom - 1.0) < 0.04;
  if (el.btnZoom100) {
    el.btnZoom100.classList.toggle('active', isAt100);
  }
  el.stageFrame.classList.toggle('is-zoomed-100', isAt100);
}

export function setZoom(newZoom) {
  state.fitMode = null;
  state.zoom = Math.max(0.15, Math.min(3.5, Math.round(newZoom * 1000) / 1000));
  applyStageDimensions();
}

/**
 * Fit the page edge-to-edge horizontally, leaving only the stage's thin side
 * gutters (CSS padding + a reserved, symmetric scrollbar gutter). Works the same
 * for portrait scans and landscape PPT-exported slides.
 */
export function zoomToFitWidth() {
  if (!state.naturalWidth) return;

  const styles = getComputedStyle(el.stageScroller);
  const available =
    el.stageScroller.clientWidth - parseFloat(styles.paddingLeft) - parseFloat(styles.paddingRight);
  if (available <= 0) {
    setZoom(1.0);
    return;
  }

  // Floor (not round) so the scaled page never exceeds the pane by a sub-pixel.
  setZoom(Math.floor((available / state.naturalWidth) * 1000) / 1000);
  state.fitMode = 'width';
}

/** Re-apply whichever fit mode is active (used on resize and page changes). */
export function refit() {
  if (state.fitMode === 'width') zoomToFitWidth();
  else if (state.fitMode === 'page') zoomToFit();
}

/**
 * Auto-fit document on stage so it fills ~85–90% of the viewport cleanly.
 */
export function zoomToFit(force100 = false) {
  if (force100 || !state.naturalWidth || !state.naturalHeight) {
    setZoom(1.0);
    return;
  }

  const containerW = el.stageScroller.clientWidth;
  const containerH = el.stageScroller.clientHeight;

  if (containerW <= 0 || containerH <= 0) {
    setZoom(1.0);
    return;
  }

  // Fills ~88% of stage viewport cleanly with balanced breathing room
  const targetW = containerW * 0.88;
  const targetH = containerH * 0.88;
  const scaleW = targetW / state.naturalWidth;
  const scaleH = targetH / state.naturalHeight;
  const fitScale = Math.min(scaleW, scaleH);

  setZoom(Math.max(0.15, Math.min(2.5, Number(fitScale.toFixed(3)))));
  state.fitMode = 'page'; // keep refitting on window resize until the user zooms manually
}

/**
 * Quick toggle between 1:1 (100% actual pixels) and Fit-to-Pane.
 * When zooming into 1:1 from a click, smoothly centers on the clicked point.
 */
export function toggleZoom100OrFit(e = null) {
  if (!state.naturalWidth || !state.naturalHeight) return;

  const isAt100 = Math.abs(state.zoom - 1.0) < 0.05;

  if (isAt100) {
    zoomToFitWidth();
    showToast('Fitted to width');
  } else {
    let focalDocX = state.naturalWidth / 2;
    let focalDocY = state.naturalHeight / 2;

    if (e && el.stageFrame.contains(e.target)) {
      const frameRect = el.stageFrame.getBoundingClientRect();
      const clickOffsetX = e.clientX - frameRect.left;
      const clickOffsetY = e.clientY - frameRect.top;
      focalDocX = clickOffsetX / state.zoom;
      focalDocY = clickOffsetY / state.zoom;
    }

    setZoom(1.0);

    // Smoothly pan to the targeted Devanagari script or fine print
    requestAnimationFrame(() => {
      const targetScrollLeft = focalDocX * 1.0 - el.stageScroller.clientWidth / 2;
      const targetScrollTop = focalDocY * 1.0 - el.stageScroller.clientHeight / 2;
      el.stageScroller.scrollTo({
        left: Math.max(0, targetScrollLeft),
        top: Math.max(0, targetScrollTop),
        behavior: 'smooth',
      });
    });

    showToast('1:1 View (100% actual pixels)');
  }
}

export function renderDocumentOnStage(imageUrl, naturalW, naturalH, docName, initialZoom = null) {
  state.docUrl = imageUrl;
  state.docName = docName;
  state.naturalWidth = naturalW;
  state.naturalHeight = naturalH;

  el.canvasPane.classList.remove('is-empty');
  el.emptyDropzone.style.display = 'none';
  el.stageScroller.style.display = 'flex';

  el.docName.textContent = docName;
  el.docDimensions.textContent = `${naturalW} × ${naturalH} px`;

  el.stageImg.src = imageUrl;
  el.stageSvg.setAttribute('viewBox', `0 0 ${naturalW} ${naturalH}`);
  el.stageSvg.innerHTML = '';

  // initialZoom: number (keep exact zoom) | 'page' | 'width' | null (default: fit width)
  if (typeof initialZoom === 'number') {
    setZoom(initialZoom);
  } else if (initialZoom === 'page') {
    zoomToFit();
  } else {
    zoomToFitWidth();
  }
}
