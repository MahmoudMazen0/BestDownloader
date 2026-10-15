/* BestDownloader - Real Playlist Command Center Component */

class PlaylistHubComponent {
  render(state) {
    const item = state.analyzedItem;
    const isPlaylist = item && item.type === 'playlist';
    const items = isPlaylist ? (item.items || []) : [];
    const selectedIndices = state.selectedPlaylistIndices || [];

    if (!isPlaylist) {
      return `
        <div class="view-container">
          <div class="view-header">
            <div class="view-header-title">
              <h1>${window.t('playlistHubTitle')}</h1>
              <p>${window.t('playlistHubSubtitle')}</p>
            </div>
          </div>

          <div class="card-panel" style="text-align: center; padding: 60px 20px; border-style: dashed; background: rgba(15, 23, 42, 0.4);">
            <i data-lucide="layers" style="width: 56px; height: 56px; color: var(--border-focus); margin-bottom: 16px;"></i>
            <h3 style="font-size: 17px; margin-bottom: 8px;">${window.t('noPlaylist')}</h3>
            <p style="font-size: 13px; color: var(--text-muted); max-width: 500px; margin: 0 auto 20px;">
              ${window.t('noPlaylistDesc')}
            </p>
            <button id="hub-go-analyze-btn" class="btn-primary-accent" style="padding: 10px 24px;">
              <i data-lucide="link"></i>
              <span>${window.t('goToAnalyze')}</span>
            </button>
          </div>
        </div>
      `;
    }

    return `
      <div class="view-container">
        <!-- View Header -->
        <div class="view-header">
          <div class="view-header-title">
            <h1>${window.t('playlistTitlePrefix')} ${window.escapeHtml(item.title)}</h1>
            <p>${window.t('totalVideos', { count: items.length })} (${window.escapeHtml(item.channel || '')})</p>
          </div>
        </div>

        <!-- Batch Filter Bar -->
        <div class="batch-filter-bar">
          <div class="filter-group">
            <i data-lucide="search" style="color: var(--text-muted); width: 16px; height: 16px;"></i>
            <input type="text" id="playlist-search-input" class="filter-input" placeholder="${window.t('searchPlaceholder')}" value="${window.escapeAttr(state.playlistFilterQuery || '')}" style="width: 220px;" />
          </div>

          <div class="filter-group">
            <span style="font-size: 12px; color: var(--text-muted);">${window.t('uniformQuality')}</span>
            <select id="uniform-quality-select" class="filter-select">
              <option value="1080">${window.t('q1080')}</option>
              <option value="720">${window.t('q720')}</option>
              <option value="480">${window.t('q480')}</option>
              <option value="mp3">${window.t('qMp3')}</option>
            </select>
          </div>

          <div class="filter-group">
            <div class="range-input-wrapper">
              <span>${window.t('rangeFrom')}</span>
              <input type="number" id="range-from-input" class="filter-input range-input" value="1" min="1" max="${items.length}" />
              <span>${window.t('rangeTo')}</span>
              <input type="number" id="range-to-input" class="filter-input range-input" value="${Math.min(items.length, 10)}" min="1" max="${items.length}" />
              <button id="apply-range-btn" class="btn-small-primary">${window.t('applyRange')}</button>
            </div>
          </div>
        </div>

        <!-- Batch Compression & Packaging Options Bar -->
        <div class="card-panel" style="margin-bottom: 14px; padding: 10px 14px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; background: rgba(6, 182, 212, 0.04); border: 1px solid rgba(6, 182, 212, 0.15);">
          <div style="display: flex; align-items: center; gap: 18px; flex-wrap: wrap;">
            <label style="display: flex; align-items: center; gap: 8px; cursor: pointer; font-size: 13px; color: var(--text-main); user-select: none;">
              <input type="checkbox" id="pl-compress-hevc" style="width: 16px; height: 16px; accent-color: var(--accent-primary); cursor: pointer;" />
              <i data-lucide="file-video" style="width: 15px; height: 15px; color: var(--accent-primary);"></i>
              <span><strong>${window.t('compressHevc')}</strong> <span style="font-size: 11px; color: var(--text-muted);">(H.265 -30~50%)</span></span>
            </label>
            <label style="display: flex; align-items: center; gap: 8px; cursor: pointer; font-size: 13px; color: var(--text-main); user-select: none;">
              <input type="checkbox" id="pl-compress-zip" style="width: 16px; height: 16px; accent-color: var(--accent-secondary); cursor: pointer;" />
              <i data-lucide="archive" style="width: 15px; height: 15px; color: var(--accent-secondary);"></i>
              <span><strong>${window.t('compressZipPlaylist')}</strong></span>
            </label>
            <label style="display: flex; align-items: center; gap: 8px; cursor: pointer; font-size: 13px; color: var(--text-main); user-select: none;">
              <input type="checkbox" id="pl-delete-after-zip" style="width: 16px; height: 16px; accent-color: var(--accent-secondary); cursor: pointer;" />
              <i data-lucide="trash-2" style="width: 15px; height: 15px; color: var(--text-muted);"></i>
              <span><strong>${window.t('deleteAfterZip')}</strong></span>
            </label>
          </div>
        </div>

        <!-- Real Data Table -->
        <div class="data-table-container">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width: 40px; text-align: center;"><input type="checkbox" id="table-header-checkbox" ${selectedIndices.length === items.length && items.length > 0 ? 'checked' : ''} title="${window.t('selectAllTitle')}" /></th>
                <th style="width: 50px;">${window.t('thIndex')}</th>
                <th style="width: 80px;">${window.t('thThumb')}</th>
                <th>${window.t('thTitle')}</th>
                <th>${window.t('thDuration')}</th>
                <th>${window.t('thStatus')}</th>
              </tr>
            </thead>
            <tbody id="playlist-table-body">
              ${this.renderTableRows(items, selectedIndices, state.playlistFilterQuery)}
            </tbody>
          </table>
        </div>

        <!-- Floating Action Deck Wrapper -->
        <div id="floating-action-wrapper">
          ${this.renderFloatingDeck(selectedIndices.length)}
        </div>
      </div>
    `;
  }

  renderFloatingDeck(selectedCount) {
    if (selectedCount === 0) return '';
    return `
      <div class="floating-action-deck">
        <div style="display: flex; align-items: center; gap: 8px;">
          <i data-lucide="check-circle-2" class="text-rose"></i>
          <span>${window.t('selectedCount', { count: selectedCount })}</span>
        </div>

        <div style="height: 20px; width: 1px; background: rgba(255, 255, 255, 0.2);"></div>

        <button id="batch-download-btn" class="btn-primary-accent" style="padding: 8px 20px;">
          <i data-lucide="download-cloud"></i>
          <span>${window.t('batchDownload', { count: selectedCount })}</span>
        </button>
      </div>
    `;
  }

  renderTableRows(items, selectedIndices, filterQuery) {
    let filtered = items;
    if (filterQuery) {
      filtered = items.filter(it => it.title.toLowerCase().includes(filterQuery.toLowerCase()));
    }

    return filtered.map(it => {
      const isSelected = selectedIndices.includes(it.index);
      return `
        <tr class="${isSelected ? 'selected-row' : ''}">
          <td style="text-align: center;"><input type="checkbox" class="row-checkbox" data-index="${window.escapeAttr(it.index)}" ${isSelected ? 'checked' : ''} /></td>
          <td class="monospace">${it.index < 10 ? '0' + it.index : it.index}</td>
          <td><img src="${window.escapeAttr(window.sanitizeUrl(it.thumbnail, window.PLACEHOLDER_THUMB || ''))}" class="table-thumb" style="background: #000;" loading="lazy" onerror="this.onerror=null;this.src=window.PLACEHOLDER_THUMB||'';" /></td>
          <td style="font-weight: 600; color: var(--text-main);">${window.escapeHtml(it.title)}</td>
          <td class="monospace">${window.escapeHtml(it.duration)}</td>
          <td>
            <span style="font-size: 11px; font-weight: 600; color: var(--status-success);">
              ${window.t('readyToDownload')}
            </span>
          </td>
        </tr>
      `;
    }).join('');
  }

  updateDOM(state) {
    const item = state.analyzedItem;
    if (!item || item.type !== 'playlist') return;
    
    const items = item.items || [];
    const selectedIndices = state.selectedPlaylistIndices || [];

    // Update Header Checkbox
    const headerCheckbox = document.getElementById('table-header-checkbox');
    if (headerCheckbox) {
      headerCheckbox.checked = selectedIndices.length === items.length && items.length > 0;
    }

    // Update Table Body
    const tbody = document.getElementById('playlist-table-body');
    if (tbody) {
      tbody.innerHTML = this.renderTableRows(items, selectedIndices, state.playlistFilterQuery);
    }

    // Update Floating Deck
    const deckWrapper = document.getElementById('floating-action-wrapper');
    if (deckWrapper) {
      deckWrapper.innerHTML = this.renderFloatingDeck(selectedIndices.length);
    }

    // Re-attach events for dynamic elements
    this.attachDynamicEvents();
  }

  attachEvents() {
    const hubGoBtn = document.getElementById('hub-go-analyze-btn');
    if (hubGoBtn) {
      hubGoBtn.addEventListener('click', () => {
        window.appStore.setState({ activeTab: 'analyze' });
      });
    }

    // Select all (Header Checkbox)
    const headerCheckbox = document.getElementById('table-header-checkbox');
    if (headerCheckbox) {
      headerCheckbox.addEventListener('change', (e) => {
        const state = window.appStore.getState();
        const items = state.analyzedItem ? (state.analyzedItem.items || []) : [];
        if (e.target.checked) {
          window.appStore.setState({ selectedPlaylistIndices: items.map(i => i.index) });
        } else {
          window.appStore.setState({ selectedPlaylistIndices: [] });
        }
      });
    }

    // Range button
    const applyRangeBtn = document.getElementById('apply-range-btn');
    if (applyRangeBtn) {
      applyRangeBtn.addEventListener('click', () => {
        const from = parseInt(document.getElementById('range-from-input').value) || 1;
        const to = parseInt(document.getElementById('range-to-input').value) || 10;
        const range = [];
        for (let i = from; i <= to; i++) {
          range.push(i);
        }
        window.appStore.setState({ selectedPlaylistIndices: range });
      });
    }

    // Search query
    const searchInput = document.getElementById('playlist-search-input');
    if (searchInput) {
      searchInput.addEventListener('input', (e) => {
        window.appStore.setState({ playlistFilterQuery: e.target.value });
      });
    }

    this.attachDynamicEvents();
  }

  attachDynamicEvents() {
    // Checkboxes inside the table
    const rowCheckboxes = document.querySelectorAll('.row-checkbox');
    rowCheckboxes.forEach(cb => {
      cb.replaceWith(cb.cloneNode(true));
    });
    
    document.querySelectorAll('.row-checkbox').forEach(cb => {
      cb.addEventListener('change', (e) => {
        const idx = parseInt(cb.getAttribute('data-index'));
        const state = window.appStore.getState();
        let selected = [...state.selectedPlaylistIndices];
        if (e.target.checked) {
          if (!selected.includes(idx)) selected.push(idx);
        } else {
          selected = selected.filter(i => i !== idx);
        }
        window.appStore.setState({ selectedPlaylistIndices: selected });
      });
    });

    // Batch download trigger
    const batchDlBtn = document.getElementById('batch-download-btn');
    if (batchDlBtn) {
      batchDlBtn.replaceWith(batchDlBtn.cloneNode(true));
      document.getElementById('batch-download-btn').addEventListener('click', async (e) => {
        const btn = e.currentTarget;
        const state = window.appStore.getState();
        const items = state.analyzedItem ? (state.analyzedItem.items || []) : [];
        const selected = state.selectedPlaylistIndices;
        const qualitySelect = document.getElementById('uniform-quality-select');
        const qVal = qualitySelect ? qualitySelect.value : '1080';
        const isAudio = qVal === 'mp3';

        const library = state.library || [];
        let alreadyDownloadedCount = 0;
        const toDownload = [];

        for (const idx of selected) {
          const found = items.find(it => it.index === idx);
          if (found) {
            const isDownloaded = library.some(f => 
              f.title.includes(found.title) || 
              found.title.includes(f.title.replace(/\.[^/.]+$/, ""))
            );
            if (isDownloaded) alreadyDownloadedCount++;
            toDownload.push({ found, isDownloaded });
          }
        }

        let skipAlreadyDownloaded = false;
        if (alreadyDownloadedCount > 0) {
          if (!confirm(window.t('playlistAlreadyDownloaded', { count: alreadyDownloadedCount }))) {
            skipAlreadyDownloaded = true;
          }
        }

        btn.disabled = true;
        btn.innerHTML = `<span>${window.t('startingDownload')}</span>`;

        const playlistTitle = state.analyzedItem.title;
        const playlistUrl = state.analyzedItem.url || '';
        const totalItems = items.length;
        const compressHevc = document.getElementById('pl-compress-hevc')?.checked || false;
        const compressZip = document.getElementById('pl-compress-zip')?.checked || false;
        const deleteAfterZip = document.getElementById('pl-delete-after-zip')?.checked || false;

        function makeTaskId(idx) {
          try {
            if (window.crypto && window.crypto.randomUUID) return `q-${idx}-${window.crypto.randomUUID()}`;
          } catch (e) {}
          return `q-${idx}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
        }

        for (const itemData of toDownload) {
          if (skipAlreadyDownloaded && itemData.isDownloaded) continue;
          const found = itemData.found;
          const padLen = totalItems >= 100 ? 3 : 2;
          const idxStr = found.index.toString().padStart(padLen, '0');
          await window.appStore.startDownload({
            id: makeTaskId(found.index),
            title: `${idxStr} - ${found.title}`,
            url: found.url,
            quality: isAudio ? 'MP3 Audio' : `${qVal}p HD`,
            ext: isAudio ? 'mp3' : 'mp4',
            height: isAudio ? null : parseInt(qVal),
            thumbnail: found.thumbnail,
            playlist_title: playlistTitle,
            playlist_url: playlistUrl,
            playlist_index: found.index,
            playlist_total: totalItems,
            compress_hevc: compressHevc,
            compress_zip: compressZip,
            delete_after_zip: deleteAfterZip
          });
        }

        window.appStore.setState({ activeTab: 'queue' });
      });
    }
    
    if (window.lucide) {
      lucide.createIcons();
    }
  }
}

window.PlaylistHubComponent = PlaylistHubComponent;
