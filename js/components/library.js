/* BestDownloader - Real Library Component (Scans Actual Download Folder on Disk) */

class LibraryComponent {
  render(state) {
    const library = state.library || [];
    const activeFilter = state.libraryFilter || 'all';
    let items = library;
    if (activeFilter !== 'all') {
      items = library.filter(it => it.type === activeFilter);
    }

    const videoCount = library.filter(i => i.type === 'video').length;
    const audioCount = library.filter(i => i.type === 'audio').length;
    const archiveCount = library.filter(i => i.type === 'archive').length;

    return `
      <div class="view-container">
        <!-- View Header -->
        <div class="view-header">
          <div class="view-header-title">
            <h1>${window.t('libraryTitle')}</h1>
            <p>${window.t('librarySubtitle')} <strong class="monospace text-cyan">${window.escapeHtml(state.downloadFolder || '')}</strong></p>
          </div>

          <!-- Category Filter Pills & Refresh -->
          <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap;">
            <button class="btn-glass ${activeFilter === 'all' ? 'active' : ''}" data-lib-filter="all">${window.t('filterAll', { count: library.length })}</button>
            <button class="btn-glass ${activeFilter === 'video' ? 'active' : ''}" data-lib-filter="video">${window.t('filterVideo', { count: videoCount })}</button>
            <button class="btn-glass ${activeFilter === 'audio' ? 'active' : ''}" data-lib-filter="audio">${window.t('filterAudio', { count: audioCount })}</button>
            <button class="btn-glass ${activeFilter === 'archive' ? 'active' : ''}" data-lib-filter="archive">${window.t('filterArchive', { count: archiveCount })}</button>
            <button id="refresh-library-btn" class="btn-icon" title="${window.t('refreshLibrary')}"><i data-lucide="refresh-cw"></i></button>
          </div>
        </div>

        <!-- Library Items Grid -->
        ${items.length === 0 ? `
          <div class="card-panel" style="text-align: center; padding: 60px 20px; border-style: dashed; background: rgba(15, 23, 42, 0.4);">
            <i data-lucide="folder" style="width: 54px; height: 54px; color: var(--border-focus); margin-bottom: 16px;"></i>
            <h3 style="font-size: 16px; margin-bottom: 6px;">${window.t('emptyLibrary')}</h3>
            <p style="font-size: 13px; color: var(--text-muted); max-width: 480px; margin: 0 auto 20px;">
              ${window.t('emptyLibraryDesc')}
            </p>
            <button id="lib-open-folder-btn" class="btn-glass">
              <i data-lucide="folder-open"></i>
              <span>${window.t('openFolderExplorer')}</span>
            </button>
          </div>
        ` : `
          <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 20px;">
            ${items.map(item => `
              <div class="card-panel" style="padding: 16px; display: flex; flex-direction: column; gap: 14px; position: relative;">
                <div style="position: relative; height: 140px; border-radius: var(--radius-md); overflow: hidden; background: #0B1120; display: flex; align-items: center; justify-content: center;">
                  <i data-lucide="${item.type === 'video' ? 'video' : item.type === 'archive' ? 'archive' : 'music'}" class="${item.type === 'video' ? 'text-rose' : item.type === 'archive' ? 'text-main' : 'text-cyan'}" style="width: 48px; height: 48px; opacity: 0.8;"></i>
                  
                  <button class="real-play-file-btn" data-path="${window.escapeAttr(item.path || '')}" title="${window.t('playFileTitle')}"
                    style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); width: 46px; height: 46px; border-radius: 50%; background: rgba(225, 29, 72, 0.9); color: white; box-shadow: var(--shadow-glow-red); border: 2px solid #FFF;">
                    <i data-lucide="play" style="width: 20px; height: 20px; margin-right: -2px;"></i>
                  </button>
                  
                  <span class="format-pill ${item.type === 'video' ? 'format-video' : item.type === 'archive' ? 'format-archive' : 'format-audio'}" style="position: absolute; top: 10px; right: 10px;">
                    ${window.escapeHtml(item.quality || '')}
                  </span>
                </div>

                <div>
                  <h3 style="font-size: 14px; font-weight: 700; color: var(--text-main); margin-bottom: 4px; word-break: break-all;">${window.escapeHtml(item.title || '')}</h3>
                  <div style="font-size: 11px; color: var(--text-muted);" class="monospace">
                    <span>${window.escapeHtml(item.size || '')}</span> • <span>${window.escapeHtml(item.date || '')}</span>
                  </div>
                </div>

                <div style="display: flex; align-items: center; justify-content: space-between; border-top: 1px solid var(--border-subtle); padding-top: 12px;">
                  <button class="btn-ghost lib-open-folder-item-btn" data-path="${window.escapeAttr(item.path || '')}" style="font-size: 12px; padding: 4px 8px;">
                    <i data-lucide="folder-open" class="text-cyan"></i>
                    <span>${window.t('showInFolder')}</span>
                  </button>

                  <button class="btn-small-primary real-play-file-btn" data-path="${window.escapeAttr(item.path || '')}" style="font-size: 11px; padding: 4px 12px;">
                    <i data-lucide="play"></i> ${window.t('playFile')}
                  </button>
                </div>
              </div>
            `).join('')}
          </div>
        `}
      </div>
    `;
  }

  attachEvents() {
    // Filter pills -> global state so app router re-renders reliably
    const filterBtns = document.querySelectorAll('[data-lib-filter]');
    filterBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        window.appStore.setState({ libraryFilter: btn.getAttribute('data-lib-filter') });
      });
    });

    // Refresh button
    const refreshBtn = document.getElementById('refresh-library-btn');
    if (refreshBtn) {
      refreshBtn.addEventListener('click', () => {
        window.appStore.fetchLibrary();
      });
    }

    // Play file button
    const playBtns = document.querySelectorAll('.real-play-file-btn');
    playBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        const path = btn.getAttribute('data-path');
        if (path) window.appStore.openFile(path);
      });
    });

    // Open folder buttons
    const openFolderBtn = document.getElementById('lib-open-folder-btn');
    if (openFolderBtn) {
      openFolderBtn.addEventListener('click', () => {
        window.appStore.openFolder();
      });
    }

    const folderItemBtns = document.querySelectorAll('.lib-open-folder-item-btn');
    folderItemBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        window.appStore.openFolder();
      });
    });
  }
}

window.LibraryComponent = LibraryComponent;
