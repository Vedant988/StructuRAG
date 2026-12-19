/**
 * Indra OCR Studio — Application State Container
 */

export const state = {
  docName: '',
  docUrl: '',
  naturalWidth: 0,
  naturalHeight: 0,
  zoom: 1.0,
  fitMode: null, // 'width' | 'page' while the zoom auto-tracks the pane; null after manual zoom
  showBoxes: true,
  activeTab: 'rendered',
  isProcessing: false,
  hoveredBlockId: null,
  extraction: null,
  pageCount: 1,
  currentPage: 0, // zero-based index of the page shown on stage
  pageSizes: [], // [{ width, height }] per page, in stage pixels
  backendUrl: window.location.port === '8000' ? '' : (window.BACKEND_URL || 'http://localhost:8000'),
};
