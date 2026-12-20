/* stage.js
 * Renderer, lights, camera rig, sky / stars / planets, voxel terrain, ocean,
 * block particles and footprints.
 */
(function () {
  'use strict';
  const B = window.Blocky, T = THREE, R = B.RAD;

  /* ======================= camera rig ======================= */
  class CamRig {
    constructor(cam) {
      this.cam = cam;
      this.pos = new T.Vector3(0, 8, 30);
      this.look = new T.Vector3(0, 4, 0);
      this.fov = 50;
      this.mode = 'static';
      this.target = null;
      this.cfg = {};
      this.angle = 0;
      this.shakeAmt = 0;
      this.shakeT = 0;
      this.user = null;
      this.tmp = new T.Vector3();
      this.tmp2 = new T.Vector3();
      this.final = new T.Vector3();
    }
    cut(pos, look, fov) {
      this.mode = 'static';
      this.target = null;
      B.toVec(pos, this.pos);
      B.toVec(look, this.look);
      if (fov) this.fov = fov;
    }
    follow(target, o) {
      this.mode = 'follow';
      this.target = target;
      this.cfg = Object.assign({ offset: [0, 6, 18], rel: false, lookOffset: [0, 3.5, 0], smooth: 3 }, o || {});
      if (this.cfg.fov) this.fov = this.cfg.fov;
    }
    orbit(center, o) {
      this.mode = 'orbit';
      this.target = center;
      this.cfg = Object.assign({ radius: 30, height: 8, speed: 6, from: 0, lookOffset: [0, 3, 0], smooth: 4 }, o || {});
      this.angle = this.cfg.from * R;
    }
    shake(amount, dur) {
      this.shakeAmt = amount;
      this.shakeT = dur || 1;
      this.shakeMax = dur || 1;
    }
    update(dt) {
      const c = this.cfg;
      if (this.mode === 'follow' && this.target) {
        const tp = B.toVec(this.target, this.tmp);
        const heading = this.target.heading || 0;
        const off = this.tmp2.set(c.offset[0], c.offset[1], c.offset[2]);
        if (c.rel) off.applyAxisAngle(new T.Vector3(0, 1, 0), heading);
        const wantPos = off.add(tp);
        const wantLook = new T.Vector3(c.lookOffset[0], c.lookOffset[1], c.lookOffset[2]).add(tp);
        if (c.smooth > 0) {
          const f = 1 - Math.exp(-c.smooth * dt);
          this.pos.lerp(wantPos, f);
          this.look.lerp(wantLook, f);
        } else {
          this.pos.copy(wantPos);
          this.look.copy(wantLook);
        }
      } else if (this.mode === 'orbit' && this.target) {
        const tp = B.toVec(this.target, this.tmp);
        this.angle += c.speed * R * dt;
        const want = new T.Vector3(tp.x + Math.sin(this.angle) * c.radius, tp.y + c.height, tp.z + Math.cos(this.angle) * c.radius);
        const wantLook = new T.Vector3(c.lookOffset[0], c.lookOffset[1], c.lookOffset[2]).add(tp);
        const f = 1 - Math.exp(-c.smooth * dt);
        this.pos.lerp(want, f);
        this.look.lerp(wantLook, f);
      }
      // viewer-controlled orbit around whatever the director is looking at
      this.final.copy(this.pos);
      if (this.user) {
        const u = this.user;
        this.final.set(
          this.look.x + Math.sin(u.yaw) * Math.cos(u.pitch) * u.dist,
          this.look.y + Math.sin(u.pitch) * u.dist,
          this.look.z + Math.cos(u.yaw) * Math.cos(u.pitch) * u.dist
        );
      }
      if (this.shakeT > 0) {
        this.shakeT -= dt;
        const k = this.shakeAmt * Math.max(0, this.shakeT / this.shakeMax);
        this.final.x += (Math.random() - 0.5) * k;
        this.final.y += (Math.random() - 0.5) * k;
        this.final.z += (Math.random() - 0.5) * k;
      }
      this.cam.position.copy(this.final);
      this.cam.lookAt(this.look);
      const aspect = this.cam.aspect;
      const vfov = this.fov * (aspect < 1 ? 1.3 : 1);
      if (Math.abs(this.cam.fov - vfov) > 0.01) {
        this.cam.fov = vfov;
        this.cam.updateProjectionMatrix();
      }
    }
    grab() {
      if (this.user) return;
      const d = new T.Vector3().subVectors(this.pos, this.look);
      const dist = Math.max(4, d.length());
      this.user = { yaw: Math.atan2(d.x, d.z), pitch: Math.asin(B.clamp(d.y / dist, -1, 1)), dist: dist };
    }
    release() { this.user = null; }
  }

  /* ======================= particles ======================= */
  class ParticleSet {
    constructor(parent, mat, cap) {
      this.cap = cap;
      this.list = [];
      this.mesh = new T.InstancedMesh(B.boxGeo(1, 1, 1), mat, cap);
      this.mesh.frustumCulled = false;
      this.mesh.castShadow = false;
      this.mesh.receiveShadow = false;
      this.mesh.setColorAt(0, new T.Color(1, 1, 1)); // r128 sizes the colour buffer from mesh.count, so do this first
      this.mesh.count = 0;
      parent.add(this.mesh);
      this.m = new T.Matrix4();
      this.c = new T.Color();
      this.q = new T.Quaternion();
      this.s = new T.Vector3();
      this.p = new T.Vector3();
    }
    add(p) {
      if (this.list.length >= this.cap) this.list.shift();
      this.list.push(p);
    }
    update(dt) {
      const L = this.list;
      for (let i = L.length - 1; i >= 0; i--) {
        const p = L[i];
        p.age += dt;
        if (p.age >= p.life) {
          L[i] = L[L.length - 1];
          L.pop();
        }
      }
      for (let i = 0; i < L.length; i++) {
        const p = L[i];
        p.vy += p.grav * dt;
        if (p.drag) {
          const d = Math.max(0, 1 - p.drag * dt);
          p.vx *= d; p.vy *= d; p.vz *= d;
        }
        p.x += p.vx * dt; p.y += p.vy * dt; p.z += p.vz * dt;
        if (p.floor != null && p.y < p.floor) {
          p.y = p.floor;
          p.vy *= -0.2; p.vx *= 0.6; p.vz *= 0.6;
        }
        const k = p.age / p.life;
        const sz = B.lerp(p.s0, p.s1, k);
        this.s.set(sz, sz, sz);
        this.p.set(p.x, p.y, p.z);
        this.m.compose(this.p, this.q, this.s);
        this.mesh.setMatrixAt(i, this.m);
        this.c.copy(p.c0).lerp(p.c1, k);
        this.mesh.setColorAt(i, this.c);
      }
      this.mesh.count = L.length;
      this.mesh.instanceMatrix.needsUpdate = true;
      if (this.mesh.instanceColor) this.mesh.instanceColor.needsUpdate = true;
    }
    clear() { this.list.length = 0; this.mesh.count = 0; }
  }

  class Particles {
    constructor(parent) {
      this.lit = new ParticleSet(parent, new T.MeshLambertMaterial({ color: 0xffffff }), 1600);
      this.glow = new ParticleSet(parent, new T.MeshBasicMaterial({ color: 0xffffff }), 900);
      this.emitters = [];
    }
    rand(a, b) { return a + Math.random() * (b - a); }
    emit(o) {
      const n = o.n || 1, set = o.glow ? this.glow : this.lit;
      const pos = B.toVec(o.pos);
      const jit = typeof o.jitter === 'number' ? [o.jitter, o.jitter, o.jitter] : o.jitter || [0, 0, 0];
      const vel = o.vel || [0, 0, 0], sp = o.spread || [0, 0, 0];
      const life = o.life || [1, 1.5], size = o.size || [1, 0.2];
      const c0 = new T.Color(Array.isArray(o.color) ? o.color[0] : o.color || '#ffffff');
      const c1 = new T.Color(Array.isArray(o.color) ? o.color[1] : o.color || '#ffffff');
      for (let i = 0; i < n; i++) {
        const s0 = this.rand(Math.min(size[0], size[0] * 0.6), size[0]);
        set.add({
          x: pos.x + this.rand(-jit[0], jit[0]), y: pos.y + this.rand(-jit[1], jit[1]), z: pos.z + this.rand(-jit[2], jit[2]),
          vx: vel[0] + this.rand(-sp[0], sp[0]), vy: vel[1] + this.rand(-sp[1], sp[1]), vz: vel[2] + this.rand(-sp[2], sp[2]),
          age: 0, life: this.rand(life[0], life[1]), s0: s0, s1: size[1] * (s0 / size[0]),
          c0: c0, c1: c1, grav: o.grav || 0, drag: o.drag || 0, floor: o.floor,
        });
      }
    }
    emitter(o) {
      const e = Object.assign({ rate: 30, acc: 0, on: true, stop() { this.on = false; } }, o);
      this.emitters.push(e);
      return e;
    }
    update(dt) {
      for (let i = this.emitters.length - 1; i >= 0; i--) {
        const e = this.emitters[i];
        if (!e.on) { this.emitters.splice(i, 1); continue; }
        e.acc += e.rate * dt;
        const n = Math.floor(e.acc);
        e.acc -= n;
        if (n > 0) {
          const base = e.target ? B.toVec(e.target) : new T.Vector3();
          const off = e.offset || [0, 0, 0];
          this.emit(Object.assign({}, e, { n: n, pos: [base.x + off[0], base.y + off[1], base.z + off[2]] }));
        }
      }
      this.lit.update(dt);
      this.glow.update(dt);
    }
    clear() { this.lit.clear(); this.glow.clear(); this.emitters.length = 0; }
  }

  /* ======================= planets ======================= */
  const EARTH_LAND = [
    [[-168, 66], [-140, 70], [-95, 72], [-80, 70], [-62, 60], [-55, 50], [-67, 44], [-76, 35], [-81, 25], [-97, 26], [-105, 20], [-118, 32], [-125, 48], [-135, 58], [-160, 60]],
    [[-55, 60], [-45, 60], [-20, 70], [-20, 82], [-60, 82], [-70, 76]],
    [[-80, 10], [-62, 10], [-50, 0], [-35, -6], [-40, -22], [-58, -38], [-66, -55], [-74, -50], [-72, -20], [-80, -5]],
    [[-10, 36], [-9, 44], [0, 50], [10, 56], [25, 70], [60, 72], [100, 78], [140, 72], [170, 66], [160, 52], [142, 48], [122, 40], [122, 28], [108, 18], [100, 5], [90, 22], [77, 8], [70, 22], [57, 25], [48, 30], [35, 36], [28, 41], [10, 44], [-5, 36]],
    [[-17, 21], [-10, 35], [10, 37], [32, 31], [43, 12], [51, 12], [40, -5], [40, -16], [33, -27], [20, -35], [12, -18], [8, 4], [-8, 5], [-17, 14]],
    [[114, -22], [130, -12], [143, -11], [153, -27], [146, -39], [130, -32], [115, -34]],
  ];
  function earthTexture() {
    const W = 160, H = 80;
    return B.canvasTex(W, H, (ctx) => {
      const rnd = B.rng(11);
      ctx.fillStyle = '#2f6fc4';
      ctx.fillRect(0, 0, W, H);
      const X = (lon) => ((lon + 180) / 360) * W, Y = (lat) => ((90 - lat) / 180) * H;
      ctx.fillStyle = '#5d9a4b';
      EARTH_LAND.forEach((poly) => {
        ctx.beginPath();
        poly.forEach((p, i) => (i ? ctx.lineTo(X(p[0]), Y(p[1])) : ctx.moveTo(X(p[0]), Y(p[1]))));
        ctx.closePath();
        ctx.fill();
      });
      ctx.fillStyle = '#c9b27a';
      ctx.fillRect(X(-10), Y(30), X(30) - X(-10), Y(18) - Y(30));
      ctx.fillStyle = '#f2f5f8';
      ctx.fillRect(0, 0, W, 4);
      ctx.fillRect(0, H - 7, W, 7);
      ctx.fillStyle = 'rgba(255,255,255,0.7)';
      for (let i = 0; i < 70; i++) ctx.fillRect(rnd() * W, rnd() * H, 4 + rnd() * 9, 2 + rnd() * 2);
    }, { nearest: true });
  }
  function moonTexture() {
    const W = 512, H = 256;
    return B.canvasTex(W, H, (ctx) => {
      const rnd = B.rng(5);
      ctx.fillStyle = '#bcb9b2';
      ctx.fillRect(0, 0, W, H);
      // highland speckle
      for (let i = 0; i < 2600; i++) { ctx.fillStyle = rnd() > 0.5 ? '#cdcac3' : '#a9a69f'; ctx.fillRect(rnd() * W, rnd() * H, 2 + rnd() * 4, 2 + rnd() * 4); }
      // dark maria
      ctx.fillStyle = '#7d7b78';
      [[60, 44, 34, 20], [104, 36, 26, 16], [96, 74, 30, 18], [176, 60, 36, 22], [38, 80, 22, 14], [204, 96, 18, 10]].forEach((m) => {
        ctx.beginPath();
        ctx.ellipse(m[0] * 2, m[1] * 2, m[2] * 2, m[3] * 2, 0, 0, 7);
        ctx.fill();
      });
      // craters: dark floor with a bright rim
      for (let i = 0; i < 900; i++) {
        const x = rnd() * W, y = 8 + rnd() * (H - 16), r = 2 + Math.pow(rnd(), 2.2) * 13;
        ctx.strokeStyle = '#e4e1da'; ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.arc(x, y, r + 1, 0, 7); ctx.stroke();
        ctx.fillStyle = '#6f6d69';
        ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
      }
    }, { nearest: true });
  }

  /* ======================= stage ======================= */
  class Stage {
    constructor(canvas) {
      this.canvas = canvas;
      this.renderer = new T.WebGLRenderer({ canvas: canvas, antialias: true });
      this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      this.renderer.shadowMap.enabled = true;
      this.renderer.shadowMap.type = T.PCFSoftShadowMap;
      this.scene = new T.Scene();
      this.camera = new T.PerspectiveCamera(50, 1, 0.5, 7000);
      this.rig = new CamRig(this.camera);
      this.world = new T.Group();
      this.scene.add(this.world);

      this.hemi = new T.HemisphereLight(0xffffff, 0x8a8a8a, 0.6);
      this.sun = new T.DirectionalLight(0xffffff, 0.9);
      this.sun.castShadow = true;
      this.sun.shadow.mapSize.set(2048, 2048);
      this.sun.shadow.bias = -0.0006;
      this.sun.shadow.normalBias = 0.05;
      this.scene.add(this.hemi, this.sun, this.sun.target);
      this.sunDir = new T.Vector3(0.5, 0.8, 0.4).normalize();
      this.shadowSize = 40;

      this.skyDome = null;
      this.starField = this.makeStars();
      this.starField.visible = false;
      this.scene.add(this.starField);

      this.fxRoot = new T.Group();
      this.scene.add(this.fxRoot);
      this.fx = new Particles(this.fxRoot);

      this.actors = new Map();
      this.updaters = [];
      this.time = 0;
      this.prints = null;
      this.groundY = 0;
      this.focus = new T.Vector3();
      this.size = { w: 1, h: 1 };
    }

    resize(w, h) {
      w = Math.max(2, Math.floor(w));
      h = Math.max(2, Math.floor(h));
      this.size = { w: w, h: h };
      this.renderer.setSize(w, h, false);
      this.camera.aspect = w / h;
      this.camera.updateProjectionMatrix();
    }

    makeStars() {
      const n = 1800, rnd = B.rng(3);
      const pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) {
        const u = rnd() * 2 - 1, a = rnd() * Math.PI * 2, r = Math.sqrt(1 - u * u);
        pos.set([Math.cos(a) * r * 3500, u * 3500, Math.sin(a) * r * 3500], i * 3);
        const b = 0.45 + rnd() * 0.55, warm = rnd();
        col.set([b, b * (0.9 + warm * 0.1), b * (0.85 + (1 - warm) * 0.15)], i * 3);
      }
      const g = new T.BufferGeometry();
      g.setAttribute('position', new T.BufferAttribute(pos, 3));
      g.setAttribute('color', new T.BufferAttribute(col, 3));
      const p = new T.Points(g, new T.PointsMaterial({ size: 2.4, sizeAttenuation: false, vertexColors: true, fog: false, depthWrite: false }));
      p.frustumCulled = false;
      p.renderOrder = -9;
      return p;
    }

    /* Configure the look of a scene. */
    look(o) {
      o = o || {};
      if (this.skyDome) {
        this.scene.remove(this.skyDome);
        B.dispose(this.skyDome);
        this.skyDome = null;
      }
      const space = !!o.space;
      this.starField.visible = space || !!o.stars;
      const sky = o.sky || (space ? ['#000000', '#000000'] : ['#6aa7e8', '#cfe6f7']);
      this.scene.background = new T.Color(space ? '#000000' : sky[1]);
      if (!space) {
        const g = new T.SphereGeometry(3000, 24, 14);
        const cols = [], p = g.attributes.position, top = new T.Color(sky[0]), bot = new T.Color(sky[1]), c = new T.Color();
        for (let i = 0; i < p.count; i++) {
          const k = Math.pow(B.clamp(p.getY(i) / 3000, 0, 1), 0.55);
          c.copy(bot).lerp(top, k);
          cols.push(c.r, c.g, c.b);
        }
        g.setAttribute('color', new T.Float32BufferAttribute(cols, 3));
        this.skyDome = new T.Mesh(g, new T.MeshBasicMaterial({ vertexColors: true, side: T.BackSide, fog: false, depthWrite: false }));
        this.skyDome.renderOrder = -10;
        this.skyDome.frustumCulled = false;
        this.scene.add(this.skyDome);
      }
      this.scene.fog = o.fog ? new T.Fog(o.fog[0], o.fog[1], o.fog[2]) : null;
      const s = o.sun || {};
      this.sunDir.set.apply(this.sunDir, s.dir || [0.5, 0.8, 0.4]).normalize();
      this.sun.color.set(s.color || '#ffffff');
      this.sun.intensity = s.i == null ? 0.62 : s.i;
      const h = o.hemi || {};
      this.hemi.color.set(h.sky || '#ffffff');
      this.hemi.groundColor.set(h.ground || '#8a8a8a');
      this.hemi.intensity = h.i == null ? 0.52 : h.i;
      // r128 Lambert multiplies ALL direct light by the shadow mask, so interiors need the sun's shadow off (shadow: 0)
      this.sun.castShadow = o.shadow !== 0;
      this.shadowSize = o.shadow || 40;
      const sc = this.sun.shadow.camera;
      sc.left = -this.shadowSize; sc.right = this.shadowSize; sc.top = this.shadowSize; sc.bottom = -this.shadowSize;
      sc.near = 1; sc.far = 700;
      sc.updateProjectionMatrix();
      this.groundY = o.groundY || 0;
    }

    add(obj, parent) {
      (parent || this.world).add(obj);
      return obj;
    }
    addActor(actor) {
      this.actors.set(actor.id, actor);
      this.world.add(actor.root);
      return actor;
    }
    removeActor(id) {
      const a = this.actors.get(id);
      if (!a) return;
      this.world.remove(a.root);
      B.dispose(a.root);
      this.actors.delete(id);
    }

    reset() {
      while (this.world.children.length) {
        const c = this.world.children[0];
        this.world.remove(c);
        B.dispose(c);
      }
      this.actors.clear();
      this.updaters.length = 0;
      this.fx.clear();
      this.prints = null;
      if (this._sunBlock) {
        this.scene.remove(this._sunBlock.m);
        this._sunBlock = null;
      }
      this.time = 0;
      this.rig.release();
      this.rig.cut([0, 8, 30], [0, 4, 0], 50);
      this.rig.shakeT = 0;
    }

    /* ---------- scenery builders ---------- */
    ground(o) {
      o = Object.assign({ size: 1600, kind: 'sand', color: null, y: 0 }, o || {});
      const info = B.groundInfo(o.kind);
      const tex = B.groundTexture(o.kind, o.color);
      const rep = o.size / (o.tile || info.tile);
      tex.repeat.set(rep, rep);
      const g = new T.Mesh(new T.PlaneGeometry(o.size, o.size), new T.MeshLambertMaterial({ map: tex }));
      g.rotation.x = -Math.PI / 2;
      g.position.y = o.y;
      g.receiveShadow = true;
      this.world.add(g);
      return g;
    }

    /* Blocky stepped terrain made from instanced columns, in a ring around the action. */
    terrain(o) {
      o = Object.assign({ inner: 60, outer: 400, cell: 6, kind: 'sand', colors: ['#ffffff', '#d2c6ae'], seed: 3, height: () => 0, base: -30 }, o || {});
      const cols = [];
      const half = Math.ceil(o.outer / o.cell);
      for (let ix = -half; ix <= half; ix++)
        for (let iz = -half; iz <= half; iz++) {
          const x = ix * o.cell, z = iz * o.cell;
          const d = Math.hypot(x, z);
          if (d < o.inner || d > o.outer) continue;
          cols.push([x, z, o.height(x, z, d)]);
        }
      const ttex = B.groundTexture(o.kind);
      const mesh = new T.InstancedMesh(B.boxGeo(1, 1, 1), new T.MeshLambertMaterial({ map: ttex }), cols.length);
      const m = new T.Matrix4(), q = new T.Quaternion(), s = new T.Vector3(), p = new T.Vector3();
      const c = new T.Color(), a = new T.Color(o.colors[0]), b = new T.Color(o.colors[1]);
      cols.forEach((col, i) => {
        const hgt = col[2] - o.base;
        s.set(o.cell + 0.02, hgt, o.cell + 0.02);
        p.set(col[0], o.base + hgt / 2, col[1]);
        m.compose(p, q, s);
        mesh.setMatrixAt(i, m);
        const k = B.noise2(col[0] * 0.07, col[1] * 0.07, o.seed + 5) * 0.6 + B.clamp(col[2] / 40, 0, 0.4);
        c.copy(a).lerp(b, k);
        mesh.setColorAt(i, c);
      });
      mesh.instanceMatrix.needsUpdate = true;
      mesh.frustumCulled = false;
      mesh.castShadow = false;
      mesh.receiveShadow = true;
      this.world.add(mesh);
      return mesh;
    }

    ocean(o) {
      o = Object.assign({ size: 3000, color: '#2a74b8', y: -0.6, amp: 0.5, seg: 64, offset: [0, 0] }, o || {});
      const g = new T.PlaneGeometry(o.size, o.size, o.seg, o.seg);
      g.rotateX(-Math.PI / 2);
      const mesh = new T.Mesh(g, new T.MeshPhongMaterial({ color: o.color, flatShading: true, shininess: 80, specular: 0x446688, transparent: true, opacity: 0.94 }));
      mesh.position.set(o.offset[0], o.y, o.offset[1]);
      mesh.receiveShadow = true;
      this.world.add(mesh);
      const pos = g.attributes.position, n = pos.count, bx = new Float32Array(n), bz = new Float32Array(n);
      for (let i = 0; i < n; i++) { bx[i] = pos.getX(i); bz[i] = pos.getZ(i); }
      this.updaters.push((dt, t) => {
        for (let i = 0; i < n; i++) {
          const x = bx[i], z = bz[i];
          pos.setY(i, o.amp * (Math.sin(x * 0.04 + t * 0.9) + Math.sin(z * 0.05 + t * 1.3) * 0.7 + Math.sin((x + z) * 0.09 + t * 1.9) * 0.4));
        }
        pos.needsUpdate = true;
        g.computeVertexNormals();
      });
      return mesh;
    }

    clouds(o) {
      o = Object.assign({ count: 14, y: 130, spread: 700, speed: 3, color: '#ffffff' }, o || {});
      const rnd = B.rng(o.seed || 21), grp = new T.Group();
      for (let i = 0; i < o.count; i++) {
        const cl = new T.Group();
        const parts = 4 + Math.floor(rnd() * 4);
        for (let k = 0; k < parts; k++) {
          const w = 18 + rnd() * 26, h = 6 + rnd() * 7, d = 14 + rnd() * 20;
          cl.add(B.box(w, h, d, o.color, { x: (rnd() - 0.5) * 50, y: (rnd() - 0.2) * 7, z: (rnd() - 0.5) * 26, emissive: '#7f8a99', cast: false, receive: false }));
        }
        cl.position.set((rnd() - 0.5) * o.spread * 2, o.y + (rnd() - 0.5) * 50, (rnd() - 0.5) * o.spread * 2 - o.spread * 0.4);
        grp.add(cl);
      }
      this.world.add(grp);
      this.updaters.push((dt) => {
        grp.children.forEach((c) => {
          c.position.x += o.speed * dt;
          if (c.position.x > o.spread) c.position.x = -o.spread;
        });
      });
      return grp;
    }

    planet(o) {
      o = Object.assign({ kind: 'earth', r: 100, pos: [0, 0, 0], spin: 0.4 }, o || {});
      const grp = new T.Group();
      let tex;
      if (o.kind === 'earth') tex = earthTexture();
      else if (o.detail) {
        tex = B.groundTexture('moon').clone();
        tex.wrapS = tex.wrapT = T.RepeatWrapping;
        tex.repeat.set(o.detail * 2, o.detail);
        tex.needsUpdate = true;
        tex.userData = { shared: false };
      } else tex = moonTexture();
      tex.userData = tex.userData || {};
      tex.userData.shared = false;
      const g = new T.SphereGeometry(o.r, 40, 22);
      const body = new T.Mesh(g, new T.MeshLambertMaterial({ map: tex, emissive: o.kind === 'earth' ? 0x0a1a30 : 0x2e2e30 }));
      grp.add(body);
      if (o.kind === 'earth') {
        grp.add(new T.Mesh(new T.SphereGeometry(o.r * 1.04, 32, 18), new T.MeshBasicMaterial({ color: 0x8ec8ff, transparent: true, opacity: 0.22, side: T.BackSide, fog: false, depthWrite: false })));
      }
      B.toVec(o.pos, grp.position);
      this.world.add(grp);
      this.updaters.push((dt) => (body.rotation.y += o.spin * R * dt));
      grp.userData.body = body;
      return grp;
    }

    /* A blocky sun for daytime skies. */
    sunBlock(dist, size, color) {
      const m = B.box(size, size, size, color || '#fff3b0', { unlit: true, cast: false, receive: false });
      m.material = new T.MeshBasicMaterial({ color: color || '#fff3b0', fog: false });
      m.frustumCulled = false;
      m.renderOrder = -8;
      this.scene.add(m);
      this._sunBlock = { m: m, d: dist };
      return m;
    }

    enablePrints(color) {
      if (this.prints) return;
      const cap = 400;
      const mesh = new T.InstancedMesh(B.boxGeo(0.85, 0.06, 1.25), new T.MeshLambertMaterial({ color: color || '#7a6a4a' }), cap);
      mesh.count = 0;
      mesh.frustumCulled = false;
      mesh.receiveShadow = true;
      this.world.add(mesh);
      this.prints = { mesh: mesh, i: 0, n: 0, cap: cap };
    }
    addPrint(x, z, heading, scale) {
      const p = this.prints;
      if (!p) return;
      const m = new T.Matrix4(), q = new T.Quaternion().setFromAxisAngle(new T.Vector3(0, 1, 0), heading);
      m.compose(new T.Vector3(x, this.groundY + 0.03, z), q, new T.Vector3(scale, 1, scale));
      p.mesh.setMatrixAt(p.i, m);
      p.i = (p.i + 1) % p.cap;
      p.n = Math.min(p.cap, p.n + 1);
      p.mesh.count = p.n;
      p.mesh.instanceMatrix.needsUpdate = true;
    }

    update(dt) {
      this.time += dt;
      this.actors.forEach((a) => a.update(dt));
      for (let i = 0; i < this.updaters.length; i++) this.updaters[i](dt, this.time);
      this.fx.update(dt);
      this.rig.update(dt);
      const cp = this.camera.position;
      if (this.skyDome) this.skyDome.position.copy(cp);
      this.starField.position.copy(cp);
      if (this._sunBlock) {
        this._sunBlock.m.position.copy(cp).addScaledVector(this.sunDir, this._sunBlock.d);
        this._sunBlock.m.lookAt(cp);
      }
      // keep the shadow frustum on the action, snapped to avoid shimmer
      const f = this.focus.copy(this.rig.look);
      f.x = Math.round(f.x / 2) * 2;
      f.z = Math.round(f.z / 2) * 2;
      f.y = 0;
      this.sun.position.copy(f).addScaledVector(this.sunDir, 220);
      this.sun.target.position.copy(f);
    }

    render() {
      this.renderer.render(this.scene, this.camera);
    }
    snapshot(w, h) {
      const old = this.size;
      this.resize(w, h);
      this.rig.update(0);
      this.render();
      const url = this.canvas.toDataURL('image/jpeg', 0.82);
      this.resize(old.w, old.h);
      return url;
    }
  }

  B.Stage = Stage;
})();
