/* BestDownloader - Simple, Clean, Modern Analyzer Component */

class AnalyzerComponent {
  render(state) {
    const item = state.analyzedItem;
    const isAnalyzing = state.isAnalyzing;
    const error = state.analyzeError;

    return `
      <div class="view-container" style="max-width: 860px; margin: 0 auto;">
        
        <!-- Top Hero Search Box -->
        <div style="text-align: center; margin-bottom: 24px;">
          <h1 style="font-size: 24px; font-weight: 800; margin-bottom: 6px;">${window.t('heroTitle')}</h1>
          <p style="font-size: 13px; color: var(--text-muted);">${window.t('heroSubtitle')}</p>
        </div>

        <!-- Big Clean Search Bar -->
        <div class="card-panel" style="padding: 8px 10px; display: flex; align-items: center; gap: 10px; border-radius: var(--radius-lg); background: var(--bg-card); box-shadow: var(--shadow-md);">
          <div style="position: relative; flex: 1; display: flex; align-items: center;">
            <i data-lucide="link-2" style="position: absolute; right: 14px; width: 20px; height: 20px; color: var(--text-muted); pointer-events: none;"></i>
            <input type="text" id="main-url-input" class="filter-input" 
              style="width: 100%; height: 48px; font-size: 14px; padding: 0 46px 0 14px; background: transparent; border: none;" 
              placeholder="${window.t('inputPlaceholder')}" 
              value="${item ? window.escapeAttr(item.url) : ''}" />
          </div>

          <button id="quick-paste-btn" class="btn-glass" style="height: 44px; padding: 0 14px;" title="${window.t('pasteTitle')}">
            <i data-lucide="clipboard"></i>
            <span>${window.t('pasteBtn')}</span>
          </button>

          <button id="start-analyze-btn" class="btn-primary-accent" style="height: 44px; padding: 0 24px; font-size: 14px;" ${isAnalyzing ? 'disabled' : ''}>
            <i data-lucide="${isAnalyzing ? 'loader-2' : 'arrow-left'}" class="${isAnalyzing ? 'pulse-icon' : ''}"></i>
            <span>${isAnalyzing ? window.t('analyzingBtn') : window.t('analyzeBtn')}</span>
          </button>
        </div>

        <!-- Error Card -->
        ${error ? `
          <div class="card-panel" style="background: rgba(239, 68, 68, 0.1); border-color: rgba(239, 68, 68, 0.3); padding: 14px 18px; margin-top: 16px;">
            <div style="display: flex; align-items: center; gap: 10px; color: var(--status-danger);">
              <i data-lucide="alert-circle" style="width: 18px; height: 18px;"></i>
              <span style="font-size: 13px;">${window.escapeHtml(error)}</span>
            </div>
          </div>
        ` : ''}

        <!-- Extracted Clean Result Preview -->
        ${item && !isAnalyzing ? `
          <div class="card-panel" style="margin-top: 20px; padding: 20px; display: flex; gap: 18px; align-items: center; flex-wrap: wrap;">
            <img src="${window.escapeAttr(window.sanitizeUrl(item.thumbnail, window.PLACEHOLDER_THUMB || ''))}" 
              onerror="this.onerror=null;this.src=window.PLACEHOLDER_THUMB||'';"
              style="width: 160px; height: 90px; border-radius: var(--radius-md); object-fit: cover; background: #000;" />
            <div style="flex: 1; min-width: 240px;">
              <h3 style="font-size: 15px; font-weight: 700; color: var(--text-main); margin-bottom: 6px; line-height: 1.4;">${window.escapeHtml(item.title)}</h3>
              <div style="font-size: 12px; color: var(--text-muted); display: flex; gap: 14px;">
                <span><i data-lucide="user" style="width: 12px; height: 12px;"></i> ${window.escapeHtml(item.channel)}</span>
                <span><i data-lucide="clock" style="width: 12px; height: 12px;"></i> ${window.escapeHtml(item.duration || '')}</span>
              </div>
            </div>
          </div>

          <!-- Quality Selection (Simplified Cards) -->
          <div id="media-matrix-wrapper">
            <!-- Injected by mediaMatrix.js -->
          </div>
        ` : ''}

        ${item && !isAnalyzing && item.type === 'playlist' ? `
          <div class="card-panel" style="margin-top: 20px; padding: 20px; text-align: center; border: 1px dashed var(--accent-primary);">
            <i data-lucide="list-video" style="width: 40px; height: 40px; color: var(--accent-primary); margin-bottom: 12px;"></i>
            <h3 style="font-size: 16px; margin-bottom: 8px;">${window.t('playlistSuccess')}</h3>
            <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 16px;">
              ${window.t('playlistReady', { count: item.items ? item.items.length : 0 })}
            </p>
            <button id="go-to-playlist-btn" class="btn-primary-accent" style="padding: 10px 24px;">
              <span>${window.t('goToPlaylist')}</span>
            </button>
          </div>
        ` : ''}

      </div>
    `;
  }

  attachEvents() {
    const startBtn = document.getElementById('start-analyze-btn');
    const input = document.getElementById('main-url-input');
    const pasteBtn = document.getElementById('quick-paste-btn');

    const triggerAnalyze = (urlToAnalyze) => {
      const url = urlToAnalyze || (input ? input.value.trim() : '');
      if (url) {
        window.appStore.analyzeUrl(url);
      }
    };

    if (startBtn) {
      startBtn.addEventListener('click', () => triggerAnalyze());
    }

    if (input) {
      input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') triggerAnalyze();
      });
      // Auto-analyze ONLY on real paste (Ctrl+V or right-click paste)
      input.addEventListener('paste', () => {
        // Wait for paste to complete before reading the value
        setTimeout(() => {
          const val = input.value.trim();
          if (val.startsWith('http://') || val.startsWith('https://')) {
            triggerAnalyze(val);
          }
        }, 100);
      });
    }

    if (pasteBtn) {
      pasteBtn.addEventListener('click', async () => {
        try {
          const text = await navigator.clipboard.readText();
          if (text && input) {
            input.value = text.trim();
            triggerAnalyze(text.trim());
          }
        } catch (e) {
          const manual = prompt(window.t('manualPastePrompt'));
          if (manual && input) {
            input.value = manual.trim();
            triggerAnalyze(manual.trim());
          }
        }
      });
    }

    const goToPlaylistBtn = document.getElementById('go-to-playlist-btn');
    if (goToPlaylistBtn) {
      goToPlaylistBtn.addEventListener('click', () => {
        window.appStore.setState({ activeTab: 'playlist' });
      });
    }
  }
}

window.AnalyzerComponent = AnalyzerComponent;
