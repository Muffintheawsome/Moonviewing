/* textures.js
 * Procedural pixel-art textures: fabric patterns for clothes, chest emblems,
 * ground materials (sand, grass, moon dust, concrete...) and prop surfaces
 * (wood, brick, hull panels, gold foil, fabric ribs...).
 * Everything is drawn on small canvases, so the repo needs no image files.
 */
(function () {
  'use strict';
  const B = window.Blocky, T = THREE;

  B.shade = function (hex, f) {
    const c = new T.Color(hex);
    c.r = B.clamp(c.r * f, 0, 1); c.g = B.clamp(c.g * f, 0, 1); c.b = B.clamp(c.b * f, 0, 1);
    return '#' + c.getHexString();
  };
  const shade = B.shade;
  const hashStr = (s) => { let h = 7; for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0; return h >>> 0; };

  /* ---------- UV-scaled boxes: one texture tile = `tile` studs on every face ---------- */
  const tgeos = new Map();
  B.texBoxGeo = function (w, h, d, tile) {
    tile = tile || 2;
    const key = [w, h, d, tile].join(',');
    let g = tgeos.get(key);
    if (g) return g;
    g = new T.BoxGeometry(w, h, d);
    const uv = g.attributes.uv;
    const dims = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]];
    for (let f = 0; f < 6; f++)
      for (let v = 0; v < 4; v++) {
        const i = f * 4 + v;
        uv.setXY(i, (uv.getX(i) * dims[f][0]) / tile, (uv.getY(i) * dims[f][1]) / tile);
      }
    g.userData.shared = true;
    tgeos.set(key, g);
    return g;
  };

  /* ======================= fabric (clothes) ======================= */
  B.PATTERNS = ['solid', 'stripes', 'hoops', 'pinstripe', 'check', 'plaid', 'dots', 'stars', 'camo', 'zigzag', 'argyle', 'denim', 'cord'];
  B.PATTERN_LABELS = {
    solid: 'Plain', stripes: 'Stripes', hoops: 'Wide hoops', pinstripe: 'Pinstripe', check: 'Checks', plaid: 'Plaid', dots: 'Polka dots',
    stars: 'Stars', camo: 'Camo', zigzag: 'Zigzag', argyle: 'Argyle', denim: 'Denim', cord: 'Corduroy',
  };
  const PAT = {
    solid() {},
    stripes(c, S, a, b) { c.fillStyle = b; for (let y = 0; y < S; y += 16) c.fillRect(0, y, S, 8); },
    hoops(c, S, a, b) { c.fillStyle = b; for (let y = 0; y < S; y += 32) c.fillRect(0, y, S, 16); },
    pinstripe(c, S, a, b) { c.fillStyle = b; for (let x = 0; x < S; x += 8) c.fillRect(x, 0, 1, S); },
    check(c, S, a, b) { c.fillStyle = b; for (let y = 0; y < S; y += 16) for (let x = 0; x < S; x += 16) if (((x + y) / 16) % 2 === 0) c.fillRect(x, y, 16, 16); },
    plaid(c, S, a, b) {
      c.globalAlpha = 0.5; c.fillStyle = b;
      c.fillRect(8, 0, 16, S); c.fillRect(0, 8, S, 16);
      c.globalAlpha = 0.45; c.fillStyle = shade(a, 0.35);
      c.fillRect(40, 0, 4, S); c.fillRect(0, 40, S, 4);
      c.globalAlpha = 1; c.fillStyle = '#ffffff55'; c.fillRect(54, 0, 1, S); c.fillRect(0, 54, S, 1);
    },
    dots(c, S, a, b) {
      c.fillStyle = b;
      for (let gy = 0; gy < 4; gy++) for (let gx = 0; gx < 4; gx++) {
        const x = gx * 16 + 8 + (gy % 2) * 8, y = gy * 16 + 8;
        c.beginPath(); c.arc(x % S, y, 3.4, 0, 7); c.fill();
      }
    },
    stars(c, S, a, b) {
      c.fillStyle = b;
      for (let gy = 0; gy < 2; gy++) for (let gx = 0; gx < 2; gx++) {
        const cx = gx * 32 + 16 + (gy % 2) * 16, cy = gy * 32 + 16;
        [0, 1].forEach((wrap) => {
          c.beginPath();
          for (let i = 0; i < 10; i++) {
            const r = i % 2 ? 3 : 7, ang = -Math.PI / 2 + (i * Math.PI) / 5;
            const x = (cx + (wrap ? -S : 0)) + Math.cos(ang) * r, y = cy + Math.sin(ang) * r;
            i ? c.lineTo(x, y) : c.moveTo(x, y);
          }
          c.closePath(); c.fill();
        });
      }
    },
    camo(c, S, a, b, rnd) {
      const cols = [b, shade(a, 0.55), shade(b, 0.6)];
      for (let i = 0; i < 26; i++) {
        c.fillStyle = cols[i % 3];
        const x = rnd() * S, y = rnd() * S, w = 8 + rnd() * 14, h = 5 + rnd() * 9;
        [[0, 0], [-S, 0], [0, -S], [-S, -S]].forEach((o) => c.fillRect(x + o[0], y + o[1], w, h));
      }
    },
    zigzag(c, S, a, b) {
      c.strokeStyle = b; c.lineWidth = 3; c.lineJoin = 'miter';
      for (let y = 4; y < S + 16; y += 16) {
        c.beginPath();
        for (let x = 0; x <= S; x += 8) (x ? c.lineTo(x, y + ((x / 8) % 2 ? 7 : 0)) : c.moveTo(x, y));
        c.stroke();
      }
    },
    argyle(c, S, a, b) {
      c.fillStyle = b;
      [[16, 16], [48, 48], [-16, 48], [48, -16], [16, 80], [80, 16]].forEach((p) => {
        c.beginPath(); c.moveTo(p[0], p[1] - 15); c.lineTo(p[0] + 15, p[1]); c.lineTo(p[0], p[1] + 15); c.lineTo(p[0] - 15, p[1]); c.fill();
      });
      c.strokeStyle = shade(a, 1.5); c.lineWidth = 1;
      c.beginPath(); c.moveTo(0, 0); c.lineTo(S, S); c.moveTo(S, 0); c.lineTo(0, S); c.stroke();
    },
    denim(c, S, a, b, rnd) {
      c.strokeStyle = 'rgba(255,255,255,0.11)'; c.lineWidth = 1.6;
      for (let i = -S; i < S * 2; i += 4) { c.beginPath(); c.moveTo(i, 0); c.lineTo(i + S, S); c.stroke(); }
      c.fillStyle = 'rgba(0,0,0,0.12)';
      for (let i = 0; i < 90; i++) c.fillRect(rnd() * S, rnd() * S, 1, 3);
      c.fillStyle = 'rgba(255,255,255,0.16)';
      for (let i = 0; i < 40; i++) c.fillRect(rnd() * S, rnd() * S, 2, 1);
    },
    cord(c, S, a, b) { c.fillStyle = 'rgba(0,0,0,0.17)'; for (let x = 0; x < S; x += 4) c.fillRect(x, 0, 2, S); },
  };
  function weave(c, S, rnd, amt) {
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
      const r = rnd();
      if (r < 0.2) { c.fillStyle = 'rgba(0,0,0,' + amt + ')'; c.fillRect(x, y, 1, 1); }
      else if (r > 0.86) { c.fillStyle = 'rgba(255,255,255,' + amt * 0.8 + ')'; c.fillRect(x, y, 1, 1); }
    }
  }
  const fabricMats = new Map();
  B.fabricMat = function (pattern, c1, c2) {
    pattern = PAT[pattern] ? pattern : 'solid';
    c2 = c2 || shade(c1, 0.6);
    const key = [pattern, c1, c2].join('|');
    let m = fabricMats.get(key);
    if (m) return m;
    const S = 64;
    const tex = B.canvasTex(S, S, (ctx) => {
      const rnd = B.rng(hashStr(key));
      ctx.fillStyle = c1;
      ctx.fillRect(0, 0, S, S);
      PAT[pattern](ctx, S, c1, c2, rnd);
      weave(ctx, S, rnd, 0.075);
    }, { nearest: true, repeat: true });
    tex.userData.shared = true;
    m = new T.MeshLambertMaterial({ map: tex });
    m.userData.shared = true;
    fabricMats.set(key, m);
    return m;
  };
  B.FABRIC_TILE = 2;

  /* A textured body-part box (UV density constant across parts). */
  B.tpart = function (w, h, d, mat, o) {
    const m = new T.Mesh(B.texBoxGeo(w, h, d, B.FABRIC_TILE), mat);
    if (o) {
      if (o.x != null) m.position.x = o.x;
      if (o.y != null) m.position.y = o.y;
      if (o.z != null) m.position.z = o.z;
    }
    m.castShadow = true;
    m.receiveShadow = true;
    return m;
  };

  /* ---------- skin & hair ---------- */
  const skinMats = new Map(), hairMats = new Map();
  B.skinMat = function (c) {
    let m = skinMats.get(c);
    if (m) return m;
    const tex = B.canvasTex(16, 16, (ctx) => {
      const rnd = B.rng(hashStr(c));
      ctx.fillStyle = c; ctx.fillRect(0, 0, 16, 16);
      for (let i = 0; i < 40; i++) { ctx.fillStyle = rnd() > 0.5 ? 'rgba(0,0,0,0.045)' : 'rgba(255,255,255,0.05)'; ctx.fillRect((rnd() * 16) | 0, (rnd() * 16) | 0, 1, 1); }
    }, { nearest: true, repeat: true });
    tex.userData.shared = true;
    m = new T.MeshLambertMaterial({ map: tex });
    m.userData.shared = true;
    skinMats.set(c, m);
    return m;
  };
  B.hairMat = function (c) {
    let m = hairMats.get(c);
    if (m) return m;
    const tex = B.canvasTex(16, 16, (ctx) => {
      const rnd = B.rng(hashStr(c) + 1);
      ctx.fillStyle = c; ctx.fillRect(0, 0, 16, 16);
      for (let x = 0; x < 16; x++) { ctx.fillStyle = rnd() > 0.5 ? 'rgba(0,0,0,0.16)' : 'rgba(255,255,255,0.13)'; ctx.fillRect(x, 0, 1, 16); }
      for (let i = 0; i < 16; i++) { ctx.fillStyle = 'rgba(255,255,255,0.10)'; ctx.fillRect((rnd() * 16) | 0, (rnd() * 16) | 0, 1, 2); }
    }, { nearest: true, repeat: true });
    tex.userData.shared = true;
    m = new T.MeshLambertMaterial({ map: tex });
    m.userData.shared = true;
    hairMats.set(c, m);
    return m;
  };

  /* ======================= chest emblems ======================= */
  B.EMBLEMS = ['none', 'star', 'bolt', 'heart', 'rocket', 'moon', 'smile', 'wing'];
  const emblemMats = new Map();
  B.emblemMat = function (kind, color) {
    const key = kind + '|' + color;
    let m = emblemMats.get(key);
    if (m) return m;
    const tex = B.canvasTex(64, 64, (c) => {
      c.clearRect(0, 0, 64, 64);
      c.fillStyle = color; c.strokeStyle = color; c.lineWidth = 5; c.lineJoin = 'round'; c.lineCap = 'round';
      const poly = (pts) => { c.beginPath(); pts.forEach((p, i) => (i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]))); c.closePath(); c.fill(); };
      if (kind === 'star') {
        const pts = []; for (let i = 0; i < 10; i++) { const r = i % 2 ? 13 : 28, a = -Math.PI / 2 + (i * Math.PI) / 5; pts.push([32 + Math.cos(a) * r, 34 + Math.sin(a) * r]); } poly(pts);
      } else if (kind === 'bolt') poly([[38, 4], [14, 36], [29, 36], [22, 60], [50, 26], [34, 26]]);
      else if (kind === 'heart') {
        c.beginPath(); c.moveTo(32, 56); c.bezierCurveTo(4, 36, 8, 10, 24, 12); c.bezierCurveTo(30, 13, 32, 18, 32, 20);
        c.bezierCurveTo(32, 18, 34, 13, 40, 12); c.bezierCurveTo(56, 10, 60, 36, 32, 56); c.fill();
      } else if (kind === 'rocket') {
        poly([[32, 4], [42, 22], [42, 46], [22, 46], [22, 22]]);
        poly([[22, 36], [12, 52], [22, 46]]); poly([[42, 36], [52, 52], [42, 46]]);
        c.fillStyle = 'rgba(255,255,255,0.85)'; c.beginPath(); c.arc(32, 26, 5, 0, 7); c.fill();
        c.fillStyle = '#ff9a2e'; poly([[27, 48], [37, 48], [32, 60]]);
      } else if (kind === 'moon') {
        c.beginPath(); c.arc(32, 32, 24, 0, 7); c.fill();
        c.globalCompositeOperation = 'destination-out'; c.beginPath(); c.arc(42, 26, 21, 0, 7); c.fill(); c.globalCompositeOperation = 'source-over';
      } else if (kind === 'smile') {
        c.beginPath(); c.arc(32, 32, 26, 0, 7); c.fill();
        c.fillStyle = '#1b1b1b'; c.fillRect(21, 20, 6, 11); c.fillRect(37, 20, 6, 11);
        c.strokeStyle = '#1b1b1b'; c.lineWidth = 4; c.beginPath(); c.arc(32, 34, 13, 0.2 * Math.PI, 0.8 * Math.PI); c.stroke();
      } else if (kind === 'wing') {
        poly([[32, 30], [4, 14], [10, 30], [2, 40], [18, 40], [32, 46]]); poly([[32, 30], [60, 14], [54, 30], [62, 40], [46, 40], [32, 46]]);
      }
    }, { nearest: false });
    tex.userData.shared = true;
    m = new T.MeshLambertMaterial({ map: tex, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 });
    m.userData.shared = true;
    emblemMats.set(key, m);
    return m;
  };

  /* ======================= ground textures ======================= */
  const GROUND = {
    sand: { c: '#dcc590', tile: 16 },
    grass: { c: '#78b04f', tile: 16 },
    moon: { c: '#b6b3ad', tile: 20 },
    concrete: { c: '#b9bbbf', tile: 24 },
    tile: { c: '#cfd3d8', tile: 16 },
    wood: { c: '#a9774a', tile: 16 },
    dirt: { c: '#8b6a47', tile: 16 },
    carpet: { c: '#3d4f66', tile: 12 },
    asphalt: { c: '#44474d', tile: 20 },
  };
  B.groundInfo = (kind) => GROUND[kind] || GROUND.sand;
  B.groundTexture = function (kind, color) {
    const info = GROUND[kind] || GROUND.sand;
    const base = new T.Color(color || info.c);
    const S = 128;
    const tex = B.canvasTex(S, S, (ctx) => {
      const rnd = B.rng(hashStr(kind) + 9);
      const img = ctx.createImageData(S, S), d = img.data;
      const px = (x, y, f) => {
        const i = ((y + S) % S * S + ((x + S) % S)) * 4;
        d[i] = B.clamp(base.r * f, 0, 1) * 255; d[i + 1] = B.clamp(base.g * f, 0, 1) * 255; d[i + 2] = B.clamp(base.b * f, 0, 1) * 255; d[i + 3] = 255;
      };
      const grain = kind === 'carpet' ? 0.2 : kind === 'asphalt' ? 0.16 : 0.1;
      for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
        let f = 1 + (rnd() - 0.5) * grain;
        if (kind === 'sand') f += 0.05 * Math.sin(x * 0.28 + y * 0.11 + Math.sin(y * 0.08) * 2.5);
        if (kind === 'moon') f += (B.noise2(x * 0.09, y * 0.09, 4) - 0.5) * 0.18;
        if (kind === 'wood') { const row = Math.floor(y / 16); f *= 0.94 + 0.1 * ((row * 7) % 5) / 5; f += 0.05 * Math.sin(x * 0.07 + row * 9) + (y % 16 === 0 ? -0.2 : 0); if (((x + row * 53) % 128) === 0) f -= 0.22; }
        if (kind === 'tile') { f = ((Math.floor(x / 32) + Math.floor(y / 32)) % 2 ? 0.88 : 1.04) + (rnd() - 0.5) * 0.03; if (x % 32 === 0 || y % 32 === 0) f = 0.7; }
        if (kind === 'concrete') { f += (B.noise2(x * 0.06, y * 0.06, 2) - 0.5) * 0.1; if (x < 2 || y < 2) f *= 0.78; }
        if (kind === 'dirt') f += (B.noise2(x * 0.12, y * 0.12, 7) - 0.5) * 0.25;
        px(x, y, f);
      }
      ctx.putImageData(img, 0, 0);
      if (kind === 'sand') {
        ctx.fillStyle = 'rgba(80,60,30,0.55)'; for (let i = 0; i < 46; i++) ctx.fillRect(rnd() * S, rnd() * S, 1, 1);
        ctx.fillStyle = 'rgba(255,250,230,0.6)'; for (let i = 0; i < 26; i++) ctx.fillRect(rnd() * S, rnd() * S, 2, 1);
      } else if (kind === 'grass') {
        for (let i = 0; i < 260; i++) { ctx.fillStyle = rnd() > 0.5 ? 'rgba(30,90,30,0.55)' : 'rgba(190,235,120,0.55)'; ctx.fillRect(rnd() * S, rnd() * S, 1, 2 + rnd() * 3); }
        ctx.fillStyle = '#fff3a0'; for (let i = 0; i < 4; i++) ctx.fillRect(rnd() * S, rnd() * S, 2, 2);
        ctx.fillStyle = '#ffffff'; for (let i = 0; i < 3; i++) ctx.fillRect(rnd() * S, rnd() * S, 2, 2);
      } else if (kind === 'moon') {
        for (let i = 0; i < 7; i++) {
          const x = rnd() * S, y = rnd() * S, r = 4 + rnd() * 9;
          [[0, 0], [-S, 0], [S, 0], [0, -S], [0, S]].forEach((o) => {
            ctx.fillStyle = 'rgba(70,68,66,0.45)'; ctx.beginPath(); ctx.arc(x + o[0], y + o[1], r, 0, 7); ctx.fill();
            ctx.strokeStyle = 'rgba(225,222,216,0.55)'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(x + o[0] - 1, y + o[1] - 1, r + 0.5, 0, 7); ctx.stroke();
          });
        }
        ctx.fillStyle = 'rgba(60,58,56,0.5)'; for (let i = 0; i < 70; i++) ctx.fillRect(rnd() * S, rnd() * S, 1, 1);
        ctx.fillStyle = 'rgba(240,238,230,0.5)'; for (let i = 0; i < 40; i++) ctx.fillRect(rnd() * S, rnd() * S, 1, 1);
      } else if (kind === 'concrete') {
        ctx.strokeStyle = 'rgba(40,40,44,0.35)'; ctx.lineWidth = 1;
        for (let i = 0; i < 3; i++) { ctx.beginPath(); let x = rnd() * S, y = rnd() * S; ctx.moveTo(x, y); for (let k = 0; k < 6; k++) { x += (rnd() - 0.4) * 10; y += (rnd() - 0.5) * 8; ctx.lineTo(x, y); } ctx.stroke(); }
        ctx.fillStyle = 'rgba(40,40,40,0.08)'; for (let i = 0; i < 5; i++) { ctx.beginPath(); ctx.arc(rnd() * S, rnd() * S, 6 + rnd() * 10, 0, 7); ctx.fill(); }
      } else if (kind === 'dirt' || kind === 'asphalt') {
        ctx.fillStyle = kind === 'dirt' ? 'rgba(60,45,30,0.55)' : 'rgba(210,210,215,0.45)';
        for (let i = 0; i < 60; i++) ctx.fillRect(rnd() * S, rnd() * S, 1 + (rnd() > 0.8 ? 1 : 0), 1);
      }
    }, { nearest: true, repeat: true });
    tex.userData.shared = false;
    return tex;
  };

  /* ======================= prop surfaces ======================= */
  const SURF = {
    wood: { tile: 4, color: '#b98a55' }, plank: { tile: 4, color: '#9a6b3c' }, brick: { tile: 4, color: '#a8503c' },
    metal: { tile: 4, color: '#8d939c', shiny: 50 }, hull: { tile: 8, color: '#eceae4', shiny: 25 }, foil: { tile: 4, color: '#c9a24a', shiny: 90 },
    fabric: { tile: 2, color: '#eadfc2' }, concrete: { tile: 8, color: '#b4b6ba' }, rock: { tile: 8, color: '#8d8a84' },
    carpet: { tile: 4, color: '#3a4a60' }, tile: { tile: 4, color: '#cfd4da' }, console: { tile: 4, color: '#8e8c84' },
    sandstone: { tile: 8, color: '#caa86a' }, panel: { tile: 4, color: '#b8bdc6', shiny: 30 }, roof: { tile: 4, color: '#6d4636' },
  };
  B.surfaceTile = (k) => (SURF[k] || SURF.wood).tile;
  const surfMats = new Map();
  B.surface = function (kind, color) {
    const sp = SURF[kind] || SURF.wood;
    color = color || sp.color;
    const key = kind + '|' + color;
    let m = surfMats.get(key);
    if (m) return m;
    const S = 64, base = color;
    const tex = B.canvasTex(S, S, (c) => {
      const rnd = B.rng(hashStr(key));
      c.fillStyle = base; c.fillRect(0, 0, S, S);
      const speck = (n, col, w, h) => { c.fillStyle = col; for (let i = 0; i < n; i++) c.fillRect((rnd() * S) | 0, (rnd() * S) | 0, w || 1, h || 1); };
      switch (kind) {
        case 'wood': case 'plank':
          for (let r = 0; r < 4; r++) {
            c.fillStyle = shade(base, 0.9 + rnd() * 0.18); c.fillRect(0, r * 16, S, 15);
            c.fillStyle = 'rgba(0,0,0,0.38)'; c.fillRect(0, r * 16 + 15, S, 1);
            for (let g = 0; g < 7; g++) { c.fillStyle = rnd() > 0.5 ? 'rgba(0,0,0,0.13)' : 'rgba(255,255,255,0.10)'; c.fillRect((rnd() * S) | 0, r * 16 + 1 + ((rnd() * 13) | 0), 10 + rnd() * 30, 1); }
            if (rnd() > 0.55) { c.fillStyle = 'rgba(40,20,0,0.35)'; c.fillRect((rnd() * 56) | 0, r * 16 + 5, 3, 3); }
            if (kind === 'plank') { c.fillStyle = 'rgba(0,0,0,0.4)'; c.fillRect(((r * 27) % S), r * 16, 1, 15); }
          }
          break;
        case 'brick':
          c.fillStyle = shade(base, 1.5); c.fillRect(0, 0, S, S);
          for (let r = 0; r < 8; r++) for (let b = -1; b < 4; b++) {
            const x = b * 16 + (r % 2) * 8;
            c.fillStyle = shade(base, 0.82 + rnd() * 0.3); c.fillRect(x + 1, r * 8 + 1, 14, 6);
            c.fillStyle = 'rgba(255,255,255,0.12)'; c.fillRect(x + 1, r * 8 + 1, 14, 1);
          }
          speck(60, 'rgba(0,0,0,0.14)');
          break;
        case 'metal': case 'panel':
          for (let y = 0; y < S; y++) { c.fillStyle = 'rgba(' + (rnd() > 0.5 ? '255,255,255' : '0,0,0') + ',0.05)'; c.fillRect(0, y, S, 1); }
          c.fillStyle = 'rgba(0,0,0,0.32)'; c.fillRect(0, 31, S, 2); c.fillRect(31, 0, 2, S);
          c.fillStyle = 'rgba(255,255,255,0.35)'; [[3, 3], [58, 3], [3, 58], [58, 58], [27, 27], [36, 36]].forEach((p) => c.fillRect(p[0], p[1], 2, 2));
          break;
        case 'hull':
          c.fillStyle = 'rgba(0,0,0,0.16)'; c.fillRect(0, 0, S, 1); c.fillRect(0, 0, 1, S); c.fillRect(0, 32, S, 1); c.fillRect(32, 0, 1, S);
          c.fillStyle = 'rgba(0,0,0,0.10)'; c.fillRect(0, 1, S, 1); c.fillRect(1, 0, 1, S);
          c.fillStyle = 'rgba(90,100,120,0.35)'; for (let i = 0; i < 8; i++) c.fillRect(4 + ((i % 4) * 16), i < 4 ? 4 : 38, 1, 1);
          speck(30, 'rgba(0,0,0,0.05)'); speck(20, 'rgba(255,255,255,0.18)');
          break;
        case 'foil':
          for (let i = 0; i < 70; i++) { c.fillStyle = rnd() > 0.5 ? 'rgba(255,240,170,0.45)' : 'rgba(90,60,10,0.35)'; const x = rnd() * S, y = rnd() * S; c.beginPath(); c.moveTo(x, y); c.lineTo(x + 3 + rnd() * 9, y + rnd() * 4 - 2); c.lineTo(x + rnd() * 6, y + 3 + rnd() * 8); c.fill(); }
          break;
        case 'fabric':
          for (let y = 0; y < S; y += 2) { c.fillStyle = 'rgba(0,0,0,0.05)'; c.fillRect(0, y, S, 1); }
          for (let x = 0; x < S; x += 2) { c.fillStyle = 'rgba(0,0,0,0.04)'; c.fillRect(x, 0, 1, S); }
          c.fillStyle = 'rgba(95,62,26,0.5)'; c.fillRect(0, 0, S, 2); c.fillRect(0, 32, S, 2);
          c.fillStyle = 'rgba(255,255,255,0.18)'; c.fillRect(0, 2, S, 1); c.fillRect(0, 34, S, 1);
          break;
        case 'concrete': case 'sandstone': case 'rock':
          for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { const n = B.noise2(x * 0.12, y * 0.12, 5) - 0.5; c.fillStyle = n > 0 ? 'rgba(255,255,255,' + n * 0.25 + ')' : 'rgba(0,0,0,' + -n * 0.3 + ')'; c.fillRect(x, y, 1, 1); }
          speck(60, 'rgba(0,0,0,0.18)'); speck(30, 'rgba(255,255,255,0.16)');
          if (kind !== 'sandstone') { c.fillStyle = 'rgba(0,0,0,0.22)'; c.fillRect(0, 0, S, 1); c.fillRect(0, 0, 1, S); }
          if (kind === 'rock') { c.strokeStyle = 'rgba(0,0,0,0.35)'; c.beginPath(); let x = rnd() * S, y = 0; c.moveTo(x, y); while (y < S) { x += (rnd() - 0.5) * 9; y += 5 + rnd() * 6; c.lineTo(x, y); } c.stroke(); }
          break;
        case 'carpet':
          for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { const r = rnd(); if (r < 0.35) { c.fillStyle = 'rgba(0,0,0,0.1)'; c.fillRect(x, y, 1, 1); } else if (r > 0.8) { c.fillStyle = 'rgba(255,255,255,0.08)'; c.fillRect(x, y, 1, 1); } }
          break;
        case 'tile':
          for (let y = 0; y < 2; y++) for (let x = 0; x < 2; x++) { c.fillStyle = (x + y) % 2 ? shade(base, 0.84) : shade(base, 1.05); c.fillRect(x * 32 + 1, y * 32 + 1, 30, 30); }
          speck(40, 'rgba(0,0,0,0.05)');
          break;
        case 'console':
          c.fillStyle = 'rgba(0,0,0,0.25)'; c.fillRect(0, 0, S, 2); c.fillRect(0, 0, 2, S);
          for (let i = 0; i < 26; i++) { c.fillStyle = ['#e24b4b', '#f1c232', '#58c26b', '#e9e9e9', '#3d3d3d'][(rnd() * 5) | 0]; c.fillRect(4 + ((rnd() * 14) | 0) * 4, 4 + ((rnd() * 14) | 0) * 4, 2, 2); }
          c.fillStyle = 'rgba(0,0,0,0.35)'; c.fillRect(0, 30, S, 2);
          break;
        case 'roof':
          for (let r = 0; r < 8; r++) { c.fillStyle = shade(base, 0.85 + rnd() * 0.3); c.fillRect(0, r * 8, S, 7); c.fillStyle = 'rgba(0,0,0,0.3)'; c.fillRect(0, r * 8 + 7, S, 1); }
          break;
        default: break;
      }
    }, { nearest: true, repeat: true });
    tex.userData.shared = true;
    const p = { map: tex };
    if (sp.shiny) { p.shininess = sp.shiny; p.specular = new T.Color(kind === 'foil' ? 0x887744 : 0x555555); m = new T.MeshPhongMaterial(p); } else m = new T.MeshLambertMaterial(p);
    m.userData.shared = true;
    surfMats.set(key, m);
    return m;
  };

  /* Textured box: tbox(w,h,d,'wood','#b98a55',{x,y,z,...}) */
  B.tbox = function (w, h, d, kind, color, o) {
    const m = new T.Mesh(B.texBoxGeo(w, h, d, B.surfaceTile(kind)), B.surface(kind, color));
    if (o) {
      if (o.x != null) m.position.x = o.x;
      if (o.y != null) m.position.y = o.y;
      if (o.z != null) m.position.z = o.z;
      if (o.rx) m.rotation.x = o.rx * B.RAD;
      if (o.ry) m.rotation.y = o.ry * B.RAD;
      if (o.rz) m.rotation.z = o.rz * B.RAD;
      if (o.name) m.name = o.name;
    }
    m.castShadow = !(o && o.cast === false);
    m.receiveShadow = !(o && o.receive === false);
    return m;
  };
  /* Textured prism/cylinder: UVs follow world size so the surface tile stays consistent. */
  const tcgeos = new Map();
  B.texCylGeo = function (rt, rb, h, seg, tile) {
    const key = [rt, rb, h, seg, tile].join(',');
    let g = tcgeos.get(key);
    if (g) return g;
    g = B.cylGeo(rt, rb, h, seg).clone();
    const uv = g.attributes.uv, circ = Math.PI * (rt + rb);
    for (let i = 0; i < uv.count; i++) uv.setXY(i, (uv.getX(i) * circ) / tile, (uv.getY(i) * h) / tile);
    g.userData.shared = true;
    tcgeos.set(key, g);
    return g;
  };
  B.tcyl = function (rt, rb, h, kind, color, o) {
    const m = new T.Mesh(B.texCylGeo(rt, rb, h, (o && o.seg) || 12, B.surfaceTile(kind)), B.surface(kind, color));
    if (o) {
      if (o.x != null) m.position.x = o.x;
      if (o.y != null) m.position.y = o.y;
      if (o.z != null) m.position.z = o.z;
      if (o.rx) m.rotation.x = o.rx * B.RAD;
      if (o.ry) m.rotation.y = o.ry * B.RAD;
      if (o.rz) m.rotation.z = o.rz * B.RAD;
    }
    m.castShadow = !(o && o.cast === false);
    m.receiveShadow = true;
    return m;
  };
})();
