/* BestDownloader - Settings Component */

class SettingsComponent {
  render(state) {
    const s = state.settings || {};
    const downloadFolder = state.downloadFolder || s.downloadFolder;
    const lang = s.language || 'ar';

    return `
      <div class="view-container">
        <!-- View Header -->
        <div class="view-header">
          <div class="view-header-title">
            <h1>${window.t('settingsTitle')}</h1>
            <p>${window.t('settingsSubtitle')}</p>
          </div>

          <button id="save-settings-btn" class="btn-primary-accent" style="padding: 10px 24px;">
            <i data-lucide="save"></i>
            <span>${window.t('saveSettings')}</span>
          </button>
        </div>

        <!-- Language Panel -->
        <div class="card-panel">
          <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 16px; display: flex; align-items: center; gap: 8px;">
            <i data-lucide="globe" class="text-rose"></i>
            <span>${window.t('language')}</span>
          </h3>

          <div style="display: flex; gap: 12px; margin-bottom: 12px;">
            <select id="setting-language-input" class="filter-input" style="height: 44px; flex: 1; border: 1px solid var(--border-light);">
              <option value="ar" ${lang === 'ar' ? 'selected' : ''}>${window.t('langAr')}</option>
              <option value="en" ${lang === 'en' ? 'selected' : ''}>${window.t('langEn')}</option>
            </select>
          </div>
        </div>

        <!-- Download Path Panel -->
        <div class="card-panel">
          <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 16px; display: flex; align-items: center; gap: 8px;">
            <i data-lucide="folder" class="text-rose"></i>
            <span>${window.t('downloadPath')}</span>
          </h3>

          <div style="display: flex; gap: 12px; margin-bottom: 12px;">
            <input type="text" id="setting-folder-input" class="filter-input" style="flex: 1; height: 44px; font-family: var(--font-mono);" value="${window.escapeAttr(downloadFolder || '')}" />
            <button id="open-current-dir-btn" class="btn-glass">
              <i data-lucide="folder-open"></i>
              <span>${window.t('openFolder')}</span>
            </button>
          </div>
        </div>

        <!-- Speed Limit Panel -->
        <div class="card-panel">
          <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 8px; display: flex; align-items: center; gap: 8px;">
            <i data-lucide="gauge" class="text-rose"></i>
            <span>${window.t('speedLimit')}</span>
          </h3>

          <div style="display: flex; gap: 12px; align-items: center;">
            <input type="number" id="setting-speed-input" class="filter-input" style="width: 140px; height: 44px;" value="0" min="0" max="1000" step="0.5" />
            <span style="font-size: 12px; color: var(--text-muted);">${window.t('speedUnit')}</span>
          </div>
        </div>

        <!-- App Update Panel -->
        <div class="card-panel">
          <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 8px; display: flex; align-items: center; gap: 8px;">
            <i data-lucide="arrow-up-circle" class="text-rose"></i>
            <span>${window.t('appUpdate')}</span>
          </h3>
          <p style="font-size: 12px; color: var(--text-muted); margin-bottom: 12px;">${window.t('appUpdateDesc')}</p>
          <div style="display: flex; gap: 12px; align-items: center; flex-wrap: wrap;">
            <span class="monospace" style="font-size: 12px;" id="app-version-text">...</span>
            <button id="check-app-update-btn" class="btn-glass">
              <i data-lucide="refresh-cw"></i>
              <span>${window.t('checkAppUpdates')}</span>
            </button>
            <button id="open-app-download-btn" class="btn-glass" style="display: none;">
              <i data-lucide="external-link"></i>
              <span>${window.t('openDownloadPage')}</span>
            </button>
          </div>
          <div id="app-update-status" style="font-size: 12px; color: var(--text-muted); margin-top: 8px;"></div>
        </div>

        <!-- Engine Panel -->
        <div class="card-panel">
          <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 8px; display: flex; align-items: center; gap: 8px;">
            <i data-lucide="cpu" class="text-rose"></i>
            <span>${window.t('updateEngine')}</span>
          </h3>
          <p style="font-size: 12px; color: var(--text-muted); margin-bottom: 12px;">${window.t('updateEngineDesc')}</p>
          <div style="display: flex; gap: 12px; align-items: center; flex-wrap: wrap;">
            <span class="monospace" style="font-size: 12px;" id="engine-version-text">...</span>
            <button id="update-engine-btn" class="btn-glass">
              <i data-lucide="refresh-cw"></i>
              <span>${window.t('checkUpdates')}</span>
            </button>
          </div>
          <div id="engine-update-status" style="font-size: 12px; color: var(--text-muted); margin-top: 8px;"></div>
        </div>
      </div>
    `;
  }

  attachEvents() {
    // Load current server values into the form
    try {
      fetch('/api/settings').then(r => r.json()).then(data => {
        const folderInput = document.getElementById('setting-folder-input');
        if (folderInput && data.downloadFolder) folderInput.value = data.downloadFolder;
        const speedInput = document.getElementById('setting-speed-input');
        if (speedInput && data.maxSpeedMBs !== undefined) speedInput.value = data.maxSpeedMBs;
      }).catch(() => {});
    } catch (e) {}
    const saveBtn = document.getElementById('save-settings-btn');
    if (saveBtn) {
      saveBtn.addEventListener('click', async () => {
        const input = document.getElementById('setting-folder-input');
        const langInput = document.getElementById('setting-language-input');
        const speedInput = document.getElementById('setting-speed-input');
        const folder = input ? input.value : '';
        const language = langInput ? langInput.value : 'ar';
        const maxSpeedMBs = speedInput ? parseFloat(speedInput.value || '0') : 0;

        try {
          const res = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ downloadFolder: folder, maxSpeedMBs })
          });
          const data = await res.json();
          if (data.error) { alert(data.error); return; }
          window.appStore.setState({
            downloadFolder: data.downloadFolder || folder,
            settings: { ...window.appStore.getState().settings, language }
          });
          alert(window.t('settingsSaved'));
        } catch (e) {
          console.error(e);
        }
      });
    }

    const openDirBtn = document.getElementById('open-current-dir-btn');
    if (openDirBtn) {
      openDirBtn.addEventListener('click', () => {
        window.appStore.openFolder();
      });
    }

    const verEl = document.getElementById('engine-version-text');
    const statusEl = document.getElementById('engine-update-status');
    const updBtn = document.getElementById('update-engine-btn');
    async function refreshEngine() {
      try {
        const res = await fetch('/api/engine/version');
        const data = await res.json();
        if (verEl) verEl.textContent = `${window.t('engineVersion')} ${data.ytdlp_version || '?'}`;
        if (statusEl && data.update && data.update.last) {
          const last = data.update.last;
          if (last.status === 'ok') {
            statusEl.textContent = `${window.t('updateSuccess')} (${window.escapeHtml(last.old || '')} → ${window.escapeHtml(last.new || '')}). ${window.t('restartRequired')}`;
          } else if (last.error) {
            statusEl.textContent = `${window.t('updateError')}: ${last.error}`;
          }
        }
        return data;
      } catch (e) { return null; }
    }
    refreshEngine();
    const appVerEl = document.getElementById('app-version-text');
    const appStatusEl = document.getElementById('app-update-status');
    const checkAppBtn = document.getElementById('check-app-update-btn');
    const openDlBtn = document.getElementById('open-app-download-btn');
    let appDlUrl = '';
    if (openDlBtn) {
      openDlBtn.addEventListener('click', () => {
        if (appDlUrl) window.open(appDlUrl, '_blank');
      });
    }
    async function refreshAppVersion() {
      try {
        const res = await fetch('/api/app/version');
        const data = await res.json();
        if (appVerEl) appVerEl.textContent = `${window.t('currentVersion')} ${data.version || '?'}`;
        return data;
      } catch (e) { return null; }
    }
    refreshAppVersion();
    if (checkAppBtn) {
      checkAppBtn.addEventListener('click', async () => {
        checkAppBtn.disabled = true;
        if (appStatusEl) appStatusEl.textContent = window.t('checkingUpdates');
        if (openDlBtn) openDlBtn.style.display = 'none';
        try {
          const data = await refreshAppVersion();
          if (!data) { if (appStatusEl) appStatusEl.textContent = window.t('updateError'); return; }
          if (!data.update_configured) { if (appStatusEl) appStatusEl.textContent = window.t('updateNotConfigured'); return; }
          if (data.check_error) { if (appStatusEl) appStatusEl.textContent = `${window.t('updateError')}: ${data.check_error}`; return; }
          if (data.update_available && data.download_url) {
            if (appStatusEl) appStatusEl.textContent = `${window.t('appUpdateAvailable')} ${data.latest}`;
            appDlUrl = data.download_url;
            if (openDlBtn) openDlBtn.style.display = '';
          } else {
            if (appStatusEl) appStatusEl.textContent = window.t('appUpToDate');
          }
        } catch (e) {
          if (appStatusEl) appStatusEl.textContent = window.t('updateError');
        } finally {
          checkAppBtn.disabled = false;
        }
      });
    }
    if (updBtn) {
      updBtn.addEventListener('click', async () => {
        updBtn.disabled = true;
        if (statusEl) statusEl.textContent = window.t('updating');
        try {
          await fetch('/api/engine/update', { method: 'POST' });
          for (let i = 0; i < 60; i++) {
            await new Promise(r => setTimeout(r, 2000));
            const data = await refreshEngine();
            if (!data) break;
            if (!data.update || !data.update.running) break;
            if (statusEl) statusEl.textContent = `${window.t('updating')} (${i * 2}s)`;
          }
          await refreshEngine();
        } catch (e) {
          if (statusEl) statusEl.textContent = window.t('updateError');
        } finally {
          updBtn.disabled = false;
        }
      });
    }
  }
}

window.SettingsComponent = SettingsComponent;
