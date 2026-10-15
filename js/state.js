/* BestDownloader - Central Application State & Real Backend API Client */

class AppStore {
  constructor() {
    this.listeners = [];

    // User preferences (persisted per browser profile)
    let lang = localStorage.getItem('bestdownloader_lang') || 'ar';

    this.state = {
      activeTab: 'analyze', // analyze | queue | playlist | library | settings
      isAnalyzing: false,
      analyzeError: null,

      // Live System Stats (Updated from real Python backend)
      currentNetSpeed: 0.0,
      diskFreeGB: 0,
      diskTotalGB: 0,
      downloadFolder: 'D:\\Downloads\\BestDownloader',

      // Real Analyzed Item (null by default - NO FAKE DATA)
      analyzedItem: null,

      // Playlist Hub Selection
      selectedPlaylistIndices: [],
      playlistFilterQuery: '',

      // Real Active Queue from backend
      queue: [],

      // Real Completed Library on disk
      library: [],
      libraryFilter: 'all', // all | video | audio | archive

      // Settings
      settings: {
        language: lang,
        downloadFolder: 'D:\\Downloads\\BestDownloader',
      }
    };
    
    // Apply initial language
    this.applyLanguageDOM(this.state.settings.language);
  }

  subscribe(listener) {
    this.listeners.push(listener);
    return () => {
      this.listeners = this.listeners.filter(l => l !== listener);
    };
  }

  notify() {
    this.listeners.forEach(listener => listener(this.state));
  }

  setState(partialState) {
    const oldLang = this.state.settings.language;
    this.state = { ...this.state, ...partialState };
    
    // If settings were updated, save lang and apply DOM updates
    if (partialState.settings && partialState.settings.language !== oldLang) {
      const newLang = partialState.settings.language;
      try {
        localStorage.setItem('bestdownloader_lang', newLang);
      } catch (e) {}
      this.applyLanguageDOM(newLang);
    }
    
    this.notify();
  }

  applyLanguageDOM(lang) {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    document.title = window.t('appTitle');
    
    // Update all elements with data-i18n
    const elements = document.querySelectorAll('[data-i18n]');
    elements.forEach(el => {
      const key = el.getAttribute('data-i18n');
      if (key && window.t) {
        el.innerHTML = window.t(key);
      }
    });
  }

  getState() {
    return this.state;
  }

  // ----------------- Real Backend API Methods -----------------

  connectSSE() {
    if (this.evtSource) return;
    let streamUrl = '/api/stream';
    try {
      const tok = window.getAppToken ? window.getAppToken() : '';
      if (tok) streamUrl += '?token=' + encodeURIComponent(tok);
    } catch (e) {}
    this.evtSource = new EventSource(streamUrl);
    this.evtSource.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data);
        
        let needsUpdate = false;
        let newState = {};

        // Check if queue changed
        if (data.queue && JSON.stringify(data.queue) !== JSON.stringify(this.state.queue)) {
          newState.queue = data.queue;
          needsUpdate = true;
        }

        // Check if disk/speed changed
        const disk = data.disk || {};
        const speed = data.active_speed_mb || 0;
        const newFolder = data.download_dir || this.state.downloadFolder;
        
        if (
          disk.free_gb !== this.state.diskFreeGB ||
          disk.total_gb !== this.state.diskTotalGB ||
          speed !== this.state.currentNetSpeed ||
          newFolder !== this.state.downloadFolder
        ) {
          newState.diskFreeGB = disk.free_gb || 0;
          newState.diskTotalGB = disk.total_gb || 0;
          newState.currentNetSpeed = speed;
          newState.downloadFolder = newFolder;
          needsUpdate = true;
        }

        if (needsUpdate) {
          this.setState(newState);
        }
      } catch (err) {
        console.error("SSE parse error", err);
      }
    };
    
    this.evtSource.onerror = () => {
      this.evtSource.close();
      this.evtSource = null;
      setTimeout(() => this.connectSSE(), 3000); // Reconnect on error
    };
  }

  async fetchQueue() {
    try {
      const res = await fetch('/api/queue');
      if (res.ok) {
        const data = await res.json();
        const queue = data.queue || [];
        // Only update state if queue actually changed to avoid unnecessary re-renders
        const currentJson = JSON.stringify(this.state.queue);
        const newJson = JSON.stringify(queue);
        if (currentJson !== newJson) {
          this.setState({ queue });
        }
      }
    } catch (e) {}
  }

  async clearQueue() {
    try {
      const res = await fetch('/api/queue/clear', { method: 'POST' });
      if (res.ok) {
        await this.fetchQueue();
      }
    } catch (e) {}
  }

  async fetchLibrary() {
    try {
      const res = await fetch('/api/library');
      if (res.ok) {
        const data = await res.json();
        const library = data.library || [];
        this.setState({ library });
      }
    } catch (e) {}
  }

  async analyzeUrl(url) {
    url = url.trim();
    if (!url) return;

    this.setState({ isAnalyzing: true, analyzeError: null });

    try {
      const res = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url })
      });

      const data = await res.json();
      if (data.error) {
        this.setState({ isAnalyzing: false, analyzeError: data.error });
      } else {
        const isPlaylist = data.type === 'playlist';
        const indices = isPlaylist ? (data.items || []).map(it => it.index) : [];
        this.setState({
          isAnalyzing: false,
          analyzeError: null,
          analyzedItem: data,
          selectedPlaylistIndices: indices,
          activeTab: isPlaylist ? 'playlist' : 'analyze'
        });
      }
    } catch (e) {
      this.setState({
        isAnalyzing: false,
        analyzeError: window.t ? window.t('analyzeError') : 'تعذر الاتصال بمحرك التنزيل الخلفي.'
      });
    }
  }

  async startDownload(taskData) {
    try {
      const res = await fetch('/api/download', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(taskData)
      });
      const data = await res.json();
      if (data.status === 'started') {
        await this.fetchQueue();
        this.setState({ activeTab: 'queue' });
      }
      return data;
    } catch (e) {
      alert((window.t ? window.t('analyzeError') : 'خطأ') + ': ' + e.message);
    }
  }

  async openFolder(path) {
    try {
      await fetch('/api/open-folder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path })
      });
    } catch (e) {}
  }

  async openFile(path) {
    try {
      await fetch('/api/open-file', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path })
      });
    } catch (e) {}
  }

  async cancelDownload(taskId) {
    try {
      await fetch('/api/queue/cancel', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ task_id: taskId })
      });
      await this.fetchQueue();
    } catch (e) {}
  }

  async retryDownload(taskId) {
    try {
      const res = await fetch('/api/queue/retry', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ task_id: taskId })
      });
      const data = await res.json();
      if (data && data.error) {
        alert(data.error);
      }
      await this.fetchQueue();
    } catch (e) {}
  }
}

// Global Store Instance
window.appStore = new AppStore();
