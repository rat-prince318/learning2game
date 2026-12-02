import * as THREE from './vendor/three.mjs';

/**
 * NOESIS MATRIX — Commercial-Grade Two-Tier 3D Orbital Engine
 * Supports 3 completely distinct Faction visual themes & custom 3D core architectures:
 *   - lumina  (预习流 · 启明先驱): Aurora Cyan + Floating Split Prism Core
 *   - axiom   (学习流 · 格物阵列): Royal Gold & Sapphire + Precision Nested Gyro-Astrolabe
 *   - arbiter (复习流 · 裁决穹顶): Crimson & Obsidian + Heavy Diamond Containment Reactor
 *
 * Supports 3 seamless camera & scene tiers:
 *   - macro   (课程战略总图): 6-12 Chapter Star-Sectors with orbital lanes, territory glow & invasion beacons
 *   - meso    (单章节知识拓扑): Camera smoothly dives down into the chosen chapter's 6-20 node facility network
 *   - battle  (战术对决星环擂台): Dramatic low-angle orbital arena with dynamic camera tracking, charge zoom & hit-stop shake
 */

const FACTION_THEMES = {
  lumina: {
    fog: 0x040b18,
    clear: 0x040b18,
    key: 0x38bdf8,
    rim: 0xa5f3fc,
    coreMain: 0x7dd3fc,
    coreEmissive: 0x0284c7,
    ringPrimary: 0x38bdf8,
    ringSecondary: 0xe0f2fe,
    deckTint: 0x08172b,
    accentHex: '#38bdf8',
  },
  axiom: {
    fog: 0x060916,
    clear: 0x060916,
    key: 0xf5c56b,
    rim: 0x38bdf8,
    coreMain: 0xfde68a,
    coreEmissive: 0xb45309,
    ringPrimary: 0xf5c56b,
    ringSecondary: 0x93c5fd,
    deckTint: 0x0b1328,
    accentHex: '#f5c56b',
  },
  arbiter: {
    fog: 0x0d050c,
    clear: 0x0d050c,
    key: 0xf43f5e,
    rim: 0xf5c56b,
    coreMain: 0xfb7185,
    coreEmissive: 0xbe123c,
    ringPrimary: 0xf43f5e,
    ringSecondary: 0xf5c56b,
    deckTint: 0x1a0b16,
    accentHex: '#f43f5e',
  },
};

export class NoesisStage3D {
  constructor(canvas, { onMacroHover, onMacroClick, onMesoHover, onMesoClick, onProjectUpdate }) {
    this.canvas = canvas;
    this.onMacroHover = onMacroHover || (() => {});
    this.onMacroClick = onMacroClick || (() => {});
    this.onMesoHover = onMesoHover || (() => {});
    this.onMesoClick = onMesoClick || (() => {});
    this.onProjectUpdate = onProjectUpdate || (() => {});

    this.factionId = 'lumina';
    this.tier = 'macro'; // 'macro' | 'meso' | 'battle' | 'overlay'
    this.inspectorOpen = false;
    this.chapters = [];
    this.mesoNodes = [];
    this.hoveredId = null;

    this.pointer = new THREE.Vector2(0, 0);
    this.pointerPx = { x: -9999, y: -9999 };
    this.startTime = performance.now() * 0.001;
    this.lastTime = this.startTime;

    this.camPosTarget = new THREE.Vector3(0, 8.2, 16.5);
    this.camLookTarget = new THREE.Vector3(0, 0.4, 0);
    this.camLookCurrent = new THREE.Vector3(0, 0.4, 0);
    this.shakeIntensity = 0;
    this.zoomPunch = 0;
    this.hitStopTimer = 0;

    this.macroGroups = new Map();
    this.mesoGroups = new Map();
    this.arcPulses = [];
    this.vfxEffects = [];

    this._m4 = new THREE.Matrix4();
    this._v3 = new THREE.Vector3();
    this._q = new THREE.Quaternion();
    this._s3 = new THREE.Vector3();

    this._initRenderer();
    this._initLights();
    this._buildStarfield();
    this._buildOrbitalDeck();
    this._buildFactionCore('lumina');

    this.macroRoot = new THREE.Group();
    this.scene.add(this.macroRoot);

    this.mesoRoot = new THREE.Group();
    this.mesoRoot.visible = false;
    this.scene.add(this.mesoRoot);

    this._bindEvents();
    this._resize();
    this._animate();
  }

  _initRenderer() {
    this.scene = new THREE.Scene();
    this.scene.fog = new THREE.Fog(0x040b18, 22, 76);

    this.camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.1, 200);
    this.camera.position.copy(this.camPosTarget);

    this.renderer = new THREE.WebGLRenderer({
      canvas: this.canvas,
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
    });
    this.renderer.setClearColor(0x040b18, 1);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
  }

  _initLights() {
    this.ambient = new THREE.AmbientLight(0x8bb8ff, 0.65);
    this.scene.add(this.ambient);

    this.hemi = new THREE.HemisphereLight(0x7dd3fc, 0x181330, 1.15);
    this.scene.add(this.hemi);

    this.keyLight = new THREE.DirectionalLight(0x38bdf8, 2.3);
    this.keyLight.position.set(10, 16, 12);
    this.scene.add(this.keyLight);

    this.rimLight = new THREE.DirectionalLight(0xf5c56b, 1.9);
    this.rimLight.position.set(-12, 9, -10);
    this.scene.add(this.rimLight);
  }

  setFactionTheme(factionId) {
    const t = FACTION_THEMES[factionId] || FACTION_THEMES.lumina;
    this.factionId = factionId;
    this.scene.fog.color.setHex(t.fog);
    this.renderer.setClearColor(t.clear, 1);
    this.keyLight.color.setHex(t.key);
    this.rimLight.color.setHex(t.rim);
    if (this.deckMainMat) this.deckMainMat.color.setHex(t.deckTint);
    if (this.deckRimMat) this.deckRimMat.color.setHex(t.ringPrimary);
    if (this.holoPlane) {
      const oldMap = this.holoPlane.material.map;
      this.holoPlane.material.map = this._makeHologramDeckTexture(t.accentHex);
      this.holoPlane.material.needsUpdate = true;
      if (oldMap) oldMap.dispose();
    }
    this._buildFactionCore(factionId);
  }

  _buildStarfield() {
    const count = 1100;
    const geo = new THREE.SphereGeometry(0.085, 4, 3);
    const mat = new THREE.MeshBasicMaterial({ color: 0xffffff });
    this.starfield = new THREE.InstancedMesh(geo, mat, count);
    const palette = [
      new THREE.Color(0xe2f2ff),
      new THREE.Color(0x7dd3fc),
      new THREE.Color(0xfde68a),
      new THREE.Color(0xc4b5fd),
      new THREE.Color(0xfda4af),
    ];

    for (let i = 0; i < count; i++) {
      const r = 28 + Math.random() * 68;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      const s = 0.45 + Math.random() * 1.45;
      this._v3.set(
        r * Math.sin(phi) * Math.cos(theta),
        r * Math.cos(phi) * 0.65 + 4,
        r * Math.sin(phi) * Math.sin(theta)
      );
      this._s3.setScalar(s);
      this._m4.compose(this._v3, this._q, this._s3);
      this.starfield.setMatrixAt(i, this._m4);
      this.starfield.setColorAt(i, palette[i % palette.length]);
    }
    this.starfield.instanceMatrix.needsUpdate = true;
    if (this.starfield.instanceColor) this.starfield.instanceColor.needsUpdate = true;
    this.scene.add(this.starfield);

    const dustCount = 150;
    this.dust = new THREE.InstancedMesh(
      new THREE.SphereGeometry(0.036, 4, 3),
      new THREE.MeshBasicMaterial({ color: 0xbae6fd, transparent: true, opacity: 0.65 }),
      dustCount
    );
    for (let i = 0; i < dustCount; i++) {
      this._v3.set((Math.random() - 0.5) * 26, Math.random() * 9 - 2, (Math.random() - 0.5) * 22);
      this._s3.setScalar(0.6 + Math.random() * 1.0);
      this._m4.compose(this._v3, this._q, this._s3);
      this.dust.setMatrixAt(i, this._m4);
    }
    this.dust.instanceMatrix.needsUpdate = true;
    this.scene.add(this.dust);
  }

  _makeHologramDeckTexture(accentHex = '#38bdf8') {
    const size = 1024;
    const c = document.createElement('canvas');
    c.width = size;
    c.height = size;
    const ctx = c.getContext('2d');
    const cx = size / 2;
    const cy = size / 2;
    ctx.clearRect(0, 0, size, size);

    const grad = ctx.createRadialGradient(cx, cy, 30, cx, cy, 495);
    grad.addColorStop(0, `${accentHex}38`);
    grad.addColorStop(0.5, `${accentHex}14`);
    grad.addColorStop(0.84, 'rgba(245, 197, 107, 0.08)');
    grad.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, size, size);

    const rings = [
      { r: 120, color: `${accentHex}aa`, w: 2.2, dash: [] },
      { r: 220, color: 'rgba(245, 197, 107, 0.55)', w: 1.8, dash: [16, 10] },
      { r: 330, color: `${accentHex}88`, w: 2.2, dash: [42, 12, 8, 12] },
      { r: 425, color: 'rgba(245, 197, 107, 0.72)', w: 2.6, dash: [] },
      { r: 478, color: `${accentHex}44`, w: 1.5, dash: [6, 10] },
    ];
    rings.forEach((rg) => {
      ctx.save();
      ctx.beginPath();
      ctx.setLineDash(rg.dash);
      ctx.strokeStyle = rg.color;
      ctx.lineWidth = rg.w;
      ctx.arc(cx, cy, rg.r, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    });

    for (let i = 0; i < 72; i++) {
      const a = (i / 72) * Math.PI * 2;
      const major = i % 6 === 0;
      ctx.beginPath();
      ctx.strokeStyle = major ? 'rgba(245, 197, 107, 0.88)' : `${accentHex}66`;
      ctx.lineWidth = major ? 3 : 1.4;
      ctx.moveTo(cx + Math.cos(a) * (major ? 404 : 416), cy + Math.sin(a) * (major ? 404 : 416));
      ctx.lineTo(cx + Math.cos(a) * 442, cy + Math.sin(a) * 442);
      ctx.stroke();
    }

    // Subtle sector radial spokes
    ctx.strokeStyle = `${accentHex}30`;
    ctx.lineWidth = 1.4;
    for (let k = 0; k < 6; k++) {
      const a = (k / 6) * Math.PI * 2;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * 120, cy + Math.sin(a) * 120);
      ctx.lineTo(cx + Math.cos(a) * 425, cy + Math.sin(a) * 425);
      ctx.stroke();
    }

    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  _buildOrbitalDeck() {
    this.deckGroup = new THREE.Group();
    this.deckGroup.position.y = -1.8;
    this.scene.add(this.deckGroup);

    this.deckMainMat = new THREE.MeshStandardMaterial({
      color: 0x08172b,
      metalness: 0.85,
      roughness: 0.24,
    });
    this.deckRimMat = new THREE.MeshStandardMaterial({
      color: 0x38bdf8,
      metalness: 0.88,
      roughness: 0.2,
      emissive: 0x0c4a6e,
      emissiveIntensity: 0.5,
    });

    const disc = new THREE.Mesh(new THREE.CylinderGeometry(9.8, 10.6, 0.4, 12), this.deckMainMat);
    disc.position.y = -0.22;
    this.deckGroup.add(disc);

    const subDisc = new THREE.Mesh(new THREE.CylinderGeometry(11.4, 10.6, 0.18, 24), this.deckMainMat);
    subDisc.position.y = -0.55;
    this.deckGroup.add(subDisc);

    const rimTorus = new THREE.Mesh(new THREE.TorusGeometry(10.1, 0.065, 12, 72), this.deckRimMat);
    rimTorus.rotation.x = Math.PI / 2;
    rimTorus.position.y = 0.02;
    this.deckGroup.add(rimTorus);

    this.holoPlane = new THREE.Mesh(
      new THREE.PlaneGeometry(22.5, 22.5),
      new THREE.MeshBasicMaterial({
        map: this._makeHologramDeckTexture('#38bdf8'),
        transparent: true,
        opacity: 0.94,
        depthWrite: false,
      })
    );
    this.holoPlane.rotation.x = -Math.PI / 2;
    this.holoPlane.position.y = 0.04;
    this.deckGroup.add(this.holoPlane);

    // Outer orbital monoliths
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2 + Math.PI / 8;
      const pylon = new THREE.Group();
      const body = new THREE.Mesh(new THREE.BoxGeometry(0.34, 2.7, 0.64), this.deckMainMat);
      const strip = new THREE.Mesh(new THREE.BoxGeometry(0.08, 2.0, 0.68), this.deckRimMat);
      pylon.add(body, strip);
      pylon.position.set(Math.cos(a) * 12.6, 0.6 + (i % 2) * 0.5, Math.sin(a) * 12.6);
      pylon.lookAt(0, 0.6, 0);
      this.deckGroup.add(pylon);
    }

    // Deep spatial grid below dais
    const pts = [];
    for (let v = -30; v <= 30; v += 3) {
      pts.push(-30, -2.5, v, 30, -2.5, v);
      pts.push(v, -2.5, -30, v, -2.5, 30);
    }
    const gGeo = new THREE.BufferGeometry();
    gGeo.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
    this.deckGroup.add(
      new THREE.LineSegments(gGeo, new THREE.LineBasicMaterial({ color: 0x162d4d, transparent: true, opacity: 0.36 }))
    );
  }

  /**
   * Builds a visually distinct 3D centerpiece architecture for each Faction!
   */
  _buildFactionCore(factionId) {
    if (this.coreGroup) {
      this.scene.remove(this.coreGroup);
    }
    const t = FACTION_THEMES[factionId] || FACTION_THEMES.lumina;
    this.coreGroup = new THREE.Group();
    this.coreGroup.position.set(0, 2.15, 0);
    this.scene.add(this.coreGroup);

    const matPrimary = new THREE.MeshStandardMaterial({
      color: t.ringPrimary,
      metalness: 0.88,
      roughness: 0.18,
      emissive: t.coreEmissive,
      emissiveIntensity: 0.45,
    });
    const matSecondary = new THREE.MeshStandardMaterial({
      color: t.ringSecondary,
      metalness: 0.9,
      roughness: 0.16,
    });
    const coreMat = new THREE.MeshStandardMaterial({
      color: t.coreMain,
      emissive: t.coreEmissive,
      emissiveIntensity: 1.15,
      metalness: 0.25,
      roughness: 0.12,
      transparent: true,
      opacity: 0.92,
    });

    this.gyroRings = [];

    if (factionId === 'lumina') {
      // Split Aurora Prism Spire + Twin Orbiting Halos
      const topPrism = new THREE.Mesh(new THREE.CylinderGeometry(0, 0.72, 1.35, 4), coreMat);
      topPrism.position.y = 0.72;
      const botPrism = new THREE.Mesh(new THREE.CylinderGeometry(0.72, 0, 1.35, 4), coreMat);
      botPrism.position.y = -0.72;
      this.coreMainMesh = new THREE.Group();
      this.coreMainMesh.add(topPrism, botPrism);
      this.coreGroup.add(this.coreMainMesh);

      this.coreCage = new THREE.Mesh(
        new THREE.SphereGeometry(1.55, 6, 4),
        new THREE.MeshBasicMaterial({ color: t.ringPrimary, wireframe: true, transparent: true, opacity: 0.45 })
      );
      this.coreGroup.add(this.coreCage);

      [
        { r: 2.15, tube: 0.042, mat: matPrimary, tiltX: 0.35, tiltZ: 0.18, speed: 0.44 },
        { r: 2.95, tube: 0.028, mat: matSecondary, tiltX: -0.55, tiltZ: 0.42, speed: -0.26 },
      ].forEach((cfg) => this._addGyroRing(cfg, t.ringPrimary, t.ringSecondary));
    } else if (factionId === 'axiom') {
      // Precision Nested Gold-Sapphire Astrolabe Matrix
      this.coreMainMesh = new THREE.Mesh(new THREE.SphereGeometry(0.88, 6, 4), coreMat);
      this.coreGroup.add(this.coreMainMesh);

      this.coreCage = new THREE.Mesh(
        new THREE.BoxGeometry(1.65, 1.65, 1.65),
        new THREE.MeshBasicMaterial({ color: t.ringPrimary, wireframe: true, transparent: true, opacity: 0.62 })
      );
      this.coreGroup.add(this.coreCage);

      [
        { r: 1.9, tube: 0.052, mat: matPrimary, tiltX: 0.55, tiltZ: 0.25, speed: 0.52 },
        { r: 2.55, tube: 0.036, mat: matSecondary, tiltX: -0.7, tiltZ: 0.55, speed: -0.34 },
        { r: 3.3, tube: 0.03, mat: matPrimary, tiltX: 0.2, tiltZ: -0.48, speed: 0.22 },
      ].forEach((cfg) => this._addGyroRing(cfg, t.ringPrimary, t.ringSecondary));
    } else {
      // Arbiter: Heavy Obsidian-Crimson Containment Reactor + Armored Blades
      this.coreMainMesh = new THREE.Mesh(new THREE.SphereGeometry(0.92, 4, 2), coreMat);
      this.coreMainMesh.scale.set(1.0, 1.35, 1.0);
      this.coreGroup.add(this.coreMainMesh);

      this.coreCage = new THREE.Group();
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2;
        const blade = new THREE.Mesh(new THREE.BoxGeometry(0.16, 2.2, 0.34), matPrimary);
        blade.position.set(Math.cos(a) * 1.45, 0, Math.sin(a) * 1.45);
        blade.lookAt(0, 0, 0);
        this.coreCage.add(blade);
      }
      this.coreGroup.add(this.coreCage);

      [
        { r: 2.2, tube: 0.06, mat: matPrimary, tiltX: 0.82, tiltZ: 0.15, speed: 0.62 },
        { r: 2.95, tube: 0.038, mat: matSecondary, tiltX: -0.82, tiltZ: -0.15, speed: -0.45 },
      ].forEach((cfg) => this._addGyroRing(cfg, t.ringPrimary, t.ringSecondary));
    }
  }

  _addGyroRing(cfg, c1, c2) {
    const holder = new THREE.Group();
    holder.rotation.set(cfg.tiltX, 0, cfg.tiltZ);
    holder.add(new THREE.Mesh(new THREE.TorusGeometry(cfg.r, cfg.tube, 12, 72), cfg.mat));
    for (let k = 0; k < 4; k++) {
      const ang = (k / 4) * Math.PI * 2;
      const pod = new THREE.Mesh(
        new THREE.SphereGeometry(0.1, 4, 2),
        new THREE.MeshBasicMaterial({ color: k % 2 === 0 ? c1 : c2 })
      );
      pod.position.set(Math.cos(ang) * cfg.r, Math.sin(ang) * cfg.r, 0);
      holder.add(pod);
    }
    holder.userData.speed = cfg.speed;
    this.gyroRings.push(holder);
    this.coreGroup.add(holder);
  }

  _clearGroup(group) {
    while (group.children.length > 0) {
      group.remove(group.children[0]);
    }
  }

  _quadBezier(p0, p1, p2, t, out = new THREE.Vector3()) {
    const u = 1 - t;
    out.set(
      u * u * p0.x + 2 * u * t * p1.x + t * t * p2.x,
      u * u * p0.y + 2 * u * t * p1.y + t * t * p2.y,
      u * u * p0.z + 2 * u * t * p1.z + t * t * p2.z
    );
    return out;
  }

  /**
   * Populate Macro Tier: 6-12 Chapter Strategic Star-Sectors arranged cleanly around the deck
   */
  setMacroChapters(chapters) {
    this.chapters = chapters || [];
    this._clearGroup(this.macroRoot);
    this.macroGroups.clear();
    this.arcPulses = this.arcPulses.filter((p) => p.tier !== 'macro');

    const count = this.chapters.length;
    const positions = new Map();

    this.chapters.forEach((ch, idx) => {
      // Arrange cleanly in a spacious elliptical orbital ring (never collides with center core)
      const angle = (idx / Math.max(1, count)) * Math.PI * 2 - Math.PI * 0.72;
      const rx = 6.2;
      const rz = 4.3;
      const pos = new THREE.Vector3(
        Math.cos(angle) * rx,
        0.25 + (idx % 2) * 0.55,
        Math.sin(angle) * rz
      );
      positions.set(ch.id, pos);

      const g = new THREE.Group();
      g.position.copy(pos);

      const palette = this._chapterPalette(ch.status, ch.invasion_active);

      // Multi-tiered fortress citadel base
      const base = new THREE.Mesh(
        new THREE.CylinderGeometry(0.82, 1.05, 0.34, 6),
        new THREE.MeshStandardMaterial({ color: 0x0d172e, metalness: 0.86, roughness: 0.22 })
      );
      base.position.y = -0.62;
      g.add(base);

      // Central chapter citadel spire
      const spireMat = new THREE.MeshStandardMaterial({
        color: palette.main,
        emissive: palette.emissive,
        emissiveIntensity: ch.status === 'locked' ? 0.22 : 1.05,
        metalness: 0.35,
        roughness: 0.14,
        transparent: true,
        opacity: ch.status === 'locked' ? 0.5 : 0.94,
      });
      const spire = new THREE.Mesh(new THREE.SphereGeometry(0.56, 4, 2), spireMat);
      spire.scale.set(0.82, 1.55, 0.82);
      spire.position.y = 0.28;
      g.add(spire);

      // Orbiting territory ring
      const halo = new THREE.Mesh(
        new THREE.TorusGeometry(1.08, 0.036, 10, 48),
        new THREE.MeshBasicMaterial({
          color: palette.accent,
          transparent: true,
          opacity: ch.status === 'locked' ? 0.24 : 0.86,
        })
      );
      halo.rotation.x = Math.PI / 2;
      halo.position.y = -0.35;
      g.add(halo);

      // Vertical beacon light pillar
      const beam = new THREE.Mesh(
        new THREE.CylinderGeometry(0.08, 0.62, 3.2, 12, 1, true),
        new THREE.MeshBasicMaterial({
          color: palette.main,
          transparent: true,
          opacity: ch.invasion_active ? 0.36 : ch.status === 'active' ? 0.22 : ch.status === 'captured' ? 0.14 : 0.04,
          side: THREE.DoubleSide,
          depthWrite: false,
        })
      );
      beam.position.y = 1.05;
      g.add(beam);

      g.userData = { id: ch.id, baseY: pos.y, spire, halo, hoverLerp: 0 };
      this.macroGroups.set(ch.id, g);
      this.macroRoot.add(g);
    });

    // Orbital lanes between prerequisite chapters
    this.chapters.forEach((ch) => {
      (ch.prereq_chapters || []).forEach((pid) => {
        const p0 = positions.get(pid);
        const p2 = positions.get(ch.id);
        if (!p0 || !p2) return;
        const mid = p0.clone().lerp(p2, 0.5);
        mid.y += 1.6;
        const pts = [];
        for (let i = 0; i <= 28; i++) {
          const v = this._quadBezier(p0, mid, p2, i / 28);
          pts.push(v.x, v.y, v.z);
        }
        const geo = new THREE.BufferGeometry();
        geo.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
        const active = ch.status !== 'locked';
        this.macroRoot.add(
          new THREE.Line(
            geo,
            new THREE.LineBasicMaterial({
              color: ch.status === 'captured' ? 0x38bdf8 : active ? 0xf5c56b : 0x334155,
              transparent: true,
              opacity: active ? 0.8 : 0.28,
            })
          )
        );
        if (active) {
          const pulse = new THREE.Mesh(
            new THREE.SphereGeometry(0.1, 6, 4),
            new THREE.MeshBasicMaterial({ color: ch.status === 'captured' ? 0x7dd3fc : 0xfde68a })
          );
          this.macroRoot.add(pulse);
          this.arcPulses.push({ tier: 'macro', mesh: pulse, p0, mid, p2, t: Math.random(), speed: 0.25 });
        }
      });
    });
  }

  /**
   * Populate Meso Tier: Single Chapter's 6-20 Knowledge Facility Nodes in 3D Topology
   */
  setMesoNodes(nodes) {
    this.mesoNodes = nodes || [];
    this._clearGroup(this.mesoRoot);
    this.mesoGroups.clear();
    this.arcPulses = this.arcPulses.filter((p) => p.tier !== 'meso');

    const positions = new Map();
    const count = this.mesoNodes.length;

    this.mesoNodes.forEach((nd, idx) => {
      // Use normalized pos2d [-1..1] if supplied, else clean 2-row topological spread
      let nx, nz;
      if (Array.isArray(nd.pos2d) && nd.pos2d.length === 2) {
        nx = nd.pos2d[0] * 5.8;
        nz = nd.pos2d[1] * 3.1;
      } else {
        const col = idx % Math.ceil(count / 2);
        const row = Math.floor(idx / Math.ceil(count / 2));
        nx = (col - (Math.ceil(count / 2) - 1) / 2) * 3.4;
        nz = (row - 0.5) * 3.4;
      }
      const pos = new THREE.Vector3(nx, nd.role === 'fortress' ? 0.75 : 0.2, nz);
      positions.set(nd.id, pos);

      const g = new THREE.Group();
      g.position.copy(pos);

      const pal = this._nodePalette(nd);
      const isBoss = nd.role === 'fortress';
      const base = new THREE.Mesh(
        new THREE.CylinderGeometry(isBoss ? 0.78 : 0.52, isBoss ? 0.95 : 0.64, 0.25, isBoss ? 8 : 6),
        new THREE.MeshStandardMaterial({ color: 0x0e1a33, metalness: 0.85, roughness: 0.22 })
      );
      base.position.y = -0.52;
      g.add(base);

      // Role-specific 3D silhouette: Beacon=Tall Prism, Mine=Cube Matrix, Drill=Twin Rings, Fortress=Crown Spire
      let core;
      const cMat = new THREE.MeshStandardMaterial({
        color: pal.main,
        emissive: pal.emissive,
        emissiveIntensity: nd.unlocked ? 1.0 : 0.22,
        metalness: 0.35,
        roughness: 0.16,
        transparent: true,
        opacity: nd.unlocked ? 0.94 : 0.48,
      });

      if (nd.role === 'mine') {
        core = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.62, 0.62), cMat);
        core.rotation.set(0.5, 0.5, 0.5);
      } else if (nd.role === 'fortress') {
        core = new THREE.Mesh(new THREE.SphereGeometry(0.58, 4, 2), cMat);
        core.scale.set(0.85, 1.65, 0.85);
      } else {
        core = new THREE.Mesh(new THREE.SphereGeometry(0.42, 4, 2), cMat);
        core.scale.set(0.75, 1.38, 0.75);
      }
      core.position.y = 0.24;
      g.add(core);

      const halo = new THREE.Mesh(
        new THREE.TorusGeometry(isBoss ? 0.98 : 0.7, 0.03, 10, 42),
        new THREE.MeshBasicMaterial({ color: pal.accent, transparent: true, opacity: nd.unlocked ? 0.82 : 0.22 })
      );
      halo.rotation.x = Math.PI / 2;
      halo.position.y = -0.3;
      g.add(halo);

      g.userData = { id: nd.id, baseY: pos.y, spire: core, halo, hoverLerp: 0 };
      this.mesoGroups.set(nd.id, g);
      this.mesoRoot.add(g);
    });

    // Prerequisite topology edges inside chapter
    this.mesoNodes.forEach((nd) => {
      (nd.prereq || []).forEach((pid) => {
        const p0 = positions.get(pid);
        const p2 = positions.get(nd.id);
        if (!p0 || !p2) return;
        const mid = p0.clone().lerp(p2, 0.5);
        mid.y += 1.0;
        const pts = [];
        for (let i = 0; i <= 24; i++) {
          const v = this._quadBezier(p0, mid, p2, i / 24);
          pts.push(v.x, v.y, v.z);
        }
        const geo = new THREE.BufferGeometry();
        geo.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
        this.mesoRoot.add(
          new THREE.Line(
            geo,
            new THREE.LineBasicMaterial({
              color: nd.role === 'fortress' ? 0xf43f5e : nd.unlocked ? 0x38bdf8 : 0x334155,
              transparent: true,
              opacity: nd.unlocked ? 0.75 : 0.28,
            })
          )
        );
        if (nd.unlocked) {
          const pulse = new THREE.Mesh(
            new THREE.SphereGeometry(0.075, 6, 4),
            new THREE.MeshBasicMaterial({ color: nd.role === 'fortress' ? 0xfda4af : 0x7dd3fc })
          );
          this.mesoRoot.add(pulse);
          this.arcPulses.push({ tier: 'meso', mesh: pulse, p0, mid, p2, t: Math.random(), speed: 0.34 });
        }
      });
    });
  }

  _chapterPalette(status, invasion) {
    if (invasion) return { main: 0xf43f5e, accent: 0xfef08a, emissive: 0xe11d48 };
    if (status === 'captured') return { main: 0x38bdf8, accent: 0xf5c56b, emissive: 0x0284c7 };
    if (status === 'active') return { main: 0xf5c56b, accent: 0xfef08a, emissive: 0xd97706 };
    return { main: 0x475569, accent: 0x64748b, emissive: 0x1e293b };
  }

  _nodePalette(nd) {
    if (nd.has_rift) return { main: 0xc084fc, accent: 0xf43f5e, emissive: 0x9333ea };
    if (nd.role === 'fortress') {
      return nd.cleared
        ? { main: 0x38bdf8, accent: 0xf5c56b, emissive: 0x0284c7 }
        : { main: 0xf43f5e, accent: 0xfda4af, emissive: 0xe11d48 };
    }
    if (nd.role === 'mine') return { main: 0xf5c56b, accent: 0xfef08a, emissive: 0xb45309 };
    if (nd.mastery >= 3) return { main: 0x34d399, accent: 0xa7f3d0, emissive: 0x059669 };
    if (nd.mastery >= 1) return { main: 0x38bdf8, accent: 0x7dd3fc, emissive: 0x0284c7 };
    return nd.unlocked
      ? { main: 0x93c5fd, accent: 0xe0f2fe, emissive: 0x2563eb }
      : { main: 0x475569, accent: 0x64748b, emissive: 0x1e293b };
  }

  setTier(tier, { inspectorOpen = false, directiveOpen = false } = {}) {
    this.tier = tier;
    this.inspectorOpen = inspectorOpen;
    this.directiveOpen = directiveOpen;
    this.hoveredId = null;

    this.macroRoot.visible = tier === 'macro';
    this.mesoRoot.visible = tier === 'meso';
    if (this.coreGroup) {
      this.coreGroup.visible = tier === 'macro' || tier === 'battle' || tier === 'overlay';
    }

    // Shift look-at dynamically so 3D beacons stay centered in the open safe zone!
    const shiftX = (inspectorOpen ? 2.2 : 0) - (directiveOpen ? 1.55 : 0);

    if (tier === 'macro') {
      this.camPosTarget.set(shiftX * 0.5, 8.8, 17.8);
      this.camLookTarget.set(shiftX, 0.3, 0);
    } else if (tier === 'meso') {
      this.camPosTarget.set(shiftX * 0.5, 7.8, 14.4);
      this.camLookTarget.set(shiftX, 0.1, 0.2);
    } else if (tier === 'battle') {
      this.camPosTarget.set(0, 2.35, 10.6);
      this.camLookTarget.set(0, 1.5, -1.2);
    } else {
      // Fullscreen Codex / Roster / Base overlay
      this.camPosTarget.set(-3.2, 3.6, 9.2);
      this.camLookTarget.set(0.5, 1.8, 0);
    }
  }

  /**
   * 3D Combat Camera & Impact Director (paired with high-FPS 2D Canvas VFX layer)
   */
  triggerCombatImpact({ heavy = false, isEnemy = false, phaseShift = false } = {}) {
    this.hitStopTimer = heavy || phaseShift ? 0.065 : 0.032; // Real 65ms Hit-Stop!
    this.shakeIntensity = phaseShift ? 0.45 : heavy ? 0.34 : 0.18;
    this.zoomPunch = phaseShift ? 2.1 : heavy ? 1.55 : 0.85;

    const color = phaseShift ? 0xf43f5e : isEnemy ? 0xf43f5e : heavy ? 0xf5c56b : 0x38bdf8;
    const center = isEnemy ? new THREE.Vector3(-3.6, 1.6, 2.2) : new THREE.Vector3(3.6, 1.9, 1.8);

    const count = heavy || phaseShift ? 80 : 45;
    const sparks = new THREE.InstancedMesh(
      new THREE.SphereGeometry(heavy ? 0.11 : 0.075, 4, 3),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 1 }),
      count
    );
    const states = [];
    for (let i = 0; i < count; i++) {
      states.push({
        p: center.clone(),
        v: new THREE.Vector3(
          (Math.random() - 0.5) * (heavy ? 18 : 11),
          (Math.random() - 0.25) * (heavy ? 14 : 9),
          (Math.random() - 0.5) * 11
        ),
        s: 0.6 + Math.random() * 1.25,
      });
    }
    this.scene.add(sparks);

    const ringMat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.92 });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.5, 0.07, 8, 36), ringMat);
    ring.position.copy(center);
    ring.lookAt(this.camera.position);
    this.scene.add(ring);

    this.vfxEffects.push({ age: 0, duration: 0.72, sparks, states, ring, ringMat });
  }

  triggerAscendPulse(colorHex = 0xf5c56b) {
    this.shakeIntensity = 0.15;
    const mat = new THREE.MeshBasicMaterial({ color: colorHex, transparent: true, opacity: 0.94 });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(1.9, 0.07, 10, 48), mat);
    ring.rotation.x = Math.PI / 2;
    ring.position.set(0, 0.6, 0);
    this.scene.add(ring);
    this.vfxEffects.push({ age: 0, duration: 0.9, ascendRing: ring, ascendMat: mat });
  }

  _bindEvents() {
    window.addEventListener('resize', () => this._resize());
    window.addEventListener('pointermove', (e) => {
      const rect = this.canvas.getBoundingClientRect();
      this.pointerPx.x = e.clientX - rect.left;
      this.pointerPx.y = e.clientY - rect.top;
      this.pointer.x = (this.pointerPx.x / rect.width) * 2 - 1;
      this.pointer.y = -(this.pointerPx.y / rect.height) * 2 + 1;
    });
    this.canvas.addEventListener('click', () => {
      if (!this.hoveredId) return;
      if (this.tier === 'macro') this.onMacroClick(this.hoveredId);
      else if (this.tier === 'meso') this.onMesoClick(this.hoveredId);
    });
  }

  _resize() {
    const w = window.innerWidth;
    const h = window.innerHeight;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h, false);
  }

  _projectInteractive() {
    if (this.tier !== 'macro' && this.tier !== 'meso') return;
    const map = this.tier === 'macro' ? this.macroGroups : this.mesoGroups;
    const w = window.innerWidth;
    const h = window.innerHeight;
    let closest = null;
    let bestDist = 64;
    const projected = [];

    map.forEach((g, id) => {
      const center = g.position.clone().project(this.camera);
      const labelPos = g.position.clone();
      labelPos.y += this.tier === 'macro' ? 1.48 : 1.18;
      labelPos.project(this.camera);

      if (center.z < 1) {
        const cx = (center.x * 0.5 + 0.5) * w;
        const cy = (-center.y * 0.5 + 0.5) * h;
        const d = Math.hypot(this.pointerPx.x - cx, this.pointerPx.y - cy);
        if (d < bestDist) {
          bestDist = d;
          closest = id;
        }
        // Clamp projected labels strictly inside Safe Area to guarantee ZERO overlap!
        const leftSafe = this.directiveOpen ? 395 : 120;
        const rightSafe = this.inspectorOpen ? w - 495 : w - 120;
        const topSafe = this.tier === 'meso' ? 148 : 112;
        const px = Math.max(leftSafe, Math.min(rightSafe, (labelPos.x * 0.5 + 0.5) * w));
        const py = Math.max(topSafe, Math.min(h - 115, (-labelPos.y * 0.5 + 0.5) * h));
        projected.push({ id, x: px, y: py, hovered: this.hoveredId === id });
      }
    });

    if (closest !== this.hoveredId) {
      this.hoveredId = closest;
      this.canvas.style.cursor = closest ? 'pointer' : 'default';
      if (this.tier === 'macro') this.onMacroHover(closest);
      else this.onMesoHover(closest);
    }
    this.onProjectUpdate(this.tier, projected);
  }

  _animate() {
    requestAnimationFrame(() => this._animate());
    const now = performance.now() * 0.001;
    const rawDt = Math.min(now - this.lastTime, 0.05);
    this.lastTime = now;

    // Real Hit-Stop pause for crisp commercial combat impact feel!
    if (this.hitStopTimer > 0) {
      this.hitStopTimer -= rawDt;
      if (this.shakeIntensity > 0.01) {
        this.camera.position.x += (Math.random() - 0.5) * this.shakeIntensity * 0.8;
        this.camera.position.y += (Math.random() - 0.5) * this.shakeIntensity * 0.8;
      }
      this.renderer.render(this.scene, this.camera);
      return;
    }

    const dt = rawDt;
    const t = now - this.startTime;

    this.starfield.rotation.y = t * 0.012;
    this.dust.rotation.y = -t * 0.025;
    if (this.holoPlane) this.holoPlane.rotation.z = t * 0.032;

    if (this.coreGroup && this.coreGroup.visible) {
      if (this.coreMainMesh) {
        this.coreMainMesh.rotation.y = t * 0.55;
        this.coreMainMesh.position.y = Math.sin(t * 1.8) * 0.12;
      }
      if (this.coreCage) {
        this.coreCage.rotation.y = -t * 0.34;
        this.coreCage.rotation.x = t * 0.16;
      }
      this.gyroRings.forEach((r) => { r.rotation.y += dt * r.userData.speed; });
    }

    const activeMap = this.tier === 'macro' ? this.macroGroups : this.mesoGroups;
    activeMap.forEach((g) => {
      const hvTarget = g.userData.id === this.hoveredId ? 1 : 0;
      g.userData.hoverLerp += (hvTarget - g.userData.hoverLerp) * Math.min(1, dt * 10);
      const hv = g.userData.hoverLerp;
      g.position.y = g.userData.baseY + Math.sin(t * 1.8 + g.position.x) * 0.11 + hv * 0.34;
      g.userData.spire.rotation.y += dt * (0.9 + hv * 2.5);
      g.userData.halo.rotation.z += dt * (0.65 + hv * 2.2);
      const sc = 1 + hv * 0.2;
      g.userData.halo.scale.set(sc, sc, 1);
    });

    this.arcPulses.forEach((p) => {
      if (p.tier !== this.tier) return;
      p.t = (p.t + dt * p.speed) % 1;
      this._quadBezier(p.p0, p.mid, p.p2, p.t, p.mesh.position);
    });

    for (let i = this.vfxEffects.length - 1; i >= 0; i--) {
      const fx = this.vfxEffects[i];
      fx.age += dt;
      const p = Math.min(1, fx.age / fx.duration);
      if (fx.sparks) {
        for (let k = 0; k < fx.states.length; k++) {
          const st = fx.states[k];
          st.p.addScaledVector(st.v, dt);
          st.v.multiplyScalar(0.92);
          this._s3.setScalar(st.s * Math.max(0.01, 1 - p));
          this._m4.compose(st.p, this._q, this._s3);
          fx.sparks.setMatrixAt(k, this._m4);
        }
        fx.sparks.instanceMatrix.needsUpdate = true;
        fx.sparks.material.opacity = Math.max(0, 1 - p);
      }
      if (fx.ring) {
        fx.ring.scale.setScalar(1 + p * 6.5);
        fx.ringMat.opacity = Math.max(0, (1 - p) * 0.9);
      }
      if (fx.ascendRing) {
        fx.ascendRing.position.y += dt * 3.8;
        fx.ascendRing.scale.setScalar(1 + p * 2.6);
        fx.ascendMat.opacity = Math.max(0, 1 - p);
      }
      if (p >= 1) {
        if (fx.sparks) { this.scene.remove(fx.sparks); fx.sparks.geometry.dispose(); fx.sparks.material.dispose(); }
        if (fx.ring) { this.scene.remove(fx.ring); fx.ring.geometry.dispose(); fx.ringMat.dispose(); }
        if (fx.ascendRing) { this.scene.remove(fx.ascendRing); fx.ascendRing.geometry.dispose(); fx.ascendMat.dispose(); }
        this.vfxEffects.splice(i, 1);
      }
    }

    const parallax = this.tier === 'battle' ? 0.35 : 0.72;
    const desired = this.camPosTarget.clone();
    desired.x += this.pointer.x * parallax;
    desired.y += this.pointer.y * (parallax * 0.42);
    desired.z -= this.zoomPunch;

    this.camera.position.lerp(desired, Math.min(1, dt * 4.8));
    this.camLookCurrent.lerp(this.camLookTarget, Math.min(1, dt * 5.2));

    if (this.shakeIntensity > 0.005) {
      this.camera.position.x += (Math.random() - 0.5) * this.shakeIntensity;
      this.camera.position.y += (Math.random() - 0.5) * this.shakeIntensity;
      this.shakeIntensity *= Math.pow(0.015, dt);
    } else {
      this.shakeIntensity = 0;
    }
    this.zoomPunch *= Math.pow(0.02, dt);

    this.camera.lookAt(this.camLookCurrent);
    this._projectInteractive();
    this.renderer.render(this.scene, this.camera);
  }
}
