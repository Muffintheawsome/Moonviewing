/* props.js
 * Reusable set pieces built from textured blocks: general props, and everything
 * for the Wright brothers story (the 1903 Flyer, launch rail, camp building, bicycles,
 * wind tunnel, telegram).
 */
(function () {
  'use strict';
  const B = window.Blocky, T = THREE, R = B.RAD;
  const P = (B.props = {});

  /* A thin beam between two points. */
  B.line = function (a, b, th, color, kind) {
    a = B.toVec(a).clone();
    b = B.toVec(b).clone();
    const len = Math.max(0.01, a.distanceTo(b));
    const m = kind ? B.tbox(th, th, len, kind, color) : B.box(th, th, len, color);
    m.position.copy(a).add(b).multiplyScalar(0.5);
    m.quaternion.setFromUnitVectors(new T.Vector3(0, 0, 1), b.clone().sub(a).normalize());
    m.castShadow = false;
    return m;
  };
  const add = (g, m) => { g.add(m); return m; };

  /* ---------- flags ---------- */
  let flagTexture = null;
  function usFlagTex() {
    if (flagTexture) return flagTexture;
    flagTexture = B.canvasTex(190, 100, (c) => {
      for (let i = 0; i < 13; i++) { c.fillStyle = i % 2 ? '#f4f4f4' : '#c2272d'; c.fillRect(0, (i * 100) / 13, 190, 100 / 13 + 1); }
      c.fillStyle = '#243a7a'; c.fillRect(0, 0, 76, 54);
      c.fillStyle = '#fff';
      for (let r = 0; r < 9; r++) for (let k = 0; k < (r % 2 ? 5 : 6); k++) c.fillRect(6 + k * 12 + (r % 2 ? 6 : 0), 5 + r * 5.4, 3, 3);
    }, { nearest: true });
    flagTexture.userData.shared = true;
    return flagTexture;
  }
  /* A flag on a pole. opts: {h, w, fh, rod, wave, color} */
  P.flag = function (s, o) {
    o = Object.assign({ h: 14, w: 9, fh: 5.2, rod: false, wave: true }, o || {});
    const g = new T.Group();
    g.add(B.cyl(0.22, 0.22, o.h, '#d8d8d8', { y: o.h / 2, seg: 8 }));
    g.add(B.sphere(0.4, '#e8c35a', { y: o.h + 0.2 }));
    const geo = new T.PlaneGeometry(o.w, o.fh, 12, 2);
    const plane = new T.Mesh(geo, o.color ? new T.MeshLambertMaterial({ color: o.color, side: T.DoubleSide }) : new T.MeshLambertMaterial({ map: usFlagTex(), side: T.DoubleSide }));
    plane.position.set(o.w / 2 + 0.2, o.h - o.fh / 2 - 0.4, 0);
    plane.castShadow = true;
    g.add(plane);
    if (o.rod) g.add(B.box(o.w + 0.4, 0.22, 0.22, '#d8d8d8', { x: o.w / 2 + 0.2, y: o.h - 0.5 }));
    if (o.wave && s) {
      const pos = geo.attributes.position, base = [];
      for (let i = 0; i < pos.count; i++) base.push(pos.getX(i));
      s.onUpdate((dt, t) => {
        for (let i = 0; i < pos.count; i++) {
          const k = (base[i] + o.w / 2) / o.w;
          pos.setZ(i, Math.sin(base[i] * 0.9 - t * 5) * 0.6 * k);
        }
        pos.needsUpdate = true;
        geo.computeVertexNormals();
      });
    }
    return g;
  };

  /* ---------- small things ---------- */
  P.coin = () => B.cyl(0.75, 0.75, 0.15, '#e8c35a', { shiny: 100, seg: 14 });
  P.crate = (w, h, d, color) => B.tbox(w, h, d, 'wood', color || '#a8794a', { y: h / 2 });
  P.tripodCamera = function () {
    const g = new T.Group();
    [[-0.9, -0.5], [0.9, -0.5], [0, 0.9]].forEach((p) => g.add(B.line([p[0] * 1.8, 0, p[1] * 1.8], [0, 3.4, 0], 0.24, '#5a4025')));
    g.add(B.tbox(1.9, 1.6, 2.3, 'wood', '#6b4a2d', { y: 4.2 }));
    g.add(B.cyl(0.55, 0.7, 1.0, '#222', { y: 4.2, z: 1.6, rx: 90, seg: 10 }));
    g.add(B.box(2.0, 0.25, 2.4, '#222', { y: 5.1 }));
    return g;
  };
  P.stake = function (label, h) {
    const g = new T.Group();
    h = h || 5;
    g.add(B.tbox(0.4, h, 0.4, 'wood', '#a8794a', { y: h / 2 }));
    g.add(B.sign(label, 5.2, 1.7, { bg: '#f2ead2', fg: '#3a2a14', y: h - 0.2, z: 0.3, border: '#7a5a30' }));
    return g;
  };
  P.telegram = function (w) {
    return B.sign('SUCCESS FOUR FLIGHTS THURSDAY MORNING\nALL AGAINST TWENTY ONE MILE WIND\nSTARTED FROM LEVEL WITH ENGINE POWER ALONE\nAVERAGE SPEED THROUGH AIR THIRTY ONE MILES\nLONGEST 57 SECONDS INFORM PRESS\nHOME CHRISTMAS    OREVELLE WRIGHT', w || 7.6, 4.6,
      { bg: '#f3ecd4', fg: '#2b2418', font: 'Courier New, monospace', weight: '700', border: '#c9b98a', align: 'center' });
  };

  /* ---------- bicycle ---------- */
  const wheelGeo = () => {
    const key = 'wheel';
    const g = new T.TorusGeometry(2.0, 0.24, 5, 16);
    const n = g.toNonIndexed(); n.computeVertexNormals();
    n.userData.shared = true;
    return n;
  };
  let _wheelGeo = null;
  P.bicycle = function (color) {
    color = color || '#b23a48';
    const g = new T.Group();
    _wheelGeo = _wheelGeo || wheelGeo();
    [-3.4, 3.4].forEach((z) => {
      const w = new T.Group();
      w.position.set(0, 2.25, z);
      const tire = new T.Mesh(_wheelGeo, B.mat('#1f1f23'));
      tire.rotation.y = Math.PI / 2;
      tire.castShadow = true;
      w.add(tire);
      for (let i = 0; i < 4; i++) w.add(B.box(0.1, 3.8, 0.1, '#cfd3d8', { rx: i * 45, cast: false }));
      w.add(B.cyl(0.4, 0.4, 0.5, '#cfd3d8', { rz: 90, seg: 8 }));
      g.add(w);
    });
    const tube = (a, b) => g.add(B.line(a, b, 0.3, color));
    tube([0, 2.25, -3.4], [0, 2.4, -0.4]); tube([0, 2.4, -0.4], [0, 4.6, -0.9]); tube([0, 4.6, -0.9], [0, 4.6, 2.4]);
    tube([0, 2.4, -0.4], [0, 4.6, 2.4]); tube([0, 4.6, 2.4], [0, 2.25, 3.4]); tube([0, 4.6, -0.9], [0, 2.25, -3.4]);
    g.add(B.box(0.3, 0.3, 0.3, '#cfd3d8', { y: 4.9, z: 2.5 }));
    g.add(B.box(2.6, 0.25, 0.25, '#2a2a2e', { y: 5.4, z: 2.5 }));
    g.add(B.box(0.9, 0.28, 1.6, '#2a2018', { y: 5.1, z: -1.1 }));
    g.add(B.cyl(0.55, 0.55, 0.2, '#cfd3d8', { y: 2.4, z: -0.4, rz: 90, seg: 8 }));
    return g;
  };

  /* ---------- workshop pieces ---------- */
  P.workbench = function (w, d) {
    const g = new T.Group();
    g.add(B.tbox(w, 0.5, d, 'wood', '#9a6b3c', { y: 3.2 }));
    [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach((p) => g.add(B.tbox(0.5, 3, 0.5, 'wood', '#7a5230', { x: (p[0] * (w - 1)) / 2, z: (p[1] * (d - 1)) / 2, y: 1.5 })));
    g.add(B.tbox(w - 1, 0.3, d - 1, 'wood', '#6d4a2b', { y: 1.0 }));
    return g;
  };
  P.shelf = function (w, h, items) {
    const g = new T.Group();
    g.add(B.tbox(0.4, h, 2, 'wood', '#6d4a2b', { x: -w / 2, y: h / 2 }));
    g.add(B.tbox(0.4, h, 2, 'wood', '#6d4a2b', { x: w / 2, y: h / 2 }));
    const rows = Math.max(2, Math.round(h / 3.2));
    for (let i = 0; i <= rows; i++) {
      const y = (i * h) / rows;
      g.add(B.tbox(w, 0.35, 2, 'wood', '#8a6038', { y: y }));
      if (i < rows && items) for (let k = 0; k < Math.floor(w / 2.4); k++) g.add(B.box(1.3 + (k % 3) * 0.3, 1.1 + ((k + i) % 3) * 0.5, 1.2, ['#b23a48', '#d8b04a', '#4a6fa5', '#6b8f4e'][(k + i) % 4], { x: -w / 2 + 1.4 + k * 2.4, y: y + 0.9 }));
    }
    return g;
  };
  /* 1901 wind tunnel: a long wooden box with a fan, a glass top and a balance on top. */
  P.windTunnel = function () {
    const g = new T.Group();
    g.add(B.tbox(3.4, 3.0, 14, 'wood', '#a8794a', { y: 4.3 }));
    g.add(B.box(2.6, 0.12, 8.5, '#bfe3f2', { y: 5.85, z: 1.0, opacity: 0.55 }));
    const fan = new T.Group();
    fan.position.set(0, 4.3, -7.2);
    fan.add(B.tbox(4.2, 4.2, 0.8, 'metal', '#555a62', {}));
    const blades = new T.Group();
    blades.position.z = -0.6;
    [0, 90].forEach((r) => blades.add(B.box(0.5, 3.4, 0.12, '#d8d8d8', { rz: r })));
    fan.add(blades);
    g.add(fan);
    g.add(B.tbox(1.2, 1.8, 1.2, 'metal', '#3a3d44', { y: 6.9, z: 1 }));
    g.add(B.box(0.12, 2.2, 0.12, '#222', { y: 8.7, z: 1 }));
    g.add(B.box(3.4, 0.12, 0.12, '#222', { y: 9.7, z: 1 }));
    [-1.7, 1.7].forEach((x) => g.add(B.tbox(0.2, 1.4, 0.2, 'wood', '#6d4a2b', { x: x, y: 5.5, z: 6.6 })));
    for (let i = 0; i < 4; i++) g.add(B.tbox(0.3, 2.2, 0.3, 'wood', '#6d4a2b', { x: i % 2 ? 1.4 : -1.4, y: 1.1, z: i < 2 ? -5 : 5 }));
    g.userData.blades = blades;
    return g;
  };
  /* small wing model for the tunnel */
  P.wingModel = () => B.tbox(2.2, 0.12, 0.7, 'metal', '#b9b9b9', { y: 6.15, z: 1 });

  /* ---------- the 1903 Wright Flyer (faces +z, skids on the ground at y = 0) ---------- */
  P.flyer = function () {
    const g = new T.Group();
    const wood = (w, h, d, x, y, z, ry) => add(g, B.tbox(w, h, d, 'wood', '#b98a55', { x: x, y: y, z: z, ry: ry }));
    const cloth = (w, h, d, x, y, z) => add(g, B.tbox(w, h, d, 'fabric', null, { x: x, y: y, z: z }));
    const yLow = 1.9, gap = 5.0, yUp = yLow + gap;
    cloth(35, 0.18, 5.8, 0, yLow, 0);
    cloth(35, 0.18, 5.8, 0, yUp, 0);
    [yLow, yUp].forEach((y) => {
      wood(35, 0.32, 0.32, 0, y, 2.95); wood(35, 0.32, 0.32, 0, y, -2.95);
      [-17.4, 17.4].forEach((x) => wood(0.3, 0.3, 6, x, y, 0));
    });
    const xs = [-16.5, -12, -8, -4, -1.2, 1.2, 4, 8, 12, 16.5];
    xs.forEach((x) => [-2.5, 2.5].forEach((z) => wood(0.24, gap, 0.24, x, (yLow + yUp) / 2, z)));
    for (let i = 0; i < xs.length - 1; i++)
      [-2.5, 2.5].forEach((z) => {
        g.add(B.line([xs[i], yLow, z], [xs[i + 1], yUp, z], 0.07, '#26262a'));
        g.add(B.line([xs[i + 1], yLow, z], [xs[i], yUp, z], 0.07, '#26262a'));
      });
    // skids
    [-3.8, 3.8].forEach((x) => {
      wood(0.5, 0.4, 25, x, 0.4, 3.5);
      wood(0.3, 1.5, 0.3, x, 1.1, 8); wood(0.3, 1.5, 0.3, x, 1.1, -1.5);
      g.add(B.line([x, 0.5, 15.5], [x, 1.6, 12.5], 0.3, '#b98a55', 'wood'));
    });
    // front elevator (canard)
    cloth(15, 0.14, 2.8, 0, 3.2, 13.4);
    cloth(15, 0.14, 2.8, 0, 5.5, 13.4);
    [-7.2, 0, 7.2].forEach((x) => wood(0.2, 2.3, 0.2, x, 4.35, 13.4));
    [-0.9, 0.9].forEach((x) => { g.add(B.line([x, yLow + 0.3, 2.5], [x, 3.2, 12.2], 0.28, '#b98a55', 'wood')); g.add(B.line([x, yUp - 0.3, 2.5], [x, 5.5, 12.2], 0.28, '#b98a55', 'wood')); });
    // rudders
    [-1.9, 1.9].forEach((x) => {
      add(g, B.tbox(0.14, 5.4, 2.6, 'fabric', null, { x: x, y: 4.6, z: -11 }));
      g.add(B.line([x, yLow + 0.3, -2.6], [x, 2.2, -10.5], 0.28, '#b98a55', 'wood'));
      g.add(B.line([x, yUp - 0.2, -2.6], [x, 6.8, -10.5], 0.28, '#b98a55', 'wood'));
    });
    // engine, tank, pilot cradle
    g.add(B.tbox(2.6, 1.7, 3.0, 'metal', '#4b4e55', { x: 2.0, y: yLow + 1.1, z: -0.4 }));
    g.add(B.tbox(1.2, 0.7, 3.0, 'metal', '#b08d3a', { x: 2.0, y: yLow + 2.5, z: 0.0 }));
    g.add(B.tbox(1.9, 0.14, 3.6, 'wood', '#8a6038', { x: -1.3, y: yLow + 0.2, z: 0.7 }));
    // propellers + chains
    const props = [];
    [-5.2, 5.2].forEach((x) => {
      const hub = new T.Group();
      hub.position.set(x, yLow + 2.5, -4.6);
      hub.add(B.tbox(0.5, 7.6, 0.14, 'wood', '#a8794a'));
      hub.add(B.box(0.7, 0.7, 0.5, '#444', {}));
      g.add(hub);
      props.push(hub);
      g.add(B.line([2.0, yLow + 1.5, -1], [x, yLow + 2.5, -4.4], 0.14, '#2a2a2e'));
    });
    g.userData = { props: props, pilot: [-1.3, yLow + 0.3, 1.0], nose: [0, 3, 15], yLow: yLow };
    return g;
  };

  /* Launch rail (runs along +z from z=0) with a small wheeled truck. */
  P.rail = function (len) {
    const g = new T.Group();
    g.add(B.tbox(0.7, 0.35, len, 'wood', '#9a6b3c', { y: 0.55, z: len / 2 }));
    for (let z = 0; z <= len; z += 5) g.add(B.tbox(3.2, 0.35, 0.8, 'wood', '#8a6038', { y: 0.18, z: z }));
    const truck = new T.Group();
    truck.add(B.tbox(5.5, 0.3, 2.2, 'wood', '#7a5230', { y: 1.0 }));
    [-1.1, 1.1].forEach((z) => truck.add(B.cyl(0.55, 0.55, 0.4, '#2a2a2e', { rz: 90, y: 0.8, z: z, seg: 8 })));
    truck.position.z = 3;
    g.add(truck);
    g.userData.truck = truck;
    return g;
  };

  /* The 1903 camp building at Kill Devil Hills: plank walls, gabled roof, big door. */
  P.shed = function () {
    const g = new T.Group();
    const W = 17, L = 40, H = 8.5;
    g.add(B.tbox(W, H, L, 'plank', '#a8845a', { y: H / 2 }));
    [-1, 1].forEach((s) => g.add(B.tbox(W / 2 + 1.2, 0.5, L + 1.6, 'roof', '#6d4636', { x: s * (W / 4 + 0.2), y: H + 2.2, rz: -s * 28 })));
    g.add(B.tbox(W + 0.4, 0.4, 0.5, 'wood', '#6d4a2b', { y: H + 0.1, z: L / 2 }));
    g.add(B.box(7.5, 7, 0.4, '#2a2118', { y: 3.5, z: L / 2 + 0.05 }));
    g.add(B.tbox(3.6, 6.6, 0.5, 'plank', '#8a6a44', { x: -4.2, y: 3.4, z: L / 2 + 0.55, ry: 70 }));
    g.add(B.tbox(0.6, 1.6, 0.6, 'wood', '#6d4a2b', { x: 6, y: H + 4.5, z: -10 }));
    [-12, -4, 4, 12].forEach((z) => g.add(B.box(0.2, 2.2, 2.2, '#2a3a4a', { x: W / 2 + 0.05, y: 5, z: z })));
    return g;
  };

  /* A weather-station hut with a sign. */
  P.hut = function (label) {
    const g = new T.Group();
    g.add(B.tbox(16, 7, 12, 'plank', '#c9c1b0', { y: 3.5 }));
    g.add(B.tbox(17.5, 0.5, 13.5, 'roof', '#5b4a40', { y: 7.3 }));
    g.add(B.box(3.2, 5.2, 0.3, '#3a2a1c', { x: 3, y: 2.6, z: 6.05 }));
    [-4.5, -1].forEach((x) => g.add(B.box(2.6, 2.4, 0.3, '#2a3a4a', { x: x, y: 4, z: 6.05 })));
    g.add(B.sign(label, 11, 1.8, { bg: '#f1ead2', fg: '#2a2418', y: 8.8, z: 6.4, border: '#8a7a50' }));
    g.add(B.tbox(0.4, 12, 0.4, 'wood', '#6d4a2b', { x: -6.5, y: 12 + 3, z: -2 }));
    return g;
  };

  /* Rolling dunes backdrop for the beach. o: {inner, outer, center:[x,z], corridor} */
  P.dunes = function (stage, o) {
    o = Object.assign({ inner: 120, outer: 330, center: [0, 0], corridor: 0 }, o || {});
    const m = stage.terrain({
      inner: o.inner, outer: o.outer, cell: 8, kind: 'sand', colors: ['#fff6e0', '#d9c79a'], seed: 11,
      height: (x, z, d) => {
        const wx = x + o.center[0], wz = z + o.center[1];
        const k = B.clamp((d - o.inner) / 80, 0, 1);
        let h = (B.fbm(wx * 0.012, wz * 0.012, 5, 3) * 26 + Math.max(0, B.noise2(wx * 0.03, wz * 0.03, 9) - 0.5) * 18) * k - 1.2;
        if (o.corridor) h = B.lerp(-1.2, h, B.clamp((Math.abs(wx) - o.corridor) / 70, 0, 1));
        return h;
      },
    });
    m.position.set(o.center[0], 0, o.center[1]);
    return m;
  };
})();
