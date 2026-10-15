/* BestDownloader - Simple Queue Manager Component */

class QueueManagerComponent {
  render(state) {
    const queue = state.queue || [];

    return `
      <div class="view-container" style="max-width: 860px; margin: 0 auto;">
        <div class="view-header" style="margin-bottom: 18px;">
          <div class="view-header-title">
            <h1 style="font-size: 20px;">${window.t('queueTitle')}</h1>
            <p>${window.t('queueSubtitle')}</p>
          </div>
          <div style="display: flex; gap: 8px;">
            <button id="clear-queue-btn" class="btn-ghost" style="font-size: 12px; padding: 6px 12px; color: var(--status-error);">
              <i data-lucide="trash-2"></i>
              <span>${window.t('clearQueue')}</span>
            </button>
            <button id="open-dest-folder-btn" class="btn-glass" style="font-size: 12px; padding: 6px 12px;">
              <i data-lucide="folder-open"></i>
              <span>${window.t('openFolder')}</span>
            </button>
          </div>
        </div>

        <div id="queue-cards-container">
        ${queue.length === 0 ? `
          <div class="card-panel" style="text-align: center; padding: 48px 20px; color: var(--text-muted);">
            <i data-lucide="inbox" style="width: 44px; height: 44px; margin-bottom: 10px; color: var(--border-focus);"></i>
            <p>${window.t('noActiveDownloads')}</p>
          </div>
        ` : queue.map(t => this.renderCard(t)).join('')}
        </div>
      </div>
    `;
  }

  updateDOM(state) {
    const container = document.getElementById('queue-cards-container');
    if (container) {
      const queue = state.queue || [];
      container.innerHTML = queue.length === 0 ? `
          <div class="card-panel" style="text-align: center; padding: 48px 20px; color: var(--text-muted);">
            <i data-lucide="inbox" style="width: 44px; height: 44px; margin-bottom: 10px; color: var(--border-focus);"></i>
            <p>${window.t('noActiveDownloads')}</p>
          </div>
        ` : queue.map(t => this.renderCard(t)).join('');
      
      if (window.lucide) window.lucide.createIcons();
      this.attachEvents();
    }
  }

  formatETA(seconds) {
    if (!seconds || seconds <= 0 || !isFinite(seconds)) return '--:--';
    const totalSecs = Math.round(seconds);
    const h = Math.floor(totalSecs / 3600);
    const m = Math.floor((totalSecs % 3600) / 60);
    const s = totalSecs % 60;
    const pad = (n) => n.toString().padStart(2, '0');
    if (h > 0) {
      return `${h}:${pad(m)}:${pad(s)}`;
    }
    return `${pad(m)}:${pad(s)}`;
  }

  renderCard(task) {
    const isCompleted = task.status === 'completed';
    const isCancelled = task.status === 'cancelled';
    const isCancelling = task.status === 'cancelling';
    const isError = task.status === 'error';
    const isFailed = task.status === 'failed';
    const isRetryable = isError || isCancelled || isFailed;
    const isActive = task.status === 'downloading';
    const isQueued = task.status === 'queued';
    const isCompressing = task.status === 'compressing';
    const isZipping = task.status === 'zipping';

    let statusColor = 'var(--accent-primary)';
    let barColor = 'var(--accent-primary)';
    if (isCompleted) { statusColor = 'var(--status-success)'; barColor = 'var(--status-success)'; }
    if (isCancelled || isCancelling || isQueued) { statusColor = 'var(--text-muted)'; barColor = 'var(--text-muted)'; }
    if (isError) { statusColor = 'var(--status-error)'; barColor = 'var(--status-error)'; }
    if (isCompressing) { statusColor = 'var(--accent-secondary)'; barColor = 'var(--accent-secondary)'; }
    if (isZipping) { statusColor = 'var(--accent-primary)'; barColor = 'var(--accent-primary)'; }

    let statusLabel = `${task.speedMBs || 0} MB/s`;
    if (isCompleted) statusLabel = window.t('completedSuccessfully');
    if (isQueued) statusLabel = window.t('queuedStatus');
    if (isCompressing) statusLabel = window.t('statusCompressing');
    if (isZipping) statusLabel = window.t('statusZipping');
    if (isCancelling) statusLabel = window.t('cancelling');
    if (isCancelled) statusLabel = window.t('cancelled');
    if (isError) statusLabel = window.t('downloadError');
    if (isFailed) { statusLabel = window.t('failedStatus'); statusColor = 'var(--status-error)'; barColor = 'var(--status-error)'; }

    const badges = [];
    if (task.compressed_hevc) {
      badges.push(`<span style="background: rgba(16,185,129,0.15); color: var(--status-success); font-size: 10px; padding: 2px 6px; border-radius: 4px; font-weight: 700;">H.265</span>`);
      if (task.saved_mb && task.saved_mb > 0) {
        badges.push(`<span style="color: var(--status-success); font-size: 10px; font-weight: 600;">(${window.t('savedSize', { saved: task.saved_mb })})</span>`);
      }
    }
    if (task.zipped) {
      badges.push(`<span style="background: rgba(6,182,212,0.15); color: var(--accent-primary); font-size: 10px; padding: 2px 6px; border-radius: 4px; font-weight: 700;">ZIP</span>`);
    }
    const skipNotes = [];
    if (task.hevc_skipped) skipNotes.push(window.escapeHtml(task.hevc_skipped));
    if (task.zip_skipped) skipNotes.push(window.escapeHtml(task.zip_skipped));
    if (task.deleted_original) skipNotes.push(window.t('deletedOriginalNote'));

    return `
      <div class="card-panel" style="margin-bottom: 12px; padding: 16px;">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
          <div style="font-weight: 700; font-size: 14px; max-width: 65%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: flex; align-items: center; gap: 8px;" title="${window.escapeAttr(task.title || '')}">
            <span>${window.escapeHtml(task.title || '')}</span>
            ${badges.join(' ')}
          </div>
          <div style="display: flex; align-items: center; gap: 8px;">
            <span class="monospace" style="font-size: 12px; font-weight: 700; color: ${statusColor};">
              ${window.escapeHtml(statusLabel)}
            </span>
            ${isActive || isQueued || isCompressing || isZipping ? `
              <button class="btn-ghost cancel-task-btn" data-task-id="${window.escapeAttr(task.id || '')}"
                style="padding: 2px 8px; font-size: 11px; color: var(--status-error); border: 1px solid rgba(239,68,68,0.3);">
                <i data-lucide="x" style="width: 12px; height: 12px;"></i>
                ${window.t('cancelDownload')}
              </button>
            ` : ''}
            ${isRetryable ? `
              <button class="btn-ghost retry-task-btn" data-task-id="${window.escapeAttr(task.id || '')}"
                style="padding: 2px 8px; font-size: 11px; color: var(--accent-primary); border: 1px solid rgba(6,182,212,0.3);">
                <i data-lucide="rotate-ccw" style="width: 12px; height: 12px;"></i>
                ${window.t('retryDownload')}
              </button>
            ` : ''}
          </div>
        </div>

        <div style="height: 6px; width: 100%; background: var(--bg-input); border-radius: var(--radius-full); overflow: hidden; margin-bottom: 8px;">
          <div style="height: 100%; width: ${Number(task.progress) || 0}%; background: ${barColor}; border-radius: var(--radius-full); transition: width 0.2s linear;"></div>
        </div>

        <div style="display: flex; justify-content: space-between; font-size: 11px; color: var(--text-muted);" class="monospace">
          <span>${window.escapeHtml(task.progress || 0)}% • ${window.escapeHtml(task.downloadedMB || 0)} / ${window.escapeHtml(task.totalSizeMB || '--')} MB</span>
          ${isCompleted ? `
            <button class="btn-ghost open-task-file-btn" data-path="${window.escapeAttr(task.filename || '')}" style="padding: 2px 8px; font-size: 11px; color: var(--status-success);">
              <i data-lucide="play" style="width: 12px; height: 12px;"></i> ${window.t('playFile')}
            </button>
          ` : isActive ? `<span>${window.t('remainingTime')} ${this.formatETA(task.etaSeconds)}</span>` : (isCompressing || isZipping) ? `<span>${window.escapeHtml(statusLabel)}</span>` : ''}
        </div>
        ${isError && task.error_msg ? `
          <div style="margin-top: 10px; padding: 8px 12px; background: rgba(239, 68, 68, 0.1); border-left: 3px solid var(--status-error); border-radius: 4px; font-size: 12px; color: var(--status-error); word-break: break-word;">
            <i data-lucide="alert-circle" style="width: 14px; height: 14px; vertical-align: middle; margin-right: 4px;"></i>
            ${window.escapeHtml(task.error_msg)}
          </div>
        ` : ''}
        ${skipNotes.length ? `
          <div style="margin-top: 8px; font-size: 11px; color: var(--text-muted);">
            ${skipNotes.join(' • ')}
          </div>
        ` : ''}
      </div>
    `;
  }

  attachEvents() {
    const openFolderBtn = document.getElementById('open-dest-folder-btn');
    if (openFolderBtn && !openFolderBtn.hasAttribute('data-events-attached')) {
      openFolderBtn.addEventListener('click', () => window.appStore.openFolder());
      openFolderBtn.setAttribute('data-events-attached', 'true');
    }

    const clearQueueBtn = document.getElementById('clear-queue-btn');
    if (clearQueueBtn && !clearQueueBtn.hasAttribute('data-events-attached')) {
      clearQueueBtn.addEventListener('click', () => {
        if (confirm(window.t('clearQueueConfirm'))) {
          window.appStore.clearQueue();
        }
      });
      clearQueueBtn.setAttribute('data-events-attached', 'true');
    }

    const openFileBtns = document.querySelectorAll('.open-task-file-btn');
    openFileBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        const path = btn.getAttribute('data-path');
        if (path) window.appStore.openFile(path);
      });
    });

    const cancelBtns = document.querySelectorAll('.cancel-task-btn');
    cancelBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        const taskId = btn.getAttribute('data-task-id');
        if (taskId) window.appStore.cancelDownload(taskId);
      });
    });

    const retryBtns = document.querySelectorAll('.retry-task-btn');
    retryBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        const taskId = btn.getAttribute('data-task-id');
        if (taskId) window.appStore.retryDownload(taskId);
      });
    });
  }
}

window.QueueManagerComponent = QueueManagerComponent;
