/* The Wright brothers: Dayton to Kitty Hawk, December 1903.
 * Facts follow the Library of Congress Wright Brothers Papers, NASA/NPS summaries and Orville's later account.
 * Anything not documented (dialogue, exact choreography) is kept out of speech bubbles. */
(function () {
  'use strict';
  const B = window.Blocky, P = B.props, T = THREE;

  /* ---------- cast ---------- */
  const SUIT = { outfit: 'suit', shirt: '#33343b', pants: '#33343b', shoes: '#2a2018', tie: '#1f1f26', hat: 'flatcap', hatColor: '#54545d', belt: false };
  const CAST = {
    wilbur: { name: 'Wilbur Wright', role: 'Older brother, age 36', look: Object.assign({}, SUIT, { hair: 'sides', hairColor: '#3b2a1c', skin: '#f0c49a' }) },
    orville: { name: 'Orville Wright', role: 'Younger brother, age 32', look: Object.assign({}, SUIT, { hair: 'short', hairColor: '#5a3b24', mustache: true, skin: '#f3cfa8', shirt: '#3b3a44', pants: '#3b3a44', hatColor: '#6b5a48' }) },
    taylor: { name: 'Charlie Taylor', role: 'Shop mechanic who built the engine', look: { outfit: 'overalls', shirt: '#8a6f4e', shirtPattern: 'check', pants: '#47607e', hat: 'cap', hatColor: '#3f3a34', hair: 'short', hairColor: '#4a3828', skin: '#e8b88c', mustache: true } },
    daniels: { name: 'John T. Daniels', role: 'Life-saving station surfman, took the photograph', look: { outfit: 'casual', shirt: '#2f4258', pants: '#3a3a3a', hat: 'cap', hatColor: '#25303f', hair: 'crew', hairColor: '#3b2a1c', skin: '#e3b184' } },
    etheridge: { name: 'Adam D. Etheridge', role: 'Life-saving station surfman', look: { outfit: 'vest', shirt: '#6b3b2b', shirtPattern: 'check', pants: '#3b3f4a', hat: 'flatcap', hatColor: '#3f3a34', hair: 'short', hairColor: '#6b5a48', skin: '#f0c49a', beard: true } },
    dough: { name: 'W. S. Dough', role: 'Life-saving station surfman', look: { outfit: 'casual', shirt: '#55633f', shirtPattern: 'stripes', pants: '#4a3a2a', hat: 'beanie', hatColor: '#463a30', hair: 'sides', hairColor: '#2b1d12', skin: '#d9a273' } },
    brinkley: { name: 'W. C. Brinkley', role: 'Local businessman from Manteo', look: { outfit: 'shirttie', shirt: '#ede6d3', pants: '#2f3340', tie: '#7a2b2b', hat: 'bowler', hatColor: '#26262c', hair: 'short', hairColor: '#7a7a7a', skin: '#f0c49a', mustache: true, glasses: 'round' } },
    moore: { name: 'Johnny Moore', role: 'Teenager from nearby Nags Head', look: { outfit: 'tee', shirt: '#b99b6a', shirtPattern: 'stripes', pants: '#4d5f7a', hat: 'cap', hatColor: '#6b4a2d', hair: 'short', hairColor: '#8a5a2e', skin: '#f3cfa8', scale: 0.86 } },
  };

  /* ---------- shared helpers ---------- */
  const HAND = { rArm: [64, -16, 0], rElbow: 38, lArm: [10, 6, 0], lElbow: 20 };
  const SHAKE = { rArm: [66, 18, 0], rElbow: 34, lArm: [10, 6, 0], lElbow: 20 };
  const sandPuff = (s, x, z, n) => s.emit({ pos: [x, 0.5, z], n: n || 26, vel: [0, 3.5, 0], spread: [5, 2.5, 5], life: [0.6, 1.5], size: [1.5, 0.2], color: ['#ece0b8', '#cdbb8a'], grav: -7, drag: 1.1, floor: 0.1 });

  function beach(s, o) {
    o = o || {};
    const st = s.stage;
    s.env({
      sky: o.sky || ['#5f9fe0', '#d8ebf5'], fog: [o.fog || '#dcecf5', 300, 1500],
      sun: { dir: o.sun || [0.5, 0.75, 0.55], color: o.sunColor || '#fff4dc', i: o.sunI == null ? 0.66 : o.sunI },
      hemi: { sky: o.hemiSky || '#dbeeff', ground: '#c9b88e', i: o.hemiI == null ? 0.52 : o.hemiI }, shadow: o.shadow || 70,
    });
    st.ground({ kind: 'sand', size: 2600, tile: 18 });
    P.dunes(st, Object.assign({ inner: 190, outer: 430, corridor: 80 }, o.dunes));
    st.clouds({ count: 9, y: 170, spread: 600, speed: o.cloudSpeed == null ? 5 : o.cloudSpeed, seed: o.seed });
    const k = {};
    k.rail = s.add(P.rail(52));
    k.flyer = P.flyer();
    k.flyer.position.set(0, 1.3, 2);
    s.add(k.flyer);
    k.rail.userData.truck.position.z = 7;
    k.shed = P.shed();
    k.shed.position.set(-62, 0, -10);
    k.shed.rotation.y = Math.PI / 2;
    s.add(k.shed);
    k.spinners = [];
    // ground-level camera target that tracks the Flyer so its altitude shows against the horizon
    k.cam = new T.Object3D();
    s.add(k.cam);
    s.onUpdate(() => k.cam.position.set(k.flyer.position.x, 0, k.flyer.position.z));
    return k;
  }
  const boardAt = [-1.3, 1.8, -0.2];
  function board(k, who) {
    k.flyer.add(who.root);
    who.root.position.set(boardAt[0], boardAt[1], boardAt[2]);
    who.root.rotation.set(0, 0, 0);
    who.heading = 0; who.wantHeading = null; who.tgtSpeed = 0; who.speed = 0;
    who.setPose('flyPilot', { blend: 0.2 });
    k.pilot = who;
  }
  function unboard(s, k, x, z) {
    const who = k.pilot;
    if (!who) return;
    s.stage.world.add(who.root);
    who.root.position.set(x, 0, z);
    who.root.rotation.set(0, 0, 0);
    who.setPose(null, { blend: 0.3 });
    k.pilot = null;
  }
  function engineOn(s, k) {
    s.sfx('engine');
    k.flyer.userData.props.forEach((h) => k.spinners.push(s.spin(h, 'z', 1100)));
    k.dust = s.emitter({ rate: 22, target: k.flyer, offset: [0, 0.5, -9], vel: [0, 2.6, -6], spread: [4, 1.6, 1.8], life: [0.5, 1.1], size: [1.2, 0.2], color: ['#ece0b8', '#cdbb8a'], drag: 1.4, grav: -3 });
  }
  function engineOff(k) {
    k.spinners.forEach((h) => h.stop());
    k.spinners.length = 0;
    if (k.dust) { k.dust.stop(); k.dust = null; }
  }
  /* One flight down the rail and out over the sand. o: {roll, dist, dur, alt, waves, wobble, pitchFn} */
  function fly(s, k, o) {
    const f = k.flyer, z0 = f.position.z, truck = k.rail.userData.truck;
    const roll = o.roll == null ? 33 : o.roll, dist = o.dist, total = roll + dist;
    const yAt = (u) => {
      const env = Math.sin(Math.PI * Math.pow(B.clamp(u, 0, 1), o.shape || 0.85));
      return o.alt * Math.max(0, env) * (1 + (o.wobble == null ? 0.3 : o.wobble) * Math.sin(u * Math.PI * 2 * (o.waves || 2.5)));
    };
    return s.anim(o.dur, (p) => {
      const d = total * (0.2 * p + 0.8 * p * p * (3 - 2 * p));
      f.position.z = z0 + d;
      let y = 0, pitch = 0, roll2 = 0;
      if (d > roll) {
        const u = (d - roll) / dist;
        y = yAt(u);
        pitch = o.pitchFn ? o.pitchFn(u) : B.clamp(-Math.atan2(yAt(u + 0.01) - y, dist * 0.01) * 0.5, -0.26, 0.26);
        roll2 = 0.07 * Math.sin(u * Math.PI * 2 * 1.7) * Math.sin(Math.PI * u);
      } else truck.position.z = f.position.z + 5;
      const base = 1.3 * (1 - B.clamp((d - roll) / 8, 0, 1));
      f.position.y = base + y;
      f.rotation.x = pitch;
      f.rotation.z = roll2;
    });
  }

  /* ======================= scenes ======================= */
  const SCENES = [];

  /* ---------- 1. The bicycle shop ---------- */
  SCENES.push({
    title: 'Two Brothers and a Bicycle Shop', when: 'Dayton, Ohio · 1901 – 1903', where: 'The Wright Cycle Company',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env({ sky: ['#3a2a1e', '#6a4e36'], fog: ['#4b3828', 130, 320], sun: { dir: [0.3, 0.85, 0.6], color: '#ffe2b0', i: 0.5 }, hemi: { sky: '#fff0d6', ground: '#8a6a48', i: 0.82 }, shadow: 60 });
      st.ground({ kind: 'wood', size: 260 });
      s.add(B.tbox(70, 30, 1.2, 'brick', '#a2523c', { y: 15, z: -26 }));
      [-35, 35].forEach((x) => s.add(B.tbox(1.2, 30, 60, 'brick', '#98482f', { x: x, y: 15, z: 4 })));
      s.add(B.tbox(70, 1.6, 2, 'wood', '#5a3c26', { y: 25.5, z: -25 }));
      s.add(B.tbox(70, 1.0, 62, 'wood', '#4a3020', { y: 30.5, z: 4 }));
      s.add(B.sign('WRIGHT CYCLE COMPANY', 34, 4.6, { bg: '#1d2a1e', fg: '#f0d98a', font: 'Lilita One, Arial Black, sans-serif', border: '#d9b44a', px: 40, y: 21.5, z: -25.3 }));
      [-22, 22].forEach((x) => {
        s.add(B.box(13, 10, 0.4, '#fff3c9', { x: x, y: 13, z: -25.3, emissive: '#ffe9a8', unlit: true }));
        s.add(B.tbox(14.4, 0.8, 0.8, 'wood', '#4a3020', { x: x, y: 18.2, z: -25.1 }));
        s.add(B.tbox(14.4, 0.8, 0.8, 'wood', '#4a3020', { x: x, y: 7.8, z: -25.1 }));
        s.add(B.tbox(0.8, 10.4, 0.8, 'wood', '#4a3020', { x: x, y: 13, z: -25.1 }));
      });
      [['#b23a48', -29, -14, 90], ['#2f6fa3', -28, -4, 80], ['#3d7d4f', 28, 8, 100], ['#d8b04a', 29, -3, 95]].forEach((b) => {
        const m = P.bicycle(b[0]);
        m.position.set(b[1], 0, b[2]);
        m.rotation.y = b[3] * Math.PI / 180;
        s.add(m);
      });
      const sh = P.shelf(14, 13, true);
      sh.position.set(25, 0, -24);
      s.add(sh);
      k.tunnel = P.windTunnel();
      k.tunnel.position.set(-10, 0, -13);
      k.tunnel.rotation.y = Math.PI / 2;
      s.add(k.tunnel);
      s.spin(k.tunnel.userData.blades, 'z', 900);
      const bench = P.workbench(16, 7);
      bench.position.set(16, 0, -9);
      s.add(bench);
      const eng = new T.Group();
      eng.add(B.tbox(5, 2.4, 3, 'metal', '#c4c8cf', { y: 1.2 }));
      for (let i = 0; i < 4; i++) eng.add(B.tcyl(0.75, 0.75, 2.2, 'metal', '#4b4e55', { x: -1.8 + i * 1.2, y: 3.5, seg: 10 }));
      eng.add(B.tcyl(1.9, 1.9, 0.5, 'metal', '#3a3d44', { x: 3.4, y: 1.4, rz: 90, seg: 14 }));
      eng.position.set(11, 3.5, -9);
      s.add(eng);
      k.engine = eng;
      [[-26, 8, 5, 4, 4], [-20.5, 8, 4.4, 3.6, 3.6], [-24, 8, 4, 3.2, 3.2]].forEach((c, i) => {
        const cr = P.crate(c[2], c[3], c[4], i === 1 ? '#8a6a44' : '#a8794a');
        cr.position.set(c[0], i === 2 ? 3.6 : 0, c[1]);
        s.add(cr);
      });
      s.add(B.sign('WRIGHT\nDAYTON, O.', 4.2, 2.6, { bg: '#e9dcb6', fg: '#3a2a14', px: 40, x: -26, y: 2, z: 10.1, border: '#7a5a30' }));
      s.ambient('shop', 0.5);
      k.wilbur = s.cast('wilbur', { pos: [-21, 0, -13], heading: 70, pose: 'pointSide' });
      k.orville = s.cast('orville', { pos: [-0.5, 0, -13], heading: -70, pose: 'work' });
      k.taylor = s.cast('taylor', { pos: [19, 0, -13.6], heading: -15, pose: 'hammer' });
      s.cut([0, 9, 30], [0, 6, -12], 46);
    },
    run: function* (s) {
      const k = s.k;
      s.camTo([4, 7.5, 20], [0, 5.5, -12], 7, { ease: 'sine' });
      yield s.narrate('Dayton, Ohio, 1901. Wilbur and Orville Wright make their living selling and repairing bicycles.');
      s.narrate('But what the brothers really want to do is fly.', { dur: 3.4 });
      yield 3.6;
      // wind tunnel
      s.cut([-10, 7, 9], [-10, 4.6, -13], 46);
      s.sfx('whoosh');
      s.emote(k.orville, 'determined', { dur: 4, react: false });
      const n2 = s.narrate('In the fall of 1901 they build a small wind tunnel, a long wooden box with a fan, and test the lift of roughly two hundred model wings.');
      s.camTo([-10, 6.2, 4.5], [-10, 4.8, -13], 9, { ease: 'sine' });
      yield n2;
      // Wilbur's recollection
      s.pose(k.wilbur, null);
      s.walkTo(k.wilbur, [-7, -2], { face: 0 });
      s.cut([-1, 6.4, 12], [-7, 4.6, -2], 32);
      yield 2.2;
      s.pose(k.wilbur, 'shrug');
      s.emote(k.wilbur, 'tired', { dur: 6.4, react: false });
      yield s.quote('"I confess that in 1901 I said to my brother Orville that man would not fly for fifty years."', 'Wilbur Wright, later recalling a discouraging year', { dur: 6 });
      s.pose(k.wilbur, null);
      s.emote(k.wilbur, 'excited', { dur: 3.2 });
      yield s.narrate('Their own careful numbers showed that the published air-pressure tables were off, so they trusted their tests instead.', { dur: 5.6 });
      // the engine
      s.cut([12, 7.2, 10], [15, 4.8, -10], 44);
      s.walkTo(k.wilbur, [4, -5], { face: 60 });
      s.walkTo(k.orville, [26, -6], { face: -60 });
      s.camTo([14, 6.8, 5.5], [15, 4.8, -10], 8, { ease: 'sine' });
      s.sfx('thud');
      const n3 = s.narrate('No car-engine maker sold one light enough. So the shop\'s mechanic, Charlie Taylor, builds an engine from scratch: about 12 horsepower, with a cast-aluminum crankcase.');
      let t = 0;
      s.onUpdate((dt) => { t += dt; k.engine.position.y = 3.5 + 0.03 * Math.sin(t * 40); });
      const sp = s.emitter({ rate: 8, target: [11, 3.2, -9], vel: [0, 3, 2], spread: [3, 2, 3], life: [0.3, 0.7], size: [0.5, 0.1], color: ['#ffd27a', '#ff7a2a'], grav: -9, glow: true });
      yield 3.5;
      s.pose(k.wilbur, 'crossArms'); s.pose(k.orville, 'crossArms');
      s.emote(k.wilbur, 'proud', { dur: 3.6, react: false });
      yield n3;
      sp.stop();
      // packing
      s.cut([-16, 7, 34], [-22, 3.8, 10], 42);
      s.pose(k.wilbur, 'carry'); s.pose(k.orville, 'carry');
      s.walkTo(k.wilbur, [-24, 15], { face: 180 });
      s.walkTo(k.orville, [-19, 17], { face: 180 });
      yield s.narrate('In September 1903 they crate up the pieces of their new machine and head south, to a windy stretch of North Carolina sand.');
      s.emote(k.orville, 'excited', { dur: 2.4 });
      yield 2.4;
    },
  });

  /* ---------- 2. Kitty Hawk and the coin toss ---------- */
  SCENES.push({
    title: 'The Sand at Kitty Hawk', when: 'September – December 14, 1903', where: 'Kill Devil Hills, near Kitty Hawk, North Carolina',
    setup(s) {
      const k = (s.k = beach(s, { shadow: 80 }));
      s.ambient('wind', 0.5);
      s.emitter({ rate: 14, target: [-60, 3, 0], vel: [24, 1, 4], spread: [6, 2, 12], life: [2, 3.5], size: [0.5, 0.15], color: ['#efe3bd', '#d6c594'], jitter: [2, 3, 120], drag: 0 });
      k.wilbur = s.cast('wilbur', { pos: [-9, 0, 4], heading: 70, pose: 'work' });
      k.orville = s.cast('orville', { pos: [9, 0, 8], heading: -80, pose: 'hammer' });
      s.cut([66, 30, 78], [-6, 10, 8], 44);
    },
    run: function* (s) {
      const k = s.k, f = k.flyer;
      s.camTo([50, 20, 58], [0, 9, 8], 8, { ease: 'sine' });
      yield s.narrate('Kill Devil Hills, near Kitty Hawk, North Carolina: steady winds, soft sand to land on, and almost no one around to watch.');
      s.cut([-24, 8, 22], [0, 7, 3], 40);
      s.camTo([-18, 7, 18], [2, 6, 3], 8, { ease: 'sine' });
      s.sfx('thud');
      yield s.narrate('They have been here since September, building and testing in the wind. Storms and cracked propeller shafts, which meant a trip back to Dayton for new ones, push the first attempt late into the year.', { dur: 8 });
      s.pose(k.wilbur, null); s.pose(k.orville, null);
      // coin toss
      s.stamp('December 14, 1903');
      s.cut([-8, 6, 38], [0, 4.5, 22], 32);
      s.walkTo(k.wilbur, [-2, 22], { face: 90 });
      yield s.walkTo(k.orville, [2, 22], { face: -90 });
      const n = s.narrate('The wind is finally right. With only one pilot seat, they toss a coin to see who goes first. Wilbur wins.');
      const coin = P.coin();
      coin.position.set(2, 4.6, 22);
      s.add(coin);
      s.sfx('coin');
      yield s.anim(1.5, (p) => {
        coin.position.set(2 - 1.2 * p, 4.6 + 12 * 4 * p * (1 - p), 22);
        coin.rotation.x = p * Math.PI * 14;
      });
      coin.rotation.set(0, 0, 0);
      coin.position.y = 0.2;
      s.emote(k.wilbur, 'excited', { dur: 2.6 });
      s.emote(k.orville, 'smile', { dur: 2.6 });
      yield n;
      // the attempt
      s.cut([28, 5, 34], [0, 6, 30], 42);
      s.walkTo(k.wilbur, [-3, 4]);
      yield s.walkTo(k.orville, [18.5, 4], { face: -90 });
      board(k, k.wilbur);
      s.emote(k.wilbur, 'determined', { dur: 6, react: false });
      yield 0.5;
      engineOn(s, k);
      s.cam.follow(k.cam, { offset: [36, 6, 10], lookOffset: [0, 4, 8], smooth: 3 });
      s.narrate('Wilbur lies down on the lower wing and opens the throttle. The Flyer rolls down the rail...', { dur: 5 });
      yield 1.6;
      s.walkTo(k.orville, [18.5, 32], { gait: 'run', speed: 7 });
      const stall = (u) => (u < 0.5 ? -0.45 * Math.pow(u / 0.5, 1.4) : -0.45 + 0.7 * ((u - 0.5) / 0.5));
      const fl = fly(s, k, { roll: 24, dist: 28, dur: 5.2, alt: 8.5, shape: 0.5, wobble: 0, pitchFn: stall });
      yield fl;
      engineOff(k);
      sandPuff(s, f.position.x, f.position.z - 2, 36);
      s.sfx('thud');
      s.shake(0.6, 0.5);
      s.stamp('About 3½ seconds');
      f.rotation.x = 0.18;
      s.pose(k.wilbur, null);
      unboard(s, k, -2, f.position.z + 2);
      k.wilbur.setPose('startle');
      s.emote(k.wilbur, 'worried', { dur: 3.6 });
      s.emote(k.orville, 'worried', { dur: 2.4 });
      s.cut([30, 7, f.position.z + 26], [0, 4, f.position.z], 40);
      s.walkTo(k.orville, [3, f.position.z + 3], { gait: 'run' });
      yield s.narrate('He pulls up too steeply. The Flyer stalls and settles into the sand after about three and a half seconds, with only minor damage.', { dur: 6.4 });
      s.pose(k.wilbur, null);
      s.emote(k.wilbur, 'determined', { dur: 3 });
      s.emote(k.orville, 'smile', { dur: 3 });
      yield s.narrate('It is not a success, but the machine did lift off under its own power. Repairs will take a few days.', { dur: 5 });
    },
  });

  /* ---------- 3. A cold morning, December 17 ---------- */
  SCENES.push({
    title: 'A Cold Morning', when: 'Thursday, December 17, 1903 · early morning', where: 'Kill Devil Hills',
    setup(s) {
      const k = (s.k = beach(s, { sky: ['#6f97c9', '#f5d9b4'], fog: '#f1d9b8', sun: [-0.7, 0.28, 0.5], sunColor: '#ffd49a', sunI: 0.72, hemiSky: '#cfe0ff', hemiI: 0.5, cloudSpeed: 9 }));
      s.ambient('wind', 0.8);
      [[-14, 18, 7, 4.5], [10, 26, 6, 4], [-5, 44, 8, 5], [20, 12, 5, 3.4], [-24, 32, 6, 4]].forEach((p, i) => {
        const ice = B.box(p[2], 0.12, p[3], '#b9dff0', { x: p[0], y: 0.08, z: p[1], ry: i * 23, opacity: 0.85, shiny: 90 });
        s.add(ice);
        s.add(B.box(p[2] * 0.4, 0.14, 0.14, '#f2fbff', { x: p[0] + 0.4, y: 0.1, z: p[1], ry: i * 23 + 30, opacity: 0.9, cast: false }));
      });
      k.tripod = P.tripodCamera();
      k.tripod.position.set(14, 0, 42);
      k.tripod.rotation.y = -Math.PI / 2;
      s.add(k.tripod);
      k.flag = P.flag(s, { h: 18, w: 6, fh: 3.6, color: '#cc2e2e' });
      k.flag.position.set(-38, -13, 20);
      s.add(k.flag);
      s.emitter({ rate: 20, target: [-70, 2, 20], vel: [26, 1, 3], spread: [6, 2, 14], life: [2, 3.6], size: [0.5, 0.15], color: ['#efe3bd', '#d6c594'], jitter: [2, 3, 90] });
      k.wilbur = s.cast('wilbur', { pos: [-6, 0, 21], heading: 15, pose: 'shiver' });
      k.orville = s.cast('orville', { pos: [3, 0, 23], heading: -10, pose: 'shiver' });
      s.cut([-4, 2.2, 32], [-12, 0.4, 18], 40);
    },
    run: function* (s) {
      const k = s.k;
      s.camTo([-8, 3.4, 33], [-8, 1.2, 18], 5, { ease: 'sine' });
      s.stamp('December 17, 1903');
      yield s.narrate('Thursday, December 17, 1903. Puddles of rain-water around camp have frozen overnight.');
      s.cut([34, 9, 50], [-4, 4.5, 14], 36);
      s.emote(k.wilbur, 'tired', { dur: 4, react: false });
      s.emote(k.orville, 'tired', { dur: 4, react: false });
      yield s.narrate('A strong, cold wind is blowing, somewhere around 20 mph or more by their own readings. They wait for it to ease. It does not.', { dur: 6.4 });
      s.emote(k.wilbur, 'determined', { dur: 3 });
      yield s.narrate('Around mid-morning they decide to try anyway.', { dur: 3.2 });
      // setting up the camera and flag
      s.cut([-6, 5, 52], [8, 4, 42], 36);
      s.pose(k.orville, null);
      s.walkTo(k.orville, [11, 40], { face: 90 });
      s.pose(k.wilbur, null);
      s.walkTo(k.wilbur, [-34, 22], { face: -90 });
      yield s.narrate('Orville sets up a camera on a tripod, aimed at the end of the rail.', { dur: 4 });
      s.pose(k.orville, 'crouch');
      s.cut([-26, 6, 34], [-38, 8, 20], 38);
      s.pose(k.wilbur, 'pointUp');
      const rise = s.anim(3.2, (p) => (k.flag.position.y = -13 * (1 - p)));
      yield s.narrate('Then they hoist a signal flag, calling the men from the nearby Life-Saving Station to be their witnesses.', { dur: 6 });
      yield rise;
      // the witnesses
      s.pose(k.wilbur, null);
      s.pose(k.orville, null);
      s.cut([-44, 4.2, 36], [-82, 3, 16], 40);
      const wit = ['daniels', 'etheridge', 'dough', 'brinkley', 'moore'];
      const spots = [[22, 38], [-10, 36], [-14, 22], [12, 28], [16, 30]];
      k.wit = wit.map((id, i) => s.cast(id, { pos: [-104 - i * 3.4, 0, 13 + (i % 2) * 5], heading: 90 }));
      const walks = k.wit.map((a, i) => s.walkPath(a, [[-30, 0, 24 + i * 2], spots[i]], { speed: 9, face: i === 0 ? 90 : 60 }));
      s.camTo([-26, 4.6, 36], [-58, 3, 18], 9, { ease: 'sine' });
      const nm = s.narrate('Five people come: surfmen John T. Daniels, Adam Etheridge and W. S. Dough; local businessman W. C. Brinkley; and a teenager named Johnny Moore.', { dur: 8.4 });
      yield nm;
      yield walks;
      // photograph briefing
      s.cut([4, 5.2, 55], [14, 4.4, 41], 36);
      s.turn(k.orville, k.wit[0]);
      s.turn(k.wit[0], k.orville);
      s.pose(k.orville, 'pointSide');
      s.emote(k.wit[0], 'surprised', { dur: 2.6 });
      yield s.narrate('Orville shows John Daniels how to work the camera: squeeze the bulb if the Flyer gets into the air.', { dur: 5.4 });
      s.pose(k.orville, null);
      s.emote(k.wit[4], 'excited', { dur: 3 });
      // handshake
      s.cut([0, 5, 50], [0, 4.4, 34], 34);
      s.walkTo(k.wilbur, [-1.7, 34], { face: 90 });
      yield s.walkTo(k.orville, [1.7, 34], { face: -90 });
      s.pose(k.wilbur, SHAKE); s.pose(k.orville, HAND);
      s.emote(k.wilbur, 'smile', { dur: 3, react: false });
      s.emote(k.orville, 'determined', { dur: 3, react: false });
      yield s.narrate('Witnesses recall the brothers shaking hands before the attempt.', { dur: 4.6 });
      s.pose(k.wilbur, null); s.pose(k.orville, null);
    },
  });

  /* ---------- 4. 10:35 a.m. ---------- */
  SCENES.push({
    title: '10:35 a.m.', when: 'December 17, 1903 · first flight', where: 'Kill Devil Hills',
    setup(s) {
      const k = (s.k = beach(s, { cloudSpeed: 9 }));
      s.ambient('wind', 0.8);
      s.emitter({ rate: 16, target: [-70, 2, 40], vel: [26, 1, 2], spread: [6, 2, 20], life: [2, 3.4], size: [0.5, 0.15], color: ['#efe3bd', '#d6c594'], jitter: [2, 3, 80] });
      k.tripod = P.tripodCamera();
      k.tripod.position.set(14, 0, 42);
      k.tripod.rotation.y = -Math.PI / 2;
      s.add(k.tripod);
      k.wilbur = s.cast('wilbur', { pos: [-3, 0, 5], heading: 0 });
      k.orville = s.cast('orville', { pos: [4, 0, 8], heading: -80 });
      const spots = [[16.5, 40.6], [-10, 36], [-13, 26], [12, 24], [18, 30]];
      k.wit = ['daniels', 'etheridge', 'dough', 'brinkley', 'moore'].map((id, i) => s.cast(id, { pos: [spots[i][0], 0, spots[i][1]], heading: i === 0 ? 90 : -50 }));
      s.cut([26, 8, 28], [0, 5, 4], 42);
    },
    run: function* (s) {
      const k = s.k, f = k.flyer;
      s.camTo([18, 6, 24], [0, 5, 4], 6, { ease: 'sine' });
      s.pose(k.wit[0], 'crouch');
      const n1 = s.narrate('Orville takes the controls, lying flat on the lower wing. Wilbur will steady the wingtip and run alongside.', { dur: 6 });
      yield s.walkTo(k.orville, [-1.5, 3]);
      board(k, k.orville);
      s.walkTo(k.wilbur, [-18.5, 4], { face: 0 });
      s.emote(k.orville, 'determined', { dur: 8, react: false });
      yield n1;
      s.cut([10, 4.5, 14], [-1, 3.4, 2], 30);
      engineOn(s, k);
      s.camTo([6, 4, 10], [-1, 3, 2], 4, { ease: 'sine' });
      s.shake(0.15, 3);
      yield s.narrate('The engine coughs to life, the propellers bite, and the Flyer strains against its restraining wire.', { dur: 4.2 });
      s.stamp('10:35 a.m.');
      s.sfx('whoosh');
      s.cam.follow(k.cam, { offset: [42, 5, 2], lookOffset: [0, 4, 10], smooth: 2.2 });
      s.walkTo(k.wilbur, [-18.5, 40], { gait: 'run', speed: 7 });
      const fl = fly(s, k, { roll: 33, dist: 105, dur: 12, alt: 5.2, waves: 2.2, wobble: 0.34 });
      yield 4.4;
      s.sfx('click');
      s.emote(k.wit[0], 'surprised', { dur: 3 });
      s.emote(k.wit[4], 'excited', { dur: 3 });
      s.emote(k.wit[1], 'surprised', { dur: 3 });
      yield s.narrate('Moments later it lifts off the rail and into the air, bobbing up and down in the gusty wind.', { dur: 4 });
      yield fl;
      engineOff(k);
      sandPuff(s, f.position.x, f.position.z - 2, 34);
      s.sfx('thud');
      s.stamp('Flight 1 · 12 s · 120 ft');
      unboard(s, k, -1.4, f.position.z + 4.5);
      s.cut([34, 5, f.position.z + 22], [0, 4, f.position.z], 40);
      s.emote(k.orville, 'joy', { dur: 6 });
      s.walkTo(k.wilbur, [-3, f.position.z + 3], { gait: 'run', speed: 8 });
      k.wit.forEach((a, i) => {
        s.pose(a, null);
        s.walkTo(a, [(i % 2 ? 6 : -6) + i, f.position.z - 6 - i * 2], { gait: 'run', speed: 8, face: 0 });
      });
      yield s.narrate('Twelve seconds. One hundred twenty feet. A flight shorter than the wingspan of a modern jumbo jet.', { dur: 5.6 });
      s.emote(k.wilbur, 'joy', { dur: 5 });
      k.wit.forEach((a, i) => s.emote(a, i % 2 ? 'happy' : 'excited', { dur: 4.6 }));
      s.sfx('cheer');
      s.jump(k.wit[4], 2, 0.7);
      yield s.quote('"...the first in the history of the world in which a machine carrying a man had raised itself by its own power into the air in full flight."', 'Orville Wright, describing the first flight', { dur: 8 });
    },
  });

  /* ---------- 5. Four flights, one gust, one telegram ---------- */
  SCENES.push({
    title: 'Four Flights and a Telegram', when: 'December 17, 1903 · until evening', where: 'Kill Devil Hills · Kitty Hawk',
    setup(s) {
      const k = (s.k = beach(s, { cloudSpeed: 9, dunes: { center: [0, 420], inner: 130, outer: 520, corridor: 90 } }));
      s.ambient('wind', 0.7);
      [[120, 105], [175, 152], [200, 174], [852, 742]].forEach((d, i) => {
        const st = P.stake(d[0] + ' ft', 5.5);
        st.position.set(i % 2 ? 14 : -14, 0, 35 + d[1]);
        st.rotation.y = i % 2 ? -Math.PI / 2 : Math.PI / 2;
        s.add(st);
      });
      k.wilbur = s.cast('wilbur', { pos: [-4, 0, 6], heading: 0 });
      k.orville = s.cast('orville', { pos: [4, 0, 8], heading: -70 });
      k.wit = ['daniels', 'etheridge', 'dough', 'brinkley', 'moore'].map((id, i) => s.cast(id, { pos: [-12 + i * 5, 0, 30 + (i % 2) * 6], heading: 20 }));
      s.cut([26, 9, 30], [0, 5, 6], 44);
    },
    run: function* (s) {
      const k = s.k, f = k.flyer;
      const launch = (who, other, dur, dist, alt, label, o) => {
        board(k, who);
        engineOn(s, k);
        s.walkTo(other, [other === k.wilbur ? -18.5 : 18.5, 40], { gait: 'run', speed: 7 });
        return fly(s, k, Object.assign({ roll: 33, dist: dist, dur: dur, alt: alt }, o));
      };
      const reset = () => {
        f.position.set(0, 1.3, 2); f.rotation.set(0, 0, 0);
        k.rail.userData.truck.position.z = 7;
      };
      yield s.narrate('The brothers take turns. Wilbur flies about 175 feet. Then Orville goes about 200. (Flights 2, 3 and 4 are shown sped up.)', { dur: 6.4 });
      // flight 2
      s.cam.follow(k.cam, { offset: [44, 6, 4], lookOffset: [0, 4, 10], smooth: 2.4 });
      s.pose(k.wilbur, null);
      s.walkTo(k.wilbur, [-1.5, 3]);
      yield 0.8;
      s.stamp('Flight 2 · Wilbur · about 175 ft');
      let fl = launch(k.wilbur, k.orville, 7, 152, 5.6, '', { waves: 2.5 });
      yield fl;
      engineOff(k); sandPuff(s, f.position.x, f.position.z - 2, 30);
      unboard(s, k, -1.4, f.position.z + 4.5);
      s.emote(k.wilbur, 'happy', { dur: 2.4 });
      // flight 3
      s.cut([34, 6, 36], [0, 4, 2], 40);
      reset();
      s.walkTo(k.orville, [-1.5, 3]);
      yield 1.2;
      s.cam.follow(k.cam, { offset: [44, 6, 4], lookOffset: [0, 4, 10], smooth: 2.4 });
      s.stamp('Flight 3 · Orville · about 200 ft');
      fl = launch(k.orville, k.wilbur, 7.5, 174, 6, '', { waves: 2.2 });
      yield fl;
      engineOff(k); sandPuff(s, f.position.x, f.position.z - 2, 30);
      unboard(s, k, 1.4, f.position.z + 4.5);
      s.emote(k.orville, 'happy', { dur: 2.4 });
      // flight 4
      s.cut([34, 6, 36], [0, 4, 2], 40);
      reset();
      s.walkTo(k.wilbur, [-1.5, 3]);
      yield 1.2;
      s.cam.follow(k.cam, { offset: [48, 8, 6], lookOffset: [0, 4, 12], smooth: 2 });
      s.stamp('Flight 4 · Wilbur · 852 ft in 59 s');
      s.narrate('Around noon Wilbur makes the longest flight of the day: 852 feet in 59 seconds, with the Flyer swooping up and down but staying in the air.', { dur: 7.6 });
      fl = launch(k.wilbur, k.orville, 24, 742, 7.2, '', { waves: 7, wobble: 0.45 });
      yield fl;
      engineOff(k); sandPuff(s, f.position.x, f.position.z - 2, 40);
      s.sfx('thud');
      unboard(s, k, -1.4, f.position.z + 4.5);
      s.emote(k.wilbur, 'joy', { dur: 4 });
      s.cut([36, 6, f.position.z + 24], [0, 4, f.position.z], 40);
      yield 1.6;
      // the gust
      k.wit.forEach((a, i) => s.walkTo(a, [4 + i * 2.2, f.position.z - 8 - i], { gait: 'run', speed: 7 }));
      const dn = k.wit[0];
      s.walkTo(k.orville, [-12, f.position.z - 4], { gait: 'run', speed: 8 });
      s.sfx('whoosh');
      s.narrate('While they talk, a strong gust catches the parked Flyer and flips it over and over. John Daniels, hanging on to it, is tumbled along with it and bruised.', { dur: 8 });
      s.cut([30, 8, f.position.z + 30], [2, 4, f.position.z], 44);
      const z1 = f.position.z, x1 = f.position.x;
      yield s.anim(3.2, (p) => {
        f.position.set(x1 + 12 * p, 1.5 + 6 * Math.sin(p * Math.PI * 3), z1 - 10 * p);
        f.rotation.set(0.5 * Math.sin(p * 9), 0, p * Math.PI * 3.4);
      });
      f.position.y = 4.5;
      f.rotation.set(0.1, 0, Math.PI * 3.4);
      s.shake(0.6, 0.6); s.sfx('thud');
      sandPuff(s, f.position.x, f.position.z, 40);
      s.emote(dn, 'worried', { dur: 4, react: false });
      s.pose(dn, 'lieBack');
      yield 2.4;
      s.pose(dn, null);
      k.wit.forEach((a) => s.emote(a, 'worried', { dur: 3.4 }));
      s.emote(k.wilbur, 'sad', { dur: 3.6 });
      yield s.narrate('The Flyer is badly damaged and will never fly again. But the brothers have made history.', { dur: 5.6 });
      // the telegram
      s.stage.look({ sky: ['#2b3d6b', '#ef9a62'], fog: ['#f3b182', 320, 1300], sun: { dir: [-0.8, 0.12, 0.3], color: '#ff9a55', i: 0.55 }, hemi: { sky: '#8aa0d8', ground: '#8a6a48', i: 0.5 }, shadow: 60 });
      const hut = P.hut('KITTY HAWK WEATHER STATION');
      hut.position.set(60, 0, f.position.z + 20);
      hut.rotation.y = -0.6;
      s.add(hut);
      s.pose(k.orville, 'think');
      s.walkTo(k.orville, [48, f.position.z + 15], { face: 90 });
      s.cut([34, 7, f.position.z + 36], [56, 5, f.position.z + 22], 40);
      yield s.narrate('That evening Orville telegraphs their father in Dayton from the nearby weather station.', { dur: 4.6 });
      const tg = P.telegram();
      tg.position.set(58, 14, f.position.z + 29);
      tg.rotation.y = -0.7;
      tg.scale.setScalar(0.01);
      s.add(tg);
      s.sfx('beep2');
      s.anim(0.6, (p) => tg.scale.setScalar(0.01 + 1.3 * p), 'out');
      s.camTo([46, 14, f.position.z + 40], [58, 14, f.position.z + 29], 5, { ease: 'sine' });
      yield s.narrate('In his hurry he writes that the longest flight lasted 57 seconds (it was 59), and the message spells his name "Orevelle."', { dur: 7.8 });
      // epilogue
      s.stage.look({ sky: ['#0b1230', '#2c3f78'], stars: true, fog: ['#27386a', 500, 2200], sun: { dir: [-0.5, 0.5, -0.6], color: '#b9c8ff', i: 0.5 }, hemi: { sky: '#8aa0e0', ground: '#6a6a80', i: 0.7 }, shadow: 60 });
      s.cut([44, 4, f.position.z + 20], [52, 30, f.position.z - 80], 54);
      const moon = s.stage.planet({ kind: 'moon', r: 90, pos: [120, 260, f.position.z - 700], spin: 0.03 });
      s.camTo([44, 6, f.position.z + 20], [110, 210, f.position.z - 640], 9, { ease: 'sine' });
      yield s.narrate('Sixty-six years later, on July 20, 1969, a small piece of the Flyer\'s wing fabric and a bit of its propeller wood were carried to the Moon aboard Apollo 11.', { dur: 9 });
      yield 1.2;
    },
  });

  B.registerStory({
    id: 'wright', title: 'The Flight at Kitty Hawk', subtitle: 'The Wright brothers, December 17, 1903', year: 1903, place: 'Kitty Hawk, North Carolina',
    tagline: 'Two bicycle makers, one cold windy morning, and twelve seconds that changed the world.', accent: '#ffb347', minutes: 5,
    summary: 'Follow Wilbur and Orville Wright from their Dayton bicycle shop and homemade wind tunnel to the sand dunes of Kitty Hawk, the coin toss, the first failed attempt, and the four flights of December 17, 1903.',
    thumb: { scene: 3, at: 6.5 },
    cast: CAST, scenes: SCENES,
    facts: [
      { when: '1890s', text: 'Wilbur and Orville Wright run a bicycle repair and sales business in Dayton, Ohio.' },
      { when: '1899–1900', text: 'They test a kite and then a glider that steer by twisting ("warping") the wings; they choose Kitty Hawk, North Carolina, for its steady winds and soft sand.' },
      { when: 'Fall 1901', text: 'After disappointing glider tests, they build a wind tunnel in Dayton and test the lift of roughly 200 wing shapes.' },
      { when: '1902', text: 'Their third glider, with a movable rudder, makes many controlled glides at Kill Devil Hills.' },
      { when: '1903', text: 'With mechanic Charlie Taylor they build a light engine of about 12 horsepower, and they carve their own propellers.' },
      { when: 'September–November 1903', text: 'They camp at Kill Devil Hills. Cracked propeller shafts send Orville back to Dayton for replacements.' },
      { when: 'December 14, 1903', text: 'A coin toss decides who flies first; Wilbur wins. His attempt stalls after a few seconds and the Flyer is slightly damaged.' },
      { when: 'December 17, 1903, 10:35 a.m.', text: 'Orville makes the first flight: about 12 seconds and 120 feet, into a strong head wind. John T. Daniels squeezes the bulb of the camera and takes the famous photograph.' },
      { when: 'December 17, 1903', text: 'Three more flights follow that morning. The fourth, by Wilbur, covers 852 feet in 59 seconds. Afterward a gust flips the parked Flyer and damages it badly.' },
      { when: 'December 17, 1903, evening', text: 'Orville telegraphs their father. The telegram gives the longest flight as 57 seconds and spells his name "Orevelle."' },
      { when: 'July 20, 1969', text: 'A piece of the Flyer\'s wing fabric and a piece of its propeller wood are carried to the Moon on Apollo 11.' },
    ],
    imagined: [
      'All dialogue is left out of speech bubbles: the only words shown are quotations from the brothers\' own writing.',
      'Who stands where, how people walk and gesture, and their faces and clothes are illustrated, not documented.',
      'Distances, the dunes, camp layout and the time of day are simplified; the Flyer is built at a Roblox-style scale.',
      'Flights 2, 3 and 4 are sped up. Wind speeds were reported as roughly 20 to 27 mph; the story simply says "around 20 mph or more".',
      'Several things are shown for storytelling, such as the signal flag being hoisted and the brothers shaking hands. Accounts mention both, but the exact moments are not recorded.',
    ],
    sources: [
      'Library of Congress, "Wilbur and Orville Wright Papers"',
      'Smithsonian National Air and Space Museum, 1903 Wright Flyer',
      'U.S. National Park Service, Wright Brothers National Memorial',
      'Orville Wright, "How We Invented the Airplane"',
      'Wilbur Wright, later statements and letters',
    ],
    epilogue: 'A piece of the 1903 Flyer went to the Moon in 1969. Continue the journey with Apollo 11.',
  });
})();
