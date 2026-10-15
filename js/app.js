/* BestDownloader - Simple Application Router */

document.addEventListener('DOMContentLoaded', () => {
  const sidebar = new window.SidebarComponent();
  const analyzerComp = new window.AnalyzerComponent();
  const mediaMatrixComp = new window.MediaMatrixComponent();
  const playlistHubComp = new window.PlaylistHubComponent();
  const queueManagerComp = new window.QueueManagerComponent();
  const libraryComp = new window.LibraryComponent();
  const settingsComp = new window.SettingsComponent();

  const tabContainer = document.getElementById('tab-content');

  function renderView() {
    const state = window.appStore.getState();
    const activeTab = state.activeTab;

    if (!tabContainer) return;

    if (activeTab === 'analyze') {
      tabContainer.innerHTML = analyzerComp.render(state);
      analyzerComp.attachEvents();

      const matrixWrapper = document.getElementById('media-matrix-wrapper');
      if (matrixWrapper) {
        matrixWrapper.innerHTML = mediaMatrixComp.render(state);
        mediaMatrixComp.attachEvents();
      }
    } else if (activeTab === 'playlist') {
      tabContainer.innerHTML = playlistHubComp.render(state);
      playlistHubComp.attachEvents();
    } else if (activeTab === 'queue') {
      tabContainer.innerHTML = queueManagerComp.render(state);
      queueManagerComp.attachEvents();
    } else if (activeTab === 'library') {
      tabContainer.innerHTML = libraryComp.render(state);
      libraryComp.attachEvents();
    } else if (activeTab === 'settings') {
      tabContainer.innerHTML = settingsComp.render(state);
      settingsComp.attachEvents();
    }

    if (window.lucide) {
      window.lucide.createIcons();
    }
  }

  let lastTab = null;
  let lastAnalyzed = null;
  let lastQueueLength = -1;
  let isAnalyzingState = false;
  let lastLanguage = null;
  let lastLibraryFilter = 'all';
  let lastLibraryLength = -1;

  window.appStore.subscribe(state => {
    const tabChanged = state.activeTab !== lastTab;
    const analyzedChanged = state.analyzedItem !== lastAnalyzed;
    const queueChanged = (state.queue || []).length !== lastQueueLength;
    const analyzingChanged = state.isAnalyzing !== isAnalyzingState;
    const langChanged = (state.settings || {}).language !== lastLanguage;
    const libraryFilterChanged = (state.libraryFilter || 'all') !== lastLibraryFilter;
    const libraryChanged = (state.library || []).length !== lastLibraryLength;

    lastTab = state.activeTab;
    lastAnalyzed = state.analyzedItem;
    lastQueueLength = (state.queue || []).length;
    isAnalyzingState = state.isAnalyzing;
    lastLanguage = (state.settings || {}).language;
    lastLibraryFilter = state.libraryFilter || 'all';
    lastLibraryLength = (state.library || []).length;

    const playlistSelectionChanged = state.selectedPlaylistIndices !== window.lastSelectedPlaylistIndices;
    const filterQueryChanged = state.playlistFilterQuery !== window.lastPlaylistFilterQuery;

    window.lastSelectedPlaylistIndices = state.selectedPlaylistIndices;
    window.lastPlaylistFilterQuery = state.playlistFilterQuery;

    if (tabChanged || analyzedChanged || analyzingChanged || langChanged) {
      if (tabChanged) {
          window.queueManagerCompDOMSetup = false;
      }
      renderView();
    } else if (state.activeTab === 'library' && (libraryFilterChanged || libraryChanged)) {
      renderView();
    } else if (state.activeTab === 'playlist' && (playlistSelectionChanged || filterQueryChanged)) {
      playlistHubComp.updateDOM(state);
      if (filterQueryChanged) {
        const input = document.getElementById('playlist-search-input');
        if (input) {
          input.focus();
          // Move cursor to the end
          const val = input.value;
          input.value = '';
          input.value = val;
        }
      }
    } else if (state.activeTab === 'queue') {
      if (!window.queueManagerCompDOMSetup) {
        renderView();
        window.queueManagerCompDOMSetup = true;
      } else {
        queueManagerComp.updateDOM(state);
      }
    }
  });

  lastTab = window.appStore.getState().activeTab;
  renderView();

  window.appStore.fetchQueue();
  window.appStore.fetchLibrary();
});
