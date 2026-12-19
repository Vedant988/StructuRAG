/**
 * Indra OCR Studio — Lightweight Syntax Highlighting
 * Produces escaped HTML for the Markdown and JSON code slates.
 * Highlighting only wraps text in spans, so `textContent` (used by Copy /
 * Download) stays byte-identical to the raw source.
 */

function escapeHtml(text) {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

const JSON_TOKEN = /("(?:\\.|[^"\\])*")(\s*:)?|\b(true|false|null)\b|-?\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b/g;

export function highlightJson(text) {
  return escapeHtml(text || '').replace(JSON_TOKEN, (match, str, colon, keyword) => {
    if (str) {
      return colon
        ? `<span class="tok-key">${str}</span>${colon}`
        : `<span class="tok-str">${str}</span>`;
    }
    if (keyword) return `<span class="tok-kw">${match}</span>`;
    return `<span class="tok-num">${match}</span>`;
  });
}

function highlightMarkdownLine(line) {
  const html = escapeHtml(line);

  if (/^#{1,6}\s/.test(line)) return `<span class="tok-heading">${html}</span>`;
  if (/^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(line)) return `<span class="tok-rule">${html}</span>`;

  return html
    .replace(/^(\s*)([-*+]|\d+\.)(\s)/, '$1<span class="tok-marker">$2</span>$3')
    .replace(/\|/g, '<span class="tok-punct">|</span>')
    .replace(/\*\*([^*]+)\*\*/g, '<span class="tok-bold">**$1**</span>')
    .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<span class="tok-em">*$2*</span>')
    .replace(/`([^`]+)`/g, '<span class="tok-code">`$1`</span>');
}

export function highlightMarkdown(text) {
  return (text || '').split('\n').map(highlightMarkdownLine).join('\n');
}
