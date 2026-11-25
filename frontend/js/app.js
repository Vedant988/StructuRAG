/**
 * Indra OCR Studio — Root Application Bootstrap
 * Orchestrates DOM events, stage controls, and view life-cycles.
 */

import { el } from './dom.js';
import { state } from './state.js';
import { setZoom, zoomToFit, toggleZoom100OrFit } from './stage.js';
import { copyActiveContent, downloadActiveContent } from './output.js';
import { loadPreset, handleIncomingFile } from './file-loader.js';

function bindEvents() {
  // Sample Presets
  el.presetBtns.forEach((btn) => {
    btn.addEventListener('click', () => loadPreset(btn.dataset.preset));
  });

  // File Upload Handlers
  el.btnUploadScan.addEventListener('click', () => el.fileInput.click());
  el.emptyDropzone.addEventListener('click', () => el.fileInput.click());
  el.fileInput.addEventListener('change', (e) => {
    if (e.target.files && e.target.files[0]) {
      handleIncomingFile(e.target.files[0]);
    }
  });

  // Drag and Drop
  el.emptyDropzone.addEventListener('dragover', (e) => {
    e.preventDefault();
    el.emptyDropzone.classList.add('drag-active');
  });

  el.emptyDropzone.addEventListener('dragleave', () => {
    el.emptyDropzone.classList.remove('drag-active');
  });

  el.emptyDropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    el.emptyDropzone.classList.remove('drag-active');
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleIncomingFile(e.dataTransfer.files[0]);
    }
  });

  // Zoom Controls
  el.btnZoomIn.addEventListener('click', () => setZoom(state.zoom + 0.15));
  el.btnZoomOut.addEventListener('click', () => setZoom(state.zoom - 0.15));
  if (el.btnZoom100) {
    el.btnZoom100.addEventListener('click', () => toggleZoom100OrFit());
  }
  el.btnZoomFit.addEventListener('click', () => zoomToFit(false));
  el.zoomValue.addEventListener('click', () => toggleZoom100OrFit());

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
    el.stageScroller.style.display = 'none';
    el.emptyDropzone.style.display = 'flex';
    el.stageSvg.innerHTML = '';
    el.renderedFlow.innerHTML = '';
    el.codeMarkdown.textContent = '# Awaiting document extraction...';
    el.codeText.textContent = 'Awaiting document extraction...';
    el.codeJson.textContent = '{\n  "status": "awaiting_document"\n}';
    el.metricBlocks.textContent = '0';
    el.metricTables.textContent = '0';
    el.metricConfidence.textContent = '—';
    el.telemetryReadout.textContent = 'Ready · CPU ONNX';
    el.presetBtns.forEach((b) => b.classList.remove('active'));
  });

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
    if (el.stageScroller.style.display !== 'none' && state.zoom < 0.95) {
      zoomToFit();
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
