/**
 * Indra OCR Studio — Root Application Bootstrap
 * Orchestrates DOM events, stage controls, and view life-cycles.
 */

import { el } from './dom.js';
import { state } from './state.js';
import { setZoom, zoomToFit, toggleZoom100OrFit, refit } from './stage.js';
import { copyActiveContent, downloadActiveContent } from './output.js';
import { loadPreset, handleIncomingFile } from './file-loader.js';
import { nextPage, prevPage, resetPages } from './pages.js';
import { cancelPendingExtraction } from './api.js';
import { showEmptyState } from './ui-states.js';
import { reviewNext } from './metrics.js';

/** Accept a dropped file anywhere in the window, with a full-screen drop hint. */
function bindWindowDrop() {
  let dragDepth = 0;
  const hasFiles = (e) => Array.from(e.dataTransfer?.types || []).includes('Files');
  const setDragging = (on) => document.body.classList.toggle('is-dragging-file', on);

  window.addEventListener('dragenter', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    dragDepth += 1;
    setDragging(true);
  });
  window.addEventListener('dragover', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'copy';
  });
  window.addEventListener('dragleave', (e) => {
    if (!hasFiles(e)) return;
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) setDragging(false);
  });
  window.addEventListener('drop', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    dragDepth = 0;
    setDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleIncomingFile(e.dataTransfer.files[0]);
    }
  });
}

function bindEvents() {
  // Sample Presets
  el.presetBtns.forEach((btn) => {
    btn.addEventListener('click', () => loadPreset(btn.dataset.preset));
  });

  // File Upload Handlers
  el.btnUploadScan.addEventListener('click', () => el.fileInput.click());
  el.emptyDropzone.addEventListener('click', () => el.fileInput.click());
  el.emptyDropzone.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      el.fileInput.click();
    }
  });
  el.fileInput.addEventListener('change', (e) => {
    if (e.target.files && e.target.files[0]) {
      handleIncomingFile(e.target.files[0]);
    }
    e.target.value = ''; // allow re-selecting the same file
  });

  bindWindowDrop();

  // Zoom Controls
  el.btnZoomIn.addEventListener('click', () => setZoom(state.zoom + 0.15));
  el.btnZoomOut.addEventListener('click', () => setZoom(state.zoom - 0.15));
  if (el.btnZoom100) {
    el.btnZoom100.addEventListener('click', () => toggleZoom100OrFit());
  }
  el.btnZoomFit.addEventListener('click', () => zoomToFit(false));
  el.zoomValue.addEventListener('click', () => toggleZoom100OrFit());

  // Page Navigation (multi-page PDFs)
  el.btnPagePrev.addEventListener('click', () => prevPage());
  el.btnPageNext.addEventListener('click', () => nextPage());

  // Click & Double-click on Document Stage to inspect dense text / Devanagari script
  el.stageFrame.addEventListener('dblclick', (e) => {
    toggleZoom100OrFit(e);
  });

  el.stageImg.addEventListener('click', (e) => {
    if (state.zoom < 0.95) {
      toggleZoom100OrFit(e);
    }
  });

  // Clear Canvas
  el.btnClearCanvas.addEventListener('click', () => {
    cancelPendingExtraction();
    resetPages();
    showEmptyState();
  });

  // Low-confidence review stepper
  el.btnReview.addEventListener('click', () => reviewNext());

  // Layout Boxes Toggle
  el.toggleBoxes.addEventListener('change', (e) => {
    state.showBoxes = e.target.checked;
    el.stageSvg.style.visibility = state.showBoxes ? 'visible' : 'hidden';
  });

  // Sheet Format Navigation
  el.navTabs.forEach((tab) => {
    tab.addEventListener('click', () => {
      const targetTab = tab.dataset.tab;
      state.activeTab = targetTab;

      el.navTabs.forEach((t) => t.classList.remove('active'));
      tab.classList.add('active');

      el.tabViews.forEach((view) => {
        view.classList.toggle('active', view.id === `view-${targetTab}`);
      });
    });
  });

  // Copy and Download
  el.btnCopy.addEventListener('click', copyActiveContent);
  el.btnDownload.addEventListener('click', downloadActiveContent);

  // Keyboard Shortcuts
  window.addEventListener('keydown', (e) => {
    if (e.target.closest && e.target.closest('input, textarea, [contenteditable="true"]')) return;
    if (e.key === 'PageDown' || e.key === ']') {
      e.preventDefault();
      nextPage();
      return;
    }
    if (e.key === 'PageUp' || e.key === '[') {
      e.preventDefault();
      prevPage();
      return;
    }
    if ((e.metaKey || e.ctrlKey) && e.key === 'c' && !window.getSelection().toString()) {
      copyActiveContent();
    }
    if (e.key === '=' || e.key === '+') {
      setZoom(state.zoom + 0.15);
    }
    if (e.key === '-' || e.key === '_') {
      setZoom(state.zoom - 0.15);
    }
    if (e.key === '0') {
      zoomToFit(false);
    }
    if (e.key === '1') {
      toggleZoom100OrFit();
    }
  });

  // Window Resize Recalculation
  window.addEventListener('resize', () => {
    if (el.stageScroller.style.display !== 'none' && state.fitMode) {
      refit();
    }
  });
}

function init() {
  bindEvents();
  // Default load archival manuscript preset
  loadPreset('marathi-manuscript');
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
