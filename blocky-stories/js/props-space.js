/* props-space.js
 * Space-age set pieces: lunar module, command/service module, Saturn V, launch tower,
 * Moon-surface kit, parachutes, capsule, recovery ship, Mission Control, and cabins.
 * Everything is built from textured blocks. 1 stud is about 0.35 m.
 */
(function () {
  'use strict';
  const B = window.Blocky, T = THREE, R = B.RAD, P = B.props;
  const add = (g, m) => { g.add(m); return m; };

  /* back-to-back sign so it reads from both sides */
  function sign2(text, w, h, o) {
    const g = new T.Group();
    g.add(B.sign(text, w, h, o));
    const b = B.sign(text, w, h, o);
    b.rotation.y = Math.PI;
    b.position.z = -(o && o.depth ? o.depth : 0.15) - 0.01;
    g.add(b);
    return g;
  }
  P.sign2 = sign2;

  /* ---------- Moon surface kit ---------- */
  P.rocks = function (n, area, seed, color) {
    const g = new T.Group(), r = B.rng(seed || 3);
    for (let i = 0; i < n; i++) {
      const s = 0.35 + Math.pow(r(), 2.2) * 2.2;
      const m = B.tbox(s * (1 + r() * 0.8), s * (0.6 + r() * 0.5), s * (1 + r() * 0.8), 'rock', color || '#8a8780', {
        x: (r() - 0.5) * area, z: (r() - 0.5) * area, y: s * 0.22, ry: r() * 360, rz: (r() - 0.5) * 24, rx: (r() - 0.5) * 24,
      });
      g.add(m);
    }
    return g;
  };

  P.lunarFlag = function () { return P.flag(null, { h: 7.2, w: 4.6, fh: 2.8, rod: true, wave: false }); };

  P.seismometer = function () {
    const g = new T.Group();
    g.add(B.tbox(2.2, 1.2, 2.2, 'foil', '#d7b449', { y: 0.8 }));
    g.add(B.box(2.4, 0.15, 2.4, '#3d4a63', { y: 1.5 }));
    [-1, 1].forEach((s) => g.add(B.tbox(0.12, 1.8, 2.0, 'panel', '#2d3b5c', { x: s * 1.55, y: 1.6, rz: s * -35 })));
    g.add(B.cyl(0.18, 0.18, 1.6, '#cfd3d8', { x: 0.8, y: 2.3, z: 0.8, seg: 6 }));
    return g;
  };
  P.reflector = function () {
    const g = new T.Group();
    g.add(B.box(0.18, 0.18, 0.18, '#666', { y: 0.3 }));
    g.add(B.tbox(0.16, 0.16, 1.2, 'metal', '#8c9097', { y: 0.7, z: -0.3, rx: 30 }));
    const panel = new T.Group();
    panel.position.set(0, 1.4, 0.05);
    panel.rotation.x = -50 * R;
    panel.add(B.tbox(2.3, 1.7, 0.12, 'metal', '#9aa0a8'));
    for (let x = 0; x < 10; x++) for (let y = 0; y < 10; y++) {
      if ((x + y) % 2) continue;
      panel.add(B.box(0.17, 0.17, 0.05, '#b8d9e6', { x: -1.0 + x * 0.22, y: -0.75 + y * 0.16, z: 0.1, cast: false }));
    }
    g.add(panel);
    return g;
  };
  P.plaque = function () {
    return B.sign('HERE MEN FROM THE PLANET EARTH\nFIRST SET FOOT UPON THE MOON\nJULY 1969, A.D.\nWE CAME IN PEACE FOR ALL MANKIND', 3.4, 2.2,
      { bg: '#b9bcc0', fg: '#26282c', font: 'Georgia, serif', px: 160, border: '#6c7076' });
  };
  P.moonCamera = function () {
    const g = new T.Group();
    [[-0.7, -0.5], [0.7, -0.5], [0, 0.8]].forEach((p) => g.add(B.line([p[0] * 1.4, 0, p[1] * 1.4], [0, 3, 0], 0.16, '#a7abb2')));
    g.add(B.tbox(1.2, 1.0, 1.7, 'foil', '#cfd3d8', { y: 3.5 }));
    g.add(B.cyl(0.35, 0.45, 0.9, '#222', { y: 3.5, z: 1.1, rx: 90, seg: 8 }));
    return g;
  };

  /* ---------- Lunar Module (faces +z; ground at y = 0) ---------- */
  P.lm = function (o) {
    o = o || {};
    const spread = o.stowed ? 8.5 : 14, footY = o.stowed ? 3.5 : 0.4;
    const g = new T.Group(), desc = new T.Group(), asc = new T.Group();
    g.add(desc); g.add(asc);
    const gold = '#cfa13d';
    // descent stage
    desc.add(B.tcyl(7, 7, 5.2, 'foil', gold, { seg: 8, y: 5.8, ry: 22.5 }));
    desc.add(B.tcyl(5.6, 5.6, 0.5, 'metal', '#8f949b', { seg: 8, y: 8.45, ry: 22.5 }));
    desc.add(B.tcyl(1.0, 2.5, 3.1, 'metal', '#6a6e75', { seg: 10, y: 2.1 }));
    [0, 90, 180, 270].forEach((deg) => {
      const leg = new T.Group();
      leg.rotation.y = deg * R;
      leg.add(B.line([0, 7.4, 6.0], [0, footY + 0.2, spread], 0.55, gold, 'foil'));
      leg.add(B.line([-1.6, 3.6, 6.6], [0, footY + 2.1, spread * 0.82], 0.28, '#b8bcc2', 'metal'));
      leg.add(B.line([1.6, 3.6, 6.6], [0, footY + 2.1, spread * 0.82], 0.28, '#b8bcc2', 'metal'));
      leg.add(B.line([0, 3.4, 6.5], [0, footY + 0.7, spread - 1.2], 0.2, '#b8bcc2', 'metal'));
      const pad = B.tcyl(1.9, 2.3, 0.4, 'foil', '#d5d7da', { seg: 10, y: footY, x: 0, z: spread });
      leg.add(pad);
      desc.add(leg);
    });
    // ascent stage
    asc.add(B.tcyl(5.4, 5.4, 6.4, 'hull', '#b9b9b2', { seg: 8, y: 11.7, ry: 22.5 }));
    asc.add(B.tbox(9.2, 5.6, 4.2, 'hull', '#bdbdb6', { y: 11.2, z: 3.6 }));
    asc.add(B.tbox(6, 3.4, 2.4, 'foil', gold, { y: 10.2, z: -5.2 }));
    asc.add(B.tbox(3.4, 1.6, 3, 'metal', '#8f949b', { y: 15.4, z: -2 }));
    // windows (two triangular-ish panes), hatch, tunnel, antennas, RCS quads
    [-1, 1].forEach((s) => asc.add(B.box(1.5, 2.1, 0.2, '#10151f', { x: s * 2.8, y: 12.4, z: 5.76, shiny: 90 })));
    asc.add(B.box(2.6, 3, 0.2, '#6b6f77', { y: 10.4, z: 5.74 }));
    asc.add(B.box(2.2, 2.6, 0.12, '#2d3036', { y: 10.4, z: 5.84 }));
    asc.add(B.cyl(1.9, 1.9, 1.3, '#8f949b', { y: 15.2, seg: 10 }));
    asc.add(B.cyl(0.25, 0.25, 4, '#cfd3d8', { y: 17.4, x: 3, z: -1, seg: 6 }));
    asc.add(B.cyl(1.9, 0.2, 0.4, '#e6e6e6', { y: 19.5, x: 3, z: -1, seg: 10 }));
    asc.add(B.cyl(2.2, 2.2, 0.3, '#e6e6e6', { y: 16.0, x: -3, z: -3, rx: 65, seg: 10 }));
    [[-4.6, 4], [4.6, 4], [-4.6, -4], [4.6, -4]].forEach((q) => asc.add(B.tbox(1.4, 1.6, 1.4, 'foil', '#b8bcc2', { x: q[0], y: 12.2, z: q[1] })));
    // porch + ladder on the forward leg
    asc.add(B.tbox(3.6, 0.3, 3.6, 'metal', '#a9adb4', { y: 8.45, z: 6.2 }));
    asc.add(B.box(0.2, 1.4, 0.2, '#a9adb4', { x: -1.7, y: 9.1, z: 7.9 }));
    asc.add(B.box(0.2, 1.4, 0.2, '#a9adb4', { x: 1.7, y: 9.1, z: 7.9 }));
    const top = [0, 8.5, 7.7], bot = [0, 3.0, 11.6];
    [-1.0, 1.0].forEach((x) => g.add(B.line([x, top[1], top[2]], [x, bot[1], bot[2]], 0.24, '#d4d6da', 'metal')));
    for (let i = 0; i < 9; i++) {
      const k = i / 8;
      g.add(B.box(2.2, 0.16, 0.34, '#c4c7cc', { y: bot[1] + (top[1] - bot[1]) * k, z: bot[2] + (top[2] - bot[2]) * k }));
    }
    // plaque bracket
    const pq = P.plaque();
    pq.position.set(0, 5.5, 8.9);
    pq.rotation.x = -43 * R;
    g.add(pq);
    g.userData = { ascent: asc, descent: desc, ladderTop: top, ladderBottom: bot, porch: [0, 8.6, 6.4], hatch: [0, 10.4, 5.9], plaque: pq, spread: spread };
    return g;
  };

  /* ---------- Command & Service Module (nose toward +z) ---------- */
  P.csm = function (o) {
    o = o || {};
    const g = new T.Group(), a = new T.Group(), sm = new T.Group(), cmg = new T.Group();
    g.add(a); a.add(sm); a.add(cmg);
    sm.add(B.tcyl(5.6, 5.6, 21, 'hull', '#dedcd4', { seg: 16, y: 10.5 }));
    sm.add(B.cyl(5.7, 5.7, 1.6, '#35373d', { seg: 16, y: 5.5 }));
    sm.add(B.cyl(5.7, 5.7, 1.6, '#35373d', { seg: 16, y: 16.5 }));
    sm.add(B.cyl(5.55, 5.55, 5.4, '#c9c8c0', { seg: 16, y: 10.8 }));
    sm.add(B.tcyl(1.5, 3.6, 5.5, 'metal', '#74777d', { seg: 12, y: -2.7 }));
    for (let i = 0; i < 4; i++) {
      const q = new T.Group(); q.rotation.y = (i * 90 + 45) * R;
      q.add(B.tbox(1.4, 1.8, 0.8, 'foil', '#b9bcc2', { y: 17.4, z: 5.7 }));
      sm.add(q);
    }
    const cm = B.tcyl(1.3, 5.6, 11, 'hull', '#bdbcb4', { seg: 16, y: 26.6 });
    cmg.add(cm);
    sm.add(B.cyl(5.65, 5.65, 0.8, '#4b4d54', { seg: 16, y: 21.4 }));
    cmg.add(B.box(1.8, 1.2, 0.3, '#10151f', { x: 0, y: 25.5, z: 3.5, rx: -22 }));
    cmg.add(B.cyl(0.35, 0.35, 4.5, '#cfd3d8', { y: 34.8, seg: 6 }));
    cmg.add(B.cyl(1.3, 1.3, 0.8, '#e6e6e6', { y: 32.5, seg: 10 }));
    sm.add(B.cyl(0.2, 0.2, 3.0, '#cfd3d8', { x: -6.3, y: 2.2, z: 0, seg: 6, rz: 28 }));
    sm.add(B.cyl(1.7, 0.3, 0.5, '#e6e6e6', { x: -7.6, y: 0.8, z: 0, seg: 10, rz: 28 }));
    if (o.damaged) {
      sm.add(B.box(0.35, 15.5, 4.8, '#17181b', { x: 5.45, y: 11.3 }));
      sm.add(B.box(0.2, 18, 6.8, '#4a423a', { x: 5.5, y: 11.3, z: -0.1 }));
      sm.add(B.box(0.5, 2.2, 2.6, '#cfc9c0', { x: 6.2, y: 3.2, z: 0.8, rz: 18, rx: 10 }));
      sm.add(B.line([5.4, 15, 1.4], [8.6, 20, 3.2], 0.12, '#222'));
      sm.add(B.line([5.4, 9, -1.6], [7.8, 5, -3.5], 0.12, '#444'));
    }
    a.rotation.x = 90 * R;
    if (o.lm) {
      const lm = P.lm({ stowed: true });
      lm.rotation.x = -90 * R;
      lm.position.z = 53;
      g.add(lm);
      g.userData.lm = lm;
    }
    g.userData.nose = [0, 0, 37];
    g.userData.sm = sm; g.userData.cm = cmg; g.userData.body = a;
    return g;
  };

  /* ---------- Saturn V (upright, base at y = 0, 316 studs tall) ---------- */
  function sicTexture() {
    return B.canvasTex(256, 256, (c) => {
      c.fillStyle = '#f2f2ee'; c.fillRect(0, 0, 256, 256);
      c.fillStyle = '#17181b';
      c.fillRect(0, 90, 64, 140); c.fillRect(128, 90, 64, 140);
      c.fillRect(0, 12, 64, 36); c.fillRect(128, 12, 64, 36);
      c.fillStyle = '#17181b'; c.fillRect(0, 232, 256, 12);
      c.fillStyle = '#17181b'; c.font = '700 22px Rubik, Arial'; c.textAlign = 'center';
      c.save(); c.translate(96, 160); c.rotate(-Math.PI / 2); c.fillText('UNITED STATES', 0, 0); c.restore();
      c.fillStyle = '#c53a3a'; c.fillRect(224, 40, 16, 6);
    }, { nearest: true });
  }
  P.saturn = function () {
    const g = new T.Group();
    const white = '#f0f0ec';
    const mk = (rt, rb, h, y, mat, seg) => {
      const m = new T.Mesh(B.cylGeo(rt, rb, h, seg || 20), mat);
      m.position.y = y; m.castShadow = true; m.receiveShadow = true;
      return add(g, m);
    };
    const hull = B.surface('hull', white);
    const sic = new T.MeshLambertMaterial({ map: sicTexture() });
    mk(14.4, 14.4, 120, 60, sic);
    mk(14.5, 14.5, 3, 121.5, B.mat('#17181b'));
    mk(14.4, 14.4, 71, 158, hull);
    mk(14.5, 14.5, 3, 123.5, B.mat('#e8e8e4'));
    mk(14.5, 14.5, 2.4, 194, B.mat('#17181b'));
    mk(14.4, 9.4, 12, 201, B.surface('hull', '#d2d2cc'));
    mk(9.4, 9.4, 51, 232.5, hull);
    mk(9.5, 9.5, 2.6, 259.3, B.mat('#17181b'));
    mk(9.4, 9.4, 2.6, 262, B.surface('hull', '#cfcfc9'));
    mk(9.4, 5.6, 23, 275, hull);
    // CSM inside the SLA's shadow, with the top visible
    mk(5.6, 5.6, 21, 297.5, B.surface('hull', '#dedcd4'));
    // Launch escape system
    mk(5.6, 1.3, 10, 313, B.surface('hull', '#cfcdc4'));
    mk(1.6, 1.6, 14, 325, B.mat('#e7e7e3'));
    mk(1.6, 0.3, 4, 334, B.mat('#e7e7e3'));
    const truss = new T.Group();
    [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach((s) => truss.add(B.line([s[0] * 1.5, 318, s[1] * 1.5], [s[0] * 0.6, 322, s[1] * 0.6], 0.3, '#e7e7e3')));
    g.add(truss);
    // F-1 engines + fins
    [[0, 0], [7, 7], [-7, 7], [7, -7], [-7, -7]].forEach((p) => g.add(B.tcyl(2.6, 3.4, 8, 'metal', '#5c5f66', { x: p[0], z: p[1], y: -3, seg: 10 })));
    [0, 90, 180, 270].forEach((d) => {
      const f = new T.Group(); f.rotation.y = d * R;
      f.add(B.tbox(0.6, 24, 11, 'hull', '#17181b', { y: 8, z: 18.2 }));
      f.add(B.tbox(0.6, 3, 8, 'hull', '#d0d0cb', { y: -2.5, z: 17 }));
      f.add(B.tbox(0.5, 1.4, 1.2, 'metal', '#5c5f66', { y: 20, z: 15.4 }));
      g.add(f);
    });
    g.userData = { engines: [[0, 0], [7, 7], [-7, 7], [7, -7], [-7, -7]], height: 335, s1c: 120, sii: 194, siv: 262 };
    return g;
  };

  /* Pad: mobile launcher deck + umbilical tower with swing arms. Rocket base sits at y = deck. */
  P.launchPad = function () {
    const g = new T.Group();
    const deck = 22;
    g.add(B.tbox(110, deck, 100, 'concrete', '#a9a79f', { y: deck / 2, x: 8 }));
    g.add(B.tbox(120, 1, 110, 'concrete', '#8f8d86', { y: 0.5, x: 8 }));
    // exhaust hole look on top
    g.add(B.box(26, 0.3, 26, '#26262a', { y: deck + 0.05 }));
    // tower
    const H = 350, tx = 52, hw = 9;
    const tower = new T.Group(); tower.position.x = tx; tower.position.y = deck;
    [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach((s) => tower.add(B.tbox(2, H, 2, 'metal', '#c24b32', { x: s[0] * hw, z: s[1] * hw, y: H / 2 })));
    for (let y = 0; y <= H; y += 25) {
      [[0, -hw, 2 * hw, 0], [0, hw, 2 * hw, 0], [-hw, 0, 0, 2 * hw], [hw, 0, 0, 2 * hw]].forEach((b) => tower.add(B.box(b[2] || 1.2, 1.2, b[3] || 1.2, '#b8432c', { x: b[0], z: b[1], y: y })));
      if (y < H) {
        tower.add(B.line([-hw, y, -hw], [hw, y + 25, -hw], 0.5, '#b8432c'));
        tower.add(B.line([hw, y, hw], [-hw, y + 25, hw], 0.5, '#b8432c'));
        tower.add(B.line([-hw, y, hw], [-hw, y + 25, -hw], 0.5, '#b8432c'));
        tower.add(B.line([hw, y, -hw], [hw, y + 25, hw], 0.5, '#b8432c'));
      }
    }
    tower.add(B.tbox(26, 5, 22, 'concrete', '#d7d5cd', { y: H + 3 }));
    tower.add(B.cyl(0.5, 0.5, 14, '#d8d8d8', { y: H + 12, seg: 6 }));
    g.add(tower);
    // swing arms
    const arms = [];
    [70, 120, 170, 225, 280, 316].forEach((y, i) => {
      const piv = new T.Group();
      piv.position.set(tx - hw, deck + y, -hw + 1);
      const len = tx - hw - 15.5;
      piv.add(B.tbox(len, 4.2, 5, 'panel', '#eeeeea', { x: -len / 2, y: 0, z: hw - 1 }));
      piv.add(B.tbox(5, 5.8, 6.2, 'panel', '#d9d9d3', { x: -len + 2, y: 0.5, z: hw - 1 }));
      piv.userData.open = 0;
      g.add(piv);
      arms.push(piv);
    });
    g.userData = { deck: deck, arms: arms, tower: tower, towerTop: H + deck };
    return g;
  };

  /* The Vehicle Assembly Building, as a backdrop. */
  P.vab = function () {
    const g = new T.Group();
    g.add(B.tbox(300, 440, 260, 'panel', '#e7e6e1', { y: 220 }));
    g.add(B.tbox(120, 380, 40, 'panel', '#dcdbd5', { y: 190, z: 150, x: 90 }));
    for (let i = 0; i < 6; i++) g.add(B.box(300.5, 2.4, 260.5, '#5a6370', { y: 70 + i * 62 }));
    g.add(B.sign('', 120, 60, { bg: '#2b3f7d', px: 6, x: -70, y: 340, z: 130.2 }));
    const flag = B.canvasTex(210, 110, (c) => {
      for (let i = 0; i < 13; i++) { c.fillStyle = i % 2 ? '#f4f4f4' : '#c2272d'; c.fillRect(0, (i * 110) / 13, 210, 110 / 13 + 1); }
      c.fillStyle = '#243a7a'; c.fillRect(0, 0, 84, 60);
      c.fillStyle = '#fff'; for (let r = 0; r < 9; r++) for (let k = 0; k < (r % 2 ? 5 : 6); k++) c.fillRect(7 + k * 13 + (r % 2 ? 6 : 0), 5 + r * 6, 3, 3);
    }, { nearest: true });
    const fl = new T.Mesh(new T.PlaneGeometry(130, 68), new T.MeshBasicMaterial({ map: flag }));
    fl.position.set(-70, 350, 130.4);
    g.add(fl);
    g.add(B.sign('NASA', 70, 24, { bg: '#e7e6e1', fg: '#c53a3a', px: 14, x: 95, y: 360, z: 130.3, font: 'Lilita One, Arial Black, sans-serif' }));
    g.add(B.tbox(150, 220, 3, 'concrete', '#cfcdc6', { y: 110, x: 140, z: 131 }));
    return g;
  };

  /* ---------- Command Module on parachutes / after splashdown ---------- */
  function chuteTex() {
    return B.canvasTex(192, 8, (c) => {
      for (let i = 0; i < 12; i++) { c.fillStyle = i % 2 ? '#f4f1e8' : '#e8641c'; c.fillRect(i * 16, 0, 16, 8); }
    }, { nearest: true });
  }
  let _chuteMat = null;
  P.capsule = function () {
    const g = new T.Group();
    const body = new T.Group();
    g.add(body);
    body.add(B.tcyl(1.3, 5.6, 11, 'hull', '#bdbcb4', { seg: 16, y: 5.5 }));
    body.add(B.cyl(5.5, 5.2, 1.1, '#3b2c26', { seg: 16, y: -0.4 }));
    body.add(B.box(1.8, 1.2, 0.3, '#10151f', { y: 4.8, z: 3.9, rx: -22 }));
    body.add(B.cyl(0.4, 0.4, 2, '#cfd3d8', { y: 12, seg: 6 }));
    g.userData.body = body;
    // flotation bags (hidden until splashdown)
    const bags = new T.Group();
    [0, 120, 240].forEach((d) => {
      const bag = B.sphere(1.9, '#e8641c', { scale: [1, 1.5, 1], x: Math.sin(d * R) * 3.4, z: Math.cos(d * R) * 3.4, y: 11, ws: 10, hs: 8 });
      bags.add(bag);
    });
    bags.visible = false;
    g.add(bags);
    g.userData.bags = bags;
    return g;
  };
  /* Three canopies above a capsule (the capsule's apex is at y = 12 in its own frame). */
  P.parachutes = function (capsule) {
    _chuteMat = _chuteMat || new T.MeshLambertMaterial({ map: chuteTex(), side: T.DoubleSide });
    const g = new T.Group();
    const spots = [[-26, 70, 4], [0, 78, -6], [26, 70, 4]];
    spots.forEach((p, i) => {
      const dome = new T.Mesh(new T.SphereGeometry(30, 24, 8, 0, Math.PI * 2, 0, Math.PI * 0.5), _chuteMat);
      dome.position.set(p[0], p[1], p[2]);
      dome.scale.y = 0.75;
      dome.castShadow = true;
      g.add(dome);
      for (let k = 0; k < 6; k++) {
        const a = (k / 6) * Math.PI * 2;
        g.add(B.line([p[0] + Math.cos(a) * 29, p[1] + 2, p[2] + Math.sin(a) * 29], [0, 12, 0], 0.12, '#e8e0cc'));
      }
    });
    g.position.y = 0;
    return g;
  };

  /* ---------- Recovery ship ---------- */
  P.ship = function (o) {
    o = o || {};
    const g = new T.Group();
    const L = o.len || 420, W = o.w || 66;
    g.add(B.tbox(W, 34, L, 'metal', o.hull || '#7a828c', { y: 6 }));
    g.add(B.tbox(W + 18, 3, L - 40, 'concrete', '#555a60', { y: 24, x: 8 }));
    g.add(B.tbox(W - 4, 1, L - 20, 'concrete', '#6d7279', { y: 23.2 }));
    g.add(B.tbox(18, 32, 74, 'panel', '#9aa1a9', { x: W / 2 - 4, y: 40, z: 8 }));
    g.add(B.tbox(20, 7, 40, 'metal', '#6d747c', { x: W / 2 - 4, y: 60, z: 8 }));
    g.add(B.cyl(0.8, 0.8, 30, '#c8cdd2', { x: W / 2 - 4, y: 80, z: 4, seg: 6 }));
    g.add(B.sign(o.number || '12', 16, 14, { bg: '#7a828c', fg: '#f4f1e8', px: 20, x: 0, y: 14, z: L / 2 + 0.2, font: 'Lilita One, Arial Black' }));
    g.add(B.sign(o.number || '12', 16, 14, { bg: '#7a828c', fg: '#f4f1e8', px: 20, x: 0, y: 24, z: -L / 2 + 0.3, ry: 180 }));
    return g;
  };
  P.helicopter = function () {
    const g = new T.Group();
    g.add(B.tbox(8, 7, 20, 'metal', '#5f6b4f', { y: 6 }));
    g.add(B.box(6.4, 4, 4, '#10151f', { y: 6.6, z: 8.4, shiny: 80 }));
    g.add(B.tbox(2, 3, 18, 'metal', '#5f6b4f', { y: 8, z: -18 }));
    g.add(B.box(0.4, 4, 3, '#444', { y: 12, z: -26 }));
    const rotor = new T.Group(); rotor.position.y = 10.2;
    [0, 90].forEach((r) => rotor.add(B.box(1.2, 0.18, 44, '#2b2d30', { ry: r })));
    g.add(rotor);
    [-2.6, 2.6].forEach((x) => g.add(B.box(0.4, 0.4, 14, '#444', { x: x, y: 1.4, z: 1 })));
    g.userData.rotor = rotor;
    return g;
  };

  /* ---------- Mission Control ---------- */
  function worldMap(ctx, w, h, t) {
    ctx.fillStyle = '#0c1a2e'; ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = 'rgba(120,180,255,0.18)'; ctx.lineWidth = 1;
    for (let x = 0; x <= w; x += w / 12) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke(); }
    for (let y = 0; y <= h; y += h / 6) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }
    ctx.fillStyle = '#2a5a3c';
    [[0.08, 0.2, 0.2, 0.3], [0.2, 0.55, 0.1, 0.3], [0.45, 0.2, 0.12, 0.2], [0.47, 0.42, 0.1, 0.28], [0.58, 0.18, 0.28, 0.3], [0.8, 0.62, 0.1, 0.12]].forEach((c) => ctx.fillRect(c[0] * w, c[1] * h, c[2] * w, c[3] * h));
    ctx.strokeStyle = '#ffd24a'; ctx.lineWidth = 3; ctx.beginPath();
    for (let i = 0; i <= 120; i++) {
      const x = (i / 120) * w, y = h / 2 + Math.sin(i / 120 * Math.PI * 4 - 0.6) * h * 0.28;
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
    }
    ctx.stroke();
    const tt = (t * 0.05) % 1;
    ctx.fillStyle = '#ff5a4a';
    ctx.beginPath(); ctx.arc(tt * w, h / 2 + Math.sin(tt * Math.PI * 4 - 0.6) * h * 0.28, 7, 0, 7); ctx.fill();
    ctx.fillStyle = '#9fd0ff'; ctx.font = '700 ' + Math.round(h * 0.07) + 'px Courier New, monospace'; ctx.textAlign = 'left';
    ctx.fillText('MISSION CONTROL CENTER  HOUSTON', 14, h * 0.1);
  }
  function trajectory(ctx, w, h, t) {
    ctx.fillStyle = '#0a1426'; ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = 'rgba(120,180,255,0.15)';
    for (let x = 0; x <= w; x += w / 16) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke(); }
    for (let y = 0; y <= h; y += h / 8) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }
    ctx.fillStyle = '#3d7bd6'; ctx.beginPath(); ctx.arc(w * 0.16, h / 2, h * 0.12, 0, 7); ctx.fill();
    ctx.fillStyle = '#bfbfbf'; ctx.beginPath(); ctx.arc(w * 0.82, h / 2, h * 0.05, 0, 7); ctx.fill();
    ctx.strokeStyle = '#ffd24a'; ctx.lineWidth = 3; ctx.setLineDash([10, 8]);
    ctx.beginPath();
    ctx.moveTo(w * 0.2, h * 0.43); ctx.bezierCurveTo(w * 0.5, h * 0.05, w * 0.95, h * 0.1, w * 0.9, h * 0.48);
    ctx.bezierCurveTo(w * 0.86, h * 0.9, w * 0.5, h * 0.95, w * 0.2, h * 0.56);
    ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = '#9fd0ff'; ctx.font = '700 ' + Math.round(h * 0.07) + 'px Courier New, monospace'; ctx.textAlign = 'left';
    ctx.fillText('TRAJECTORY', 14, h * 0.1);
    ctx.fillStyle = Math.floor(t * 2) % 2 ? '#ff5a4a' : '#7a2a24';
    ctx.beginPath(); ctx.arc(w * 0.6, h * 0.1, 6, 0, 7); ctx.fill();
  }
  P.screenDraw = { worldMap: worldMap, trajectory: trajectory };

  /* A live canvas screen: call .userData.refresh(time) to redraw. */
  P.screen = function (w, h, draw, px) {
    px = px || 16;
    const cw = Math.round(w * px), ch = Math.round(h * px);
    const cv = document.createElement('canvas');
    cv.width = cw; cv.height = ch;
    const ctx = cv.getContext('2d');
    const tex = new T.CanvasTexture(cv);
    tex.userData = {};
    const face = new T.MeshBasicMaterial({ map: tex });
    const side = B.mat('#1a1d24');
    const m = new T.Mesh(B.boxGeo(w, h, 0.6), [side, side, side, side, face, side]);
    m.userData.refresh = (t) => { draw(ctx, cw, ch, t || 0); tex.needsUpdate = true; };
    m.userData.draw = draw;
    m.userData.refresh(0);
    return m;
  };

  P.missionControl = function (o) {
    o = o || {};
    const g = new T.Group();
    g.add(B.tbox(110, 0.6, 90, 'carpet', '#4f6048', { y: -0.3 }));
    g.add(B.tbox(110, 44, 1.2, 'panel', '#cfd2cc', { y: 22, z: -45 }));
    [-55, 55].forEach((x) => g.add(B.tbox(1.2, 44, 90, 'panel', '#c4c8c2', { y: 22, x: x })));
    const scr = P.screen(62, 30, worldMap, 14);
    scr.position.set(0, 26, -44.2);
    g.add(scr);
    const side = P.screen(14, 9, (c, w, h, t) => {
      c.fillStyle = '#0b1220'; c.fillRect(0, 0, w, h);
      c.fillStyle = '#7dff9a'; c.font = '700 ' + Math.round(h * 0.34) + 'px Courier New, monospace'; c.textAlign = 'center';
      c.fillText('MET', w / 2, h * 0.38);
      const s = Math.floor(t) % 60, m = Math.floor(t / 60) % 60, hh = Math.floor(t / 3600) % 100;
      c.fillText([hh, m, s].map((v) => String(v).padStart(2, '0')).join(':'), w / 2, h * 0.82);
    }, 12);
    side.position.set(-42, 29, -44.2);
    g.add(side);
    const rows = ['FLIGHT', 'CAPCOM', 'FIDO', 'GUIDO', 'RETRO', 'EECOM', 'GNC', 'SURGEON', 'TELMU', 'CONTROL', 'INCO', 'PROCEDURES'];
    const seats = {};
    const names = o.rows || [
      ['FIDO', 'GUIDO', 'RETRO', 'SURGEON', 'CAPCOM'],
      ['EECOM', 'GNC', 'TELMU', 'CONTROL', 'INCO'],
      ['FLIGHT', 'PROCEDURES', 'NETWORK', 'AFD', 'PAO'],
      ['', '', '', '', ''],
    ];
    names.forEach((row, r) => {
      const z = -20 + r * 11, y = r * 1.0;
      g.add(B.tbox(104, y + 0.6, 10.5, 'concrete', '#8a8d8a', { y: (y + 0.6) / 2 - 0.3, z: z + 1.6 }));
      row.forEach((n, i) => {
        const x = -36 + i * 18;
        g.add(B.tbox(9.5, 2.2, 3.6, 'console', '#59606b', { x: x, y: y + 1.3, z: z - 1 }));
        g.add(B.tbox(9.5, 0.35, 4.2, 'console', '#3a4048', { x: x, y: y + 2.5, z: z - 0.8 }));
        g.add(B.tbox(4.2, 3.2, 2.4, 'console', '#2f343c', { x: x - 2, y: y + 4.1, z: z - 1.4 }));
        g.add(B.box(3.2, 2.2, 0.15, '#1a3a24', { x: x - 2, y: y + 4.2, z: z - 0.18, emissive: '#1d7a3a' }));
        g.add(B.box(3.4, 0.2, 2.2, '#cfd3d8', { x: x + 2.4, y: y + 2.75, z: z - 0.3 }));
        g.add(B.tbox(2.0, 0.6, 2.0, 'wood', '#3c3027', { x: x, y: y + 0.9, z: z + 3.4 }));
        g.add(B.tbox(0.3, 1, 0.3, 'metal', '#222', { x: x, y: y + 0.4, z: z + 3.4 }));
        if (n) {
          const sg = sign2(n, 8, 1.7, { bg: '#1c2a46', fg: '#f4f1e8', px: 40, border: '#6b7fae' });
          sg.position.set(x, y + 8.4, z - 1);
          g.add(sg);
          g.add(B.box(0.2, 3.4, 0.2, '#6b7fae', { x: x, y: y + 6.7, z: z - 1.1 }));
          seats[n] = { pos: [x, y, z + 3.4], heading: 180, row: r };
        }
      });
    });
    g.userData = { seats: seats, screen: scr, side: side, rowNames: rows };
    return g;
  };

  /* ---------- Cabin (the interior of a command module or lunar module) ---------- */
  P.cabin = function (o) {
    o = o || {};
    const W = o.w || 22, H = o.h || 12, D = o.d || 18;
    const g = new T.Group();
    const wall = o.wall || '#6e7480';
    g.add(B.tbox(W, 0.6, D, 'metal', '#5b6068', { y: -0.3 }));
    g.add(B.tbox(W, 0.6, D, 'panel', '#8a909b', { y: H + 0.3 }));
    [-1, 1].forEach((s) => g.add(B.tbox(0.6, H, D, 'panel', wall, { x: s * (W / 2 + 0.3), y: H / 2 })));
    // front wall (toward +z... the crew looks toward -z) with a window
    const ww = 6, wh = 4.4, wy = H * 0.62;
    g.add(B.tbox((W - ww) / 2, H, 0.6, 'panel', wall, { x: -(W + ww) / 4, y: H / 2, z: -D / 2 }));
    g.add(B.tbox((W - ww) / 2, H, 0.6, 'panel', wall, { x: (W + ww) / 4, y: H / 2, z: -D / 2 }));
    g.add(B.tbox(ww, wy - wh / 2, 0.6, 'panel', wall, { y: (wy - wh / 2) / 2, z: -D / 2 }));
    g.add(B.tbox(ww, H - wy - wh / 2, 0.6, 'panel', wall, { y: wy + wh / 2 + (H - wy - wh / 2) / 2, z: -D / 2 }));
    g.add(B.box(ww + 0.8, 0.4, 0.8, '#2b2f36', { y: wy + wh / 2, z: -D / 2 }));
    g.add(B.box(ww + 0.8, 0.4, 0.8, '#2b2f36', { y: wy - wh / 2, z: -D / 2 }));
    g.add(B.box(0.4, wh, 0.8, '#2b2f36', { x: -ww / 2, y: wy, z: -D / 2 }));
    g.add(B.box(0.4, wh, 0.8, '#2b2f36', { x: ww / 2, y: wy, z: -D / 2 }));
    // back wall panel with switches
    g.add(B.tbox(W, H, 0.6, 'console', '#5a606b', { y: H / 2, z: D / 2 }));
    // instrument panel under the window
    g.add(B.tbox(W - 4, 3.2, 2.2, 'console', '#4a505b', { y: 1.9, z: -D / 2 + 1.5 }));
    g.add(B.box(3.2, 1.6, 0.15, '#1a3a24', { x: -4, y: 3.4, z: -D / 2 + 2.6, emissive: '#1d7a3a' }));
    g.add(B.box(3.2, 1.6, 0.15, '#3a1a1a', { x: 4, y: 3.4, z: -D / 2 + 2.6, emissive: '#a02424' }));
    g.add(B.tbox(W - 6, 2.2, 3, 'console', '#40454f', { y: 0.5, z: D / 2 - 2.5 }));
    // hatch and handrails
    g.add(B.cyl(2.2, 2.2, 0.5, '#8f949b', { x: -W / 2 + 0.7, y: 6.2, rz: 90, seg: 12 }));
    g.add(B.box(0.3, 0.3, 8, '#cfd3d8', { x: W / 2 - 1, y: H - 2.2 }));
    g.userData = { window: [0, wy, -D / 2], w: W, h: H, d: D };
    return g;
  };

  /* The Apollo 13 "mailbox": a square command-module CO2 canister joined to the round lunar-module
   * system with a suit hose, a plastic bag, a cardboard flight-plan cover and duct tape. */
  P.mailbox = function () {
    const g = new T.Group(), parts = {};
    parts.square = new T.Group();
    parts.square.add(B.tbox(3.4, 3.4, 1.7, 'metal', '#a4aab2', { y: 0 }));
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) parts.square.add(B.box(0.55, 0.55, 0.12, '#3a3f47', { x: i * 0.9, y: j * 0.9, z: 0.88 }));
    parts.square.position.set(-2.6, 0, 0);
    parts.round = new T.Group();
    parts.round.add(B.cyl(1.7, 1.7, 3.2, '#c6cad0', { seg: 16, rx: 90, z: 0 }));
    parts.round.add(B.cyl(1.2, 1.2, 0.2, '#3a3f47', { seg: 12, rx: 90, z: 1.6 }));
    parts.round.position.set(3.2, 0, 0);
    parts.cover = B.tbox(3.8, 2.8, 0.18, 'wood', '#cdb98e', { x: 0.2, y: 0.2, z: 1.05, ry: 8, rz: -5 });
    parts.bag = B.box(3.2, 2.2, 0.5, '#d7ecf5', { x: 0.3, y: -0.2, z: 1.5, opacity: 0.45, cast: false, shiny: 70 });
    parts.hose = new T.Group();
    parts.hose.add(B.line([0.6, -1.3, 0.7], [1.4, -2.6, 1.6], 0.5, '#e8e4da'));
    parts.hose.add(B.line([1.4, -2.6, 1.6], [3.4, -2.2, 1.4], 0.5, '#e8e4da'));
    parts.tape = new T.Group();
    [-1.2, 0, 1.2].forEach((x) => parts.tape.add(B.box(0.45, 3.4, 0.14, '#8d9399', { x: x + 0.25, y: 0.2, z: 1.6, rz: 6 })));
    parts.tape.add(B.box(5.4, 0.45, 0.14, '#8d9399', { x: 0.4, y: 0.4, z: 1.62, rz: -3 }));
    Object.keys(parts).forEach((k) => g.add(parts[k]));
    g.userData.parts = parts;
    return g;
  };

  /* A small floating Earth/Moon rock "hero" prop for shelves etc. */
  P.rock = function (r, color) { return B.tbox(r * 1.6, r, r * 1.3, 'rock', color || '#8a8780', { y: r * 0.4, ry: 30 }); };
})();
