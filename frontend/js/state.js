/**
 * Indra OCR Studio — Application State Container
 */

export const state = {
  docName: '',
  docUrl: '',
  naturalWidth: 0,
  naturalHeight: 0,
  zoom: 1.0,
  showBoxes: true,
  activeTab: 'rendered',
  isProcessing: false,
  hoveredBlockId: null,
  extraction: null,
  backendUrl: window.location.port === '8000' ? '' : (window.BACKEND_URL || 'http://localhost:8000'),
};
