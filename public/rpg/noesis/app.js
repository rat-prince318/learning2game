import katex from '../../study/katex/tex.mjs';
import { NoesisStage3D } from './scene3d.js';
import { CombatVFX2D } from './vfx2d.js';
import { SpineFighterRig } from './spine2d.js';

/* ===================== LAYERED VISCERAL SCI-FI AUDIO ENGINE ===================== */
class SciFiSFX {
  constructor() {
    this.enabled = true;
    this.ctx = null;
    this.noiseBuf = null;
  }

  _ctx() {
    if (!this.enabled) return null;
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) this.ctx = new AC();
    }
    if (this.ctx && this.ctx.state === 'suspended') this.ctx.resume().catch(() => {});
    if (this.ctx && !this.noiseBuf) {
      const len = Math.floor(this.ctx.sampleRate * 0.28);
      const buf = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
      const data = buf.getChannelData(0);
      for (let i = 0; i < len; i++) {
        data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (this.ctx.sampleRate * 0.065));
      }
      this.noiseBuf = buf;
    }
    return this.ctx;
  }

  play(kind, combo = 0) {
    const ctx = this._ctx();
    if (!ctx) return;
    const now = ctx.currentTime;
    const pitchBoost = 1 + Math.min(0.36, combo * 0.06);

    const tone = (type, f0, f1, dur, vol, delay = 0) => {
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.type = type;
      o.frequency.setValueAtTime(Math.max(28, f0), now + delay);
      if (f1 !== f0) o.frequency.exponentialRampToValueAtTime(Math.max(28, f1), now + delay + dur);
      g.gain.setValueAtTime(vol, now + delay);
      g.gain.exponentialRampToValueAtTime(0.001, now + delay + dur);
      o.connect(g);
      g.connect(ctx.destination);
      o.start(now + delay);
      o.stop(now + delay + dur + 0.02);
    };

    const crunch = (freq, q, dur, vol, delay = 0) => {
      if (!this.noiseBuf) return;
      const src = ctx.createBufferSource();
      src.buffer = this.noiseBuf;
      const flt = ctx.createBiquadFilter();
      flt.type = 'bandpass';
      flt.frequency.setValueAtTime(freq, now + delay);
      flt.Q.value = q;
      const g = ctx.createGain();
      g.gain.setValueAtTime(vol, now + delay);
      g.gain.exponentialRampToValueAtTime(0.001, now + delay + dur);
      src.connect(flt);
      flt.connect(g);
      g.connect(ctx.destination);
      src.start(now + delay);
      src.stop(now + delay + Math.min(0.27, dur + 0.02));
    };

    if (kind === 'click') {
      tone('triangle', 820, 1260, 0.05, 0.065);
    } else if (kind === 'charge') {
      tone('sine', 240, 760, 0.24, 0.08);
      tone('triangle', 480, 1120, 0.22, 0.05, 0.035);
    } else if (kind === 'slash') {
      // Sub-bass punch + metallic blade transient + noise cleave!
      tone('sine', 155, 36, 0.17, 0.22);
      tone('sawtooth', 780 * pitchBoost, 125, 0.15, 0.13);
      tone('triangle', 1480 * pitchBoost, 540, 0.09, 0.08, 0.015);
      crunch(2200 * pitchBoost, 1.4, 0.14, 0.18);
    } else if (kind === 'crit') {
      // Heavy anime impact: deep sub drop + dual noise shatter + rising metallic chord!
      tone('sine', 185, 30, 0.28, 0.28);
      crunch(1800, 1.1, 0.22, 0.25);
      crunch(4200, 2.2, 0.16, 0.16, 0.03);
      [523.25, 659.25, 783.99, 1046.5].forEach((f, i) =>
        tone('triangle', f * pitchBoost, f * 1.06 * pitchBoost, 0.24, 0.1, i * 0.038)
      );
    } else if (kind === 'enemy_hit') {
      tone('sine', 140, 32, 0.22, 0.24);
      tone('sawtooth', 260, 82, 0.22, 0.14);
      crunch(1100, 1.2, 0.18, 0.2);
    } else if (kind === 'shield') {
      tone('sine', 420, 880, 0.2, 0.09);
      tone('triangle', 920, 660, 0.18, 0.07, 0.04);
    } else if (kind === 'wrong') {
      tone('sawtooth', 210, 105, 0.24, 0.12);
    } else if (kind === 'levelup') {
      [440, 554.37, 659.25, 880].forEach((f, i) => tone('sine', f, f, 0.3, 0.1, i * 0.06));
    } else if (kind === 'phase2') {
      tone('sine', 160, 28, 0.52, 0.26);
      tone('sawtooth', 150, 58, 0.52, 0.15);
      crunch(1400, 0.9, 0.26, 0.22);
    }
  }
}

/* ===================== KATEX MATH RENDERER ===================== */
function renderMath(text) {
  if (!text) return '';
  const esc = String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const disp1 = esc.replace(/\\\[([\s\S]*?)\\\]/g, (_, tex) => {
    try { return katex.renderToString(tex, { displayMode: true, throwOnError: false }); }
    catch { return tex; }
  });
  const disp2 = disp1.replace(/\$\$([\s\S]*?)\$\$/g, (_, tex) => {
    try { return katex.renderToString(tex, { displayMode: true, throwOnError: false }); }
    catch { return tex; }
  });
  const inl1 = disp2.replace(/\\\(([\s\S]*?)\\\)/g, (_, tex) => {
    try { return katex.renderToString(tex, { displayMode: false, throwOnError: false }); }
    catch { return tex; }
  });
  return inl1.replace(/(?<!\\)\$(?!\s)([^\$\n]{1,140}?)(?<!\s|\\)\$/g, (m, tex) => {
    if (/^\d+(\.\d+)?$/.test(tex)) return m;
    try { return katex.renderToString(tex, { displayMode: false, throwOnError: false }); }
    catch { return tex; }
  });
}

/* ===================== API CLIENT ===================== */
async function api(path, { method = 'GET', body } = {}) {
  const isForm = body instanceof FormData;
  const resp = await fetch(path, {
    method,
    headers: {
      Accept: 'application/json',
      ...(body && !isForm ? { 'Content-Type': 'application/json' } : {}),
    },
    body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const msg = data?.detail || data?.error?.message || `请求失败 (${resp.status})`;
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return data;
}

/* ===================== UNIVERSAL LLM COURSE INGESTION + LIVE PROGRESS UI ===================== */
const INGEST_STAGES = [
  { idx: 1, title: '01 文档深度解析' },
  { idx: 2, title: '02 知识图谱提取' },
  { idx: 3, title: '03 秘籍与题库精编' },
  { idx: 4, title: '04 星域拓扑编译' },
];

function renderIngestProgressHTML(job, smoothPct = null, elapsedSec = 0) {
  const rawPct = Number(job.percent || 4);
  const done = job.status === 'completed';
  const failed = job.status === 'failed';
  const pct = done ? 100 : Math.max(2, Math.min(96, Math.round(smoothPct ?? rawPct)));
  let curStage = Number(job.stage_index || 1);
  if (!done && !failed && curStage === 2 && pct >= 56) curStage = 3;

  const stageLabels = {
    1: 'STAGE 01 // 多格式文档与公式图像深度解析',
    2: 'STAGE 02 // 大模型全学科概念与四段式秘籍提炼',
    3: 'STAGE 03 // 自足条件实战四选题并发精编',
    4: done ? 'COMPLETE // 专属 3D 课程星域构建就绪' : 'STAGE 04 // 3D 轨道空间站与首领防线编译',
  };

  return `
    <div class="ingest-top-row">
      <span class="ingest-stage-title" style="color:${failed ? '#fda4af' : done ? 'var(--emerald)' : '#fff'};">
        ${failed ? '⚠ 课程解析受阻' : stageLabels[curStage] || stageLabels[1]}
      </span>
      <span class="ingest-pct">${pct}%</span>
    </div>
    <div class="ingest-bar-track">
      <div class="ingest-bar-fill" style="width:${pct}%;${failed ? 'background:var(--crimson);animation:none;' : ''}"></div>
    </div>
    <div class="ingest-detail-msg">
      <span>${job.message || '正在处理课程资料...'}</span>
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        ${!done && !failed && elapsedSec > 0 ? `<span class="chip">耗时 ${elapsedSec.toFixed(1)}s</span>` : ''}
        ${job.detected_genre && job.detected_genre !== '识别中' ? `<span class="chip violet">体裁：${job.detected_genre}</span>` : ''}
        ${job.pages_parsed ? `<span class="chip">解析 ${job.pages_parsed} 页/节</span>` : ''}
        ${job.nodes_extracted ? `<span class="chip gold">知识点 ${job.nodes_extracted}</span>` : ''}
        ${job.questions_authored ? `<span class="chip emerald">考题 ${job.questions_authored}</span>` : ''}
      </div>
    </div>
    <div class="ingest-stages-grid">
      ${INGEST_STAGES.map((st) => {
        const cls = done || curStage > st.idx ? 'done' : curStage === st.idx && !failed ? 'active' : '';
        const icon = done || curStage > st.idx ? '✓' : curStage === st.idx && !failed ? '◈' : '○';
        return `<div class="ingest-step-pill chamfer-sm ${cls}"><span>${icon}</span><span>${st.title}</span></div>`;
      }).join('')}
    </div>
  `;
}

async function runNoesisCourseIngest(files, { factionId, courseTitle, panelEl }) {
  const tStart = performance.now();
  let displayPct = 4;
  panelEl.classList.remove('hidden');
  panelEl.innerHTML = renderIngestProgressHTML(
    {
      percent: 4,
      stage_index: 1,
      status: 'running',
      message: `正在上传 ${files.length} 份课程文件并初始化大模型解析管线...`,
    },
    displayPct,
    0
  );

  const fd = new FormData();
  files.forEach((f) => fd.append('files', f));
  fd.append('faction_id', factionId || 'lumina');
  if (courseTitle) fd.append('course_title', courseTitle);

  let job = await api('/rpg/noesis/ingest', { method: 'POST', body: fd });
  displayPct = Math.max(displayPct, Number(job.percent || 6));
  panelEl.innerHTML = renderIngestProgressHTML(job, displayPct, (performance.now() - tStart) * 0.001);

  const jobId = job.job_id;
  for (let poll = 0; poll < 720; poll++) {
    if (job.status === 'completed') {
      panelEl.innerHTML = renderIngestProgressHTML(job, 100, (performance.now() - tStart) * 0.001);
      return job.campaign;
    }
    if (job.status === 'failed') throw new Error(job.error || job.message || '课程导入失败');
    await new Promise((r) => setTimeout(r, 420));
    job = await api(`/rpg/noesis/ingest/${encodeURIComponent(jobId)}`);
    const srvPct = Number(job.percent || 4);
    if (srvPct > displayPct) {
      displayPct = srvPct;
    } else if (job.status === 'running' && displayPct < 91) {
      displayPct += (92 - displayPct) * 0.022;
    }
    panelEl.innerHTML = renderIngestProgressHTML(job, displayPct, (performance.now() - tStart) * 0.001);
  }
  throw new Error('课程资料体量较大，解析超时，请按章节分批上传重试。');
}

/* ===================== APP STATE ===================== */
const sfx = new SciFiSFX();
const appState = {
  catalog: null,
  campaign: null,
  selectedFaction: 'lumina',
  ingestedCampaign: null,
  ingestingBusy: false,
  view: 'onboarding', // 'onboarding' | 'macro' | 'meso' | 'fullscreen' | 'battle'
  activeChapterId: null,
  inspectorTarget: null, // { type: 'chapter'|'node', id }
  workspaceTab: 'codex', // 'codex' | 'roster' | 'rifts' | 'upload'
  codexSelectedNodeId: null,
  codexDrill: null,
  rosterTrial: null,
  battleStep: 'select_action', // 'select_action' | 'solve_question' | 'turn_resolved'
  selectedAction: 'standard',
  lastTurnEvents: null,
  resolvedQuestion: null,
};

/* ===================== DOM REFS ===================== */
const el = {
  stageCanvas: document.getElementById('stage-canvas'),
  vfxCanvas: document.getElementById('vfx-canvas'),
  fxPopups: document.getElementById('fx-popups'),
  cutinOverlay: document.getElementById('cutin-overlay'),
  cutinImg: document.getElementById('cutin-img'),
  cutinEn: document.getElementById('cutin-en'),
  cutinCn: document.getElementById('cutin-cn'),
  toast: document.getElementById('toast'),

  topCourseTitle: document.getElementById('top-course-title'),
  topFactionSub: document.getElementById('top-faction-sub'),
  hudFaction: document.getElementById('hud-faction'),
  hudCredits: document.getElementById('hud-credits'),
  hudPower: document.getElementById('hud-power'),
  btnTopRifts: document.getElementById('btn-top-rifts'),
  btnTopSfx: document.getElementById('btn-top-sfx'),
  btnTopHome: document.getElementById('btn-top-home'),

  onboardingFactions: document.getElementById('onboarding-factions'),
  btnSrcBuiltin: document.getElementById('btn-src-builtin'),
  onboardFileInput: document.getElementById('onboard-file-input'),
  onboardUploadStatus: document.getElementById('onboard-upload-status'),
  onboardIngestPanel: document.getElementById('onboard-ingest-panel'),
  btnLaunchCampaign: document.getElementById('btn-launch-campaign'),

  mesoBreadcrumb: document.getElementById('meso-breadcrumb'),
  btnBackMacro: document.getElementById('btn-back-macro'),
  mesoBcCode: document.getElementById('meso-bc-code'),
  mesoBcName: document.getElementById('meso-bc-name'),
  mesoBcProgress: document.getElementById('meso-bc-progress'),

  directiveRail: document.getElementById('directive-rail'),
  directiveToggle: document.getElementById('directive-toggle'),
  directiveArrow: document.getElementById('directive-arrow'),
  directiveBody: document.getElementById('directive-body'),

  mapLabelsLayer: document.getElementById('map-labels-layer'),
  mapInspector: document.getElementById('map-inspector'),
  mapDock: document.getElementById('map-dock'),
  wsRoot: document.getElementById('ws-root'),

  battleView: document.getElementById('battle-view'),
  battlePlayerBox: document.getElementById('battle-player-box'),
  battlePlayerArt: document.getElementById('battle-player-art'),
  playerSpineCanvas: document.getElementById('player-spine-canvas'),
  battlePlayerImg: document.getElementById('battle-player-img'),
  battleAllyBadge: document.getElementById('battle-ally-badge'),
  battleAllyImg: document.getElementById('battle-ally-img'),
  battlePlayerName: document.getElementById('battle-player-name'),
  battlePlayerHpText: document.getElementById('battle-player-hp-text'),
  battlePlayerFill: document.getElementById('battle-player-fill'),
  battlePlayerGhost: document.getElementById('battle-player-ghost'),
  battlePlayerChips: document.getElementById('battle-player-chips'),
  battleEnergyPips: document.getElementById('battle-energy-pips'),

  battleCombo: document.getElementById('battle-combo'),
  battleTurnBadge: document.getElementById('battle-turn-badge'),
  btnBattleRetreat: document.getElementById('btn-battle-retreat'),

  battleEnemyBox: document.getElementById('battle-enemy-box'),
  battleEnemyArt: document.getElementById('battle-enemy-art'),
  enemySpineCanvas: document.getElementById('enemy-spine-canvas'),
  battleEnemyImg: document.getElementById('battle-enemy-img'),
  battleEnemyName: document.getElementById('battle-enemy-name'),
  battleEnemyHpText: document.getElementById('battle-enemy-hp-text'),
  battleEnemyFill: document.getElementById('battle-enemy-fill'),
  battleEnemyGhost: document.getElementById('battle-enemy-ghost'),
  battleEnemyChips: document.getElementById('battle-enemy-chips'),
  battleIntentLabel: document.getElementById('battle-intent-label'),
  battleConsole: document.getElementById('battle-console'),
};

/* ===================== ENGINES INIT (3D + 2D VFX + 2D SPINE RIGS) ===================== */
const vfx2d = new CombatVFX2D(el.vfxCanvas);
const playerSpine = new SpineFighterRig(el.playerSpineCanvas, { side: 'player', accent: '#38bdf8' });
const enemySpine = new SpineFighterRig(el.enemySpineCanvas, { side: 'enemy', accent: '#f43f5e' });
const plateMap = new Map();

function syncSpineCanvasSizes() {
  if (appState.view !== 'battle') return;
  const pr = el.playerSpineCanvas.getBoundingClientRect();
  if (pr.width > 40 && pr.height > 40) playerSpine.resize(pr.width, pr.height);
  const er = el.enemySpineCanvas.getBoundingClientRect();
  if (er.width > 40 && er.height > 40) enemySpine.resize(er.width, er.height);
}
window.addEventListener('resize', syncSpineCanvasSizes);

let spineLastTime = performance.now() * 0.001;
function tickSpineRigs() {
  requestAnimationFrame(tickSpineRigs);
  const now = performance.now() * 0.001;
  const dt = Math.min(now - spineLastTime, 0.05);
  spineLastTime = now;
  if (appState.view !== 'battle') return;
  playerSpine.updateAndRender(now, dt);
  enemySpine.updateAndRender(now, dt);
}
requestAnimationFrame(tickSpineRigs);

const stage3d = new NoesisStage3D(el.stageCanvas, {
  onMacroHover: (id) => highlightPlate(id),
  onMacroClick: (id) => selectChapterInspector(id),
  onMesoHover: (id) => highlightPlate(id),
  onMesoClick: (id) => selectNodeInspector(id),
  onProjectUpdate: (_tier, list) => {
    for (let i = 0; i < list.length; i++) {
      const p = list[i];
      const node = plateMap.get(p.id);
      if (!node) continue;
      node.style.setProperty('--px', `${p.x.toFixed(1)}px`);
      node.style.setProperty('--py', `${p.y.toFixed(1)}px`);
    }
  },
});

function highlightPlate(id) {
  plateMap.forEach((p, key) => p.classList.toggle('hovered', key === id));
}

let toastTimer = null;
function showToast(msg) {
  el.toast.textContent = msg;
  el.toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.toast.classList.remove('show'), 2900);
}

function triggerCutin({ portrait, en, cn }) {
  el.cutinImg.src = portrait;
  el.cutinEn.textContent = en;
  el.cutinCn.textContent = cn;
  el.cutinOverlay.classList.remove('active');
  void el.cutinOverlay.offsetWidth;
  el.cutinOverlay.classList.add('active');
}

function spawnPopup(text, { side = 'enemy', cls = '' } = {}) {
  const n = document.createElement('div');
  n.className = `dmg-pop ${cls}`;
  n.textContent = text;
  const x = side === 'enemy' ? window.innerWidth * 0.72 : window.innerWidth * 0.28;
  const y = window.innerHeight * 0.29;
  n.style.left = `${x + (Math.random() - 0.5) * 44}px`;
  n.style.top = `${y + (Math.random() - 0.5) * 30}px`;
  el.fxPopups.appendChild(n);
  setTimeout(() => n.remove(), 960);
}

function pulseAnim(node, cls, ms = 380) {
  node.classList.remove(cls);
  void node.offsetWidth;
  node.classList.add(cls);
  setTimeout(() => node.classList.remove(cls), ms);
}

/* ===================== THEME & VIEW DIRECTOR ===================== */
function applyFactionTheme(factionId) {
  document.body.dataset.faction = factionId;
  stage3d.setFactionTheme(factionId);
}

function isDirectiveOpen() {
  return !el.directiveRail.classList.contains('collapsed');
}

function setDirectiveCollapsed(collapsed) {
  el.directiveRail.classList.toggle('collapsed', collapsed);
  el.directiveArrow.textContent = collapsed ? '▸' : '▾';
}

function setView(view) {
  appState.view = view;
  document.body.dataset.view = view;
  if (view === 'macro') {
    el.mesoBreadcrumb.classList.add('hidden');
    stage3d.setTier('macro', { inspectorOpen: Boolean(appState.inspectorTarget), directiveOpen: isDirectiveOpen() });
    renderMacroPlates();
    setDockActive('macro');
  } else if (view === 'meso') {
    el.mesoBreadcrumb.classList.remove('hidden');
    setDirectiveCollapsed(true);
    stage3d.setTier('meso', { inspectorOpen: Boolean(appState.inspectorTarget), directiveOpen: false });
    renderMesoPlates();
    setDockActive('macro');
  } else if (view === 'battle') {
    closeInspector(false);
    stage3d.setTier('battle');
    requestAnimationFrame(syncSpineCanvasSizes);
  } else if (view === 'fullscreen') {
    closeInspector(false);
    stage3d.setTier('overlay');
  } else {
    stage3d.setTier('macro', { inspectorOpen: false, directiveOpen: false });
  }
}

function setDockActive(key) {
  el.mapDock.querySelectorAll('.dock-tab').forEach((b) => {
    b.classList.toggle('active', b.dataset.dock === key);
  });
}

function closeInspector(updateCam = true) {
  appState.inspectorTarget = null;
  el.mapInspector.classList.add('hidden');
  if (updateCam && (appState.view === 'macro' || appState.view === 'meso')) {
    stage3d.setTier(appState.view, { inspectorOpen: false, directiveOpen: isDirectiveOpen() });
  }
}

/* ===================== ONBOARDING (3 DISTINCT FACTIONS) ===================== */
function renderOnboarding() {
  const factions = appState.catalog.factions;
  el.onboardingFactions.innerHTML = '';

  factions.forEach((f) => {
    const selected = f.id === appState.selectedFaction;
    const card = document.createElement('button');
    card.type = 'button';
    card.className = `faction-hero-card chamfer ${selected ? 'selected' : ''}`;
    card.style.setProperty('--card-color', f.theme);
    card.dataset.factionCard = f.id;
    card.innerHTML = `
      <div class="faction-card-visual">
        <span class="faction-role-pill chamfer-sm">${f.mode_label}</span>
        <img src="${f.portrait}" alt="${f.commander}" />
      </div>
      <div class="faction-card-title">
        <h3>${f.name}</h3>
        <span>${f.en_name}</span>
      </div>
      <div class="faction-card-cmd">指挥官：${f.commander} | 基础 ATK ${f.base_atk} / HP ${f.base_hp}</div>
      <p class="faction-card-mech">
        <strong>被动：</strong>${f.passive_desc}<br>
        <strong>战技：</strong>${f.ultimate_desc}
      </p>
    `;
    card.addEventListener('click', () => {
      sfx.play('click');
      appState.selectedFaction = f.id;
      applyFactionTheme(f.id);
      renderOnboarding();
    });
    el.onboardingFactions.appendChild(card);
  });
}

/* ===================== CAMPAIGN SYNC & TOP HUD ===================== */
function syncCampaign(campaign) {
  appState.campaign = campaign;
  localStorage.setItem('noesis_campaign_id', campaign.campaign_id);
  applyFactionTheme(campaign.faction_id);

  el.topCourseTitle.textContent = campaign.course_title;
  el.topFactionSub.textContent = `NOESIS MATRIX // ${campaign.faction.en_name}`;
  el.hudFaction.textContent = `${campaign.faction.name} | ${campaign.faction.mode_label.split(' ')[0]}`;
  el.hudCredits.textContent = String(campaign.credits);
  el.hudPower.textContent = `ATK ${campaign.stats.atk} / HP ${campaign.stats.max_hp}`;
  el.btnTopRifts.textContent = `心魔裂隙 (${campaign.weakness_rifts.length})`;

  stage3d.setMacroChapters(campaign.chapters);
  renderDirectives();

  if (appState.view === 'macro') {
    renderMacroPlates();
    if (appState.inspectorTarget?.type === 'chapter') {
      renderChapterInspector(appState.inspectorTarget.id);
    }
  } else if (appState.view === 'meso') {
    const ch = getChapter(appState.activeChapterId);
    if (ch) {
      stage3d.setMesoNodes(ch.nodes);
      updateMesoBreadcrumb(ch);
      renderMesoPlates();
      if (appState.inspectorTarget?.type === 'node') {
        renderNodeInspector(appState.inspectorTarget.id);
      }
    }
  }
}

function getChapter(chId) {
  return appState.campaign?.chapters.find((c) => c.id === chId) || null;
}

function findNode(nodeId) {
  for (const ch of appState.campaign?.chapters || []) {
    const nd = ch.nodes.find((n) => n.id === nodeId);
    if (nd) return { chapter: ch, node: nd };
  }
  return null;
}

/* ===================== DIRECTIVE RAIL ===================== */
function renderDirectives() {
  const qs = appState.campaign?.quests || [];
  el.directiveBody.innerHTML = '';
  qs.forEach((q) => {
    const div = document.createElement('div');
    div.className = `q-item chamfer-sm ${q.completed ? 'done' : ''}`;
    div.innerHTML = `
      <div class="q-top"><span>${q.tag}</span><span>${q.current}/${q.target}</span></div>
      <div class="q-title">${q.title}</div>
      <div class="q-desc">${q.desc}</div>
      <div class="q-act">
        <button class="btn-cyber ${q.completed ? 'ghost' : ''} chamfer-sm" style="padding:4px 10px;font-size:11px;" ${q.completed ? 'disabled' : ''}>
          ${q.completed ? '已完成 ✓' : '前往执行 →'}
        </button>
      </div>
    `;
    const btn = div.querySelector('button');
    if (!q.completed) {
      btn.addEventListener('click', () => {
        sfx.play('click');
        handleQuestNavigate(q);
      });
    }
    el.directiveBody.appendChild(div);
  });
}

function handleQuestNavigate(q) {
  const c = appState.campaign;
  if (q.id.includes('rift') || q.tag.includes('心魔') || q.tag.includes('复盘')) {
    openWorkspace('rifts');
    return;
  }
  if (q.id.includes('recruit') || q.tag.includes('招募') || q.tag.includes('学士')) {
    openWorkspace('roster');
    return;
  }
  const targetCh = c.chapters.find((ch) => ch.status === 'active') || c.chapters[0];
  if (targetCh) enterMesoChapter(targetCh.id);
}

/* ===================== MACRO MAP (STAR-SECTORS) ===================== */
function renderMacroPlates() {
  el.mapLabelsLayer.innerHTML = '';
  plateMap.clear();
  (appState.campaign?.chapters || []).forEach((ch) => {
    const plate = document.createElement('div');
    const cls = ch.invasion_active ? 'invasion' : ch.status;
    plate.className = `map-plate chamfer-sm ${cls}`;
    const statusLabel = ch.invasion_active
      ? '敌袭警报 ⚠'
      : ch.captured
      ? '已占领 ✦'
      : ch.status === 'active'
      ? '可攻略'
      : '未连通';
    plate.innerHTML = `
      <div class="map-plate-top"><span>${ch.code}</span><span>${statusLabel}</span></div>
      <div class="map-plate-name">${ch.name}</div>
      <div class="map-plate-sub">
        <span>${ch.mastered_count}/${ch.node_count} 节点</span>
        <div class="mini-bar"><span style="width:${ch.progress_pct}%"></span></div>
      </div>
    `;
    plate.addEventListener('click', () => selectChapterInspector(ch.id));
    el.mapLabelsLayer.appendChild(plate);
    plateMap.set(ch.id, plate);
  });
}

function selectChapterInspector(chapterId) {
  sfx.play('click');
  setDirectiveCollapsed(true);
  appState.inspectorTarget = { type: 'chapter', id: chapterId };
  stage3d.setTier('macro', { inspectorOpen: true, directiveOpen: false });
  renderChapterInspector(chapterId);
}

function renderChapterInspector(chapterId) {
  const ch = getChapter(chapterId);
  if (!ch) return;
  el.mapInspector.classList.remove('hidden');

  const boss = ch.boss;
  const roleCount = { beacon: 0, mine: 0, drill: 0, fortress: 0 };
  ch.nodes.forEach((n) => { roleCount[n.role] = (roleCount[n.role] || 0) + 1; });
  const fortressNode = ch.nodes.find((n) => n.role === 'fortress') || ch.nodes[ch.nodes.length - 1];

  el.mapInspector.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;border-bottom:1px solid var(--accent-border);padding-bottom:12px;margin-bottom:14px;">
      <div>
        <div style="font-family:var(--mono);font-size:10.5px;color:var(--accent-bright);">${ch.code} // ${ch.discipline}</div>
        <h3 style="margin:4px 0 0;font-size:20px;">${ch.name}</h3>
        <div style="font-size:12px;color:var(--muted);margin-top:2px;">${ch.subtitle}</div>
      </div>
      <button class="btn-cyber ghost chamfer-sm" id="ins-close" style="padding:4px 10px;">✕</button>
    </div>

    <div style="display:flex;align-items:center;gap:12px;padding:10px 12px;background:rgba(15,25,48,0.78);border:1px solid rgba(244,63,94,0.38);margin-bottom:14px;">
      <img src="${boss.portrait}" alt="${boss.name}" style="width:68px;height:82px;object-fit:contain;" />
      <div>
        <span class="chip crimson">星域守卫首领 | ${ch.boss_hp} HP</span>
        <div style="font-family:var(--display);font-weight:900;font-size:15px;margin-top:4px;">${boss.name}</div>
        <div style="font-size:11.5px;color:var(--muted);margin-top:2px;">“${boss.quote}”</div>
      </div>
    </div>

    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:14px;">
      <div class="stat-pill chamfer-sm" style="justify-content:space-between;"><span class="lbl">章节进度</span><span class="val accent">${ch.progress_pct}%</span></div>
      <div class="stat-pill chamfer-sm" style="justify-content:space-between;"><span class="lbl">知识节点</span><span class="val">${ch.node_count} 个</span></div>
      <div class="stat-pill chamfer-sm" style="justify-content:space-between;"><span class="lbl">预习信标</span><span class="val">${roleCount.beacon}</span></div>
      <div class="stat-pill chamfer-sm" style="justify-content:space-between;"><span class="lbl">靶场/矿场</span><span class="val">${roleCount.drill + roleCount.mine}</span></div>
    </div>

    ${ch.invasion_active ? `
      <div style="padding:10px 12px;background:rgba(244,63,94,0.16);border:1px solid var(--crimson);margin-bottom:14px;font-size:12.5px;color:#ffe4e6;">
        <strong>⚠ 敌派反扑警报：</strong>敌方正在冲击本星域防线，立即守卫可获双倍声望与强化奖励！
      </div>
    ` : ''}

    <div style="font-size:12px;color:var(--muted);margin-bottom:8px;">本章包含核心知识点：</div>
    <div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:18px;">
      ${ch.nodes.map((n) => `<span class="chip ${n.mastery >= 2 ? 'emerald' : n.has_rift ? 'crimson' : ''}">${n.topic} (Lv.${n.mastery})</span>`).join('')}
    </div>

    <div style="display:flex;flex-direction:column;gap:9px;">
      ${ch.status === 'locked'
        ? `<button class="btn-cyber ghost chamfer-sm" disabled>需先攻克前置章节要塞解锁</button>`
        : `
          <button class="btn-cyber gold chamfer-sm" id="ins-dive" style="width:100%;padding:11px;">下潜进入本章 3D 知识拓扑 →</button>
          ${ch.invasion_active
            ? `<button class="btn-cyber crimson chamfer-sm" id="ins-defend" style="width:100%;">紧急迎战敌派入侵！</button>`
            : fortressNode.unlocked
            ? `<button class="btn-cyber crimson chamfer-sm" id="ins-boss" style="width:100%;">直击本章首领要塞：${boss.name}</button>`
            : `<button class="btn-cyber ghost chamfer-sm" disabled style="width:100%;">首领要塞未解锁（请先下潜攻克前置节点）</button>`
          }
        `}
    </div>
  `;

  el.mapInspector.querySelector('#ins-close').addEventListener('click', () => closeInspector(true));
  el.mapInspector.querySelector('#ins-dive')?.addEventListener('click', () => { sfx.play('click'); enterMesoChapter(ch.id); });
  el.mapInspector.querySelector('#ins-boss')?.addEventListener('click', () => { sfx.play('click'); launchBattle(ch.id, fortressNode.id, 'boss'); });
  el.mapInspector.querySelector('#ins-defend')?.addEventListener('click', () => { sfx.play('click'); launchBattle(ch.id, fortressNode.id, 'invasion'); });
}

/* ===================== MESO MAP (SINGLE CHAPTER KNOWLEDGE TOPOLOGY) ===================== */
function updateMesoBreadcrumb(ch) {
  el.mesoBcCode.textContent = `${ch.code} // ${ch.discipline}`;
  el.mesoBcName.textContent = ch.name;
  el.mesoBcProgress.textContent = `${ch.mastered_count}/${ch.node_count} 已掌握 (${ch.progress_pct}%)`;
}

function enterMesoChapter(chapterId) {
  const ch = getChapter(chapterId);
  if (!ch) return;
  if (ch.status === 'locked') {
    showToast('该章节星域尚未解锁，请先攻克前置星域要塞！');
    return;
  }
  appState.activeChapterId = ch.id;
  appState.inspectorTarget = null;
  el.mapInspector.classList.add('hidden');
  stage3d.setMesoNodes(ch.nodes);
  updateMesoBreadcrumb(ch);
  setView('meso');
}

const ROLE_LABELS = {
  beacon: '预习信标',
  mine: '算力矿场',
  drill: '演武靶场',
  fortress: '章节要塞',
};

function renderMesoPlates() {
  const ch = getChapter(appState.activeChapterId);
  if (!ch) return;
  el.mapLabelsLayer.innerHTML = '';
  plateMap.clear();

  ch.nodes.forEach((nd) => {
    const plate = document.createElement('div');
    const cls = nd.role === 'fortress' ? 'fortress' : nd.unlocked ? '' : 'locked';
    plate.className = `map-plate chamfer-sm ${cls}`;
    plate.innerHTML = `
      <div class="map-plate-top">
        <span>${ROLE_LABELS[nd.role] || nd.role}${nd.recommended ? ' ★' : ''}</span>
        <span>Lv.${nd.mastery}/3</span>
      </div>
      <div class="map-plate-name">${nd.topic}</div>
      <div class="map-plate-sub">
        <span>${nd.archetype}</span>
        ${nd.has_rift ? '<span style="color:#fda4af;font-weight:700;">心魔!</span>' : ''}
      </div>
    `;
    plate.addEventListener('click', () => selectNodeInspector(nd.id));
    el.mapLabelsLayer.appendChild(plate);
    plateMap.set(nd.id, plate);
  });
}

function selectNodeInspector(nodeId) {
  sfx.play('click');
  setDirectiveCollapsed(true);
  appState.inspectorTarget = { type: 'node', id: nodeId };
  stage3d.setTier('meso', { inspectorOpen: true, directiveOpen: false });
  renderNodeInspector(nodeId);
}

function renderNodeInspector(nodeId) {
  const found = findNode(nodeId);
  if (!found) return;
  const { chapter: ch, node: nd } = found;
  el.mapInspector.classList.remove('hidden');
  const compReward = appState.campaign.faction_id === 'lumina' ? 25 : 15;

  el.mapInspector.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;border-bottom:1px solid var(--accent-border);padding-bottom:12px;margin-bottom:14px;">
      <div>
        <div style="font-family:var(--mono);font-size:10.5px;color:var(--accent-bright);">${nd.code} // ${ROLE_LABELS[nd.role]}</div>
        <h3 style="margin:4px 0 0;font-size:18px;">${nd.topic}</h3>
      </div>
      <button class="btn-cyber ghost chamfer-sm" id="ins-node-close" style="padding:4px 10px;">✕</button>
    </div>

    <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px;">
      <span class="chip">${nd.archetype}</span>
      <span class="chip gold">熟练度 Lv.${nd.mastery} / 3</span>
      ${nd.comprehended ? '<span class="chip emerald">✓ 已预习参悟</span>' : ''}
      ${nd.has_rift ? '<span class="chip crimson">存在错题心魔</span>' : ''}
    </div>

    <div class="manual-card gold" style="margin-bottom:10px;padding:12px 14px;">
      <h4>白话直觉速览</h4>
      <p style="font-size:13px;">${renderMath(nd.manual.intuition)}</p>
    </div>
    <div class="manual-card" style="margin-bottom:14px;padding:12px 14px;">
      <h4>核心规律</h4>
      <p style="font-size:13px;">${renderMath(nd.manual.core)}</p>
    </div>

    <div style="display:flex;flex-direction:column;gap:9px;">
      ${!nd.unlocked
        ? `<button class="btn-cyber ghost chamfer-sm" disabled>请先完成前置节点解锁</button>`
        : `
          <button class="btn-cyber ghost chamfer-sm" id="ins-open-codex">打开完整四段式秘籍 &amp; 演武修炼 →</button>
          ${!nd.comprehended ? `<button class="btn-cyber gold chamfer-sm" id="ins-comprehend">完成预习参悟 (+${compReward} 声望)</button>` : ''}
          ${nd.role === 'mine' ? `<button class="btn-cyber gold chamfer-sm" id="ins-mine">算力矿场采集（概念快答赚声望）</button>` : ''}
          ${nd.role === 'fortress'
            ? `<button class="btn-cyber crimson chamfer-sm" id="ins-fortress-fight">挑战章节首领：${ch.boss.name}（${ch.boss_hp} HP）</button>`
            : `<button class="btn-cyber crimson chamfer-sm" id="ins-skirmish">发起节点战术演武对战 →</button>`
          }
        `}
    </div>
  `;

  el.mapInspector.querySelector('#ins-node-close').addEventListener('click', () => closeInspector(true));
  el.mapInspector.querySelector('#ins-open-codex')?.addEventListener('click', () => {
    sfx.play('click');
    appState.codexSelectedNodeId = nd.id;
    openWorkspace('codex');
  });
  el.mapInspector.querySelector('#ins-comprehend')?.addEventListener('click', async () => {
    try {
      const res = await api(`/rpg/noesis/campaigns/${appState.campaign.campaign_id}/comprehend`, {
        method: 'POST',
        body: { chapter_id: ch.id, node_id: nd.id },
      });
      sfx.play('levelup');
      stage3d.triggerAscendPulse();
      syncCampaign(res.campaign);
      showToast(`预习参悟完成！《${nd.topic}》点亮 Lv.1，声望 +${res.result.reward_credits}`);
    } catch (e) { showToast(e.message); }
  });
  el.mapInspector.querySelector('#ins-mine')?.addEventListener('click', () => {
    sfx.play('click');
    appState.codexSelectedNodeId = nd.id;
    appState.codexDrill = { nodeId: nd.id, qIndex: 0, mode: 'mine', result: null };
    openWorkspace('codex');
  });
  el.mapInspector.querySelector('#ins-fortress-fight')?.addEventListener('click', () => {
    sfx.play('click');
    launchBattle(ch.id, nd.id, 'boss');
  });
  el.mapInspector.querySelector('#ins-skirmish')?.addEventListener('click', () => {
    sfx.play('click');
    launchBattle(ch.id, nd.id, 'standard');
  });
}

/* ===================== FULLSCREEN WORKSPACES ===================== */
function openWorkspace(tab) {
  appState.workspaceTab = tab;
  if (tab !== 'codex') appState.codexDrill = null;
  if (tab !== 'roster') appState.rosterTrial = null;
  setView('fullscreen');
  renderWorkspace();
}

function renderWorkspace() {
  const tab = appState.workspaceTab;
  if (tab === 'codex') renderCodexWorkspace();
  else if (tab === 'roster') renderRosterWorkspace();
  else if (tab === 'rifts') renderRiftsWorkspace();
  else if (tab === 'upload') renderUploadWorkspace();
}

function wsHeader(kicker, title) {
  return `
    <div class="ws-header">
      <div>
        <div style="font-family:var(--mono);font-size:10.5px;letter-spacing:2px;color:var(--accent-bright);">${kicker}</div>
        <h2>${title}</h2>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn-cyber ${appState.workspaceTab === 'codex' ? '' : 'ghost'} chamfer-sm" data-ws-switch="codex">全域智库</button>
        <button class="btn-cyber ${appState.workspaceTab === 'roster' ? '' : 'ghost'} chamfer-sm" data-ws-switch="roster">学士编队</button>
        <button class="btn-cyber ${appState.workspaceTab === 'rifts' ? '' : 'ghost'} chamfer-sm" data-ws-switch="rifts">心魔裂隙 (${appState.campaign.weakness_rifts.length})</button>
        <button class="btn-cyber ${appState.workspaceTab === 'upload' ? '' : 'ghost'} chamfer-sm" data-ws-switch="upload">导入新课程</button>
        <button class="btn-cyber gold chamfer-sm" id="ws-return-map">← 返回 3D 沙盘</button>
      </div>
    </div>
  `;
}

function bindWsCommonHeader() {
  el.wsRoot.querySelector('#ws-return-map')?.addEventListener('click', () => {
    sfx.play('click');
    setView(appState.activeChapterId ? 'meso' : 'macro');
  });
  el.wsRoot.querySelectorAll('[data-ws-switch]').forEach((b) => {
    b.addEventListener('click', () => {
      sfx.play('click');
      openWorkspace(b.dataset.wsSwitch);
    });
  });
}

/* --- 1. CODEX --- */
function renderCodexWorkspace() {
  const c = appState.campaign;
  if (!appState.codexSelectedNodeId) {
    appState.codexSelectedNodeId = c.chapters[0]?.nodes[0]?.id;
  }
  const found = findNode(appState.codexSelectedNodeId) || { chapter: c.chapters[0], node: c.chapters[0].nodes[0] };
  const { chapter: ch, node: nd } = found;

  const sidebarHtml = c.chapters.map((chap) => `
    <div class="codex-ch-group">
      <div class="codex-ch-title">${chap.code} // ${chap.name}</div>
      ${chap.nodes.map((item) => `
        <button class="codex-node-btn ${item.id === nd.id ? 'active' : ''}" data-codex-node="${item.id}">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${item.topic}</span>
          <span style="font-family:var(--mono);font-size:10.5px;color:${item.mastery >= 3 ? 'var(--emerald)' : 'var(--gold)'};">Lv.${item.mastery}</span>
        </button>
      `).join('')}
    </div>
  `).join('');

  let mainHtml = '';
  if (appState.codexDrill && appState.codexDrill.nodeId === nd.id) {
    const q = nd.questions[appState.codexDrill.qIndex % nd.questions.length];
    const isMine = appState.codexDrill.mode === 'mine';
    const res = appState.codexDrill.result;
    mainHtml = `
      <div style="background:var(--surface-solid);border:1px solid var(--accent-border);padding:22px;" class="chamfer">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <span class="chip gold">${isMine ? '算力矿场采集快答' : `演武靶场修炼 | Lv.${nd.mastery} → Lv.${Math.min(3, nd.mastery + 1)}`}</span>
          <button class="btn-cyber ghost chamfer-sm" id="btn-exit-drill">返回四段式秘籍</button>
        </div>
        <p class="quiz-stem">${renderMath(q.prompt)}</p>
        <div class="options-grid" style="grid-template-columns:1fr;">
          ${q.options.map((opt, idx) => {
            let cls = '';
            if (res) {
              if (idx === res.correct_index) cls = 'correct';
              else if (idx === appState.codexDrill.picked) cls = 'wrong';
            }
            return `<button class="opt-btn chamfer-sm ${cls}" data-drill-choice="${idx}" ${res ? 'disabled' : ''}>
              <span class="opt-key">${idx + 1}</span>
              <span>${renderMath(opt)}</span>
            </button>`;
          }).join('')}
        </div>
        ${res ? `
          <div class="feedback-bar" style="margin-top:14px;">
            <div>
              <strong style="color:${res.correct ? 'var(--emerald)' : '#fda4af'};">
                ${res.correct
                  ? (isMine ? `✓ 采集成功！声望 +${res.credits_gained}` : `✓ 修炼突破！熟练度 Lv.${res.old_mastery} → Lv.${res.new_mastery}/3`)
                  : '✗ 推演偏差（已自动记入心魔错题裂隙，供后续专项斩除）'}
              </strong><br>
              <span>${renderMath(res.explanation || q.explanation)}</span>
            </div>
            <button class="btn-cyber gold chamfer-sm" id="btn-drill-again">${nd.mastery < 3 || isMine ? '继续下一题 →' : '已达 Lv.3 上限，返回'}</button>
          </div>
        ` : `<div style="margin-top:12px;font-size:13px;color:var(--muted);">💡 提示：${renderMath(q.hint)}</div>`}
      </div>
    `;
  } else {
    mainHtml = `
      <div style="background:var(--surface-solid);border:1px solid var(--accent-border);padding:24px;" class="chamfer">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
          <div>
            <div style="font-family:var(--mono);font-size:10.5px;color:var(--accent-bright);">${ch.code} // ${ch.name} // ${nd.code}</div>
            <h3 style="margin:4px 0 8px;font-size:23px;">${nd.topic}</h3>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <span class="chip">${nd.archetype}</span>
            <span class="chip gold">熟练度 Lv.${nd.mastery} / 3 ${nd.mastery >= 3 ? '(圆满封顶)' : ''}</span>
          </div>
        </div>
        <div class="manual-4grid">
          <div class="manual-card gold"><h4>01 // 一句话白话直觉（零基础先导）</h4><p>${renderMath(nd.manual.intuition)}</p></div>
          <div class="manual-card"><h4>02 // 核心机制与公式拆解</h4><p>${renderMath(nd.manual.core)}</p></div>
          <div class="manual-card crimson"><h4>03 // 正例与初学者避坑边界</h4><p>${renderMath(nd.manual.example)}<br><br>${renderMath(nd.manual.pitfall)}</p></div>
          <div class="manual-card violet"><h4>04 // 讲义原文溯源（防幻觉锚点）</h4><p>${renderMath(nd.manual.source)}</p></div>
        </div>
        <div style="display:flex;justify-content:flex-end;gap:10px;flex-wrap:wrap;margin-top:16px;">
          ${!nd.comprehended
            ? `<button class="btn-cyber gold chamfer-sm" id="codex-comprehend">完成预习参悟 (+${c.faction_id === 'lumina' ? 25 : 15} 声望)</button>`
            : ''}
          ${nd.mastery < 3
            ? `<button class="btn-cyber chamfer-sm" id="codex-train">演武修炼（答题升至 Lv.${nd.mastery + 1}）</button>`
            : `<button class="btn-cyber ghost chamfer-sm" disabled>已达 Lv.3 圆满上限（防数值崩塌）</button>`}
          ${nd.role === 'mine' ? `<button class="btn-cyber gold chamfer-sm" id="codex-mine">矿场采集声望</button>` : ''}
          ${ch.status !== 'locked' && nd.unlocked
            ? `<button class="btn-cyber crimson chamfer-sm" id="codex-battle">前往该节点实战对决 →</button>` : ''}
        </div>
      </div>
    `;
  }

  el.wsRoot.innerHTML = `
    ${wsHeader('CODEX // 全域智库秘典', `课程共 ${c.chapters.length} 大星域 ${c.stats.total_nodes} 个知识点（综合掌握度 ${c.stats.overall_mastery_pct}%）`)}
    <div class="codex-layout">
      <div class="codex-sidebar chamfer-sm">${sidebarHtml}</div>
      <div>${mainHtml}</div>
    </div>
  `;
  bindWsCommonHeader();

  el.wsRoot.querySelectorAll('[data-codex-node]').forEach((b) => {
    b.addEventListener('click', () => {
      sfx.play('click');
      appState.codexSelectedNodeId = b.dataset.codexNode;
      appState.codexDrill = null;
      renderCodexWorkspace();
    });
  });

  el.wsRoot.querySelector('#codex-comprehend')?.addEventListener('click', async () => {
    try {
      const res = await api(`/rpg/noesis/campaigns/${c.campaign_id}/comprehend`, {
        method: 'POST',
        body: { chapter_id: ch.id, node_id: nd.id },
      });
      sfx.play('levelup');
      syncCampaign(res.campaign);
      showToast(`参悟成功！《${nd.topic}》点亮 Lv.1`);
      renderCodexWorkspace();
    } catch (e) { showToast(e.message); }
  });

  el.wsRoot.querySelector('#codex-train')?.addEventListener('click', () => {
    sfx.play('click');
    appState.codexDrill = { nodeId: nd.id, qIndex: nd.mastery % nd.questions.length, mode: 'train', result: null };
    renderCodexWorkspace();
  });

  el.wsRoot.querySelector('#codex-mine')?.addEventListener('click', () => {
    sfx.play('click');
    appState.codexDrill = { nodeId: nd.id, qIndex: 0, mode: 'mine', result: null };
    renderCodexWorkspace();
  });

  el.wsRoot.querySelector('#codex-battle')?.addEventListener('click', () => {
    sfx.play('click');
    launchBattle(ch.id, nd.id, nd.role === 'fortress' ? 'boss' : 'standard');
  });

  el.wsRoot.querySelector('#btn-exit-drill')?.addEventListener('click', () => {
    sfx.play('click');
    appState.codexDrill = null;
    renderCodexWorkspace();
  });

  el.wsRoot.querySelectorAll('[data-drill-choice]').forEach((b) => {
    b.addEventListener('click', async () => {
      const idx = Number(b.dataset.drillChoice);
      const q = nd.questions[appState.codexDrill.qIndex % nd.questions.length];
      const endpoint = appState.codexDrill.mode === 'mine' ? 'mine' : 'train';
      try {
        const res = await api(`/rpg/noesis/campaigns/${c.campaign_id}/${endpoint}`, {
          method: 'POST',
          body: { chapter_id: ch.id, node_id: nd.id, question_id: q.id, choice_index: idx },
        });
        appState.codexDrill.picked = idx;
        appState.codexDrill.result = res.result;
        sfx.play(res.result.correct ? 'levelup' : 'wrong');
        syncCampaign(res.campaign);
        renderCodexWorkspace();
      } catch (e) { showToast(e.message); }
    });
  });

  el.wsRoot.querySelector('#btn-drill-again')?.addEventListener('click', () => {
    sfx.play('click');
    if (appState.codexDrill.mode === 'train' && nd.mastery >= 3) {
      appState.codexDrill = null;
    } else {
      appState.codexDrill = {
        nodeId: nd.id,
        qIndex: (appState.codexDrill.qIndex + 1) % nd.questions.length,
        mode: appState.codexDrill.mode,
        result: null,
      };
    }
    renderCodexWorkspace();
  });
}

/* --- 2. ROSTER & SQUAD RECRUITMENT --- */
function renderRosterWorkspace() {
  const c = appState.campaign;

  if (appState.rosterTrial) {
    const tr = appState.rosterTrial;
    const q = tr.ally.trial_questions[tr.qIndex];
    el.wsRoot.innerHTML = `
      ${wsHeader('RECRUITMENT TRIAL // 学士入队考校', `考校对象：${tr.ally.name}（第 ${tr.qIndex + 1}/${tr.ally.trial_questions.length} 题）`)}
      <div style="display:grid;grid-template-columns:260px 1fr;gap:24px;background:var(--surface-solid);border:1px solid var(--accent-border);padding:24px;" class="chamfer">
        <div class="ally-thumb" style="height:320px;"><img src="${tr.ally.portrait}" alt="${tr.ally.name}" /></div>
        <div>
          <span class="chip gold">${tr.ally.talent_name} // ${tr.ally.role}</span>
          <p class="quiz-stem" style="margin-top:14px;">${renderMath(q.prompt)}</p>
          <div class="options-grid" style="grid-template-columns:1fr;">
            ${q.options.map((opt, idx) => `
              <button class="opt-btn chamfer-sm" data-trial-pick="${idx}">
                <span class="opt-key">${idx + 1}</span><span>${renderMath(opt)}</span>
              </button>
            `).join('')}
          </div>
          <div style="margin-top:14px;display:flex;justify-content:space-between;align-items:center;">
            <span style="font-size:13px;color:var(--muted);">💡 提示：${renderMath(q.hint)}</span>
            <button class="btn-cyber ghost chamfer-sm" id="btn-cancel-trial">返回名士榜</button>
          </div>
        </div>
      </div>
    `;
    bindWsCommonHeader();
    el.wsRoot.querySelector('#btn-cancel-trial').addEventListener('click', () => {
      appState.rosterTrial = null;
      renderRosterWorkspace();
    });
    el.wsRoot.querySelectorAll('[data-trial-pick]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        sfx.play('click');
        tr.answers.push(Number(btn.dataset.trialPick));
        if (tr.qIndex + 1 < tr.ally.trial_questions.length) {
          tr.qIndex += 1;
          renderRosterWorkspace();
        } else {
          try {
            const res = await api(`/rpg/noesis/campaigns/${c.campaign_id}/recruit`, {
              method: 'POST',
              body: { ally_id: tr.ally.id, answers: tr.answers },
            });
            syncCampaign(res.campaign);
            if (res.result.recruited) {
              sfx.play('crit');
              triggerCutin({
                portrait: tr.ally.portrait,
                en: `ALLY RECRUITED // ${tr.ally.talent_en || 'SQUAD JOINED'}`,
                cn: `学士归队 ${tr.ally.name.split(' ')[0]}`,
              });
              showToast(`招募成功！${tr.ally.name} 已加入编队并上阵支援！`);
            } else {
              sfx.play('wrong');
              showToast('入队考校未全对，声望未扣除，可重整思路再试！');
            }
            appState.rosterTrial = null;
            renderRosterWorkspace();
          } catch (e) {
            showToast(e.message);
            appState.rosterTrial = null;
            renderRosterWorkspace();
          }
        }
      });
    });
    return;
  }

  const cards = c.allies.map((a) => {
    const owned = c.unlocked_allies.includes(a.id);
    const equipped = c.equipped_ally === a.id;
    const canAfford = c.credits >= a.cost;
    return `
      <div class="ally-card chamfer-sm ${equipped ? 'equipped' : ''}">
        <div class="ally-thumb"><img src="${a.portrait}" alt="${a.name}" /></div>
        <div style="display:flex;flex-direction:column;justify-content:space-between;">
          <div>
            <div style="font-size:11.5px;color:var(--accent-bright);font-weight:700;">${a.role}</div>
            <h3 style="margin:3px 0 6px;font-size:19px;">${a.name}</h3>
            <div style="display:flex;gap:5px;flex-wrap:wrap;margin-bottom:8px;">
              <span class="chip gold">【${a.talent_name}】</span>
              ${a.bonus_atk ? `<span class="chip">+${a.bonus_atk} ATK</span>` : ''}
              ${a.bonus_hp ? `<span class="chip emerald">+${a.bonus_hp} HP</span>` : ''}
            </div>
            <p style="font-size:13px;color:#cbd5e1;line-height:1.5;margin:0 0 12px;">${a.assist_desc}</p>
          </div>
          <div>
            ${equipped
              ? `<button class="btn-cyber gold chamfer-sm" data-unequip="1" style="width:100%;">当前出战支援中（点击下阵）</button>`
              : owned
              ? `<button class="btn-cyber chamfer-sm" data-equip="${a.id}" style="width:100%;">编入战斗支援位 →</button>`
              : `<button class="btn-cyber gold chamfer-sm" data-recruit="${a.id}" ${canAfford ? '' : 'disabled'} style="width:100%;">
                  ${canAfford ? `发起入队考校（消耗 ${a.cost} 声望）` : `声望不足（需 ${a.cost}，当前 ${c.credits}）`}
                </button>`}
          </div>
        </div>
      </div>
    `;
  }).join('');

  el.wsRoot.innerHTML = `
    ${wsHeader('SQUAD & RECRUITMENT // 学士招募与编队', `当前可用声望：${c.credits} | 已招募 ${c.unlocked_allies.length}/${c.allies.length} 位学士`)}
    <div class="roster-grid">${cards}</div>
  `;
  bindWsCommonHeader();

  el.wsRoot.querySelectorAll('[data-recruit]').forEach((b) => {
    b.addEventListener('click', () => {
      sfx.play('click');
      const ally = c.allies.find((x) => x.id === b.dataset.recruit);
      appState.rosterTrial = { ally, qIndex: 0, answers: [] };
      renderRosterWorkspace();
    });
  });
  el.wsRoot.querySelectorAll('[data-equip]').forEach((b) => {
    b.addEventListener('click', async () => {
      const res = await api(`/rpg/noesis/campaigns/${c.campaign_id}/squad`, {
        method: 'POST',
        body: { ally_id: b.dataset.equip },
      });
      sfx.play('click');
      syncCampaign(res.campaign);
      showToast('已更新战斗支援学士！');
      renderRosterWorkspace();
    });
  });
  el.wsRoot.querySelectorAll('[data-unequip]').forEach((b) => {
    b.addEventListener('click', async () => {
      const res = await api(`/rpg/noesis/campaigns/${c.campaign_id}/squad`, {
        method: 'POST',
        body: { ally_id: null },
      });
      sfx.play('click');
      syncCampaign(res.campaign);
      renderRosterWorkspace();
    });
  });
}

/* --- 3. WEAKNESS RIFTS --- */
function renderRiftsWorkspace() {
  const c = appState.campaign;
  const rifts = c.weakness_rifts;
  let body = '';
  if (!rifts.length) {
    body = `
      <div style="text-align:center;padding:64px 20px;background:var(--surface-solid);border:1px solid var(--accent-border);" class="chamfer">
        <div style="font-size:36px;margin-bottom:10px;">✦</div>
        <h3 style="margin:0 0 8px;">当前智域清明，暂无错题心魔！</h3>
        <p style="color:var(--muted);font-size:14px;">战斗或修炼中答错的题目会自动汇集于此，重做答对可获双倍声望与熟练度加成。</p>
      </div>
    `;
  } else {
    const r = rifts[0];
    const q = r.question;
    body = `
      <div style="background:var(--surface-solid);border:1px solid var(--crimson);padding:24px;" class="chamfer">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <span class="chip crimson">心魔裂隙待净化：剩余 ${rifts.length} 道 | 《${r.topic}》</span>
          <span class="chip gold">${c.faction_id === 'arbiter' ? '裁决穹顶被动：双倍声望生效中' : '净化奖励：+40 声望 + 熟练度'}</span>
        </div>
        <p class="quiz-stem">${renderMath(q.prompt)}</p>
        <div class="options-grid" style="grid-template-columns:1fr;">
          ${q.options.map((opt, idx) => `
            <button class="opt-btn chamfer-sm" data-rift-opt="${idx}">
              <span class="opt-key">${idx + 1}</span><span>${renderMath(opt)}</span>
            </button>
          `).join('')}
        </div>
        <div style="margin-top:12px;font-size:13px;color:var(--muted);">💡 提示：${renderMath(q.hint)}</div>
      </div>
    `;
  }

  el.wsRoot.innerHTML = `
    ${wsHeader('WEAKNESS RIFTS // 心魔错题裂隙', '集中攻克薄弱环节，斩除心魔直接转化为宗门声望与战力')}
    ${body}
  `;
  bindWsCommonHeader();

  if (rifts.length) {
    const r = rifts[0];
    el.wsRoot.querySelectorAll('[data-rift-opt]').forEach((b) => {
      b.addEventListener('click', async () => {
        try {
          const res = await api(`/rpg/noesis/campaigns/${c.campaign_id}/rift-clear`, {
            method: 'POST',
            body: { rift_id: r.id, node_id: r.node_id, question_id: r.question_id, choice_index: Number(b.dataset.riftOpt) },
          });
          syncCampaign(res.campaign);
          if (res.result.cleared) {
            sfx.play('levelup');
            showToast(`心魔已斩除！声望 +${res.result.credits_gained}`);
          } else {
            sfx.play('wrong');
            showToast(`仍需巩固：${res.result.explanation}`);
          }
          renderRiftsWorkspace();
        } catch (e) { showToast(e.message); }
      });
    });
  }
}

/* --- 4. IMPORT ANY COURSE (UNIVERSAL LLM COMPILER + LIVE PROGRESS) --- */
function renderUploadWorkspace() {
  el.wsRoot.innerHTML = `
    ${wsHeader('COURSE COMPILER // 大模型全学科课程导入引擎', '支持物理/数学/AI/医学/历史/文学等任意课件、教材、讲义或试卷，实时编译 3D 星域与四段式秘籍')}
    <div style="background:var(--surface-solid);border:1px solid var(--accent-border);padding:28px;" class="chamfer">
      <div style="margin-bottom:16px;">
        <label style="display:block;font-size:13px;color:var(--muted);margin-bottom:6px;">自定义课程星域名称（可选）</label>
        <input id="ws-course-name" type="text" placeholder="例如：大学物理力学 / 临床医学内科学 / 线性代数 / 中国近代史"
          style="width:100%;padding:10px 14px;background:rgba(15,25,48,0.85);border:1px solid var(--accent-border);color:#fff;font-size:14px;" />
      </div>
      <label class="upload-box chamfer-sm" for="ws-file-input" style="display:block;">
        <div style="font-size:32px;color:var(--accent-bright);margin-bottom:8px;">↥</div>
        <div style="font-family:var(--display);font-size:18px;font-weight:900;margin-bottom:6px;">点击选择一份或多份课程资料</div>
        <div style="font-size:13px;color:var(--muted);">全面兼容 PDF / PPTX / DOCX / MD / TXT / PNG / JPG（含无答案习题卷与百页公式课件）</div>
        <input id="ws-file-input" type="file" multiple accept=".pdf,.pptx,.docx,.txt,.md,.png,.jpg,.jpeg" style="display:none;" />
      </label>
      <div id="ws-ingest-panel" class="ingest-panel hidden" style="margin-top:18px;"></div>
    </div>
  `;
  bindWsCommonHeader();

  el.wsRoot.querySelector('#ws-file-input').addEventListener('change', async (e) => {
    const files = [...(e.target.files || [])];
    if (!files.length || appState.ingestingBusy) return;
    const panelEl = el.wsRoot.querySelector('#ws-ingest-panel');
    const customTitle = el.wsRoot.querySelector('#ws-course-name').value.trim();
    appState.ingestingBusy = true;
    try {
      const created = await runNoesisCourseIngest(files, {
        factionId: appState.campaign.faction_id,
        courseTitle: customTitle || files[0].name.replace(/\.[^.]+$/, ''),
        panelEl,
      });
      sfx.play('levelup');
      appState.activeChapterId = null;
      syncCampaign(created);
      setTimeout(() => {
        setView('macro');
        stage3d.triggerAscendPulse();
        showToast(`新课程《${created.course_title}》导入成功：${created.chapters.length} 大星域 / ${created.stats.total_nodes} 个节点！`);
      }, 420);
    } catch (err) {
      sfx.play('wrong');
      showToast(`导入失败：${err.message}`);
    } finally {
      appState.ingestingBusy = false;
    }
  });
}

/* ===================== TACTICAL TURN-BASED BATTLE ARENA (SPINE2D + IMPACT FRAMES) ===================== */
async function launchBattle(chapterId, nodeId, mode = 'standard') {
  try {
    const res = await api(`/rpg/noesis/campaigns/${appState.campaign.campaign_id}/battle/start`, {
      method: 'POST',
      body: { chapter_id: chapterId, node_id: nodeId, mode },
    });
    appState.battleStep = 'select_action';
    appState.selectedAction = 'standard';
    appState.lastTurnEvents = null;
    playerSpine.play('idle');
    enemySpine.play('idle');
    syncCampaign(res.campaign);
    setView('battle');
    renderBattleHUD();
    renderBattleConsole();
  } catch (e) {
    showToast(e.message);
  }
}

function renderBattleHUD() {
  const c = appState.campaign;
  const b = c?.active_battle;
  if (!b) return;

  playerSpine.setCharacter(c.faction.portrait, c.faction.theme);
  playerSpine.setShield(b.player_shield > 0);
  el.battlePlayerImg.src = c.faction.portrait;
  el.battlePlayerName.textContent = `${c.faction.commander.split(' ')[0]} // ${c.faction.name}`;
  el.battlePlayerHpText.textContent = `${b.player_hp} / ${b.player_max_hp}`;
  const pPct = Math.max(0, (b.player_hp / b.player_max_hp) * 100);
  el.battlePlayerFill.style.width = `${pPct}%`;
  el.battlePlayerGhost.style.width = `${pPct}%`;

  if (c.equipped_ally_info) {
    el.battleAllyBadge.style.display = 'block';
    el.battleAllyImg.src = c.equipped_ally_info.portrait;
  } else {
    el.battleAllyBadge.style.display = 'none';
  }

  const pChips = [`<span class="chip">ATK ${c.stats.atk}</span>`];
  if (b.player_shield > 0) pChips.push(`<span class="chip gold">🛡 护盾 ${b.player_shield}</span>`);
  if (b.resonance > 0) pChips.push(`<span class="chip violet">共鸣 ×${b.resonance}</span>`);
  el.battlePlayerChips.innerHTML = pChips.join('');

  el.battleEnergyPips.innerHTML = Array.from({ length: b.max_energy || 4 }, (_, i) =>
    `<span class="energy-pip ${i < b.energy ? 'on' : ''}"></span>`
  ).join('');

  el.battleEnemyBox.classList.toggle('phase2', b.enemy_phase >= 2);
  enemySpine.setCharacter(b.enemy.portrait, b.enemy_phase >= 2 ? '#f5c56b' : '#f43f5e');
  enemySpine.setShield(b.enemy_shield > 0);
  el.battleEnemyImg.src = b.enemy.portrait;
  el.battleEnemyName.textContent = b.enemy.name;
  el.battleEnemyHpText.textContent = `${b.enemy_hp} / ${b.enemy_max_hp}`;
  const ePct = Math.max(0, (b.enemy_hp / b.enemy_max_hp) * 100);
  el.battleEnemyFill.style.width = `${ePct}%`;
  el.battleEnemyGhost.style.width = `${ePct}%`;

  const eChips = [];
  if (b.enemy_shield > 0) eChips.push(`<span class="chip gold">🛡 敌盾 ${b.enemy_shield}</span>`);
  if (b.enemy_phase >= 2) eChips.push(`<span class="chip crimson">⚡ PHASE 2 狂暴形态</span>`);
  else eChips.push(`<span class="chip">${b.current_question?.archetype || '战术交锋'}</span>`);
  el.battleEnemyChips.innerHTML = eChips.join('');

  el.battleIntentLabel.textContent = `${b.enemy_intent.label} — ${b.enemy_intent.desc}`;
  el.battleCombo.textContent = `COMBO x${b.combo}`;
  el.battleTurnBadge.textContent = `TURN ${b.turn}`;
}

function renderBattleConsole() {
  const c = appState.campaign;
  const b = c?.active_battle;
  if (!b) return;

  const f = c.faction;
  const ally = c.equipped_ally_info;

  if (appState.battleStep === 'select_action') {
    const canUlt = b.energy >= 2;
    const canAlly = Boolean(ally) && b.energy >= 1 && b.ally_cooldown <= 0;
    el.battleConsole.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
        <span style="font-family:var(--mono);font-size:11px;color:var(--accent-bright);font-weight:900;">
          PHASE 1 // 选择本回合战术指令（先定策略，再以知识破招）
        </span>
        <span style="font-size:12.5px;color:var(--muted);">快捷键：[Q] 常规 | [W] 壁垒 | [E] 学派战技 | [R] 学士协战</span>
      </div>
      <div class="tactical-actions-grid">
        <button class="tact-btn chamfer-sm" data-act="standard">
          <div class="tact-head"><span>[Q] STANDARD</span><span>+1 EN</span></div>
          <div class="tact-name">常规解析</div>
          <div class="tact-desc">标准攻击输出，稳定积攒能量与连击层数。</div>
        </button>
        <button class="tact-btn chamfer-sm" data-act="defend">
          <div class="tact-head"><span>[W] AEGIS GUARD</span><span>+1 EN</span></div>
          <div class="tact-name">逻辑壁垒</div>
          <div class="tact-desc">答对立即获得 <strong>+4 护盾</strong> 与半额伤害，专克敌方蓄力重击！</div>
        </button>
        <button class="tact-btn ult chamfer-sm" data-act="ultimate" ${canUlt ? '' : 'disabled'}>
          <div class="tact-head"><span>[E] ULTIMATE</span><span style="color:#fde68a;">消耗 2 EN</span></div>
          <div class="tact-name">${f.ultimate_name}</div>
          <div class="tact-desc">${(f.ultimate_desc.split('：')[1] || f.ultimate_desc).replace(/[）)]+$/, '')}</div>
        </button>
        <button class="tact-btn chamfer-sm" data-act="ally_assist" ${canAlly ? '' : 'disabled'}>
          <div class="tact-head"><span>[R] ALLY ASSIST</span><span>${ally ? (b.ally_cooldown > 0 ? `冷却 ${b.ally_cooldown} 回合` : '消耗 1 EN') : '未编队'}</span></div>
          <div class="tact-name">${ally ? `协战：${ally.talent_name}` : '学士协战（未装备）'}</div>
          <div class="tact-desc">${ally ? ally.assist_desc : '前往「学士招募编队」招募并上阵支援学士即可解锁！'}</div>
        </button>
      </div>
    `;
    el.battleConsole.querySelectorAll('[data-act]').forEach((btn) => {
      btn.addEventListener('click', () => chooseTacticalAction(btn.dataset.act));
    });
    return;
  }

  const q = appState.battleStep === 'turn_resolved' && appState.resolvedQuestion
    ? appState.resolvedQuestion
    : b.current_question;
  const ev = appState.lastTurnEvents;
  const actionLabels = {
    standard: '常规解析',
    defend: '逻辑壁垒 (+4 护盾)',
    ultimate: `学派战技 // ${f.ultimate_name}`,
    ally_assist: `学士协战 // ${ally?.talent_name || ''}`,
  };

  el.battleConsole.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        <span class="chip gold">已选指令：${actionLabels[appState.selectedAction]}</span>
        <span class="chip">${q.topic} // ${q.archetype}</span>
      </div>
      <div style="display:flex;gap:8px;">
        ${appState.battleStep === 'solve_question' ? `
          <button class="btn-cyber ghost chamfer-sm" id="btn-back-act" style="padding:4px 10px;font-size:12px;">重选指令</button>
          <button class="btn-cyber ghost chamfer-sm" id="btn-use-insight" style="padding:4px 10px;font-size:12px;">
            ${c.faction_id === 'lumina' && b.energy >= 1 && !b.insight_armed ? '全知透视（排错+直觉）' : '秘籍提示 [H]'}
          </button>
        ` : ''}
      </div>
    </div>
    ${b.insight_hint ? `<div style="margin-top:8px;padding:7px 12px;background:var(--accent-dim);border-left:3px solid var(--accent);font-size:13px;color:var(--accent-bright);">✦ 战术洞察：${renderMath(b.insight_hint)}</div>` : ''}
    <p class="quiz-stem">${renderMath(q.prompt)}</p>
    <div class="options-grid">
      ${q.options.map((opt, idx) => {
        const elim = (b.eliminated_indices || []).includes(idx);
        let cls = elim ? 'eliminated' : '';
        if (ev) {
          if (idx === ev.correct_index) cls = 'correct';
          else if (idx === appState.lastPickedChoice) cls = 'wrong';
        }
        return `<button class="opt-btn chamfer-sm ${cls}" data-b-opt="${idx}" ${ev || elim ? 'disabled' : ''}>
          <span class="opt-key">${idx + 1}</span>
          <span>${renderMath(opt)}</span>
        </button>`;
      }).join('')}
    </div>
    ${ev ? `
      <div class="feedback-bar">
        <div>
          <strong style="color:${ev.correct ? 'var(--emerald)' : '#fda4af'};">
            ${b.status === 'victory'
              ? `✦ 战斗胜利！${ev.rewards?.chapter_captured ? '成功占领本章节星域并解锁后续星域！' : ''}声望 +${ev.rewards?.credits || 0}`
              : b.status === 'defeat'
              ? '⚠ 护盾击穿，暂退整备（答错题目已自动收进心魔裂隙）'
              : ev.correct
              ? `✓ 指令命中！造成 ${ev.damage_dealt} 伤${ev.shield_gained ? ` | 护盾 +${ev.shield_gained}` : ''}${ev.healed ? ` | 生命 +${ev.healed}` : ''}`
              : `✗ 解析失误！承受 ${ev.player_damage_taken} 点反击伤害（已记入心魔裂隙）`}
          </strong>
          <div style="margin-top:3px;">${renderMath(ev.explanation)}</div>
        </div>
        <button class="btn-cyber gold chamfer-sm" id="btn-battle-continue" style="flex-shrink:0;">
          ${b.status === 'victory' ? '凯旋返回沙盘 →' : b.status === 'defeat' ? '前往智库整备 →' : '进入下一回合 →'}
        </button>
      </div>
    ` : ''}
  `;

  el.battleConsole.querySelector('#btn-back-act')?.addEventListener('click', () => {
    sfx.play('click');
    playerSpine.play('idle');
    appState.battleStep = 'select_action';
    renderBattleConsole();
  });

  el.battleConsole.querySelector('#btn-use-insight')?.addEventListener('click', async () => {
    try {
      const mode = c.faction_id === 'lumina' && b.energy >= 1 && !b.insight_armed ? 'omni_insight' : 'hint';
      const res = await api(`/rpg/noesis/campaigns/${c.campaign_id}/battle/insight`, {
        method: 'POST',
        body: { mode },
      });
      sfx.play('charge');
      playerSpine.play('charge');
      vfx2d.playChargeArray('player', c.faction.theme);
      syncCampaign(res.campaign);
      renderBattleHUD();
      renderBattleConsole();
    } catch (e) { showToast(e.message); }
  });

  el.battleConsole.querySelectorAll('[data-b-opt]').forEach((btn) => {
    btn.addEventListener('click', () => submitBattleChoice(Number(btn.dataset.bOpt)));
  });

  el.battleConsole.querySelector('#btn-battle-continue')?.addEventListener('click', () => {
    sfx.play('click');
    if (b.status === 'victory') {
      appState.campaign.active_battle = null;
      setView(appState.activeChapterId ? 'meso' : 'macro');
      showToast('捷报：战略进度已同步至 3D 沙盘！');
    } else if (b.status === 'defeat') {
      appState.campaign.active_battle = null;
      openWorkspace('rifts');
    } else {
      playerSpine.play('idle');
      enemySpine.play('idle');
      appState.battleStep = 'select_action';
      appState.lastTurnEvents = null;
      renderBattleHUD();
      renderBattleConsole();
    }
  });
}

function chooseTacticalAction(action) {
  sfx.play(action === 'ultimate' || action === 'ally_assist' ? 'charge' : 'click');
  appState.selectedAction = action;
  appState.battleStep = 'solve_question';
  const theme = appState.campaign.faction.theme;
  if (action === 'defend') {
    playerSpine.play('defend');
    vfx2d.playShieldDome('player', { color: theme, broken: false });
  } else {
    playerSpine.play('charge');
    if (action === 'ultimate' || action === 'ally_assist') {
      vfx2d.playChargeArray('player', theme);
    }
  }
  renderBattleConsole();
}

async function submitBattleChoice(choiceIdx) {
  const c = appState.campaign;
  appState.lastPickedChoice = choiceIdx;
  appState.resolvedQuestion = structuredClone(c.active_battle.current_question);
  const action = appState.selectedAction;

  vfx2d.playChargeArray('player', c.faction.theme);

  try {
    const res = await api(`/rpg/noesis/campaigns/${c.campaign_id}/battle/turn`, {
      method: 'POST',
      body: { action, choice_index: choiceIdx },
    });
    const ev = res.turn_events;
    appState.lastTurnEvents = ev;
    appState.battleStep = 'turn_resolved';

    res.campaign.active_battle = res.battle;
    syncCampaign(res.campaign);
    playMultiStageCombatFX(ev, res.campaign.faction.theme, res.battle);
    renderBattleHUD();
    renderBattleConsole();
  } catch (e) {
    showToast(e.message);
  }
}

/**
 * Synchronizes 2D Spine Skeletal Kinematics + Anime Impact Frames + Crescent Waves + 3D Camera Hit-Stop + Layered Audio
 */
function playMultiStageCombatFX(ev, themeColor, battle) {
  const isHeavy = ev.player_action === 'ultimate' || ev.damage_dealt >= 4;
  const combo = battle?.combo || 0;

  if (ev.cutin) {
    triggerCutin(ev.cutin);
  }

  if (ev.correct) {
    if (ev.shield_gained > 0) {
      sfx.play('shield');
      playerSpine.play('defend');
      vfx2d.playShieldDome('player', { color: themeColor, broken: false });
      spawnPopup(`+${ev.shield_gained} 护盾`, { side: 'player', cls: 'heal' });
    }
    if (ev.healed > 0) {
      vfx2d.playHealPulse('player', '#34d399');
      spawnPopup(`+${ev.healed} HP`, { side: 'player', cls: 'heal' });
    }
    if (ev.damage_dealt > 0) {
      // Spine dash-in cleave with neon afterimages!
      playerSpine.play(isHeavy ? 'ultimate' : 'attack');
      if (ev.player_action === 'ally_assist' || ev.player_action === 'ultimate') {
        vfx2d.playLaserBarrage('player', 'enemy', { color: isHeavy ? '#f5c56b' : themeColor, beams: isHeavy ? 5 : 3 });
      }
      // Exact blade contact moment (135ms into lunge)
      setTimeout(() => {
        sfx.play(isHeavy ? 'crit' : 'slash', combo);
        const freezeSec = isHeavy ? 0.068 : 0.036;
        playerSpine.freeze(freezeSec);
        enemySpine.play(battle?.status === 'victory' ? 'ko' : 'hit');
        enemySpine.freeze(freezeSec);

        vfx2d.playMultiSlash('enemy', {
          color: isHeavy ? '#fde68a' : themeColor,
          count: isHeavy ? 6 : 3,
          heavy: isHeavy,
        });
        stage3d.triggerCombatImpact({ heavy: isHeavy, isEnemy: false });
        pulseAnim(el.battleView, isHeavy ? 'rgb-shock' : 'recoil-r', 340);
        spawnPopup(isHeavy ? `-${ev.damage_dealt} CRIT!` : `-${ev.damage_dealt}`, {
          side: 'enemy',
          cls: isHeavy ? 'crit' : '',
        });
        if (ev.shield_broken) {
          vfx2d.playShieldDome('enemy', { color: '#f5c56b', broken: true });
        }
        if (battle?.status === 'victory') {
          setTimeout(() => playerSpine.play('victory'), 620);
        }
      }, 135);
    }
    if (ev.phase_changed) {
      setTimeout(() => {
        sfx.play('phase2');
        vfx2d.playPhaseOverdrive('enemy');
        stage3d.triggerCombatImpact({ heavy: true, phaseShift: true });
        pulseAnim(el.battleView, 'rgb-shock', 360);
        showToast('⚠ 首领进入第二阶段：护盾再生，意图全面狂暴化！');
      }, 440);
    }
  } else {
    // Enemy counter-strike Spine animation + impact!
    enemySpine.play('attack');
    setTimeout(() => {
      const blocked = ev.player_damage_taken <= 0;
      sfx.play(blocked ? 'shield' : 'enemy_hit');
      enemySpine.freeze(0.045);
      playerSpine.play(battle?.status === 'defeat' ? 'ko' : blocked ? 'defend' : 'hit');
      playerSpine.freeze(0.045);

      vfx2d.playMultiSlash('player', {
        color: '#f43f5e',
        count: 4,
        heavy: ev.player_damage_taken >= 4,
      });
      stage3d.triggerCombatImpact({ heavy: ev.player_damage_taken >= 4, isEnemy: true });
      pulseAnim(el.battleView, 'recoil-l', 320);

      if (!blocked) {
        spawnPopup(`-${ev.player_damage_taken}`, { side: 'player', cls: 'enemy' });
      } else {
        vfx2d.playShieldDome('player', { color: '#38bdf8', broken: false });
        spawnPopup('BLOCKED!', { side: 'player', cls: 'crit' });
      }
    }, 135);
  }
}

/* ===================== EVENT BINDINGS ===================== */
el.btnSrcBuiltin.addEventListener('click', () => {
  sfx.play('click');
  appState.ingestedCampaign = null;
  el.onboardIngestPanel.classList.add('hidden');
  el.onboardUploadStatus.textContent = '已选择：内置 AIE1903 全课程（6 大星域 36 知识点）';
});

el.onboardFileInput.addEventListener('change', async (e) => {
  const files = [...(e.target.files || [])];
  if (!files.length || appState.ingestingBusy) return;
  appState.ingestingBusy = true;
  el.btnLaunchCampaign.disabled = true;
  el.onboardUploadStatus.textContent = '';
  try {
    const camp = await runNoesisCourseIngest(files, {
      factionId: appState.selectedFaction,
      courseTitle: files[0].name.replace(/\.[^.]+$/, ''),
      panelEl: el.onboardIngestPanel,
    });
    appState.ingestedCampaign = camp;
    el.onboardUploadStatus.textContent = `✓ 已就绪：《${camp.course_title}》（${camp.chapters.length} 大星域 / ${camp.stats.total_nodes} 知识点）`;
    sfx.play('levelup');
  } catch (err) {
    sfx.play('wrong');
    el.onboardUploadStatus.textContent = `⚠ ${err.message}`;
  } finally {
    appState.ingestingBusy = false;
    el.btnLaunchCampaign.disabled = false;
  }
});

el.btnLaunchCampaign.addEventListener('click', async () => {
  if (appState.ingestingBusy) return;
  sfx.play('levelup');
  el.btnLaunchCampaign.disabled = true;
  el.btnLaunchCampaign.textContent = '正在接入智域星图...';
  try {
    let campaign = appState.ingestedCampaign;
    if (campaign) {
      if (campaign.faction_id !== appState.selectedFaction) {
        const sw = await api(`/rpg/noesis/campaigns/${campaign.campaign_id}/switch-faction`, {
          method: 'POST',
          body: { faction_id: appState.selectedFaction },
        });
        campaign = sw.campaign;
      }
    } else {
      campaign = await api('/rpg/noesis/campaigns', {
        method: 'POST',
        body: { faction_id: appState.selectedFaction, course_source: 'builtin' },
      });
    }
    appState.activeChapterId = null;
    syncCampaign(campaign);
    setView('macro');
    stage3d.triggerAscendPulse();
    showToast(`欢迎接入【${campaign.faction.name}】！点击任意发光星域可查看详情或下潜`);
  } catch (err) {
    showToast(err.message);
  } finally {
    el.btnLaunchCampaign.disabled = false;
    el.btnLaunchCampaign.textContent = '接入智域战略总图 →';
  }
});

el.btnBackMacro.addEventListener('click', () => {
  sfx.play('click');
  appState.activeChapterId = null;
  appState.inspectorTarget = null;
  el.mapInspector.classList.add('hidden');
  setView('macro');
});

el.directiveToggle.addEventListener('click', () => {
  sfx.play('click');
  const nextCollapsed = !el.directiveRail.classList.contains('collapsed');
  setDirectiveCollapsed(nextCollapsed);
  if (appState.view === 'macro' || appState.view === 'meso') {
    stage3d.setTier(appState.view, { inspectorOpen: Boolean(appState.inspectorTarget), directiveOpen: !nextCollapsed });
  }
});

el.mapDock.querySelectorAll('.dock-tab').forEach((btn) => {
  btn.addEventListener('click', () => {
    sfx.play('click');
    const key = btn.dataset.dock;
    if (key === 'macro') {
      appState.activeChapterId = null;
      appState.inspectorTarget = null;
      el.mapInspector.classList.add('hidden');
      setView('macro');
    } else {
      openWorkspace(key);
    }
  });
});

el.btnTopRifts.addEventListener('click', () => { sfx.play('click'); openWorkspace('rifts'); });
el.btnTopSfx.addEventListener('click', () => {
  sfx.enabled = !sfx.enabled;
  el.btnTopSfx.textContent = sfx.enabled ? 'SFX ON' : 'SFX OFF';
  if (sfx.enabled) sfx.play('click');
});
el.btnTopHome.addEventListener('click', () => {
  sfx.play('click');
  renderOnboarding();
  setView('onboarding');
});

el.btnBattleRetreat.addEventListener('click', async () => {
  sfx.play('click');
  try {
    const res = await api(`/rpg/noesis/campaigns/${appState.campaign.campaign_id}/battle/retreat`, { method: 'POST' });
    syncCampaign(res.campaign);
  } catch {}
  setView(appState.activeChapterId ? 'meso' : 'macro');
});

// Keyboard shortcuts in Battle
window.addEventListener('keydown', (e) => {
  if (appState.view !== 'battle' || !appState.campaign?.active_battle) return;
  const k = e.key.toLowerCase();
  if (k === 'escape') { el.btnBattleRetreat.click(); return; }

  if (appState.battleStep === 'select_action') {
    const map = { q: 'standard', w: 'defend', e: 'ultimate', r: 'ally_assist' };
    if (map[k]) {
      const btn = el.battleConsole.querySelector(`[data-act="${map[k]}"]`);
      if (btn && !btn.disabled) btn.click();
    }
  } else if (appState.battleStep === 'solve_question') {
    if (e.key >= '1' && e.key <= '4') {
      const btn = el.battleConsole.querySelector(`[data-b-opt="${Number(e.key) - 1}"]`);
      if (btn && !btn.disabled) btn.click();
    } else if (k === 'h') {
      el.battleConsole.querySelector('#btn-use-insight')?.click();
    }
  } else if (appState.battleStep === 'turn_resolved' && e.key === 'Enter') {
    el.battleConsole.querySelector('#btn-battle-continue')?.click();
  }
});

/* ===================== BOOTSTRAP ===================== */
async function boot() {
  try {
    appState.catalog = await api('/rpg/noesis/catalog');
    renderOnboarding();
    applyFactionTheme(appState.selectedFaction);

    const urlId = new URLSearchParams(window.location.search).get('campaign');
    if (urlId) {
      try {
        const saved = await api(`/rpg/noesis/campaigns/${encodeURIComponent(urlId)}`);
        syncCampaign(saved);
        setView(saved.active_battle ? 'battle' : 'macro');
        if (saved.active_battle) { renderBattleHUD(); renderBattleConsole(); }
        return;
      } catch {}
    }
    setView('onboarding');
  } catch (err) {
    showToast(`初始化失败：${err.message}`);
  }
}

boot();
