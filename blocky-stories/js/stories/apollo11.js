/* Apollo 11: the first landing on the Moon, July 1969.
 * Facts follow NASA's Apollo 11 Mission Report, the Apollo Flight Journal and the Smithsonian National Air and Space Museum.
 * Speech bubbles are used ONLY for words that appear in the air-to-ground transcript. Everything else is a narrator caption. */
(function () {
  'use strict';
  const B = window.Blocky, P = B.props, T = THREE, R = B.RAD;

  /* ---------- cast ---------- */
  const CAST = {
    armstrong: { name: 'Neil Armstrong', role: 'Commander, age 38', look: { outfit: 'spacesuit', hair: 'short', hairColor: '#a68a5c', skin: '#f0c49a' } },
    aldrin: { name: 'Buzz Aldrin', role: 'Lunar Module Pilot, age 39', look: { outfit: 'spacesuit', hair: 'crew', hairColor: '#8a6a3c', skin: '#f3cfa8' } },
    collins: { name: 'Michael Collins', role: 'Command Module Pilot, age 38', look: { outfit: 'spacesuit', hair: 'sides', hairColor: '#4a3828', skin: '#e8b88c' } },
    duke: { name: 'Charlie Duke', role: 'CAPCOM, the voice from Houston', look: { outfit: 'shirttie', shirt: '#ecebe4', pants: '#3d4147', tie: '#2a2f45', hair: 'short', hairColor: '#6b4a2a', skin: '#f0c49a' } },
    kranz: { name: 'Gene Kranz', role: 'Flight Director', look: { outfit: 'vest', shirt: '#f4f1e6', shirtPattern: 'solid', pants: '#33363d', hair: 'crew', hairColor: '#6a5030', skin: '#f0c49a' } },
    bales: { name: 'Steve Bales', role: 'Guidance officer', look: { outfit: 'shirttie', shirt: '#cfd9e3', pants: '#3a3a40', tie: '#5a3a3a', hair: 'short', hairColor: '#2b1d12', glasses: 'round', skin: '#f3cfa8' } },
    fan1: { name: 'Launch spectator', role: 'Watching from the Florida shore', look: { outfit: 'casual', shirt: '#d9534f', shirtPattern: 'check', pants: '#4d5f7a', hat: 'cap', hatColor: '#f4f1e8', hair: 'short', hairColor: '#3b2a1c', skin: '#f0c49a' } },
    fan2: { name: 'Launch spectator', role: 'Watching from the Florida shore', look: { outfit: 'casual', shirt: '#f0c14b', shirtPattern: 'stripes', pants: '#3b5b8c', hair: 'long', hairColor: '#3a2417', glasses: 'sun', skin: '#8d5a36' } },
    fan3: { name: 'Young spectator', role: 'Watching from the Florida shore', look: { outfit: 'tee', shirt: '#3d8dd8', shirtPattern: 'hoops', pants: '#2d3f6b', hair: 'crew', hairColor: '#2b1d12', skin: '#d9a273', scale: 0.72 } },
    fan4: { name: 'Launch spectator', role: 'Watching from the Florida shore', look: { outfit: 'vest', shirt: '#2f6b4a', shirtPattern: 'plaid', pants: '#4a3a2a', hat: 'flatcap', hatColor: '#8a7a5a', hair: 'sides', hairColor: '#6a6a6a', mustache: true, skin: '#e3b184' } },
    sailor1: { name: 'Navy sailor', role: 'USS Hornet', look: { outfit: 'tee', shirt: '#f4f1e8', pants: '#f4f1e8', hat: 'cap', hatColor: '#f4f1e8', hair: 'short', hairColor: '#4a3828', skin: '#e8b88c' } },
    sailor2: { name: 'Navy sailor', role: 'USS Hornet', look: { outfit: 'tee', shirt: '#f4f1e8', pants: '#f4f1e8', hat: 'cap', hatColor: '#f4f1e8', hair: 'short', hairColor: '#2b1d12', skin: '#b9814f' } },
    diver: { name: 'Recovery swimmer', role: 'Navy underwater demolition team', look: { outfit: 'casual', shirt: '#e8641c', pants: '#1f2229', shoes: '#1f2229', hat: 'beanie', hatColor: '#1f2229', hair: 'short', hairColor: '#3b2a1c', skin: '#e3b184' } },
  };

  /* ---------- small helpers ---------- */
  function palm(h) {
    const g = new T.Group(), n = 5;
    for (let i = 0; i < n; i++) g.add(B.tbox(1.3 - i * 0.1, h / n + 0.12, 1.3 - i * 0.1, 'wood', '#8a6a42', { y: (i + 0.5) * h / n, x: Math.sin(i * 0.7) * 0.5 }));
    for (let i = 0; i < 8; i++) {
      const leaf = new T.Group();
      leaf.position.y = h;
      leaf.rotation.y = (i / 8) * Math.PI * 2;
      leaf.add(B.box(0.9, 0.22, 7.2, i % 2 ? '#3f7a3a' : '#4d8a42', { y: -0.6, z: 3.4, rx: 22 }));
      g.add(leaf);
    }
    return g;
  }
  function scrub(seed, n, area, cx, cz, avoid) {
    const g = new T.Group(), r = B.rng(seed);
    for (let i = 0; i < n; i++) {
      const x = cx + (r() - 0.5) * area, z = cz + (r() - 0.5) * area;
      if (avoid && avoid(x, z)) continue;
      const s = 2 + r() * 3.5;
      g.add(B.tbox(s * 1.2, s, s * 1.2, 'fabric', r() > 0.5 ? '#4d7a3a' : '#6a8a3e', { x: x, z: z, y: s / 2, ry: r() * 90 }));
    }
    return g;
  }
  const puff = (s, x, y, z, n, col) => s.emit({ pos: [x, y, z], n: n || 20, vel: [0, 2, 0], spread: [5, 2, 5], life: [0.8, 2], size: [1.4, 0.2], color: col || ['#cfcbc2', '#9a968e'], grav: -2, drag: 1.1, floor: 0.1 });

  /* The Moon's surface for scenes 4 and 5. */
  function moonScape(s, o) {
    o = o || {};
    const st = s.stage;
    s.env(Object.assign({}, ENV_SURFACE, { sun: { dir: o.sun || [0.7, 0.42, 0.55], color: '#fff8ea', i: 0.72 }, shadow: o.shadow || 60 }));
    st.ground({ kind: 'moon', size: 3000 });
    const ro = P.rocks(o.rocks || 60, o.area || 180, o.seed || 5);
    s.add(ro);
    if (o.horizon !== false) {
      const r = B.rng(9), g = new T.Group();
      for (let i = 0; i < 26; i++) {
        const a = (i / 26) * Math.PI * 2 + r() * 0.2, d = 700 + r() * 500, h = 10 + r() * 38, w = 90 + r() * 160;
        g.add(B.tbox(w, h, w * 0.6, 'rock', '#7f7d79', { x: Math.cos(a) * d, z: Math.sin(a) * d, y: h * 0.1, ry: r() * 90 }));
      }
      s.add(g);
    }
    if (o.earth !== false) st.planet({ kind: 'earth', r: 70, pos: o.earthPos || [-420, 380, -900], spin: 0.5 });
  }

  const ENV_ORBIT = { space: true, stars: true, sun: { dir: [0.6, 0.3, 0.55], color: '#fff6e4', i: 0.95 }, hemi: { sky: '#506080', ground: '#2a2a34', i: 0.38 }, shadow: 0 };
  const ENV_INSIDE = { space: true, stars: true, sun: { dir: [0.3, 0.8, 0.4], color: '#fff6e4', i: 0.1 }, hemi: { sky: '#d6dae6', ground: '#6c6c78', i: 0.45 }, shadow: 0 };
  const ENV_SURFACE = { space: true, stars: true, sky: ['#000000', '#000000'], sun: { dir: [0.7, 0.42, 0.55], color: '#fff8ea', i: 0.72 }, hemi: { sky: '#8a8e9e', ground: '#55555d', i: 0.42 }, shadow: 60 };
  function cabinLights(cab, H, i) {
    [[0, H - 1.2, -1], [0, H - 1.2, 5]].forEach((p) => {
      const l = new T.PointLight(0xfff1dc, i || 1.0, 70, 1);
      l.position.set(p[0], p[1], p[2]);
      cab.add(l);
    });
  }

  /* Interiors (the cabins at x ≈ 600–800 and Mission Control at x ≈ -800) sit far from the outdoor set.
   * Group them so they are only drawn, and only lit, while the camera is inside them. Call at the end of setup(). */
  function regions(s) {
    const world = s.stage.world, mc = new T.Group(), cab = new T.Group();
    world.children.slice().forEach((o) => {
      if (o.userData && o.userData.body) return; // planets stay in the sky
      if (o.position.x < -700) mc.add(o);
      else if (o.position.x > 500 && o.position.x < 1000) cab.add(o);
    });
    world.add(mc); world.add(cab);
    let cur = '';
    s.onUpdate(() => {
      const x = s.cam.pos.x, r = x < -700 ? 'mc' : x > 500 && x < 1000 ? 'cab' : 'out';
      if (r === cur) return;
      cur = r;
      mc.visible = r === 'mc';
      cab.visible = r === 'cab';
    });
  }

  /* One long-exposure rocket exhaust. */
  function flameCone(h, w) {
    const g = new T.Group();
    const mk = (col, k, op) => {
      const m = B.cyl(w * 0.5 * k, w * 0.08 * k, h * k, col, { seg: 8, unlit: true, opacity: op, cast: false, receive: false, y: -h * k / 2 });
      g.add(m);
      return m;
    };
    mk('#ff8a1e', 1, 0.8); mk('#ffd45a', 0.62, 0.9); mk('#fff4c8', 0.3, 1);
    return g;
  }

  /* ======================= scenes ======================= */
  const SCENES = [];

  /* ---------- 1. Liftoff ---------- */
  SCENES.push({
    title: 'Liftoff', when: 'July 16, 1969 · 9:32 a.m. EDT', where: 'Launch Complex 39A · Kennedy Space Center, Florida',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env({ sky: ['#4a86d4', '#cfe3ee'], fog: ['#d5e6ec', 900, 3400], sun: { dir: [-0.5, 0.6, 0.6], color: '#fff0d2', i: 0.68 }, hemi: { sky: '#e1efff', ground: '#9a9a6a', i: 0.55 }, shadow: 120 });
      st.ground({ kind: 'grass', size: 2000, tile: 24 });
      st.ocean({ size: 3600, y: -0.6, amp: 0.5, offset: [0, -2500] });
      st.clouds({ count: 12, y: 280, spread: 1100, speed: 3, seed: 4 });
      k.pad = P.launchPad();
      s.add(k.pad);
      k.sat = P.saturn();
      k.sat.position.set(0, 22, 0);
      s.add(k.sat);
      k.vab = P.vab();
      k.vab.position.set(980, 0, -520);
      k.vab.rotation.y = -0.55;
      s.add(k.vab);
      // the road the crew rides out on, and a viewing area
      s.add(B.tbox(34, 0.3, 560, 'concrete', '#55555a', { y: 0.15, z: 340 }));
      s.add(B.tbox(34, 0.32, 3, 'concrete', '#e8e3c8', { y: 0.17, z: 340 }));
      s.add(scrub(7, 60, 1200, 0, 380, (x, z) => Math.abs(x) < 40 && z > -80));
      const r = B.rng(12);
      for (let i = 0; i < 18; i++) {
        const p = palm(14 + r() * 9);
        const side = i % 2 ? 1 : -1;
        p.position.set(side * (70 + r() * 300), 0, 420 + r() * 330);
        p.rotation.y = r() * 6;
        s.add(p);
      }
      s.add(B.sign('APOLLO 11', 40, 8, { bg: '#16213f', fg: '#f4f1e8', font: 'Lilita One, Arial Black, sans-serif', border: '#c53a3a', px: 36, x: -150, y: 8, z: 640, ry: 15 }));
      k.a = s.cast('armstrong', { pos: [0, 0, 405], heading: 0, look: { helmet: false } });
      k.b = s.cast('aldrin', { pos: [-5, 0, 410], heading: 0, look: { helmet: false } });
      k.c = s.cast('collins', { pos: [5, 0, 410], heading: 0, look: { helmet: false } });
      k.fans = [['fan1', -9], ['fan2', -3.5], ['fan3', 1.2], ['fan4', 6]].map((f, i) => s.cast(f[0], { pos: [f[1] - 57, 0, 698 + (i % 2) * 1.5], heading: 180 }));
      k.fans.forEach((a) => (a.root.visible = false));
      s.cut([-300, 26, 690], [10, 120, 0], 40);
    },
    run: function* (s) {
      const k = s.k, sat = k.sat;
      s.ambient('wind', 0.3);
      s.camTo([-210, 20, 590], [10, 150, 0], 9, { ease: 'sine' });
      yield s.narrate('July 16, 1969. At Kennedy Space Center in Florida, a Saturn V rocket stands on Launch Complex 39A: 363 feet tall, taller than the Statue of Liberty.', { dur: 9 });
      // the crew walks out
      s.stamp('Launch day');
      s.cut([7, 4, 476], [0, 7, 400], 36);
      [k.a, k.b, k.c].forEach((a, i) => s.walkTo(a, [[0, 454], [-5, 458], [5, 458]][i], { speed: 5.6 }));
      s.pose(k.c, 'wave');
      s.emote(k.a, 'smile', { dur: 8, react: false });
      yield s.narrate('Commander Neil Armstrong, lunar module pilot Buzz Aldrin and command module pilot Michael Collins head to the rocket.', { dur: 6.4 });
      s.cut([0, 6.2, 474], [0, 5.2, 454], 34);
      s.pose(k.c, null);
      s.emote(k.a, 'smile', { dur: 4, react: false });
      s.emote(k.b, 'determined', { dur: 4, react: false });
      s.emote(k.c, 'grin', { dur: 4, react: false });
      yield s.narrate('Armstrong is 38, Aldrin 39 and Collins 38. They will fly farther from Earth than any people before them.', { dur: 6.4 });
      // spectators
      k.fans.forEach((a) => (a.root.visible = true));
      s.cut([-58.5, 5.0, 711], [0, 105, 0], 42);
      s.sfx('cheer');
      k.fans.forEach((a, i) => { s.pose(a, 'shade'); s.emote(a, i % 2 ? 'excited' : 'surprised', { dur: 5, react: false }); });
      yield s.narrate('An estimated million people have come to watch from beaches, bridges and roadsides along the Florida coast.', { dur: 6 });
      // countdown and ignition
      s.cut([-300, 26, 690], [10, 130, 0], 40);
      k.fans.forEach((a) => s.pose(a, null));
      s.stamp('T − 9 s · ignition');
      s.sfx('rumble');
      const flames = [[0, 0], [7, 7], [-7, 7], [7, -7], [-7, -7]].map((p) => {
        const f = flameCone(30, 5);
        f.position.set(p[0], -6, p[1]);
        sat.add(f);
        return f;
      });
      const base = new T.Object3D();
      base.position.set(0, 18, 0);
      s.add(base);
      s.emitter({ rate: 160, target: base, vel: [0, 2, 0], spread: [34, 6, 34], life: [3, 6], size: [16, 36], color: ['#f4f1ea', '#a8a398'], drag: 0.7, grav: 1.4, floor: 3, jitter: [8, 4, 8] });
      k.flame = s.onUpdate((dt, t) => flames.forEach((f, i) => f.scale.set(1, 0.85 + 0.3 * Math.sin(t * 40 + i * 2), 1)));
      s.emitter({ rate: 110, target: sat, offset: [0, -26, 0], vel: [0, -12, 0], spread: [6, 3, 6], life: [1.6, 3.6], size: [6, 22], color: ['#ffffff', '#b2ada2'], drag: 0.5, grav: 1.2 });
      s.emitter({ rate: 120, target: sat, offset: [0, -12, 0], vel: [0, -26, 0], spread: [5, 4, 5], life: [0.25, 0.7], size: [9, 1], color: ['#ffe9a0', '#ff6a1a'], glow: true, drag: 0.2 });
      s.shake(0.8, 5);
      yield 3.4;
      for (let n = 5; n > 0; n--) { s.stamp('T − ' + n); s.sfx('beep'); yield 1; }
      // liftoff
      s.stamp('Liftoff · 9:32 a.m. EDT');
      s.sfx('boom');
      s.shake(1.4, 8);
      k.pad.userData.arms.forEach((arm) => s.anim(2.2, (p) => (arm.rotation.y = -1.3 * p), 'inOut'));
      const y0 = sat.position.y;
      s.onUpdate((dt, t) => {
        k.t = (k.t || 0) + dt;
        if (k.t < 2) sat.position.x = 0.25 * Math.sin(k.t * 60) * (1 - k.t / 2);
      });
      const climb = s.anim(30, (p) => {
        const t = p * 30;
        sat.position.y = y0 + 0.5 * 4.4 * t * t;
      });
      s.narrate('Five F-1 engines roar, burning more than 12 tons of fuel every second and pushing with about 7.5 million pounds of thrust.', { dur: 8 });
      yield 5;
      s.cam.look.set(0, 160, 0);
      s.onUpdate(() => { if (!k.chase) s.cam.look.lerp(new T.Vector3(0, sat.position.y + 50, 0), 0.08); });
      yield 4;
      k.chase = true;
      s.cam.follow(sat, { offset: [-170, -90, 470], lookOffset: [0, 20, 0], smooth: 1.1, fov: 40 });
      s.sfx('whoosh');
      yield s.narrate('It clears the tower in about 12 seconds. Less than 12 minutes later, Apollo 11 is circling the Earth.', { dur: 7.6 });
      yield 2.2;
      s.narrate('Three hours later, the crew fires the third stage again and heads for the Moon, 240,000 miles away.', { dur: 7 });
      yield 6.4;
    },
  });


  /* ---------- 2. Eagle separates ---------- */
  SCENES.push({
    title: 'Eagle Separates', when: 'July 20, 1969', where: 'In orbit around the Moon',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env(ENV_ORBIT);
      k.moon = st.planet({ kind: 'moon', r: 1500, pos: [0, -1580, 0], spin: 0.3, detail: 60 });
      k.moon.rotation.z = Math.PI / 2;
      st.planet({ kind: 'earth', r: 120, pos: [-900, 520, -1500], spin: 0.6 });
      k.csm = P.csm({ lm: true });
      s.add(k.csm);
      k.lm = k.csm.userData.lm;
      k.cab = P.cabin({ w: 20, h: 11, d: 16, wall: '#8a909b' });
      k.cab.position.set(600, 0, 0);
      cabinLights(k.cab, 11, 0.75);
      s.add(k.cab);
      k.col = s.cast('collins', { pos: [600, 2.6, 2.5], heading: 180, pose: 'float', look: { helmet: false } });
      regions(s);
      s.cut([90, 22, 12], [0, 4, 30], 40);
    },
    run: function* (s) {
      const k = s.k;
      s.ambient('space', 0.35);
      s.stamp('July 20, 1969');
      s.camTo([66, 14, 8], [0, 4, 30], 10, { ease: 'sine' });
      yield s.narrate('Four days after liftoff, Apollo 11 is orbiting the Moon. Armstrong and Aldrin have moved into the lunar module, Eagle. Collins stays in the command module, Columbia.', { dur: 10 });
      // Collins inside Columbia
      s.env(ENV_INSIDE);
      s.cut([600, 6.4, -7.4], [600, 6.2, 2.5], 46);
      s.emote(k.col, 'think', { dur: 7, react: false });
      yield s.narrate('Michael Collins will circle the Moon alone. Each time Columbia passes behind it, he loses radio contact with Earth.', { dur: 7.2 });
      s.emote(k.col, 'worried', { dur: 6, react: false });
      yield s.quote('"I am alone now, truly alone, and absolutely isolated from any known life."', 'Michael Collins, in his memoir Carrying the Fire', { dur: 6.4 });
      // undocking
      s.env(ENV_ORBIT);
      s.cut([66, 10, 66], [0, 5, 58], 38);
      s.stamp('Undocking');
      s.sfx('click');
      s.stage.world.attach(k.lm);
      s.anim(6, (p) => { k.lm.position.z = 53 + 26 * p; });
      yield 3.4;
      s.sfx('beep2');
      yield s.quote('"The Eagle has wings."', 'Neil Armstrong, soon after separating', { dur: 4 });
      // the lander flips to face the surface and moves away
      s.camTo([72, 12, 92], [0, 0, 108], 8, { ease: 'sine' });
      const z0 = k.lm.position.z, y0 = k.lm.position.y;
      s.anim(8, (p) => {
        k.lm.rotation.x = -Math.PI / 2 * (1 - p);
        k.lm.position.z = z0 + 52 * p;
        k.lm.position.y = y0 - 8 * p;
      }, 'inOut');
      yield s.narrate('Eagle turns to face the surface. Columbia flies close by to check that the landing legs have unfolded.', { dur: 7.6 });
      yield s.narrate('About an hour later, Eagle fires its descent engine for the 12-minute dive to the surface of the Sea of Tranquility.', { dur: 7.4 });
    },
  });


  /* ---------- 3. Fuel running low ---------- */
  SCENES.push({
    title: 'Sixty Seconds of Fuel', when: 'July 20, 1969 · the last minutes of the descent', where: 'Eagle · Mission Control, Houston · Sea of Tranquility',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env(ENV_INSIDE);
      // exterior: a patch of the Moon at the origin
      const ext = st.ground({ kind: 'moon', size: 1200 });
      ext.position.y = 0;
      s.add(P.rocks(90, 240, 7));
      const ring = new T.Group();
      for (let i = 0; i < 16; i++) { const a = (i / 16) * 6.283; const r = P.rock(1.8 + (i % 3) * 0.9, '#7f7d79'); r.position.set(Math.cos(a) * 30, 0, Math.sin(a) * 30); ring.add(r); }
      ring.position.set(-34, 0, -26);
      ring.add(B.cyl(29, 29, 0.14, '#66645f', { seg: 24, y: 0.07 }));
      s.add(ring);
      st.planet({ kind: 'earth', r: 60, pos: [-420, 380, -900], spin: 0.5 });
      k.lm = P.lm();
      k.lm.position.set(0, 140, -90);
      s.add(k.lm);
      k.flame = flameCone(13, 3.4);
      k.flame.position.set(0, 1.4, 0);
      k.lm.add(k.flame);
      // the cabin and its window view
      k.cab = P.cabin({ wall: '#707682' });
      k.cab.position.set(800, 0, 0);
      cabinLights(k.cab, 12, 0.55);
      s.add(k.cab);
      k.surf = new T.Group();
      k.surf.position.set(800, -140, -120);
      const wg = st.ground({ kind: 'moon', size: 1600 });
      k.surf.add(wg);
      k.surf.add(P.rocks(90, 300, 21));
      s.add(k.surf);
      k.alarm = B.box(1.5, 0.9, 0.2, '#ff3b30', { x: 800, y: 3.55, z: -6.2, emissive: '#ff3b30', unlit: true, cast: false });
      k.alarm.visible = false;
      s.add(k.alarm);
      k.armstrong = s.cast('armstrong', { pos: [797.4, 0, 2.6], heading: 180, pose: 'hold' });
      k.aldrin = s.cast('aldrin', { pos: [802.6, 0, 2.6], heading: 180, pose: 'hold' });
      // Mission Control
      k.mc = P.missionControl();
      k.mc.position.set(-800, 0, 0);
      [[-30, 14, -20], [30, 14, -20], [0, 14, 10], [-30, 14, 20], [30, 14, 20]].forEach((p) => { const l = new T.PointLight(0xfff1dc, 1.0, 90, 1); l.position.set(p[0], p[1], p[2]); k.mc.add(l); });
      s.add(k.mc);
      const seat = (n) => { const q = k.mc.userData.seats[n]; return [q.pos[0] - 800, q.pos[1], q.pos[2]]; };
      k.bales = s.cast('bales', { pos: seat('GUIDO'), heading: 180, pose: 'sitLean' });
      k.duke = s.cast('duke', { pos: seat('CAPCOM'), heading: 180, pose: 'sitLean' });
      k.kranz = s.cast('kranz', { pos: seat('FLIGHT'), heading: 180, pose: 'sit' });
      ['FIDO', 'RETRO', 'SURGEON', 'EECOM', 'GNC'].forEach((n, i) => {
        const a = s.cast(['bales', 'duke', 'kranz', 'bales', 'duke'][i], { as: 'ctrl' + i, pos: seat(n), heading: 180, pose: 'sitLean', look: { hair: ['sides', 'crew', 'short', 'bun', 'afro'][i], hairColor: ['#2b1d12', '#7a7a7a', '#5a3b24', '#3b2a1c', '#1f1a16'][i], shirt: ['#d9e3ee', '#e8e2d0', '#cfd8c6', '#e6d9d9', '#d8dde8'][i], skin: B.SKIN_TONES[[1, 2, 0, 3, 4][i]], shirtPattern: ['solid', 'pinstripe', 'solid', 'check', 'solid'][i] } });
        a.name = 'Flight controller';
      });
      k.alt = 140;
      s.onUpdate(() => {
        const f = Math.max(0, k.alt) / 140;
        k.surf.position.y = -k.alt - 6;
        k.lm.position.y = k.alt;
        k.lm.position.z = -86 * Math.pow(f, 1.3);
        k.flame.visible = !k.off;
        k.flame.scale.set(1, 0.85 + 0.3 * Math.sin(s.t * 38), 1);
      });
      regions(s);
      s.cut([800, 6.4, -8.2], [800, 5.5, 2.6], 48);
    },
    run: function* (s) {
      const k = s.k;
      const descend = (to, dur) => { const from = k.alt; return s.anim(dur, (p) => (k.alt = from + (to - from) * p), 'sine'); };
      s.ambient('hall', 0.25);
      s.stamp('Powered descent');
      s.emote(k.armstrong, 'determined', { dur: 8, react: false });
      s.emote(k.aldrin, 'think', { dur: 8, react: false });
      descend(95, 12);
      yield s.narrate('Eagle has no seats: Armstrong and Aldrin stand at the controls as the lander falls toward the surface.', { dur: 7 });
      // 1202
      k.alarm.visible = true;
      s.sfx('beep2');
      s.stamp('Program alarm 1202');
      s.onUpdate(() => { if (k.alarm) k.alarm.visible = k.alarmOn && Math.floor(s.t * 3) % 2 === 0; });
      k.alarmOn = true;
      s.emote(k.armstrong, 'worried', { dur: 6, react: false });
      s.emote(k.aldrin, 'worried', { dur: 6, react: false });
      descend(70, 10);
      yield s.say(k.armstrong, 'Give us a reading on the 1202 program alarm.', { dur: 4.6, mood: 'worried' });
      // Houston decides
      s.env(ENV_INSIDE);
      s.sfx('radio');
      s.cut([-811, 6.0, -23.5], [-818, 4.8, -16.6], 40);
      s.emote(k.bales, 'worried', { dur: 4, react: false });
      s.emote(k.kranz, 'determined', { dur: 6, react: false });
      yield s.narrate('In Houston, guidance officer Steve Bales has seconds to decide. The computer is overloaded with extra data but still doing its job, so he calls GO, and flight director Gene Kranz keeps the landing on.', { dur: 9 });
      s.emote(k.bales, 'determined', { dur: 3, react: false });
      k.alarmOn = false;
      // manual control
      s.cut([800, 7.4, 0.5], [800, 6.2, -9], 58);
      descend(36, 9);
      s.stamp('Armstrong takes over');
      s.emote(k.armstrong, 'determined', { dur: 9, react: false });
      yield s.narrate('Looking out the window, Armstrong sees that the computer is aiming for a crater ringed with boulders. He takes manual control and flies on, searching for a smooth place to land.', { dur: 9 });
      // exterior
      s.env(ENV_SURFACE);
      s.cut([70, 46, 18], [0, 26, -24], 42);
      s.cam.follow(k.lm, { offset: [64, 2, 14], lookOffset: [0, -3, 0], smooth: 2.6, fov: 42 });
      descend(20, 6);
      yield 3;
      s.stamp('Low fuel');
      yield 3;
      // Houston counts down the fuel
      s.cut([-757, 6.0, -23.5], [-764, 4.8, -16.6], 40);
      s.sfx('radio');
      s.emote(k.kranz, 'worried', { dur: 4, react: false });
      yield s.say(k.duke, '60 seconds.', { dur: 2.6, mood: 'worried' });
      // dust and touchdown
      s.cam.follow(k.lm, { offset: [34, 2, 22], lookOffset: [0, -4, 0], smooth: 3, fov: 44 });
      const dust = new T.Object3D();
      s.add(dust);
      s.onUpdate(() => dust.position.set(k.lm.position.x, 0.4, k.lm.position.z));
      k.dust = s.emitter({ rate: 150, target: dust, vel: [0, 1.4, 0], spread: [26, 1.2, 26], life: [1.2, 2.6], size: [3.5, 9], color: ['#d4d0c6', '#8c8982'], drag: 0.7, floor: 0.1, jitter: [3, 0.2, 3] });
      s.narrate('Dust streams out sideways as Eagle hovers over the surface with less than a minute of fuel left. Estimates of the exact margin differ.', { dur: 8 });
      descend(0, 7);
      yield 5.4;
      // contact light, engine stop
      s.env(ENV_INSIDE);
      s.cut([800, 6.4, -8.2], [800, 5.5, 2.6], 48);
      s.sfx('beep');
      yield s.say(k.aldrin, 'Contact light.', { dur: 2.2, mood: 'surprised' });
      k.off = true; k.dust.stop();
      s.sfx('thud');
      yield s.say(k.armstrong, 'Okay, engine stop.', { dur: 2.6, mood: 'determined' });
      s.stamp('4:17 p.m. EDT');
      s.sfx('chime');
      yield s.say(k.armstrong, 'Houston, Tranquility Base here. The Eagle has landed.', { dur: 5, mood: 'joy' });
      // Houston breathes again
      s.cut([-757, 6.0, -23.5], [-764, 4.8, -16.6], 40);
      s.sfx('radio');
      s.emote(k.bales, 'joy', { dur: 6 });
      s.emote(k.kranz, 'happy', { dur: 6 });
      s.say(k.duke, 'Roger, Twan— Tranquility, we copy you on the ground. You got a bunch of guys about to turn blue. We\'re breathing again. Thanks a lot.', { dur: 8.4, mood: 'happy' });
      s.sfx('cheer');
      yield 8.8;
      s.cut([800, 6.4, -8.2], [800, 5.5, 2.6], 48);
      s.emote(k.aldrin, 'joy', { dur: 4.6 });
      yield s.say(k.armstrong, 'Thank you.', { dur: 2.2, mood: 'proud' });
      yield s.narrate('Eagle has touched down in the Sea of Tranquility, several miles beyond its planned site. Armstrong and Aldrin shake hands.', { dur: 7.4 });
    },
  });


  /* shared by scenes 4 and 5: walk an actor down the LM ladder, facing the lander */
  function ladderDescend(s, lm, who, dur) {
    const ud = lm.userData, top = ud.ladderTop, bot = ud.ladderBottom;
    who.setPose('climb', { blend: 0.2 });
    return s.anim(dur, (p) => {
      who.root.position.set(0, B.lerp(top[1], bot[1], p) + 0.2, B.lerp(top[2], bot[2], p) + 1.25);
      who.heading = Math.PI; who.wantHeading = null;
    });
  }

  /* ---------- 4. One small step ---------- */
  SCENES.push({
    title: 'One Small Step', when: 'July 20, 1969 · 10:56 p.m. EDT', where: 'Sea of Tranquility, the Moon',
    setup(s) {
      const k = (s.k = {});
      moonScape(s, { rocks: 80, area: 220, seed: 5 });
      k.lm = P.lm();
      s.add(k.lm);
      s.footprints('#807d77');
      k.a = s.cast('armstrong', { pos: [0, 8.6, 3.6], heading: 180 });
      k.b = s.cast('aldrin', { pos: [0, 8.6, 2.4], heading: 180 });
      k.b.root.visible = false;
      k.a.root.visible = false;
      s.cut([-56, 17, 66], [0, 6, 6], 42);
    },
    run: function* (s) {
      const k = s.k, a = k.a, b = k.b;
      s.ambient('space', 0.25);
      s.stamp('July 20, 1969');
      yield s.narrate('About six and a half hours after landing, the astronauts have suited up and drained the air from Eagle\'s cabin. At roughly 10:40 p.m. EDT, Armstrong opens the hatch.', { dur: 8.6 });
      // out of the hatch
      a.root.visible = true;
      a.setPose('crouch');
      s.cut([18, 10, 24], [0, 8, 7], 40);
      s.emote(a, 'determined', { dur: 6, react: false });
      yield s.move(a, { pos: [0, 8.6, 6.8] }, 3.4, 'inOut');
      a.setPose(null);
      yield 0.6;
      // down the ladder
      s.cut([24, 6.4, 13], [0, 5.8, 10], 36);
      s.stamp('The ladder');
      const lad = ladderDescend(s, k.lm, a, 10);
      yield 7.4;
      s.emote(a, 'think', { dur: 3, react: false });
      yield lad;
      a.setPose('lookDown', { blend: 0.4 });
      yield s.quote('"The surface is fine and powdery. I can pick it up loosely with my toe."', 'Neil Armstrong, from the foot of the ladder', { dur: 6.4 });
      // the step
      s.cut([17, 4.4, 22], [0, 3.6, 13.6], 36);
      a.setPose(null);
      s.emote(a, 'proud', { dur: 7, react: false });
      yield 0.8;
      s.stamp('10:56 p.m. EDT');
      const y1 = a.root.position.y, z1 = a.root.position.z;
      s.anim(0.7, (p) => { a.root.position.y = y1 * (1 - p); a.root.position.z = z1 + 1.4 * p; });
      yield 0.8;
      a.setPose(null, { blend: 0.2 });
      a.root.position.set(0, 0, z1 + 1.4);
      a.heading = Math.PI;
      s.sfx('chime');
      yield s.turn(a, 62, { dur: 0.6 });
      yield s.say(a, 'That\'s one small step for man, one giant leap for mankind.', { dur: 7, mood: 'proud' });
      // walking around while the world watches
      s.cut([-30, 7, 40], [0, 4, 14], 42);
      s.walkTo(a, [-8, 24], { gait: 'moon', speed: 4.2 });
      yield s.narrate('An estimated 600 million people watch on television as Armstrong takes the first steps on another world.', { dur: 7 });
      s.walkTo(a, [-12, 18], { gait: 'moon', speed: 3.4, face: 90 });
      // Aldrin follows
      b.root.visible = true;
      b.root.position.set(0, 8.6, 6.8);
      s.cut([24, 6.4, 13], [0, 5.8, 10], 36);
      s.stamp('About 20 minutes later');
      const lad2 = ladderDescend(s, k.lm, b, 8);
      s.emote(b, 'determined', { dur: 8, react: false });
      yield lad2;
      const by1 = b.root.position.y, bz1 = b.root.position.z;
      s.anim(0.6, (p) => { b.root.position.y = by1 * (1 - p); b.root.position.z = bz1 + 1.2 * p; });
      yield 0.7;
      b.setPose(null, { blend: 0.2 });
      b.root.position.set(0, 0, bz1 + 1.2);
      s.cut([-2, 5.2, 48], [-4, 4.2, 20], 40);
      s.walkTo(b, [4, 22], { gait: 'moon', speed: 3.4, face: -90 });
      s.emote(b, 'surprised', { dur: 4 });
      yield s.narrate('Buzz Aldrin joins him on the surface. Both men find that moving in one-sixth gravity is easy, but the powdery dust is slippery.', { dur: 7.4 });
    },
  });

  /* ---------- 5. Magnificent desolation ---------- */
  SCENES.push({
    title: 'Magnificent Desolation', when: 'July 20 – 21, 1969 · about 2½ hours outside', where: 'Tranquility Base',
    setup(s) {
      const k = (s.k = {});
      moonScape(s, { rocks: 90, area: 260, seed: 8, sun: [0.55, 0.4, 0.6] });
      k.lm = P.lm();
      s.add(k.lm);
      s.footprints('#807d77');
      k.flag = P.lunarFlag();
      k.flag.position.set(-34, 0, 26);
      k.flag.rotation.y = 0.5;
      k.flag.visible = false;
      s.add(k.flag);
      k.seis = P.seismometer(); k.seis.position.set(26, 0, 46); k.seis.visible = false; s.add(k.seis);
      k.refl = P.reflector(); k.refl.position.set(34, 0, 44); k.refl.rotation.y = -0.5; k.refl.visible = false; s.add(k.refl);
      k.tv = P.moonCamera(); k.tv.position.set(-24, 0, 52); k.tv.rotation.y = 2.5; s.add(k.tv);
      k.a = s.cast('armstrong', { pos: [-6, 0, 22], heading: 100 });
      k.b = s.cast('aldrin', { pos: [8, 0, 22], heading: -100 });
      s.cut([-34, 10, 70], [0, 4, 20], 42);
    },
    run: function* (s) {
      const k = s.k, a = k.a, b = k.b;
      s.ambient('space', 0.25);
      s.stamp('2 h 31 min on the surface');
      s.cam.orbit(new T.Vector3(0, 3, 22), { radius: 34, height: 6, speed: 4, from: 20, lookOffset: [0, 3, 0], smooth: 3 });
      s.walkTo(a, [-6, 22], { face: 100 });
      yield s.narrate('For about two and a half hours the two men work outside, bounding across the dust and testing how to move, carry and work in the Moon\'s weak gravity.', { dur: 8 });
      // the quotes
      s.cut([-8, 5, 34], [6, 5.4, 22], 40);
      s.emote(b, 'love', { dur: 3.6, react: false });
      yield s.say(b, 'Beautiful view.', { dur: 2.6, mood: 'love' });
      s.emote(a, 'happy', { dur: 4 });
      yield s.say(a, 'Isn\'t that something? Magnificent sight out here.', { dur: 4.6, mood: 'happy' });
      s.emote(b, 'proud', { dur: 4, react: false });
      yield s.say(b, 'Magnificent desolation.', { dur: 3.4, mood: 'proud' });
      // moon hops
      s.cut([-30, 7, 50], [0, 5, 22], 44);
      s.walkPath(b, [[-16, 26], [-4, 18], [12, 28]], { gait: 'moon', speed: 8 });
      s.walkPath(a, [[14, 30], [-8, 34]], { gait: 'moon', speed: 5 });
      s.jump(b, 3.2, 1.4);
      yield s.narrate('Aldrin finds that a loping, kangaroo-like hop is the quickest way to get around. A suit and backpack that weigh roughly 180 pounds on Earth feel like about 30 pounds here.', { dur: 9 });
      // flag
      s.cut([-8, 6, 40], [-32, 4, 26], 42);
      s.walkTo(a, [-30, 30], { gait: 'moon', speed: 5.6, face: 0 });
      s.walkTo(b, [-24, 26], { gait: 'moon', speed: 5.6, face: 90 });
      yield 6;
      s.pose(a, 'plantFlag', { blend: 0.2 }); s.pose(b, 'plantFlag', { blend: 0.2 });
      yield 0.8;
      k.flag.visible = true;
      s.sfx('thud');
      s.pose(a, null); s.pose(b, null);
      s.walkTo(a, [-26, 36], { gait: 'moon', speed: 3, face: 180 });
      s.cut([-2, 6, 52], [-30, 5, 26], 40);
      s.stamp('The flag');
      yield 1.4;
      s.pose(b, 'salute', { blend: 0.3 });
      s.emote(b, 'proud', { dur: 5, react: false });
      s.emote(a, 'smile', { dur: 5, react: false });
      yield s.narrate('They raise the American flag. With no wind to make it fly, a horizontal rod holds it out.', { dur: 6 });
      s.pose(b, null);
      // the call
      s.walkTo(a, [-18, 30], { face: 60 }); s.walkTo(b, [-14, 24], { face: 80 });
      s.cut([-2, 5.4, 44], [-16, 5.6, 28], 40);
      s.pose(a, 'radio'); s.pose(b, 'handsBack');
      s.sfx('radio');
      s.emote(a, 'surprised', { dur: 4 });
      yield s.quote('"...this certainly has to be the most historic telephone call ever made."', 'President Richard Nixon, by radio-telephone from the White House', { dur: 6.6 });
      s.pose(a, null); s.pose(b, null);
      // instruments
      s.cut([44, 7, 60], [30, 3, 44], 40);
      s.walkTo(b, [30, 42], { gait: 'moon', speed: 5, face: 0 });
      s.walkTo(a, [22, 40], { gait: 'moon', speed: 5, face: 0 });
      yield 4.6;
      s.pose(b, 'work'); s.pose(a, 'work');
      yield 1.4;
      k.seis.visible = true; k.refl.visible = true;
      s.sfx('click');
      s.stamp('Experiments set up');
      s.emote(b, 'proud', { dur: 3.6, react: false });
      yield s.narrate('They set up a seismometer to detect moonquakes and a laser reflector. Scientists still bounce laser beams off that mirror to measure the distance to the Moon.', { dur: 8.4 });
      s.pose(b, null); s.pose(a, null);
      // samples
      s.cut([10, 6, 40], [4, 3, 30], 44);
      s.walkTo(a, [4, 32], { gait: 'moon', speed: 4, face: 180 });
      s.walkTo(b, [-2, 30], { gait: 'moon', speed: 4, face: 150 });
      yield 3;
      s.pose(a, 'work'); s.pose(b, 'work');
      yield s.narrate('They scoop up about 47 pounds (21.5 kg) of Moon rocks and soil to take home.', { dur: 5.4 });
      s.pose(a, null); s.pose(b, null);
      // plaque
      s.walkTo(a, [-16, 30], { gait: 'moon', speed: 5 }); s.walkTo(b, [14, 34], { gait: 'moon', speed: 5 });
      s.cut([10, 6.8, 14], [0, 5.6, 9.2], 30);
      yield s.quote('"Here men from the planet Earth first set foot upon the Moon. July 1969, A.D. We came in peace for all mankind."', 'The plaque on Eagle\'s landing leg', { dur: 8.4 });
      s.cut([-34, 12, 70], [0, 6, 18], 44);
      yield s.narrate('They also leave a patch honoring the Apollo 1 crew and medals for two Soviet cosmonauts who had died, Yuri Gagarin and Vladimir Komarov.', { dur: 7.4 });
    },
  });


  /* ---------- 6. Going home ---------- */
  SCENES.push({
    title: 'Going Home', when: 'July 21 – 22, 1969', where: 'Tranquility Base · lunar orbit',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env(ENV_INSIDE);
      // the Moon patch (exterior)
      const g = st.ground({ kind: 'moon', size: 1200 });
      g.position.y = 0;
      s.add(P.rocks(80, 240, 8));
      k.lm = P.lm();
      s.add(k.lm);
      k.flame = flameCone(11, 3.2);
      k.flame.position.set(0, 8.6, 0);
      k.flame.visible = false;
      k.lm.userData.ascent.add(k.flame);
      k.flag = P.lunarFlag();
      k.flag.position.set(-30, 0, 24);
      k.flag.rotation.y = 0.5;
      s.add(k.flag);
      // cabin interior
      k.cab = P.cabin({ wall: '#707682' });
      k.cab.position.set(800, 0, 0);
      cabinLights(k.cab, 12, 0.55);
      s.add(k.cab);
      k.panel = new T.Group();
      k.panel.position.set(794.4, 5.6, -8.5);
      k.panel.add(B.box(4.6, 3.4, 0.25, '#2a2e36', {}));
      for (let i = 0; i < 6; i++) k.panel.add(B.box(0.55, 0.55, 0.4, i === 2 ? '#d83a30' : '#cfd3d8', { x: -1.5 + (i % 3) * 1.5, y: 0.8 - Math.floor(i / 3) * 1.5, z: 0.25 }));
      s.add(k.panel);
      k.pen = B.box(0.14, 0.14, 1.5, '#1c2a55', { cast: false });
      k.a = s.cast('armstrong', { pos: [801.4, 0, -1.2], heading: 215, look: { helmet: false } });
      k.b = s.cast('aldrin', { pos: [794.6, 0, -5.0], heading: 180, look: { helmet: false } });
      // orbit set (far above the surface so the two never meet)
      k.orb = new T.Group();
      k.orb.position.set(0, 5000, 0);
      s.add(k.orb);
      k.moon = st.planet({ kind: 'moon', r: 1500, pos: [0, 5000 - 1580, 0], spin: 0.3, detail: 60 });
      k.moon.rotation.z = Math.PI / 2;
      k.moon.visible = false;
      k.csm = P.csm();
      k.orb.add(k.csm);
      k.eagle = P.lm({ stowed: true });
      k.eagle.userData.descent.visible = false;
      k.eagle.rotation.x = -Math.PI / 2;
      k.eagle.position.set(0, 0, 53);
      k.orb.add(k.eagle);
      k.eagle.visible = false;
      regions(s);
      s.cut([800, 6.4, -8.2], [802, 5.5, 2.4], 48);
    },
    run: function* (s) {
      const k = s.k, a = k.a, b = k.b;
      s.ambient('hall', 0.2);
      s.stamp('July 21, 1969');
      s.cut([801.4, 6.2, -3.8], [795.6, 5.5, -5.2], 46);
      s.lookAt(b, [801.4, 5.8, -3.8]);
      s.emote(a, 'tired', { dur: 4, react: false });
      s.emote(b, 'surprised', { dur: 5, react: false });
      yield s.narrate('After resting inside Eagle, Aldrin notices something alarming: the circuit breaker that arms the ascent engine has broken off, probably knocked by his bulky backpack.', { dur: 8.8 });
      // the pen
      s.cam.cut([800.2, 6.3, -3.6], [795.2, 5.6, -5.6], 40);
      s.hold(b, k.pen, 'r', [0, -0.1, 0.35], [0, 0, 0]);
      s.pose(b, { rArm: [84, 6, 0], rElbow: 18, lArm: [16, 6, 0], lElbow: 30 }, { blend: 0.4 });
      s.emote(b, 'determined', { dur: 6, react: false });
      yield 1.4;
      s.sfx('click');
      s.stamp('A felt-tip pen to the rescue');
      yield s.narrate('Houston and the crew agree on a fix. Aldrin pushes the broken breaker in with the tip of a felt-tip pen, and it works.', { dur: 6.8 });
      s.pose(b, null);
      s.lookAt(b, null);
      s.emote(b, 'wink', { dur: 3 });
      s.emote(a, 'laugh', { dur: 3 });
      yield 1.8;
      // lift-off from the Moon
      s.env(ENV_SURFACE);
      s.stamp('July 21 · 1:54 p.m. EDT');
      const asc = k.lm.userData.ascent;
      s.cut([-52, 12, 54], [0, 12, 4], 42);
      yield s.narrate('After 21 hours on the surface, Eagle\'s ascent stage lifts off, leaving its lower half behind as a launch platform.', { dur: 7 });
      k.flame.visible = true;
      s.sfx('boom');
      s.shake(0.5, 2);
      s.emit({ pos: [0, 8, 0], n: 90, vel: [0, 2, 0], spread: [26, 2, 26], life: [1.5, 3.2], size: [3, 8], color: ['#d8d3c8', '#8e8b84'], drag: 0.9, floor: 0.1, jitter: [4, 1, 4] });
      s.emit({ pos: [0, 8, 0], n: 50, vel: [0, 18, 0], spread: [10, 4, 10], life: [0.6, 1.2], size: [2, 0.4], color: ['#ffe7a0', '#ff6a1a'], glow: true, drag: 0.5 });
      s.anim(1.4, (p) => { k.flag.rotation.z = -1.35 * p * p; k.flag.rotation.x = 0.1 * p; });
      let tt = 0;
      s.cam.follow(asc, { offset: [-60, -6, 40], lookOffset: [0, 8, 0], smooth: 1.4, fov: 44 });
      const rise = s.anim(14, (p, dt) => {
        tt += dt;
        asc.position.y = 0.5 * 2.2 * tt * tt;
        asc.position.z = 0.04 * tt * tt * tt;
        asc.rotation.x = Math.min(0.5, 0.01 * tt * tt);
        k.flame.scale.set(1, 0.9 + 0.2 * Math.sin(tt * 40), 1);
      });
      yield s.narrate('The engine\'s exhaust blows dust outward, and Aldrin later said he saw the flag knocked over.', { dur: 6.4 });
      yield rise;
      // rendezvous
      s.env(ENV_ORBIT);
      k.moon.visible = true;
      k.eagle.visible = true;
      k.eagle.position.set(0, 12, 200);
      s.stamp('In lunar orbit');
      s.cut([66, 28, 150], [0, 5000 + 6, 70], 40);
      s.cam.pos.y += 5000; s.cam.look.y = 5000 + 6;
      yield s.narrate('Michael Collins has circled the Moon alone for almost a day. Now Eagle\'s ascent stage comes back to meet him.', { dur: 6.4 });
      s.camTo([48, 5030, 92], [0, 5004, 56], 12, { ease: 'sine' });
      const ez = k.eagle.position.z, ey = k.eagle.position.y;
      yield s.anim(12, (p) => { k.eagle.position.z = B.lerp(ez, 53, p); k.eagle.position.y = B.lerp(ey, 0, p); }, 'inOut');
      s.sfx('click');
      s.stamp('Docked');
      s.emote(a, 'happy', { dur: 1, react: false });
      yield s.narrate('The two spacecraft dock. The Moon rocks move into Columbia, and Eagle\'s ascent stage is left behind in orbit.', { dur: 6.8 });
      yield s.narrate('All three astronauts are together again. Now they fire Columbia\'s engine and head for Earth.', { dur: 5.8 });
    },
  });

  /* ---------- 7. Splashdown ---------- */
  SCENES.push({
    title: 'Splashdown', when: 'July 24, 1969 · 12:50 p.m. EDT', where: 'Pacific Ocean · USS Hornet',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env({ sky: ['#3f84d0', '#cfe6f3'], fog: ['#d3e8f2', 900, 3800], sun: { dir: [0.4, 0.8, 0.3], color: '#fff4dc', i: 0.72 }, hemi: { sky: '#e1efff', ground: '#6a8aa8', i: 0.55 }, shadow: 90 });
      st.ocean({ size: 4400, y: -0.6, amp: 0.7, color: '#2a74b8' });
      st.clouds({ count: 12, y: 260, spread: 1500, speed: 4, seed: 9 });
      k.cap = P.capsule();
      k.cap.position.set(0, 520, 0);
      k.chutes = P.parachutes(k.cap);
      k.cap.add(k.chutes);
      s.add(k.cap);
      k.ship = P.ship({ number: '12', len: 420, w: 66 });
      k.ship.position.set(640, 0, -1000);
      k.ship.rotation.y = -0.6;
      s.add(k.ship);
      k.heli = P.helicopter();
      k.heli.position.set(-700, 90, 400);
      s.add(k.heli);
      k.collar = B.cyl(9, 9, 1.8, '#e8641c', { seg: 18, y: 0.3 });
      k.collar.visible = false;
      s.add(k.collar);
      k.raft = B.cyl(8, 8, 1.4, '#e8641c', { seg: 16, y: 0.2, x: 22, z: 6 });
      k.raft.visible = false;
      s.add(k.raft);
      const BIG = { outfit: 'flightsuit', shirt: '#596a5b', hat: 'beanie', helmet: false, shoes: '#2b2f2c' };
      k.a = s.cast('armstrong', { pos: [22, 1, 4], heading: -30, look: BIG });
      k.b = s.cast('aldrin', { pos: [24.5, 1, 7.5], heading: -30, look: BIG });
      k.c = s.cast('collins', { pos: [20, 1, 8], heading: -30, look: BIG });
      [k.a, k.b, k.c].forEach((x) => (x.root.visible = false));
      k.d1 = s.cast('diver', { pos: [10, 0, 22], heading: 180 });
      k.d1.root.visible = false;
      // the carrier deck, far off to the side so it stays dry
      k.deck = new T.Group();
      k.deck.position.set(0, 26, 2200);
      s.add(k.deck);
      k.deck.add(B.tbox(160, 3, 300, 'concrete', '#5a6067', { y: -1.5 }));
      k.deck.add(B.sign('12', 24, 20, { bg: '#5a6067', fg: '#f4f1e8', font: 'Lilita One, Arial Black, sans-serif', px: 18, x: -40, y: 0.1, z: 40, rx: -90 }));
      k.mqf = new T.Group();
      k.mqf.add(B.tbox(34, 1, 10, 'metal', '#b9bec6', { y: 0.5 }));
      k.mqf.add(B.tbox(34, 10.4, 1, 'metal', '#dfe2e6', { y: 5.2, z: -4.6 }));
      [-16.6, 16.6].forEach((x) => k.mqf.add(B.tbox(0.8, 10.4, 10, 'metal', '#dfe2e6', { x: x, y: 5.2 })));
      k.mqf.add(B.tbox(34, 1.4, 10, 'metal', '#c4c8ce', { y: 11.1 }));
      k.mqf.add(B.tbox(34, 1.2, 0.6, 'metal', '#c4c8ce', { y: 1.4, z: 4.8 }));
      k.mqf.add(B.box(34, 8.4, 0.2, '#bfe3ff', { y: 6.2, z: 4.9, opacity: 0.2, cast: false, shiny: 90 }));
      k.mqf.add(B.sign('MOBILE QUARANTINE FACILITY', 22, 2.2, { bg: '#dfe2e6', fg: '#1d2a4a', px: 22, y: 12.9, z: 4.9 }));
      k.mqf.position.set(10, 0, 12);
      k.deck.add(k.mqf);
      k.s1 = s.cast('sailor1', { as: 's1', pos: [-20, 26, 2206], heading: 90 });
      k.s2 = s.cast('sailor2', { as: 's2', pos: [-20, 26, 2214], heading: 90 });
      k.s3 = s.cast('sailor1', { as: 's3', pos: [20, 26, 2204], heading: -90, look: { skin: '#d9a273', hair: 'crew' } });
      k.s4 = s.cast('sailor2', { as: 's4', pos: [20, 26, 2212], heading: -90, look: { skin: '#f0c49a', hair: 'sides' } });
      [k.s1, k.s2, k.s3, k.s4].forEach((x) => (x.root.visible = false));
      s.cut([90, 20, 190], [0, 330, 0], 48);
    },
    run: function* (s) {
      const k = s.k;
      s.ambient('wind', 0.4);
      s.stamp('July 24, 1969');
      s.cam.follow(k.cap, { offset: [96, -10, 190], lookOffset: [0, 52, 0], smooth: 1.4, fov: 50 });
      const sway = s.onUpdate((dt, t) => { k.cap.rotation.z = 0.07 * Math.sin(t * 0.9); k.cap.rotation.x = 0.05 * Math.sin(t * 0.7 + 1); });
      let tt = 0;
      const fall = s.anim(26, (p) => { k.cap.position.y = Math.max(0.4, 520 * Math.pow(1 - p, 1.5)); });
      yield s.narrate('Eight days after leaving Florida, Columbia has survived the fiery plunge back through the atmosphere. Three big parachutes slow it for a landing at sea.', { dur: 9 });
      yield s.narrate('Splashdown comes at 12:50 p.m. EDT, about 900 miles (1,450 km) southwest of Hawaii. The mission has lasted a little over 8 days.', { dur: 7.6 });
      yield fall;
      // splash
      s.cam.cut([26, 5, 46], [0, 8, 0], 44);
      s.sfx('splash');
      s.emit({ pos: [0, 1, 0], n: 80, vel: [0, 14, 0], spread: [12, 6, 12], life: [0.8, 1.8], size: [2.6, 0.5], color: ['#ffffff', '#9fd0ee'], grav: -22, drag: 0.4, floor: -0.2 });
      s.shake(0.4, 0.8);
      k.cap.rotation.set(0, 0, 0);
      k.cap.remove(k.chutes);
      k.cap.userData.bags.visible = true;
      s.add(k.chutes);
      k.chutes.position.set(0, 0, 0);
      s.anim(4, (p) => { k.chutes.position.set(40 * p, -3 * p, -26 * p); k.chutes.scale.y = 1 - 0.7 * p; });
      s.onUpdate(() => { if (s.t > 0 && k.chutes.scale.y < 0.31) k.chutes.visible = false; });
      yield 2;
      s.stamp('Splashdown · 12:50 p.m. EDT');
      yield s.narrate('Orange flotation bags inflate to keep the capsule upright. Navy helicopters and swimmers arrive within minutes.', { dur: 6.4 });
      // recovery
      s.cam.cut([46, 8, 70], [10, 5, 6], 46);
      k.collar.visible = true; k.raft.visible = true;
      k.d1.root.visible = true;
      s.walkTo(k.d1, [10, 8], { speed: 6 });
      const hs = s.spin(k.heli.userData.rotor, 'y', 900);
      yield s.move(k.heli, { pos: [34, 40, 40] }, 6, 'out');
      [k.a, k.b, k.c].forEach((x) => (x.root.visible = true));
      s.cut([10, 7, 40], [22, 5.6, 7], 40);
      s.sfx('cheer');
      s.emote(k.a, 'joy', { dur: 6 });
      s.emote(k.b, 'happy', { dur: 6 });
      s.emote(k.c, 'excited', { dur: 6 });
      yield s.narrate('Armstrong, Aldrin and Collins climb out in special gray suits. Doctors want to be sure they have not brought back any Moon germs.', { dur: 7.6 });
      hs.stop();
      // on deck
      s.cut([-48, 34, 2182], [0, 30, 2208], 44);
      [k.a, k.b, k.c].forEach((x, i) => { x.root.position.set(-46 + i * 4, 26, 2207 + i * 3); x.heading = Math.PI / 2; });
      [k.s1, k.s2, k.s3, k.s4].forEach((x) => (x.root.visible = true));
      [k.a, k.b, k.c].forEach((x, i) => s.walkTo(x, [-4 + i * 3, 2208 + i * 2], { speed: 3.6, face: 90 }));
      [k.s1, k.s2, k.s3, k.s4].forEach((x, i) => { s.pose(x, 'cheer'); s.emote(x, 'excited', { dur: 8 }); });
      s.stamp('USS Hornet');
      s.sfx('cheer');
      yield s.narrate('Aboard the carrier USS Hornet, sailors cheer. The astronauts walk straight into a sealed quarantine trailer, where they will stay for 21 days.', { dur: 8.4 });
      // inside the trailer
      [k.s1, k.s2, k.s3, k.s4].forEach((x) => (x.root.visible = false));
      [k.a, k.b, k.c].forEach((x, i) => { x.root.position.set(5 + i * 5, 27, 2214); x.heading = 0; x.setPose(null); });
      s.cut([10, 31, 2236], [10, 29.6, 2214], 34);
      s.emote(k.a, 'proud', { dur: 7 }); s.emote(k.b, 'happy', { dur: 7 }); s.emote(k.c, 'joy', { dur: 7 });
      yield s.narrate('President Nixon greets them through the trailer window. Apollo 11 is complete.', { dur: 6.4 });
    },
  });

  /* shared with the Apollo 13 story */
  B.spaceKit = { ENV_ORBIT, ENV_INSIDE, ENV_SURFACE, cabinLights, flameCone, palm, scrub, puff, regions };

  B.registerStory({
    id: 'apollo11', title: 'One Giant Leap', subtitle: 'Apollo 11, July 1969', year: 1969, place: 'Florida · the Moon · the Pacific',
    tagline: 'Three astronauts, one fragile lander, and the first footsteps on another world.', accent: '#6cc0ff', minutes: 8,
    summary: 'Ride a Saturn V from Florida, watch Eagle land with less than a minute of fuel to spare, step onto the Moon with Neil Armstrong and Buzz Aldrin, and splash down in the Pacific.',
    thumb: { scene: 4, at: 44 },
    cast: CAST, scenes: SCENES,
    facts: [
      { when: 'May 25, 1961', text: 'President John F. Kennedy asks the nation to commit to landing a man on the Moon and returning him safely to Earth before the end of the decade.' },
      { when: 'July 16, 1969, 9:32 a.m. EDT', text: 'Apollo 11 lifts off from Launch Complex 39A at Kennedy Space Center on a Saturn V, about 363 feet tall. The crew: Neil Armstrong (38), Buzz Aldrin (39) and Michael Collins (38).' },
      { when: 'July 19, 1969', text: 'The spacecraft enters orbit around the Moon.' },
      { when: 'July 20, 1969', text: 'Armstrong and Aldrin undock the lunar module Eagle from the command module Columbia. Collins stays in orbit.' },
      { when: 'July 20, 1969, 4:17 p.m. EDT', text: 'During the descent the guidance computer gives "1202" and "1201" program alarms. Controllers judge them safe to continue. Armstrong takes manual control to avoid a boulder-strewn crater, and Eagle lands in the Sea of Tranquility with very little fuel left (estimates of the exact margin vary).' },
      { when: 'July 20, 1969, 10:56 p.m. EDT', text: 'Armstrong steps onto the surface, watched live by an estimated 600 million people. Aldrin follows about 19 minutes later.' },
      { when: 'July 20 – 21, 1969', text: 'The two men spend about 2½ hours outside. They plant a flag, set up a seismometer and a laser reflector, take a call from President Nixon and collect about 47.5 pounds (21.5 kg) of Moon rocks and soil.' },
      { when: 'July 21, 1969, 1:54 p.m. EDT', text: 'After about 21½ hours on the surface, Eagle\'s ascent stage lifts off. Aldrin has pushed in a broken engine-arming circuit breaker with a felt-tip pen. The ascent stage docks with Columbia a few hours later.' },
      { when: 'July 24, 1969, 12:50 p.m. EDT', text: 'Columbia splashes down in the Pacific, roughly 900 miles (1,450 km) southwest of Hawaii, close to the carrier USS Hornet. The crew is quarantined for about three weeks as a precaution.' },
      { when: 'Total', text: 'The mission lasts about 8 days, 3 hours and 18 minutes. Roughly 400,000 people worked on Apollo.' },
    ],
    imagined: [
      'Speech bubbles are used only for lines in the air-to-ground transcript (Armstrong\'s "1202" question, Duke\'s "60 seconds" and "We\'re breathing again", Aldrin\'s "Contact light", "Beautiful view" and "Magnificent desolation", and Armstrong\'s landing call and first words on the Moon). Armstrong said he meant "for a man"; the "a" is hard to hear on the recording.',
      'Every facial expression, gesture and walking route is illustrated. What people really felt in each moment is not shown by the record.',
      'The launch spectators and Navy sailors are made up, and so are the faces of the other flight controllers. Where each controller sat is a simplification.',
      'Distances, heights and timing are compressed: the descent is shown in about a minute, the Moon looks much closer in orbit than it is, and the hatch, ladder and pen scenes are simplified.',
      'Collins\'s "alone" quotation comes from his memoir, not from a radio transcript. The Nixon line is quoted from the call itself.',
      'Recovery is simplified: in reality helicopters lifted the crew from a raft to the Hornet, and the trailer window was where the President greeted them.',
    ],
    sources: [
      'NASA, Apollo 11 Mission Report (MSC-00171)',
      'NASA, Apollo Flight Journal and Apollo Lunar Surface Journal (air-to-ground transcripts)',
      'Smithsonian National Air and Space Museum, Apollo 11 collection',
      'Michael Collins, "Carrying the Fire"',
      'NASA History Office, Apollo 11 timeline and press kit',
    ],
    epilogue: 'Apollo 11 came home safely. Next: Apollo 13, the mission that went wrong.',
  });
})();
