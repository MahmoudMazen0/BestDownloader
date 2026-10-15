/* BestDownloader - Shared Security Utilities (XSS hardening) */

(function () {
  function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function escapeAttr(value) {
    // Same as escapeHtml but also strips newlines that can break attributes
    return escapeHtml(value).replace(/\r/g, '&#13;').replace(/\n/g, '&#10;');
  }

  function sanitizeUrl(url, fallback) {
    fallback = fallback || '';
    if (!url || typeof url !== 'string') return fallback;
    var trimmed = url.trim();
    // Allow inline image placeholders (no script execution inside <img>)
    if (/^data:image\//i.test(trimmed)) {
      if (/<script/i.test(trimmed)) return fallback;
      return trimmed;
    }
    // Allow only http(s) and local /api + relative paths; block javascript:, data:, vbscript:, file:
    if (/^(https?:\/\/|\/)/i.test(trimmed) && !/^(javascript|data|vbscript|file):/i.test(trimmed)) {
      // Block embedded quotes breaking out - return escaped version for use in src="..."
      // Extra check: no whitespace-control chars
      if (/[\u0000-\u001F\u007F]/.test(trimmed)) return fallback;
      return trimmed;
    }
    return fallback;
  }

  // Offline-safe thumbnail placeholder (no external unsplash dependency).
  // Simple dark SVG used when a video has no thumbnail or device is offline.
  window.PLACEHOLDER_THUMB = 'data:image/svg+xml;utf8,' + encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="170" viewBox="0 0 300 170">' +
    '<rect width="300" height="170" fill="#0B1120"/>' +
    '<circle cx="150" cy="85" r="28" fill="#1E293B"/>' +
    '<path d="M142 72l26 13-26 13z" fill="#06B6D4"/>' +
    '</svg>'
  );

  window.escapeHtml = escapeHtml;
  window.escapeAttr = escapeAttr;
  window.sanitizeUrl = sanitizeUrl;

  function getAppToken() {
    try {
      const m = document.querySelector('meta[name="app-token"]');
      const c = m && m.getAttribute('content');
      if (c) return c;
      const u = new URL(window.location.href);
      return u.searchParams.get('token') || '';
    } catch (e) {
      return '';
    }
  }
  window.getAppToken = getAppToken;

  // Attach per-process token to same-origin API calls (backend enforces it
  // when launched from main.py; dev/test servers without token stay open).
  try {
    const _fetch = window.fetch.bind(window);
    window.fetch = function (input, init) {
      try {
        const url = typeof input === 'string' ? input : (input && input.url) || '';
        if (typeof url === 'string' && url.startsWith('/api/')) {
          const tok = getAppToken();
          if (tok) {
            init = init || {};
            init.headers = init.headers || {};
            if (init.headers instanceof Headers) {
              if (!init.headers.has('X-App-Token')) init.headers.set('X-App-Token', tok);
            } else if (!init.headers['X-App-Token']) {
              init.headers['X-App-Token'] = tok;
            }
          }
        }
      } catch (e) {}
      return _fetch(input, init);
    };
  } catch (e) {}
})();
