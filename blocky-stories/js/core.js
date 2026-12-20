/* core.js
 * Namespace, math helpers, cached block builders (geometry + materials),
 * and the small task / routine system that runs story scripts.
 */
(function () {
  'use strict';
  if (!window.THREE) {
    throw new Error('Three.js did not load. Check your connection and reload the page.');
  }
  const T = THREE;
  const B = (window.Blocky = {});

  /* ---------- math ---------- */
  B.RAD = Math.PI / 180;
  B.clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  B.lerp = (a, b, t) => a + (b - a) * t;
  B.damp = (a, b, k, dt) => a + (b - a) * (1 - Math.exp(-k * dt));
  B.angleDiff = (a, b) => {
    let d = (b - a) % (Math.PI * 2);
    if (d > Math.PI) d -= Math.PI * 2;
    if (d < -Math.PI) d += Math.PI * 2;
    return d;
  };
  B.ease = {
    linear: (t) => t,
    in: (t) => t * t,
    out: (t) => 1 - (1 - t) * (1 - t),
    inOut: (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2),
    cubicIn: (t) => t * t * t,
    cubicOut: (t) => 1 - Math.pow(1 - t, 3),
    cubicInOut: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
    sine: (t) => 0.5 - 0.5 * Math.cos(Math.PI * t),
  };
  B.rng = function (seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };
  // Smooth 2D value noise, deterministic for a seed.
  B.noise2 = function (x, z, seed) {
    seed = seed || 1;
    const h = (ix, iz) => {
      let n = (ix * 374761393 + iz * 668265263 + seed * 144665) | 0;
      n = (n ^ (n >>> 13)) * 1274126177;
      return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
    };
    const x0 = Math.floor(x), z0 = Math.floor(z);
    const fx = x - x0, fz = z - z0;
    const sx = fx * fx * (3 - 2 * fx), sz = fz * fz * (3 - 2 * fz);
    const a = h(x0, z0), b = h(x0 + 1, z0), c = h(x0, z0 + 1), d = h(x0 + 1, z0 + 1);
    return B.lerp(B.lerp(a, b, sx), B.lerp(c, d, sx), sz);
  };
  B.fbm = function (x, z, seed, oct) {
    let v = 0, amp = 0.5, f = 1;
    for (let i = 0; i < (oct || 3); i++) {
      v += amp * B.noise2(x * f, z * f, (seed || 1) + i * 17);
      amp *= 0.5;
      f *= 2;
    }
    return v;
  };

  /* Accepts [x,z], [x,y,z], Vector3, Object3D or an Actor and returns a Vector3 (world). */
  B.toVec = function (p, out) {
    out = out || new T.Vector3();
    if (!p) return out.set(0, 0, 0);
    if (p.isVector3) return out.copy(p);
    if (p.root && p.root.isObject3D) {
      p.root.updateWorldMatrix(true, false);
      return p.root.getWorldPosition(out);
    }
    if (p.isObject3D) {
      p.updateWorldMatrix(true, false);
      return p.getWorldPosition(out);
    }
    if (p.length === 2) return out.set(p[0], 0, p[1]);
    return out.set(p[0], p[1], p[2]);
  };

  /* ---------- cached geometry & materials ---------- */
  const geos = new Map();
  const mats = new Map();
  function cached(key, make) {
    let g = geos.get(key);
    if (!g) {
      g = make();
      g.userData.shared = true;
      geos.set(key, g);
    }
    return g;
  }
  function flat(g) {
    const n = g.toNonIndexed();
    n.computeVertexNormals();
    g.dispose();
    return n;
  }
  B.boxGeo = (w, h, d) => cached('b' + [w, h, d], () => new T.BoxGeometry(w, h, d));
  B.cylGeo = (rt, rb, h, seg) =>
    cached('c' + [rt, rb, h, seg], () => flat(new T.CylinderGeometry(rt, rb, h, seg)));
  B.sphereGeo = (r, ws, hs) =>
    cached('s' + [r, ws, hs], () => flat(new T.SphereGeometry(r, ws, hs)));

  B.mat = function (color, o) {
    o = o || {};
    const key = [color, o.shiny || 0, o.emissive || '', o.opacity == null ? 1 : o.opacity, o.unlit ? 1 : 0, o.double ? 1 : 0].join('|');
    let m = mats.get(key);
    if (m) return m;
    const p = { color: new T.Color(color) };
    if (o.opacity != null && o.opacity < 1) {
      p.transparent = true;
      p.opacity = o.opacity;
      p.depthWrite = false;
    }
    if (o.double) p.side = T.DoubleSide;
    if (o.unlit) {
      m = new T.MeshBasicMaterial(p);
    } else if (o.shiny) {
      p.shininess = typeof o.shiny === 'number' ? o.shiny : 70;
      p.specular = new T.Color(0x666666);
      if (o.emissive) p.emissive = new T.Color(o.emissive);
      m = new T.MeshPhongMaterial(p);
    } else {
      if (o.emissive) p.emissive = new T.Color(o.emissive);
      m = new T.MeshLambertMaterial(p);
    }
    m.userData.shared = true;
    mats.set(key, m);
    return m;
  };

  function applyOpts(m, o) {
    if (!o) return m;
    if (o.x != null) m.position.x = o.x;
    if (o.y != null) m.position.y = o.y;
    if (o.z != null) m.position.z = o.z;
    if (o.rx) m.rotation.x = o.rx * B.RAD;
    if (o.ry) m.rotation.y = o.ry * B.RAD;
    if (o.rz) m.rotation.z = o.rz * B.RAD;
    if (o.scale != null) {
      if (typeof o.scale === 'number') m.scale.setScalar(o.scale);
      else m.scale.set(o.scale[0], o.scale[1], o.scale[2]);
    }
    if (o.name) m.name = o.name;
    if (m.isMesh) {
      m.castShadow = o.cast !== false;
      m.receiveShadow = o.receive !== false;
    }
    return m;
  }
  B.mesh = (geo, mat, o) => applyOpts(new T.Mesh(geo, mat), o);
  B.box = (w, h, d, color, o) => B.mesh(B.boxGeo(w, h, d), B.mat(color, o), o);
  B.cyl = (rTop, rBottom, h, color, o) =>
    B.mesh(B.cylGeo(rTop, rBottom, h, (o && o.seg) || 12), B.mat(color, o), o);
  B.sphere = (r, color, o) =>
    B.mesh(B.sphereGeo(r, (o && o.ws) || 12, (o && o.hs) || 8), B.mat(color, o), o);
  B.group = function (children, o) {
    const g = new T.Group();
    (children || []).forEach((c) => c && g.add(c));
    return applyOpts(g, o);
  };

  B.dispose = function (root) {
    root.traverse((o) => {
      if (o.geometry && !o.geometry.userData.shared) o.geometry.dispose();
      const ms = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
      ms.forEach((m) => {
        if (m.userData.shared) return;
        if (m.map && !m.map.userData.shared) m.map.dispose();
        m.dispose();
      });
    });
  };

  /* Canvas texture helpers */
  B.canvasTex = function (w, h, draw, opts) {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    draw(c.getContext('2d'), w, h);
    const t = new T.CanvasTexture(c);
    t.userData = {}; // r128 textures have no userData by default
    t.anisotropy = 4;
    if (opts && opts.nearest) {
      t.magFilter = T.NearestFilter;
      t.minFilter = T.NearestMipmapLinearFilter;
    }
    if (opts && opts.repeat) t.wrapS = t.wrapT = T.RepeatWrapping;
    return t;
  };

  /* A flat sign (self-lit) with text. Returns a thin box mesh. */
  B.sign = function (text, w, h, o) {
    o = o || {};
    const bg = o.bg || '#1d2433', fg = o.fg || '#f5f1e6';
    const lines = String(text).split('\n');
    const px = o.px || 128;
    const tex = B.canvasTex(Math.round(w * px), Math.round(h * px), (ctx, cw, ch) => {
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, cw, ch);
      if (o.border) {
        ctx.strokeStyle = o.border;
        ctx.lineWidth = Math.max(4, cw * 0.012);
        ctx.strokeRect(ctx.lineWidth, ctx.lineWidth, cw - ctx.lineWidth * 2, ch - ctx.lineWidth * 2);
      }
      ctx.fillStyle = fg;
      ctx.textAlign = o.align || 'center';
      ctx.textBaseline = 'middle';
      const fs = Math.min(ch / (lines.length + 0.6), cw / (Math.max(...lines.map((l) => l.length)) * 0.62 + 1));
      ctx.font = (o.weight || '700') + ' ' + fs + 'px ' + (o.font || 'Rubik, Arial, sans-serif');
      lines.forEach((l, i) => {
        const y = ch / 2 + (i - (lines.length - 1) / 2) * fs * 1.15;
        ctx.fillText(l, o.align === 'left' ? fs * 0.5 : cw / 2, y);
      });
    });
    tex.userData.shared = false;
    const face = new T.MeshBasicMaterial({ map: tex });
    const side = B.mat(o.edge || '#222831');
    const m = new T.Mesh(B.boxGeo(w, h, o.depth || 0.15), [side, side, side, side, face, side]);
    m.castShadow = false;
    return applyOpts(m, o);
  };

  /* Small pixel-noise texture for sand, moon dust, grass, floors. */
  B.noiseTexture = function (base, variance, repeat, seed, cells) {
    const n = cells || 24;
    const r = B.rng(seed || 7);
    const col = new T.Color(base);
    const tex = B.canvasTex(n, n, (ctx) => {
      for (let y = 0; y < n; y++)
        for (let x = 0; x < n; x++) {
          const k = 1 + (r() - 0.5) * variance;
          ctx.fillStyle = 'rgb(' + [col.r, col.g, col.b].map((v) => Math.round(B.clamp(v * k, 0, 1) * 255)).join(',') + ')';
          ctx.fillRect(x, y, 1, 1);
        }
    }, { nearest: true, repeat: true });
    tex.repeat.set(repeat, repeat);
    return tex;
  };

  /* ---------- tasks ---------- */
  B.Task = class Task {
    constructor(o) {
      this.dur = 0;
      this.t = 0;
      this.done = false;
      Object.assign(this, o || {});
    }
    tick(dt) {
      if (this.done) return;
      if (!this._started) {
        this._started = true;
        if (this.start) this.start(this);
      }
      this.t += dt;
      let fin = false;
      if (this.step && this.step(dt, this) === true) fin = true;
      if (this.dur > 0) {
        const p = Math.min(1, this.t / this.dur);
        if (this.update) this.update(this.easeFn ? this.easeFn(p) : p, dt, this);
        if (p >= 1) fin = true;
      }
      if (fin) this.finish();
    }
    finish() {
      if (this.done) return;
      this.done = true;
      if (this.end) this.end(this);
    }
    cancel() {
      if (this.done) return;
      this.done = true;
      this.cancelled = true;
      if (this.onCancel) this.onCancel(this);
    }
  };

  /* A routine drives a generator. Each `yield` waits for:
   *   a number (seconds), a Task, an array of those (all of them),
   *   a function (until it returns true), or nothing (next frame). */
  function norm(v) {
    if (v == null) return { t: 0.0001 };
    if (typeof v === 'number') return { t: v };
    if (typeof v === 'function') return { fn: v };
    if (Array.isArray(v)) return { all: v.map(norm) };
    if (v.isRoutine) return { task: v };
    return { task: v };
  }
  function ready(w, dt) {
    if (w.all) {
      let ok = true;
      w.all.forEach((x) => {
        if (!ready(x, dt)) ok = false;
      });
      return ok;
    }
    if (w.fn) return !!w.fn();
    if (w.task) return !!w.task.done;
    w.t -= dt;
    return w.t <= 0;
  }
  B.Routine = class Routine {
    constructor(genFn, arg) {
      this.isRoutine = true;
      this.gen = genFn(arg);
      this.wait = { t: 0 };
      this.done = false;
    }
    update(dt) {
      let guard = 0;
      while (!this.done && guard++ < 64) {
        if (!ready(this.wait, dt)) return;
        dt = 0;
        const r = this.gen.next();
        if (r.done) {
          this.done = true;
          return;
        }
        this.wait = norm(r.value);
      }
    }
    cancel() {
      this.done = true;
      try {
        this.gen.return();
      } catch (e) {
        /* ignore */
      }
    }
  };

  /* ---------- tiny persistence (never required) ---------- */
  B.store = {
    get(key, fallback) {
      try {
        const v = localStorage.getItem('blockystories.' + key);
        return v ? JSON.parse(v) : fallback;
      } catch (e) {
        return fallback;
      }
    },
    set(key, val) {
      try {
        localStorage.setItem('blockystories.' + key, JSON.stringify(val));
      } catch (e) {
        /* storage unavailable */
      }
    },
  };

  B.stories = [];
  B.registerStory = (s) => B.stories.push(s);
})();
