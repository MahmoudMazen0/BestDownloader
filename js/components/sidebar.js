/* BestDownloader - Sidebar Navigation & Real System Status Component */

class SidebarComponent {
  constructor() {
    this.badgeEl = document.getElementById('sidebar-queue-badge');
    this.diskTextEl = document.getElementById('disk-space-text');
    this.diskFillEl = document.getElementById('disk-fill-bar');

    this.init();
  }

  init() {
    // Navigation items click handling
    const navItems = document.querySelectorAll('.sidebar-nav .nav-item');
    navItems.forEach(btn => {
      btn.addEventListener('click', () => {
        const tab = btn.getAttribute('data-tab');
        window.appStore.setState({ activeTab: tab });
        if (tab === 'library') window.appStore.fetchLibrary();
        if (tab === 'queue') window.appStore.fetchQueue();
      });
    });

    // Subscribe to state changes
    window.appStore.subscribe(state => this.render(state));

    // Initial fetch
    window.appStore.fetchQueue();
    
    // Connect to SSE stream
    window.appStore.connectSSE();
  }

  render(state) {
    // Update Nav Active State
    const navItems = document.querySelectorAll('.sidebar-nav .nav-item');
    navItems.forEach(btn => {
      if (btn.getAttribute('data-tab') === state.activeTab) {
        btn.classList.add('active');
      } else {
        btn.classList.remove('active');
      }
    });

    // Update Active Queue Badge (downloading + queued + post-processing)
    const activeDownloadingCount = (state.queue || []).filter(q => ['downloading', 'queued', 'compressing', 'zipping'].includes(q.status)).length;
    if (this.badgeEl) {
      this.badgeEl.textContent = activeDownloadingCount;
      this.badgeEl.style.display = activeDownloadingCount > 0 ? 'inline-block' : 'none';
    }

    // Update Real Disk Info
    if (this.diskTextEl && this.diskFillEl) {
      if (state.diskTotalGB > 0) {
        this.diskTextEl.textContent = `${state.diskFreeGB} / ${state.diskTotalGB} GB`;
        const usedPercentage = Math.min(100, Math.max(0, Math.round(((state.diskTotalGB - state.diskFreeGB) / state.diskTotalGB) * 100)));
        this.diskFillEl.style.width = `${usedPercentage}%`;
      } else {
        this.diskTextEl.textContent = window.t ? window.t('calculating') : "جاري الحساب...";
        this.diskFillEl.style.width = "0%";
      }
    }
  }
}

window.SidebarComponent = SidebarComponent;
