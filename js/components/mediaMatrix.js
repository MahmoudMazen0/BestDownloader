/* BestDownloader - Simple, Clean Quality Matrix Component */

class MediaMatrixComponent {
  constructor() {
    this.selectedCardId = null;
    this.selectedCardData = null;
  }

  render(state) {
    const item = state.analyzedItem;
    if (!item || item.type !== 'single') return '';

    const videoCards = item.video_cards || [];
    const audioCards = item.audio_cards || [];

    if (!this.selectedCardId) {
      const rec = videoCards.find(v => v.recommended) || videoCards[0];
      if (rec) {
        this.selectedCardId = rec.id;
        this.selectedCardData = {
          quality: rec.title,
          ext: rec.ext || 'mp4',
          height: rec.height,
          size: rec.size
        };
      }
    }

    return `
      <div style="margin-top: 20px; display: flex; flex-direction: column; gap: 16px;">
        
        <!-- Video List -->
        <div>
          <span style="font-size: 13px; font-weight: 700; color: var(--text-secondary); margin-bottom: 8px; display: block;">${window.t('videoOptions')}</span>
          <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 10px;">
            ${videoCards.map(c => `
              <div class="matrix-card ${this.selectedCardId === c.id ? 'selected' : ''}" 
                data-card-id="${window.escapeAttr(c.id)}" 
                data-title="${window.escapeAttr(c.title)}" 
                data-ext="${window.escapeAttr(c.ext || 'mp4')}" 
                data-height="${window.escapeAttr(c.height || '')}" 
                data-size="${window.escapeAttr(c.size)}"
                style="padding: 12px 16px; border-radius: var(--radius-md);">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                  <strong style="font-size: 14px; color: var(--text-main);">${window.escapeHtml(c.title)}</strong>
                  <span class="monospace" style="font-size: 12px; color: var(--text-muted);">${window.escapeHtml(c.size)}</span>
                </div>
              </div>
            `).join('')}
          </div>
        </div>

        <!-- Audio List -->
        <div>
          <span style="font-size: 13px; font-weight: 700; color: var(--text-secondary); margin-bottom: 8px; display: block;">${window.t('audioOptions')}</span>
          <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 10px;">
            ${audioCards.map(c => `
              <div class="matrix-card ${this.selectedCardId === c.id ? 'selected' : ''}" 
                data-card-id="${window.escapeAttr(c.id)}" 
                data-title="${window.escapeAttr(c.title)}" 
                data-ext="${window.escapeAttr(c.ext || 'mp3')}" 
                data-height="" 
                data-size="${window.escapeAttr(c.size)}"
                style="padding: 12px 16px; border-radius: var(--radius-md);">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                  <strong style="font-size: 14px; color: var(--accent-secondary);">${window.escapeHtml(c.title)}</strong>
                  <span class="monospace" style="font-size: 12px; color: var(--text-muted);">${window.escapeHtml(c.size)}</span>
                </div>
              </div>
            `).join('')}
          </div>
        </div>

        <!-- Subtitle Option -->
        <div style="display: flex; align-items: center; gap: 10px; padding: 10px 14px; background: var(--bg-input); border-radius: var(--radius-md); border: 1px solid var(--border-subtle);">
          <label style="display: flex; align-items: center; gap: 8px; cursor: pointer; font-size: 13px; color: var(--text-secondary); user-select: none;">
            <input type="checkbox" id="subtitle-checkbox" style="width: 15px; height: 15px; accent-color: var(--accent-primary); cursor: pointer;" />
            <i data-lucide="subtitles" style="width: 16px; height: 16px; color: var(--accent-primary);"></i>
            <span>${window.t('downloadSubtitles')}</span>
          </label>
          <select id="subtitle-lang-select" class="filter-select" style="font-size: 12px; padding: 4px 8px; height: 28px;">
            <option value="ar">العربية</option>
            <option value="en" selected>English</option>
            <option value="fr">Français</option>
            <option value="de">Deutsch</option>
            <option value="es">Español</option>
            <option value="all">${window.t('allLangs')}</option>
          </select>
        </div>

        <!-- Compression & Packaging Options -->
        <div style="display: flex; flex-direction: column; gap: 8px; padding: 12px 14px; background: rgba(6, 182, 212, 0.05); border-radius: var(--radius-md); border: 1px solid rgba(6, 182, 212, 0.2);">
          <span style="font-size: 12px; font-weight: 700; color: var(--accent-primary); display: flex; align-items: center; gap: 6px;">
            <i data-lucide="sparkles" style="width: 14px; height: 14px;"></i>
            ${window.t('compressOptions')}
          </span>
          <div style="display: flex; flex-wrap: wrap; gap: 16px;">
            <label style="display: flex; align-items: center; gap: 8px; cursor: pointer; font-size: 13px; color: var(--text-main); user-select: none;">
              <input type="checkbox" id="compress-hevc-checkbox" style="width: 16px; height: 16px; accent-color: var(--accent-primary); cursor: pointer;" />
              <i data-lucide="file-video" style="width: 15px; height: 15px; color: var(--accent-primary);"></i>
              <div>
                <strong>${window.t('compressHevc')}</strong>
                <span style="display: block; font-size: 11px; color: var(--text-muted);">${window.t('compressHevcHint')}</span>
              </div>
            </label>
            <label style="display: flex; align-items: center; gap: 8px; cursor: pointer; font-size: 13px; color: var(--text-main); user-select: none;">
              <input type="checkbox" id="compress-zip-checkbox" style="width: 16px; height: 16px; accent-color: var(--accent-secondary); cursor: pointer;" />
              <i data-lucide="archive" style="width: 15px; height: 15px; color: var(--accent-secondary);"></i>
              <div>
                <strong>${window.t('compressZip')}</strong>
                <span style="display: block; font-size: 11px; color: var(--text-muted);">${window.t('compressZipHint')}</span>
              </div>
            </label>
            <label style="display: flex; align-items: center; gap: 8px; cursor: pointer; font-size: 13px; color: var(--text-main); user-select: none;">
              <input type="checkbox" id="delete-after-zip-checkbox" style="width: 16px; height: 16px; accent-color: var(--accent-secondary); cursor: pointer;" />
              <i data-lucide="trash-2" style="width: 15px; height: 15px; color: var(--text-muted);"></i>
              <div>
                <strong>${window.t('deleteAfterZip')}</strong>
                <span style="display: block; font-size: 11px; color: var(--text-muted);">${window.t('deleteAfterZipHint')}</span>
              </div>
            </label>
          </div>
        </div>

        <!-- Start Download Button -->
        <div style="margin-top: 10px; display: flex; justify-content: flex-end;">
          <button id="start-real-download-btn" class="btn-primary-accent" style="height: 48px; padding: 0 32px; font-size: 15px; border-radius: var(--radius-md);">
            <i data-lucide="download"></i>
            <span>${window.t('downloadNow')} (${this.selectedCardData ? window.escapeHtml(this.selectedCardData.quality) : ''})</span>
          </button>
        </div>

      </div>
    `;
  }

  attachEvents() {
    const cards = document.querySelectorAll('.matrix-card');
    cards.forEach(card => {
      card.addEventListener('click', () => {
        cards.forEach(c => c.classList.remove('selected'));
        card.classList.add('selected');

        this.selectedCardId = card.getAttribute('data-card-id');
        this.selectedCardData = {
          quality: card.getAttribute('data-title'),
          ext: card.getAttribute('data-ext'),
          height: card.getAttribute('data-height') ? parseInt(card.getAttribute('data-height')) : null,
          size: card.getAttribute('data-size')
        };

        const btnSpan = document.querySelector('#start-real-download-btn span');
        if (btnSpan) {
          btnSpan.textContent = `${window.t('downloadNow')} (${this.selectedCardData.quality})`;
        }
      });
    });

    const startBtn = document.getElementById('start-real-download-btn');
    if (startBtn) {
      startBtn.addEventListener('click', () => {
        const state = window.appStore.getState();
        const item = state.analyzedItem;
        if (!item || !this.selectedCardData) return;

        // Check if already downloaded
        const library = state.library || [];
        const isDownloaded = library.some(f => 
          f.title.includes(item.title) || 
          item.title.includes(f.title.replace(/\.[^/.]+$/, ""))
        );

        if (isDownloaded) {
          if (!confirm(window.t('alreadyDownloaded', { title: item.title }))) {
            return;
          }
        }

        window.appStore.startDownload({
          id: (window.crypto && window.crypto.randomUUID ? `q-${window.crypto.randomUUID()}` : `q-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`),
          title: item.title,
          url: item.url,
          quality: this.selectedCardData.quality,
          ext: this.selectedCardData.ext,
          height: this.selectedCardData.height,
          thumbnail: item.thumbnail,
          subtitles: document.getElementById('subtitle-checkbox')?.checked || false,
          subtitle_lang: document.getElementById('subtitle-lang-select')?.value || 'en',
          compress_hevc: document.getElementById('compress-hevc-checkbox')?.checked || false,
          compress_zip: document.getElementById('compress-zip-checkbox')?.checked || false,
          delete_after_zip: document.getElementById('delete-after-zip-checkbox')?.checked || false
        });
      });
    }
  }
}

window.MediaMatrixComponent = MediaMatrixComponent;
