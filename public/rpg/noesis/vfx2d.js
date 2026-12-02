/**
 * NOESIS MATRIX — High-FPS 2D Additive Combat VFX Engine
 * Delivers genuine multi-stage commercial anime RPG combat animations:
 * - Rotating geometric quantum charge arrays
 * - Multi-angle glowing Bezier energy sword slashes with hot white cores
 * - Homing multi-beam plasma barrages with impact shockwaves
 * - Hexagonal shield domes & shattering glass-shard barrier break FX
 * - Boss Phase-2 Overdrive crimson shockwave nova
 */
export class CombatVFX2D {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.effects = [];
    this.particles = [];
    this.flashAlpha = 0;
    this.flashColor = '#ffffff';
    this.lastTime = performance.now() * 0.001;

    this._resize();
    window.addEventListener('resize', () => this._resize());
    this._loop();
  }

  _resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.w = window.innerWidth;
    this.h = window.innerHeight;
    this.canvas.width = Math.floor(this.w * dpr);
    this.canvas.height = Math.floor(this.h * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  _anchor(side) {
    return {
      x: side === 'enemy' ? this.w * 0.74 : this.w * 0.26,
      y: this.h * 0.34,
    };
  }

  /**
   * 1. Pre-strike geometric quantum charge array + converging particles
   */
  playChargeArray(side, color = '#38bdf8') {
    const pos = this._anchor(side);
    this.effects.push({
      kind: 'charge',
      x: pos.x,
      y: pos.y,
      color,
      age: 0,
      duration: 0.42,
    });
    for (let i = 0; i < 26; i++) {
      const a = Math.random() * Math.PI * 2;
      const dist = 120 + Math.random() * 140;
      this.particles.push({
        x: pos.x + Math.cos(a) * dist,
        y: pos.y + Math.sin(a) * dist,
        vx: -Math.cos(a) * (dist / 0.32),
        vy: -Math.sin(a) * (dist / 0.32),
        size: 2 + Math.random() * 3.5,
        color,
        age: 0,
        life: 0.34,
        drag: 0.98,
      });
    }
  }

  /**
   * 2. Multi-stage curved Bezier energy sword slashes + spark shower
   */
  playMultiSlash(targetSide, { color = '#38bdf8', count = 3, heavy = false } = {}) {
    const pos = this._anchor(targetSide);
    if (heavy) {
      this.flashColor = color;
      this.flashAlpha = 0.28;
    }
    for (let i = 0; i < count; i++) {
      const delay = i * 0.075;
      const angle = (Math.random() - 0.5) * 1.9 + (i % 2 === 0 ? -0.55 : 0.65);
      const len = (heavy ? 240 : 175) + Math.random() * 60;
      this.effects.push({
        kind: 'slash',
        x: pos.x + (Math.random() - 0.5) * 70,
        y: pos.y + (Math.random() - 0.5) * 65,
        angle,
        len,
        bend: (Math.random() - 0.5) * 95,
        color,
        width: heavy ? 11 : 7,
        age: -delay,
        duration: 0.36,
      });
    }
    this._burstSparks(pos.x, pos.y, color, heavy ? 54 : 30, heavy ? 780 : 520);
    this.effects.push({
      kind: 'shockwave',
      x: pos.x,
      y: pos.y,
      maxR: heavy ? 220 : 140,
      color,
      age: 0,
      duration: 0.45,
    });
  }

  /**
   * 3. Homing curved quantum energy bolts (great for Ally Assist & Axiom Overdrive!)
   */
  playLaserBarrage(fromSide, toSide, { color = '#f5c56b', beams = 4 } = {}) {
    const from = this._anchor(fromSide);
    const to = this._anchor(toSide);
    for (let i = 0; i < beams; i++) {
      const delay = i * 0.055;
      const midX = (from.x + to.x) * 0.5 + (Math.random() - 0.5) * 120;
      const midY = Math.min(from.y, to.y) - 90 - Math.random() * 140 + i * 35;
      this.effects.push({
        kind: 'bolt',
        x0: from.x,
        y0: from.y + (Math.random() - 0.5) * 60,
        cx: midX,
        cy: midY,
        x1: to.x + (Math.random() - 0.5) * 50,
        y1: to.y + (Math.random() - 0.5) * 50,
        color,
        age: -delay,
        duration: 0.42,
      });
    }
    setTimeout(() => {
      this._burstSparks(to.x, to.y, color, 46, 680);
      this.effects.push({
        kind: 'shockwave',
        x: to.x,
        y: to.y,
        maxR: 190,
        color,
        age: 0,
        duration: 0.42,
      });
    }, 180);
  }

  /**
   * 4. Hexagonal energy shield dome or shatter explosion
   */
  playShieldDome(side, { color = '#38bdf8', broken = false } = {}) {
    const pos = this._anchor(side);
    if (!broken) {
      this.effects.push({
        kind: 'shield',
        x: pos.x,
        y: pos.y,
        color,
        age: 0,
        duration: 0.65,
      });
    } else {
      this.flashColor = '#fde68a';
      this.flashAlpha = 0.24;
      for (let i = 0; i < 24; i++) {
        const a = (i / 24) * Math.PI * 2 + Math.random() * 0.2;
        const spd = 220 + Math.random() * 440;
        this.particles.push({
          x: pos.x + Math.cos(a) * 55,
          y: pos.y + Math.sin(a) * 55,
          vx: Math.cos(a) * spd,
          vy: Math.sin(a) * spd - 60,
          size: 7 + Math.random() * 8,
          shape: 'hex',
          rot: Math.random() * Math.PI,
          vrot: (Math.random() - 0.5) * 12,
          color,
          age: 0,
          life: 0.65,
          drag: 0.94,
        });
      }
      this.effects.push({
        kind: 'shockwave',
        x: pos.x,
        y: pos.y,
        maxR: 210,
        color: '#fde68a',
        age: 0,
        duration: 0.48,
      });
    }
  }

  /**
   * 5. Boss Phase-2 Overdrive Nova
   */
  playPhaseOverdrive(side = 'enemy') {
    const pos = this._anchor(side);
    this.flashColor = '#f43f5e';
    this.flashAlpha = 0.36;
    [0, 0.12, 0.24].forEach((delay, idx) => {
      this.effects.push({
        kind: 'shockwave',
        x: pos.x,
        y: pos.y,
        maxR: 240 + idx * 80,
        color: idx === 1 ? '#fde68a' : '#f43f5e',
        age: -delay,
        duration: 0.6,
      });
    });
    this._burstSparks(pos.x, pos.y, '#f43f5e', 75, 860);
  }

  /**
   * 6. Heal / Restorative Pulse
   */
  playHealPulse(side = 'player', color = '#34d399') {
    const pos = this._anchor(side);
    this.effects.push({
      kind: 'shield',
      x: pos.x,
      y: pos.y,
      color,
      age: 0,
      duration: 0.58,
    });
    for (let i = 0; i < 28; i++) {
      this.particles.push({
        x: pos.x + (Math.random() - 0.5) * 140,
        y: pos.y + 80 + Math.random() * 40,
        vx: (Math.random() - 0.5) * 45,
        vy: -(160 + Math.random() * 220),
        size: 3 + Math.random() * 4,
        color,
        age: 0,
        life: 0.72,
        drag: 0.97,
      });
    }
  }

  _burstSparks(x, y, color, count, speed) {
    for (let i = 0; i < count; i++) {
      const a = Math.random() * Math.PI * 2;
      const spd = (0.25 + Math.random() * 0.75) * speed;
      this.particles.push({
        x,
        y,
        vx: Math.cos(a) * spd,
        vy: Math.sin(a) * spd,
        size: 2.2 + Math.random() * 4.2,
        color: i % 4 === 0 ? '#ffffff' : color,
        age: 0,
        life: 0.35 + Math.random() * 0.38,
        drag: 0.91,
      });
    }
  }

  _drawHex(ctx, x, y, r, rot = 0) {
    ctx.beginPath();
    for (let i = 0; i < 6; i++) {
      const a = rot + (i / 6) * Math.PI * 2;
      const px = x + Math.cos(a) * r;
      const py = y + Math.sin(a) * r;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.closePath();
  }

  _loop() {
    requestAnimationFrame(() => this._loop());
    const now = performance.now() * 0.001;
    const dt = Math.min(now - this.lastTime, 0.05);
    this.lastTime = now;

    const ctx = this.ctx;
    ctx.clearRect(0, 0, this.w, this.h);

    if (this.flashAlpha > 0.005) {
      ctx.save();
      ctx.fillStyle = this.flashColor;
      ctx.globalAlpha = this.flashAlpha;
      ctx.fillRect(0, 0, this.w, this.h);
      ctx.restore();
      this.flashAlpha *= Math.pow(0.015, dt);
    }

    ctx.save();
    ctx.globalCompositeOperation = 'lighter';

    // Render effects
    for (let i = this.effects.length - 1; i >= 0; i--) {
      const ef = this.effects[i];
      ef.age += dt;
      if (ef.age < 0) continue;
      const p = Math.min(1, ef.age / ef.duration);

      if (ef.kind === 'charge') {
        const r = 45 + (1 - p) * 95;
        ctx.save();
        ctx.translate(ef.x, ef.y);
        ctx.rotate(p * 3.2);
        ctx.strokeStyle = ef.color;
        ctx.globalAlpha = Math.sin(p * Math.PI) * 0.9;
        ctx.lineWidth = 2.5;
        this._drawHex(ctx, 0, 0, r, 0);
        ctx.stroke();
        this._drawHex(ctx, 0, 0, r * 0.68, Math.PI / 6);
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(0, 0, r * 1.15, 0, Math.PI * 2);
        ctx.setLineDash([16, 10]);
        ctx.stroke();
        ctx.restore();
      } else if (ef.kind === 'slash') {
        const alpha = p < 0.25 ? p / 0.25 : 1 - (p - 0.25) / 0.75;
        const sweep = Math.min(1, p * 2.8);
        ctx.save();
        ctx.translate(ef.x, ef.y);
        ctx.rotate(ef.angle);
        ctx.lineCap = 'round';

        const x0 = -ef.len * 0.5;
        const x1 = -ef.len * 0.5 + ef.len * sweep;
        const cx = 0;
        const cy = ef.bend;

        // Outer neon glow
        ctx.globalAlpha = alpha * 0.85;
        ctx.strokeStyle = ef.color;
        ctx.shadowColor = ef.color;
        ctx.shadowBlur = 24;
        ctx.lineWidth = ef.width * (1.2 - p * 0.6);
        ctx.beginPath();
        ctx.moveTo(x0, 0);
        ctx.quadraticCurveTo(cx, cy, x1, 0);
        ctx.stroke();

        // Blinding white-hot core
        ctx.globalAlpha = alpha;
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = Math.max(1.5, ef.width * 0.36 * (1 - p * 0.5));
        ctx.beginPath();
        ctx.moveTo(x0, 0);
        ctx.quadraticCurveTo(cx, cy, x1, 0);
        ctx.stroke();
        ctx.restore();
      } else if (ef.kind === 'bolt') {
        const tHead = Math.min(1, p * 1.45);
        const tTail = Math.max(0, tHead - 0.42);
        ctx.save();
        ctx.strokeStyle = ef.color;
        ctx.shadowColor = ef.color;
        ctx.shadowBlur = 18;
        ctx.lineWidth = 6 * (1 - p * 0.5);
        ctx.lineCap = 'round';
        ctx.globalAlpha = 1 - p * 0.6;
        ctx.beginPath();
        for (let s = 0; s <= 16; s++) {
          const t = tTail + (tHead - tTail) * (s / 16);
          const u = 1 - t;
          const bx = u * u * ef.x0 + 2 * u * t * ef.cx + t * t * ef.x1;
          const by = u * u * ef.y0 + 2 * u * t * ef.cy + t * t * ef.y1;
          if (s === 0) ctx.moveTo(bx, by);
          else ctx.lineTo(bx, by);
        }
        ctx.stroke();
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.restore();
      } else if (ef.kind === 'shockwave') {
        const r = 18 + ef.maxR * (1 - Math.pow(1 - p, 3));
        ctx.save();
        ctx.strokeStyle = ef.color;
        ctx.globalAlpha = (1 - p) * 0.92;
        ctx.lineWidth = Math.max(1.5, 9 * (1 - p));
        ctx.beginPath();
        ctx.arc(ef.x, ef.y, r, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      } else if (ef.kind === 'shield') {
        const r = 90 + Math.sin(p * Math.PI) * 32;
        ctx.save();
        ctx.strokeStyle = ef.color;
        ctx.fillStyle = ef.color;
        ctx.globalAlpha = Math.sin(p * Math.PI) * 0.22;
        this._drawHex(ctx, ef.x, ef.y, r, p * 0.6);
        ctx.fill();
        ctx.globalAlpha = Math.sin(p * Math.PI) * 0.95;
        ctx.lineWidth = 3;
        ctx.stroke();
        this._drawHex(ctx, ef.x, ef.y, r * 0.78, -p * 0.6);
        ctx.lineWidth = 1.5;
        ctx.stroke();
        ctx.restore();
      }

      if (p >= 1) this.effects.splice(i, 1);
    }

    // Render particles
    for (let i = this.particles.length - 1; i >= 0; i--) {
      const pt = this.particles[i];
      pt.age += dt;
      if (pt.age >= pt.life) {
        this.particles.splice(i, 1);
        continue;
      }
      pt.x += pt.vx * dt;
      pt.y += pt.vy * dt;
      pt.vx *= Math.pow(pt.drag, dt * 60);
      pt.vy *= Math.pow(pt.drag, dt * 60);
      const alpha = 1 - pt.age / pt.life;

      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.fillStyle = pt.color;
      if (pt.shape === 'hex') {
        pt.rot += pt.vrot * dt;
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 1.2;
        this._drawHex(ctx, pt.x, pt.y, pt.size, pt.rot);
        ctx.fill();
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, pt.size * (0.4 + alpha * 0.6), 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }

    ctx.restore();
  }
}
