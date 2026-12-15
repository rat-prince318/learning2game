(() => {
  const base = new URL('../', document.currentScript.src).pathname.replace(/\/$/, '');
  const fetchResource = window.fetch.bind(window);
  const calls = new Map();
  let worker, sequence = 0, loading, status;
  const requested = new URLSearchParams(location.search).get('lang');
  if (requested === 'zh' || requested === 'en') {
    try { localStorage.setItem('learning2game.locale', requested); } catch {}
  }
  const samples = __FIELD_BOOKS__;
  for (const [key, books] of Object.entries(samples)) {
    try { localStorage.setItem('l2g.fieldbook.4.' + key, JSON.stringify(books)); } catch {}
  }
  const lang = () => {
    try { return localStorage.getItem('learning2game.locale') === 'en' ? 'en' : 'zh'; }
    catch { return document.documentElement.lang === 'en' ? 'en' : 'zh'; }
  };
  const text = (zh, en) => lang() === 'en' ? en : zh;

  if (location.pathname.startsWith(base + '/studio/') && new URLSearchParams(location.search).has('court')) {
    document.documentElement.classList.add('opening-court');
    document.addEventListener('DOMContentLoaded', () => {
      document.querySelector('#opening-court strong').textContent = text('投篮配对', 'Basketball Matching');
      document.querySelector('#opening-court a').textContent = text('返回首页', 'Back to home');
    });
  }

  function notify(message, failed = false) {
    if (!document.body) return;
    if (!status) {
      status = document.createElement('div');
      status.setAttribute('role', 'status');
      status.style.cssText = 'position:fixed;z-index:2147483647;left:50%;bottom:5vh;transform:translateX(-50%);padding:12px 22px;color:white;background:#18181bdf;border:1px solid #ffffff2b;border-radius:30px;box-shadow:0 6px 26px #0002;backdrop-filter:blur(14px);font:14px/1.5 var(--ui-type);max-width:86vw;pointer-events:none';
      document.body.append(status);
    }
    status.textContent = message;
    if (failed) setTimeout(() => status?.remove(), 7000);
  }

  function launch() {
    if (worker) return;
    const url = base + '/runtime/worker.js?v=2';
    // Retain a warm interpreter across the Course Studio to game navigation.
    let engine;
    if (typeof SharedWorker !== 'undefined') {
      try { engine = new SharedWorker(url, {name: 'edugame-aie1903-v2', extendedLifetime: true}); }
      catch { /* Restricted browser profile. Use a dedicated worker below. */ }
    }
    engine ??= new Worker(url);
    worker = engine.port ?? engine;
    loading = setTimeout(() => notify(text('正在载入游戏引擎，首次打开需要片刻。',
      'Loading the game engine for the first time…')), 900);
    worker.onmessage = ({data}) => {
      if (data.total) {
        const meter = document.querySelector('#opening-court progress');
        if (meter && data.loaded < data.total) meter.value = data.loaded / data.total;
        else meter?.removeAttribute('value');
        if (status) notify(data.loaded < data.total
          ? text('正在载入游戏资源', 'Loading game files') + '  ' + data.loaded + ' / ' + data.total
          : text('正在启动游戏引擎…', 'Starting the game engine…'));
        return;
      }
      clearTimeout(loading);
      status?.remove();
      status = null;
      const active = calls.get(data.id);
      if (!active) return;
      calls.delete(data.id);
      if (data.failed) {
        const message = text('载入失败，请刷新页面重试。', 'Refresh the page to try again.');
        notify(message, true);
        active.reject(Error(message));
      } else active.resolve(data.result);
    };
    engine.onerror = () => {
      clearTimeout(loading);
      const message = text('游戏引擎载入失败，请刷新页面重试。', 'The engine could not load. Refresh to retry.');
      notify(message, true);
      for (const call of calls.values()) call.reject(Error(message));
      calls.clear();
      if (engine.port) engine.port.close();
      else engine.terminate();
      worker = null;
    };
  }

  const apiRoute = /^\/(?:edugame\/(?:read|lessons)|health|court|materials|jobs|sessions|games|matching-plans|game-recommendations|demo|rpg\/(?:noesis\/(?:catalog|capabilities|ingest|campaigns)|chronicle\/study-review|expedition-catalog|expedition-outline|expeditions|plans|games|sessions|battles))(?:\/|$)/;
  window.fetch = async (input, options = {}) => {
    const request = input instanceof Request ? input : null;
    const url = new URL(request?.url ?? input, location.href);
    const path = url.pathname.startsWith(base + '/') ? url.pathname.slice(base.length) : url.pathname;
    if (url.origin !== location.origin || !apiRoute.test(path)) return fetchResource(input, options);
    const method = (options.method ?? request?.method ?? 'GET').toUpperCase();
    const headers = new Headers(options.headers || request?.headers);
    let body = options.body || '', filename = '';
    if (path === '/edugame/read') {
      const form = body instanceof FormData ? body : await request?.clone().formData();
      const file = form?.get('file');
      if (!(file instanceof File) || file.size === 0 || file.size > 24 * 1024 ** 2) {
        return Response.json({message: text('请上传 24 MiB 以内的非空文件。', 'Choose a file up to 24 MiB.')}, {status: 413});
      }
      filename = file.name;
      body = new Uint8Array(await file.arrayBuffer());
    } else if (request && !body) body = await request.clone().text();
    if (typeof body !== 'string' && !(body instanceof Uint8Array)) body = '';
    const id = ++sequence;
    const language = headers.get('Accept-Language') || '';
    const result = await new Promise((resolve, reject) => {
      launch();
      calls.set(id, {resolve, reject});
      worker.postMessage({id, method, path: path + url.search, body, filename,
        lang: /^(zh|en)$/.test(language) ? language : lang(),
        materialToken: headers.get('X-Material-Token') || '', noesisToken: headers.get('X-Noesis-Token') || ''},
        body instanceof Uint8Array ? [body.buffer] : []);
    });
    const init = {status: result.status};
    return result.status === 204 ? new Response(null, init) : Response.json(result.data, init);
  };

  window.eduGameLocal = true;
  const route = location.pathname.slice(base.length);
  const [game, selector] = route.startsWith('/rpg/noesis/')
    ? ['noesis', 'label[for="onboard-file-input"],label[for="ws-file-input"],#onboard-file-input,#ws-file-input,[data-dock="upload"],[data-ws-switch="upload"]']
    : route === '/rpg/chronicle.html' ? ['chronicle', '#chronicle-upload,#chronicle-files,.desk-file-field']
    : route.startsWith('/rpg/') ? ['lantern', '.lr-file,#lr-files']
    : route.startsWith('/studio/') ? ['court', '#go-upload,label[for="material-file"],#material-file,#sample-button,#new-material']
    : [];
  if (!selector) return;
  function openStudio(event) {
    event.preventDefault();
    event.stopImmediatePropagation();
    location.assign(base + '/course/?game=' + game);
  }
  document.addEventListener('click', event => {
    if (event.target instanceof Element && event.target.closest(selector)) openStudio(event);
  }, true);
  document.addEventListener('drop', event => {
    if (event.target instanceof Element && event.target.closest('#drop-zone,.upload-box')) openStudio(event);
  }, true);
})();
