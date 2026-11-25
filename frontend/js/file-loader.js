/**
 * Indra OCR Studio — File Ingestion & Preset Loader
 */

import { el } from './dom.js';
import { renderDocumentOnStage } from './stage.js';
import { renderBoundingBoxes } from './overlay.js';
import { renderOutputViews, showToast } from './output.js';
import { extractWithIndraOCR } from './api.js';
import { PRESETS } from './presets.js';

export function loadPreset(presetKey) {
  const preset = PRESETS[presetKey];
  if (!preset) return;

  el.presetBtns.forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.preset === presetKey);
  });

  const svgContent = preset.generateScanSvg();
  const blob = new Blob([svgContent], { type: 'image/svg+xml' });
  const url = URL.createObjectURL(blob);

  renderDocumentOnStage(url, preset.width, preset.height, preset.name);

  el.extractionBeam.style.display = 'block';
  el.telemetryPill.classList.add('running');
  el.telemetryReadout.textContent = 'Parsing...';

  setTimeout(() => {
    el.extractionBeam.style.display = 'none';
    renderBoundingBoxes(preset.blocks);
    renderOutputViews({
      timings: preset.timings,
      blocks: preset.blocks,
      markdown: preset.markdown,
    });
    showToast(`${preset.name} loaded`);
  }, 160);
}

export function handleIncomingFile(file) {
  if (!file) return;

  const isPdf = file.name.toLowerCase().endsWith('.pdf');
  const isImage = file.type.startsWith('image/');

  if (!isPdf && !isImage) {
    showToast('Please upload a PDF or image scan (PNG, JPG, WebP)');
    return;
  }

  el.presetBtns.forEach((btn) => btn.classList.remove('active'));

  if (isImage) {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      renderDocumentOnStage(url, img.naturalWidth, img.naturalHeight, file.name);
      extractWithIndraOCR(file);
    };
    img.src = url;
  } else if (isPdf) {
    // PDF handling with PDF.js
    if (window.pdfjsLib) {
      window.pdfjsLib.GlobalWorkerOptions.workerSrc =
        'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';
      const fileReader = new FileReader();
      fileReader.onload = async function () {
        try {
          const typedarray = new Uint8Array(this.result);
          const pdf = await window.pdfjsLib.getDocument(typedarray).promise;
          const page = await pdf.getPage(1);
          const rotation = page.rotate || 0;
          const viewport = page.getViewport({ scale: 1.5, rotation: rotation });
          const canvas = document.createElement('canvas');
          canvas.width = Math.round(viewport.width);
          canvas.height = Math.round(viewport.height);
          const ctx = canvas.getContext('2d');
          await page.render({ canvasContext: ctx, viewport: viewport }).promise;
          const imgUrl = canvas.toDataURL('image/png');
          renderDocumentOnStage(imgUrl, canvas.width, canvas.height, file.name);
          extractWithIndraOCR(file);
        } catch (pdfErr) {
          console.warn('PDF.js render fallback:', pdfErr);
          renderPdfFallback(file);
        }
      };
      fileReader.readAsArrayBuffer(file);
    } else {
      renderPdfFallback(file);
    }
  }
}

export function renderPdfFallback(file) {
  const placeholderWidth = 760;
  const placeholderHeight = 1075; // Standard 1 : 1.414 ISO A4 paper aspect ratio
  const svgPdf = `<svg xmlns="http://www.w3.org/2000/svg" width="${placeholderWidth}" height="${placeholderHeight}" viewBox="0 0 ${placeholderWidth} ${placeholderHeight}">
    <rect width="${placeholderWidth}" height="${placeholderHeight}" fill="#FAF8F5" />
    <rect x="40" y="40" width="680" height="995" fill="none" stroke="#DCD7CC" stroke-width="1.5" stroke-dasharray="4 4" />
    <text x="380" y="515" font-family="'Instrument Serif', serif" font-size="28" fill="#1C1A17" text-anchor="middle">${file.name}</text>
    <text x="380" y="550" font-family="'IBM Plex Mono', monospace" font-size="13" fill="#6E6A63" text-anchor="middle">PDF Document · Fit-to-Pane View</text>
  </svg>`;
  const blob = new Blob([svgPdf], { type: 'image/svg+xml' });
  const url = URL.createObjectURL(blob);
  renderDocumentOnStage(url, placeholderWidth, placeholderHeight, file.name);
  extractWithIndraOCR(file);
}
