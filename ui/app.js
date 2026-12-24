/* BestDownloader v3 — single-screen controller (Dark Pro) */
(function () {
  var analyzed = null;
  var selected = null; // {quality, ext, height}
  var libFilter = 'all';

  function $(id) { return document.getElementById(id); }
  function esc(v) {
    if (window.escapeHtml) return window.escapeHtml(v);
    // Local fallback identical to utils.js (never raw String into innerHTML)
    return String(v == null ? '' : v)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function escAttr(v) { return window.escapeAttr ? window.escapeAttr(v) : esc(v); }
  function icons() { if (window.lucide) window.lucide.createIcons(); }
  function setLang(lang) {
    try { localStorage.setItem('bestdownloader_lang', lang); } catch (e) {}
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
  }

  function applyI18n() {
    if (!window.t) return;
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      el.textContent = window.t(el.getAttribute('data-i18n'));
    });
  }

  function showError(msg) {
    var box = $('error-box');
    box.hidden = !msg;
    box.textContent = msg || '';
  }
  function setLoading(on) {
    $('loading-box').hidden = !on;
    $('analyze-btn').disabled = on;
  }
  function newTaskId() {
    try { if (window.crypto && window.crypto.randomUUID) return 'q-' + window.crypto.randomUUID(); } catch (e) {}
    return 'q-' + Date.now() + '-' + Math.random().toString(36).slice(2, 10);
  }

  function renderFormats(item) {
    var vf = $('video-formats'), af = $('audio-formats');
    vf.innerHTML = ''; af.innerHTML = '';
    selected = null;
    function chip(c, box) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'format-chip' + (c.recommended && !selected ? ' selected' : '');
      b.innerHTML = '<span>' + esc(c.title) + '</span><span class="size">' + esc(c.size || '') + '</span>';
      b.addEventListener('click', function () {
        box.querySelectorAll('.format-chip').forEach(function (x) { x.classList.remove('selected'); });
        document.querySelectorAll('.format-chip').forEach(function (x) { x.classList.remove('selected'); });
        b.classList.add('selected');
        selected = { quality: c.title, ext: c.ext || 'mp4', height: c.height || null };
      });
      if (c.recommended && !selected) selected = { quality: c.title, ext: c.ext || 'mp4', height: c.height || null };
      box.appendChild(b);
    }
    (item.video_cards || []).forEach(function (c) { chip(c, vf); });
    (item.audio_cards || []).forEach(function (c) { chip(c, af); });
    if (!selected && (item.video_cards || []).length) {
      var c0 = item.video_cards[0];
      selected = { quality: c0.title, ext: c0.ext || 'mp4', height: c0.height || null };
    }
  }

  async function analyze(url) {
    url = (url || '').trim();
    if (!url) return;
    showError(''); setLoading(true);
    try {
      var res = await fetch('/api/analyze', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: url })
      });
      var data = await res.json();
      if (data.error) { showError(data.error); return; }
      analyzed = data;
      $('result-thumb').src = window.sanitizeUrl(data.thumbnail, window.PLACEHOLDER_THUMB || '');
      $('result-thumb').onerror = function () { this.onerror = null; this.src = window.PLACEHOLDER_THUMB || ''; };
      $('result-title').textContent = data.title || '';
      var isPl = data.type === 'playlist';
      $('result-sub').textContent = (data.channel || '') + (data.duration ? ' • ' + data.duration : '');
      var note = $('playlist-note');
      if (isPl) {
        note.hidden = false;
        note.textContent = 'قائمة تشغيل: ' + ((data.items || []).length) + ' فيديو — سيتم تنزيلها بالجودة المحددة.';
      } else { note.hidden = true; }
      $('result-card').hidden = false;
      var fw = $('formats-wrap');
      if (!isPl) { renderFormats(data); fw.hidden = false; $('playlist-list').hidden = true; }
      else {
        renderFormats(playlistAsSingle(data)); fw.hidden = false;
        renderPlaylistItems(data.items || [], '');
        $('playlist-list').hidden = false;
      }
    } catch (e) {
      showError(window.t ? window.t('analyzeError') : 'تعذر الاتصال بمحرك التنزيل الخلفي.');
    } finally { setLoading(false); icons(); }
  }

  function renderPlaylistItems(items, query) {
    var box = $('playlist-items');
    var q = (query || '').trim().toLowerCase();
    box.innerHTML = items.filter(function (it) {
      return !q || String(it.title || '').toLowerCase().indexOf(q) >= 0;
    }).map(function (it) {
      return '<label style="display:flex;gap:8px;align-items:center;font-size:13px">' +
        '<input type="checkbox" class="pl-check" data-index="' + escAttr(it.index) + '" checked> ' +
        '<span>' + esc(it.index) + '. ' + esc(it.title) + '</span>' +
        '<span class="muted mono">' + esc(it.duration || '') + '</span></label>';
    }).join('') || '<p class="muted">لا توجد نتائج مطابقة</p>';
  }

  function playlistAsSingle(pl) {
    return {
      video_cards: [
        { id: 'v-1080', title: '1080p Full HD', ext: 'mp4', height: 1080, size: 'حسب الفيديو', recommended: true },
        { id: 'v-720', title: '720p HD', ext: 'mp4', height: 720, size: 'حسب الفيديو' },
        { id: 'v-480', title: '480p SD', ext: 'mp4', height: 480, size: 'حسب الفيديو' }
      ],
      audio_cards: [
        { id: 'a-mp3', title: 'MP3 High Quality', ext: 'mp3', height: null, size: 'حسب المدة' }
      ]
    };
  }

  async function startDownload() {
    if (!analyzed || !selected) return;
    var isPl = analyzed.type === 'playlist';
    var base = {
      title: analyzed.title, url: analyzed.url, quality: selected.quality,
      ext: selected.ext, height: selected.height, thumbnail: analyzed.thumbnail || '',
      subtitles: $('tg-subtitles').checked, subtitle_lang: $('sub-lang').value,
      compress_hevc: $('tg-hevc').checked, compress_zip: $('tg-zip').checked,
      delete_after_zip: $('tg-delete').checked
    };
    var btn = $('download-btn');
    if (btn.disabled) return;
    btn.disabled = true;
    try {
      if (isPl) {
        var allItems = analyzed.items || [];
        var checked = {};
        document.querySelectorAll('.pl-check').forEach(function (cb) {
          if (cb.checked) checked[cb.getAttribute('data-index')] = true;
        });
        var items = allItems.filter(function (it) { return checked[String(it.index)]; });
        if (!items.length) { showError('اختر عنصراً واحداً على الأقل من القائمة'); return; }
        for (var i = 0; i < items.length; i++) {
          var it = items[i];
          await fetch('/api/download', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(Object.assign({}, base, {
              id: newTaskId(), title: it.index + ' - ' + it.title, url: it.url,
              thumbnail: it.thumbnail || '',
              playlist_title: analyzed.title, playlist_url: analyzed.url,
              playlist_index: it.index, playlist_total: items.length
            }))
          });
        }
      } else {
        await fetch('/api/download', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(Object.assign({}, base, { id: newTaskId() }))
        });
      }
      await refreshQueue();
      switchView('queue');
    } catch (e) { showError(String(e && e.message || e)); }
    finally { btn.disabled = false; }
  }

  function fmtETA(s) {
    if (!s || s <= 0 || !isFinite(s)) return '--:--';
    var t = Math.round(s), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), sec = t % 60;
    var pad = function (n) { return String(n).padStart(2, '0'); };
    return h > 0 ? h + ':' + pad(m) + ':' + pad(sec) : pad(m) + ':' + pad(sec);
  }

  function queueItemHtml(t) {
    var label = t.status === 'completed' ? 'اكتمل بنجاح'
      : t.status === 'queued' ? 'في الانتظار…'
      : t.status === 'compressing' ? 'جاري الضغط H.265…'
      : t.status === 'zipping' ? 'جاري الأرشفة…'
      : t.status === 'error' || t.status === 'failed' ? 'فشل'
      : t.status === 'cancelled' ? 'تم الإلغاء' : ((t.speedMBs || 0) + ' MB/s');
    var barCls = t.status === 'completed' ? ' done' : (t.status === 'error' || t.status === 'failed') ? ' err' : '';
    var btns = '';
    if (['downloading', 'queued', 'compressing', 'zipping'].indexOf(t.status) >= 0)
      btns += '<button class="btn-ghost q-cancel" data-id="' + escAttr(t.id) + '">إلغاء</button>';
    if (['error', 'failed', 'cancelled'].indexOf(t.status) >= 0)
      btns += '<button class="btn-ghost q-retry" data-id="' + escAttr(t.id) + '">إعادة المحاولة</button>';
    return '<div class="q-item"><div class="q-head"><span class="q-title" title="' + escAttr(t.title) + '">' + esc(t.title) +
      '</span><span class="mono">' + esc(label) + '</span></div>' +
      '<div class="q-bar"><div class="q-fill' + barCls + '" style="width:' + (Number(t.progress) || 0) + '%"></div></div>' +
      '<div class="q-sub"><span>' + esc(t.progress || 0) + '% • ' + esc(t.downloadedMB || 0) + ' / ' + esc(t.totalSizeMB || '—') + ' MB</span>' +
      '<span>' + (t.status === 'downloading' ? 'متبقي ' + fmtETA(t.etaSeconds) : esc(t.error_msg || t.hevc_skipped || t.zip_skipped || '')) + '</span></div>' +
      (btns ? '<div class="row-gap">' + btns + '</div>' : '') + '</div>';
  }

  function renderQueue(q) {
      var html = q.length ? q.map(queueItemHtml).join('') : '<p class="muted">لا توجد تحميلات نشطة حالياً</p>';
      $('queue-list').innerHTML = html;
      $('queue-list-full').innerHTML = html;
      var active = q.filter(function (t) { return ['downloading', 'queued', 'compressing', 'zipping'].indexOf(t.status) >= 0; }).length;
      var badge = $('queue-badge');
      badge.style.display = active ? '' : 'none';
      badge.textContent = active;
      document.querySelectorAll('.q-cancel').forEach(function (b) {
        b.addEventListener('click', async function () {
          await fetch('/api/queue/cancel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ task_id: b.getAttribute('data-id') }) });
          refreshQueue();
        });
      });
      document.querySelectorAll('.q-retry').forEach(function (b) {
        b.addEventListener('click', async function () {
          await fetch('/api/queue/retry', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ task_id: b.getAttribute('data-id') }) });
          refreshQueue();
        });
      });
  }

  var evtSource = null;
  function connectSSE() {
    if (evtSource) return;
    var url = '/api/stream';
    try {
      var tok = window.getAppToken ? window.getAppToken() : '';
      if (tok) url += '?token=' + encodeURIComponent(tok);
    } catch (e) {}
    try {
      evtSource = new EventSource(url);
      evtSource.onmessage = function (e) {
        try {
          var d = JSON.parse(e.data);
          if (d && d.queue) renderQueue(d.queue);
          if (d && d.disk && d.disk.total_gb > 0) {
            $('disk-text').textContent = d.disk.free_gb + ' / ' + d.disk.total_gb + ' GB';
            var used = Math.round((d.disk.total_gb - d.disk.free_gb) / d.disk.total_gb * 100);
            $('disk-fill').style.width = Math.min(100, Math.max(0, used)) + '%';
          }
        } catch (err) {}
      };
      evtSource.onerror = function () {
        try { evtSource.close(); } catch (e) {}
        evtSource = null;
        setTimeout(connectSSE, 3000);
      };
    } catch (e) {}
  }

  async function refreshQueue() {
    try {
      var res = await fetch('/api/queue');
      var data = await res.json();
      renderQueue(data.queue || []);
    } catch (e) {}
  }

  async function refreshLibrary() {
    try {
      var res = await fetch('/api/library');
      var data = await res.json();
      var items = data.library || [];
      if (libFilter !== 'all') items = items.filter(function (x) { return x.type === libFilter; });
      $('lib-path').textContent = '';
      $('library-grid').innerHTML = items.length ? items.map(function (x) {
        var thumb = x.thumb ? '<img src="/thumbs/' + escAttr(x.thumb.split(/[\\/]/).pop()) + '" alt="" loading="lazy" onerror="this.remove()">' : '';
        return '<div class="lib-card"><div class="lib-thumb">' + thumb + '<i data-lucide="' + (x.type === 'audio' ? 'music' : x.type === 'archive' ? 'archive' : 'video') + '"></i></div>' +
          '<div class="lib-title">' + esc(x.title) + '</div><div class="muted mono">' + esc(x.size) + ' • ' + esc(x.date) + ' • ' + esc(x.quality) + '</div>' +
          '<div class="row-gap"><button class="btn-ghost lib-open" data-path="' + escAttr(x.path) + '">فتح</button></div></div>';
      }).join('') : '<p class="muted">لا توجد ملفات بعد — حمّل أول فيديو وسيظهر هنا.</p>';
      document.querySelectorAll('.lib-open').forEach(function (b) {
        b.addEventListener('click', async function () {
          try {
            await fetch('/api/open-file', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: b.getAttribute('data-path') }) });
          } catch (e) {}
        });
      });
      icons();
    } catch (e) {}
  }

  async function refreshSystem() {
    try {
      var res = await fetch('/api/system');
      var d = await res.json();
      if (d.disk && d.disk.total_gb > 0) {
        $('disk-text').textContent = d.disk.free_gb + ' / ' + d.disk.total_gb + ' GB';
        var used = Math.round((d.disk.total_gb - d.disk.free_gb) / d.disk.total_gb * 100);
        $('disk-fill').style.width = Math.min(100, Math.max(0, used)) + '%';
      }
      $('lib-path').textContent = d.download_dir || '';
    } catch (e) {}
  }

  function switchView(name) {
    document.querySelectorAll('#main-nav .nav-btn').forEach(function (b) {
      b.classList.toggle('active', b.getAttribute('data-view') === name);
    });
    document.querySelectorAll('.view').forEach(function (v) { v.classList.remove('active'); });
    var el = $('view-' + name);
    if (el) el.classList.add('active');
    if (name === 'queue') refreshQueue();
    if (name === 'library') refreshLibrary();
    icons();
  }

  document.addEventListener('DOMContentLoaded', function () {
    var lang = 'ar';
    try { lang = localStorage.getItem('bestdownloader_lang') || 'ar'; } catch (e) {}
    setLang(lang);
    var sel = $('set-lang'); if (sel) sel.value = lang;

    var input = $('url-input');
    input.focus();
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter') analyze(input.value); });
    input.addEventListener('paste', function () {
      setTimeout(function () {
        var v = input.value.trim();
        if (/^https?:\/\//i.test(v)) analyze(v);
      }, 60);
    });
    $('analyze-btn').addEventListener('click', function () { analyze(input.value); });
    $('paste-btn').addEventListener('click', async function () {
      try {
        var t = await navigator.clipboard.readText();
        if (t) { input.value = t.trim(); analyze(t.trim()); }
      } catch (e) { input.focus(); }
    });
    $('download-btn').addEventListener('click', startDownload);
    var plSearch = $('playlist-search');
    if (plSearch) plSearch.addEventListener('input', function () {
      if (analyzed && analyzed.type === 'playlist') renderPlaylistItems(analyzed.items || [], plSearch.value);
    });

    document.querySelectorAll('#main-nav .nav-btn').forEach(function (b) {
      b.addEventListener('click', function () { switchView(b.getAttribute('data-view')); });
    });
    $('lib-filters').addEventListener('click', function (e) {
      var b = e.target.closest('[data-filter]');
      if (!b) return;
      libFilter = b.getAttribute('data-filter');
      document.querySelectorAll('#lib-filters .chip-btn').forEach(function (x) { x.classList.remove('active'); });
      b.classList.add('active');
      refreshLibrary();
    });
    $('lib-refresh').addEventListener('click', refreshLibrary);
    $('clear-queue-btn').addEventListener('click', async function () {
      await fetch('/api/queue/clear', { method: 'POST' }); refreshQueue();
    });
    $('open-folder-btn').addEventListener('click', async function () {
      try { await fetch('/api/open-folder', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); } catch (e) {}
    });

    // Settings: load values + engine/app update wiring
    async function refreshVersions() {
      try {
        var sr = await fetch('/api/settings'); var sd = await sr.json();
        $('set-folder').value = sd.downloadFolder || '';
        $('set-speed').value = sd.maxSpeedMBs || 0;
        $('data-path-info').textContent = (sd.portable ? 'وضع محمول — البيانات: ' : 'بيانات التطبيق: ') + (sd.dataDir || '');
      } catch (e) {}
      try {
        var er = await fetch('/api/engine/version'); var ed = await er.json();
        $('engine-version').textContent = 'yt-dlp ' + (ed.ytdlp_version || '?') + ' • ffmpeg ' + (ed.ffmpeg_available ? 'متوفر' : 'غير متوفر') + (ed.hevc_supported ? ' • H.265 مدعوم' : ed.hevc_checking ? ' • جاري فحص H.265…' : ' • H.265 غير مدعوم');
      } catch (e) {}
      try {
        var ar = await fetch('/api/app/version'); var ad = await ar.json();
        $('app-version').textContent = 'BestDownloader ' + (ad.version || '?');
      } catch (e) {}
    }
    refreshVersions();
    $('engine-update-btn').addEventListener('click', async function () {
      var st = $('update-status'); st.textContent = 'جاري تحديث المحرك…';
      try {
        await fetch('/api/engine/update', { method: 'POST' });
        for (var i = 0; i < 45; i++) {
          await new Promise(function (r) { setTimeout(r, 2000); });
          var er2 = await fetch('/api/engine/version'); var ed2 = await er2.json();
          if (!ed2.update || !ed2.update.running) {
            var last = ed2.update && ed2.update.last;
            st.textContent = last && last.status === 'ok' ? (last.log || 'تم التحديث بنجاح.') : ((last && last.error) || 'تعذر التحديث.');
            break;
          }
        }
        refreshVersions();
      } catch (e) { st.textContent = 'تعذر التحديث.'; }
    });
    $('app-update-btn').addEventListener('click', async function () {
      var st = $('update-status'); st.textContent = 'جاري التحقق من تحديثات التطبيق…';
      try {
        var r = await fetch('/api/app/version'); var d = await r.json();
        if (!d.update_configured) st.textContent = 'خادم التحديثات غير مهيأ بعد.';
        else if (d.check_error) st.textContent = 'تعذر التحقق: ' + d.check_error;
        else if (d.update_available) {
          st.textContent = 'توجد نسخة جديدة ' + d.latest;
          if (d.download_url && /^https:\/\//i.test(d.download_url)) {
            var a = document.createElement('a');
            a.href = d.download_url; a.target = '_blank'; a.textContent = ' — فتح صفحة التحميل';
            st.appendChild(a);
          }
        } else st.textContent = 'نسختك هي الأحدث.';
      } catch (e) { st.textContent = 'تعذر التحقق.'; }
    });
    $('set-save').addEventListener('click', async function () {
      try {
        var r = await fetch('/api/settings', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ downloadFolder: $('set-folder').value, maxSpeedMBs: parseFloat($('set-speed').value || '0') })
        });
        var d = await r.json();
        if (d.error) alert(d.error);
        else { setLang($('set-lang').value); applyI18n(); refreshSystem(); }
      } catch (e) {}
    });

    refreshQueue(); refreshLibrary(); refreshSystem(); applyI18n(); connectSSE(); icons();
    setInterval(refreshSystem, 10000);
  });
})();
