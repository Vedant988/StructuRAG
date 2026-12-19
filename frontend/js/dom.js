/**
 * Indra OCR Studio — Centralized DOM Registry
 */

export const el = {
  // Panes
  canvasPane: document.querySelector('.canvas-pane'),

  // Header & Telemetry
  telemetryPill: document.getElementById('telemetry-pill'),
  telemetryReadout: document.getElementById('telemetry-readout'),
  presetBtns: document.querySelectorAll('.preset-btn'),
  btnUploadScan: document.getElementById('btn-upload-scan'),
  fileInput: document.getElementById('file-input'),

  // Canvas Stage
  emptyDropzone: document.getElementById('empty-dropzone'),
  stageScroller: document.getElementById('stage-scroller'),
  stageFrame: document.getElementById('stage-frame'),
  stageImg: document.getElementById('stage-img'),
  stageSvg: document.getElementById('stage-svg'),
  extractionBeam: document.getElementById('extraction-beam'),
  docName: document.getElementById('doc-name'),
  docDimensions: document.getElementById('doc-dimensions'),
  zoomValue: document.getElementById('zoom-value'),
  btnZoomIn: document.getElementById('btn-zoom-in'),
  btnZoomOut: document.getElementById('btn-zoom-out'),
  btnZoom100: document.getElementById('btn-zoom-100'),
  btnZoomFit: document.getElementById('btn-zoom-fit'),
  btnClearCanvas: document.getElementById('btn-clear-canvas'),
  toggleBoxes: document.getElementById('toggle-boxes'),
  coordTicker: document.getElementById('coord-ticker'),
  pageTicker: document.getElementById('page-ticker'),
  pageNav: document.getElementById('page-nav'),
  btnPagePrev: document.getElementById('btn-page-prev'),
  btnPageNext: document.getElementById('btn-page-next'),

  // Output Sheet
  navTabs: document.querySelectorAll('.nav-tab'),
  tabViews: document.querySelectorAll('.tab-view'),
  btnCopy: document.getElementById('btn-copy'),
  copyText: document.getElementById('copy-text'),
  btnDownload: document.getElementById('btn-download'),

  // Views
  renderedFlow: document.getElementById('rendered-flow'),
  codeMarkdown: document.getElementById('code-markdown'),
  codeText: document.getElementById('code-text'),
  codeJson: document.getElementById('code-json'),

  // Footer Metrics
  metricBlocks: document.getElementById('metric-blocks'),
  metricConfidence: document.getElementById('metric-confidence'),
  metricTables: document.getElementById('metric-tables'),
  metricPages: document.getElementById('metric-pages'),
  metricReview: document.getElementById('metric-review'),
  btnReview: document.getElementById('btn-review'),

  // Toast
  toast: document.getElementById('studio-toast'),
};
