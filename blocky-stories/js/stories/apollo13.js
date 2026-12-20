/* Apollo 13: the mission that went wrong, April 1970.
 * Facts follow NASA's Apollo 13 Mission Report, the Report of the Apollo 13 Review Board (the "Cortright report"),
 * the Apollo Flight Journal and the Smithsonian National Air and Space Museum.
 * Speech bubbles are used ONLY for words that appear in the air-to-ground transcript. Everything else is a narrator caption. */
(function () {
  'use strict';
  const B = window.Blocky, P = B.props, T = THREE, R = B.RAD;
  const K = B.spaceKit;
  const regions = K.regions, ENV_ORBIT = K.ENV_ORBIT, ENV_INSIDE = K.ENV_INSIDE, cabinLights = K.cabinLights, flameCone = K.flameCone, palm = K.palm, scrub = K.scrub;

  /* ---------- cast ---------- */
  const SUIT = '#86aedc';
  const CAST = {
    lovell: { name: 'Jim Lovell', role: 'Commander, age 42', look: { outfit: 'flightsuit', shirt: SUIT, hair: 'short', hairColor: '#7a5a38', skin: '#f0c49a' } },
    swigert: { name: 'Jack Swigert', role: 'Command Module Pilot, age 38', look: { outfit: 'flightsuit', shirt: SUIT, hair: 'crew', hairColor: '#2b1d12', skin: '#e8b88c' } },
    haise: { name: 'Fred Haise', role: 'Lunar Module Pilot, age 36', look: { outfit: 'flightsuit', shirt: SUIT, hair: 'sides', hairColor: '#4a3828', skin: '#f3cfa8' } },
    lousma: { name: 'Jack Lousma', role: 'CAPCOM, the voice from Houston', look: { outfit: 'shirttie', shirt: '#ecebe4', pants: '#3d4147', tie: '#3a2f45', hair: 'crew', hairColor: '#8a6a3c', skin: '#f0c49a' } },
    kerwin: { name: 'Joe Kerwin', role: 'CAPCOM during re-entry', look: { outfit: 'shirttie', shirt: '#dfe6ee', pants: '#34383f', tie: '#2a3f5a', hair: 'short', hairColor: '#4a3020', skin: '#f0c49a' } },
    liebergot: { name: 'Sy Liebergot', role: 'EECOM, the electrical and life-support engineer', look: { outfit: 'shirttie', shirt: '#d9e3ee', pants: '#3a3a40', tie: '#5a3a3a', hair: 'short', hairColor: '#2b1d12', glasses: 'round', skin: '#f3cfa8' } },
    lunney: { name: 'Glynn Lunney', role: 'Flight Director', look: { outfit: 'vest', shirt: '#e8e2d0', shirtPattern: 'solid', pants: '#2f3238', hair: 'sides', hairColor: '#4a3828', skin: '#e8b88c' } },
    eng1: { name: 'Ground engineer', role: 'Houston', look: { outfit: 'shirttie', shirt: '#e6e2d6', pants: '#3a4048', tie: '#2f4a6a', hair: 'crew', hairColor: '#5a3b24', glasses: 'square', skin: '#f0c49a' } },
    eng2: { name: 'Ground engineer', role: 'Houston', look: { outfit: 'casual', shirt: '#cfd8c6', shirtPattern: 'stripes', pants: '#3b3f47', hair: 'sides', hairColor: '#7a7a7a', mustache: true, skin: '#e3b184' } },
    eng3: { name: 'Ground engineer', role: 'Houston', look: { outfit: 'shirttie', shirt: '#d8dde8', shirtPattern: 'check', pants: '#2f343c', tie: '#6a3a3a', hair: 'afro', hairColor: '#1f1a16', skin: '#8d5a36' } },
    sailor1: { name: 'Navy sailor', role: 'USS Iwo Jima', look: { outfit: 'tee', shirt: '#f4f1e8', pants: '#f4f1e8', hat: 'cap', hatColor: '#f4f1e8', hair: 'short', hairColor: '#4a3828', skin: '#e8b88c' } },
    sailor2: { name: 'Navy sailor', role: 'USS Iwo Jima', look: { outfit: 'tee', shirt: '#f4f1e8', pants: '#f4f1e8', hat: 'cap', hatColor: '#f4f1e8', hair: 'short', hairColor: '#2b1d12', skin: '#b9814f' } },
  };

  /* ---------- helpers ---------- */
  /* The two flight-director screens and rows of consoles in Houston. Returns the actors keyed by their console. */
  function houston(s, k, ox, cap) {
    k.mc = P.missionControl({ rows: [['FIDO', 'EECOM', 'FLIGHT', 'SURGEON', 'CAPCOM'], ['GUIDO', 'GNC', 'TELMU', 'CONTROL', 'INCO'], ['RETRO', 'PROCEDURES', 'NETWORK', 'AFD', 'PAO'], ['', '', '', '', '']] });
    k.mc.position.set(ox, 0, 0);
    [[-30, 14, -20], [30, 14, -20], [0, 14, 10], [-30, 14, 20], [30, 14, 20]].forEach((p) => {
      const l = new T.PointLight(0xfff1dc, 1.0, 90, 1);
      l.position.set(p[0], p[1], p[2]);
      k.mc.add(l);
    });
    s.add(k.mc);
    const seat = (n) => { const q = k.mc.userData.seats[n]; return [q.pos[0] + ox, q.pos[1], q.pos[2]]; };
    k.seat = seat;
    k.lousma = k.capcom = s.cast(cap || 'lousma', { pos: seat('CAPCOM'), heading: 180, pose: 'sitLean' });
    k.liebergot = s.cast('liebergot', { pos: seat('EECOM'), heading: 180, pose: 'sitLean' });
    k.lunney = s.cast('lunney', { pos: seat('FLIGHT'), heading: 180, pose: 'sit' });
    const ex = ['FIDO', 'SURGEON', 'GUIDO', 'GNC', 'TELMU', 'CONTROL', 'INCO', 'RETRO'];
    ex.forEach((n, i) => {
      const a = s.cast(['eng1', 'eng2', 'eng3'][i % 3], { as: 'ctrl' + i, pos: seat(n), heading: 180, pose: 'sitLean', look: { hair: ['sides', 'crew', 'short', 'bun', 'afro', 'short', 'crew', 'sides'][i], shirt: ['#d9e3ee', '#e8e2d0', '#cfd8c6', '#e6d9d9', '#d8dde8', '#e4dcc8', '#d3dde0', '#e2e6ee'][i] } });
      a.name = 'Flight controller';
      (k.ctrls = k.ctrls || []).push(a);
    });
    return k;
  }
  const flash = (s, pos, n) => s.emit({ pos: pos, n: n || 40, vel: [0, 0, 0], spread: [9, 9, 9], life: [0.15, 0.5], size: [9, 2], color: ['#fff6d6', '#ffcf6a'], glow: true, drag: 1.5 });
  const CAM = {
    capcom: [[-757, 6.0, -23.5], [-764, 4.8, -16.6]],
    eecom: [[-811, 6.0, -23.5], [-818, 4.8, -16.6]],
    flight: [[-793, 6.0, -23.5], [-800, 4.8, -16.6]],
    wide: [[-800, 13, -40], [-800, 3.5, -8]],
  };

  /* ======================= scenes ======================= */
  const SCENES = [];

  /* ---------- 1. Launch ---------- */
  SCENES.push({
    title: 'Third Time to the Moon', when: 'April 11, 1970 · 2:13 p.m. EST', where: 'Launch Complex 39A · Kennedy Space Center, Florida',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env({ sky: ['#4a86d4', '#cfe3ee'], fog: ['#d5e6ec', 900, 3400], sun: { dir: [-0.5, 0.6, 0.6], color: '#fff0d2', i: 0.68 }, hemi: { sky: '#e1efff', ground: '#9a9a6a', i: 0.55 }, shadow: 120 });
      st.ground({ kind: 'grass', size: 2000, tile: 24 });
      st.ocean({ size: 3600, y: -0.6, amp: 0.5, offset: [0, -2500] });
      st.clouds({ count: 10, y: 280, spread: 1100, speed: 3, seed: 13 });
      k.pad = P.launchPad();
      s.add(k.pad);
      k.sat = P.saturn();
      k.sat.position.set(0, 22, 0);
      s.add(k.sat);
      k.vab = P.vab();
      k.vab.position.set(980, 0, -520);
      k.vab.rotation.y = -0.55;
      s.add(k.vab);
      s.add(B.tbox(34, 0.3, 560, 'concrete', '#55555a', { y: 0.15, z: 340 }));
      s.add(B.tbox(34, 0.32, 3, 'concrete', '#e8e3c8', { y: 0.17, z: 340 }));
      s.add(scrub(17, 60, 1200, 0, 380, (x, z) => Math.abs(x) < 40 && z > -80));
      const r = B.rng(31);
      for (let i = 0; i < 16; i++) {
        const p = palm(14 + r() * 9);
        p.position.set((i % 2 ? 1 : -1) * (70 + r() * 300), 0, 420 + r() * 330);
        p.rotation.y = r() * 6;
        s.add(p);
      }
      const walk = { helmet: false, outfit: 'spacesuit' };
      k.a = s.cast('lovell', { pos: [0, 0, 405], heading: 0, look: walk });
      k.b = s.cast('swigert', { pos: [-5, 0, 410], heading: 0, look: walk });
      k.c = s.cast('haise', { pos: [5, 0, 410], heading: 0, look: walk });
      s.cut([-300, 26, 690], [10, 120, 0], 40);
    },
    run: function* (s) {
      const k = s.k, sat = k.sat;
      s.ambient('wind', 0.3);
      s.camTo([-210, 20, 590], [10, 150, 0], 8, { ease: 'sine' });
      yield s.narrate('April 11, 1970. Apollo 13 is meant to be NASA\'s third trip to land on the Moon. After two successful landings, some people have started to think of Moon flights as routine.', { dur: 9.4 });
      s.stamp('Launch day');
      s.cut([7, 4, 476], [0, 7, 400], 36);
      [k.a, k.b, k.c].forEach((a, i) => s.walkTo(a, [[0, 454], [-5, 458], [5, 458]][i], { speed: 5.6 }));
      s.emote(k.a, 'smile', { dur: 7, react: false });
      s.emote(k.b, 'determined', { dur: 7, react: false });
      s.emote(k.c, 'grin', { dur: 7, react: false });
      yield s.narrate('Commander Jim Lovell, command module pilot Jack Swigert and lunar module pilot Fred Haise. For Lovell, 42, it is a fourth trip into space.', { dur: 7.6 });
      s.cut([0, 6.2, 474], [0, 5.2, 454], 34);
      s.emote(k.b, 'happy', { dur: 6, react: false });
      yield s.narrate('Swigert is on the crew only because of a last-minute change. Days before launch, doctors feared that Ken Mattingly, the original pilot, would fall ill with German measles in flight, so the backup pilot took his seat.', { dur: 10 });
      // ignition
      s.cut([-300, 26, 690], [10, 130, 0], 40);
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
      s.onUpdate((dt, t) => flames.forEach((f, i) => f.scale.set(1, 0.85 + 0.3 * Math.sin(t * 40 + i * 2), 1)));
      s.emitter({ rate: 110, target: sat, offset: [0, -26, 0], vel: [0, -12, 0], spread: [6, 3, 6], life: [1.6, 3.6], size: [6, 22], color: ['#ffffff', '#b2ada2'], drag: 0.5, grav: 1.2 });
      s.emitter({ rate: 120, target: sat, offset: [0, -12, 0], vel: [0, -26, 0], spread: [5, 4, 5], life: [0.25, 0.7], size: [9, 1], color: ['#ffe9a0', '#ff6a1a'], glow: true, drag: 0.2 });
      s.shake(0.8, 4);
      yield 3;
      s.stamp('Liftoff · 2:13 p.m. EST');
      s.sfx('boom');
      s.shake(1.4, 8);
      k.pad.userData.arms.forEach((arm) => s.anim(2.2, (p) => (arm.rotation.y = -1.3 * p), 'inOut'));
      const y0 = sat.position.y;
      s.anim(30, (p) => { const t = p * 30; sat.position.y = y0 + 0.5 * 4.4 * t * t; });
      s.narrate('Five F-1 engines push the 363-foot rocket off the pad.', { dur: 5 });
      yield 4.4;
      s.cam.look.set(0, 160, 0);
      s.onUpdate(() => { if (!k.chase) s.cam.look.lerp(new T.Vector3(0, sat.position.y + 50, 0), 0.08); });
      yield 3;
      k.chase = true;
      s.cam.follow(sat, { offset: [-170, -90, 470], lookOffset: [0, 20, 0], smooth: 1.1, fov: 40 });
      s.sfx('whoosh');
      yield s.narrate('Near the top of the climb, the second stage\'s center engine shuts down about two minutes early. The other engines burn longer to make up the speed, and the crew still reaches orbit.', { dur: 9.6 });
      yield s.narrate('About two and a half hours later the third stage fires again and sends Apollo 13 toward the Moon.', { dur: 6 });
      yield 1.2;
    },
  });

  /* ---------- 2. The explosion ---------- */
  SCENES.push({
    title: '"We\'ve Had a Problem"', when: 'April 13, 1970 · about 56 hours into the flight', where: 'Apollo 13 · Mission Control, Houston',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env(ENV_ORBIT);
      st.planet({ kind: 'earth', r: 110, pos: [-1000, 420, -1700], spin: 0.5 });
      k.csm = P.csm({ lm: true });
      k.csmD = P.csm({ lm: true, damaged: true });
      k.csmD.visible = false;
      s.add(k.csm); s.add(k.csmD);
      // inside Odyssey
      k.cab = P.cabin({ w: 20, h: 11, d: 16, wall: '#8a909b' });
      k.cab.position.set(600, 0, 0);
      cabinLights(k.cab, 11, 0.75);
      s.add(k.cab);
      k.alarm = B.box(1.8, 1.0, 0.2, '#ff3b30', { x: 600, y: 3.5, z: -5.2, emissive: '#ff3b30', unlit: true, cast: false });
      k.alarm.visible = false;
      s.add(k.alarm);
      k.lov = s.cast('lovell', { pos: [595.4, 2.6, 2.6], heading: 180, pose: 'float' });
      k.swi = s.cast('swigert', { pos: [600, 2.6, 2.8], heading: 180, pose: 'float' });
      k.hai = s.cast('haise', { pos: [604.6, 2.6, 2.6], heading: 180, pose: 'float' });
      houston(s, k, -800);
      regions(s);
      s.cut([95, 20, 40], [0, 4, 24], 40);
    },
    run: function* (s) {
      const k = s.k;
      s.ambient('space', 0.35);
      s.stamp('April 13, 1970');
      s.camTo([66, 12, 12], [0, 2, 26], 9, { ease: 'sine' });
      yield s.narrate('Two days out, Apollo 13 is about 200,000 miles from Earth and coasting toward the Moon. The trip has gone smoothly. The crew has just finished a TV broadcast for people back home.', { dur: 9.6 });
      // Houston asks for a routine task
      s.env(ENV_INSIDE);
      s.sfx('radio');
      s.cut(CAM.capcom[0], CAM.capcom[1], 40);
      s.pose(k.lousma, 'radio');
      s.emote(k.lousma, 'smile', { dur: 5, react: false });
      yield s.narrate('In Houston, the capsule communicator, or CAPCOM, asks the crew to do a routine chore: stir the oxygen and hydrogen tanks so the gauges stay accurate.', { dur: 7.6 });
      s.pose(k.lousma, null);
      s.cut([600, 6.2, -7.2], [600, 5.0, 2.6], 48);
      s.emote(k.swi, 'smile', { dur: 4, react: false });
      s.pose(k.swi, 'work');
      s.emote(k.lov, 'smile', { dur: 3, react: false });
      yield 3.4;
      // the bang
      s.sfx('boom');
      s.shake(2.4, 6);
      k.alarm.visible = true;
      s.onUpdate(() => { if (k.alarmOn) k.alarm.visible = Math.floor(s.t * 3) % 2 === 0; });
      k.alarmOn = true;
      flash(s, [600, 5, 0], 50);
      [k.lov, k.swi, k.hai].forEach((a) => { s.pose(a, 'startle'); s.emote(a, 'shocked', { dur: 3.4, react: false }); });
      s.stamp('A loud bang · about 9:08 p.m. in Houston');
      yield 1.2;
      [k.lov, k.swi, k.hai].forEach((a) => s.pose(a, 'float'));
      yield 1.4;
      s.emote(k.swi, 'worried', { dur: 6, react: false });
      yield s.say(k.swi, 'Okay, Houston, we\'ve had a problem here.', { dur: 4.4, mood: 'worried' });
      // Houston answers
      s.sfx('radio');
      s.cut(CAM.capcom[0], CAM.capcom[1], 40);
      s.emote(k.lousma, 'surprised', { dur: 4, react: false });
      yield s.say(k.lousma, 'This is Houston. Say again, please.', { dur: 3.6, mood: 'surprised' });
      s.cut([600, 6.2, -7.2], [600, 5.0, 2.6], 48);
      s.sfx('radio');
      s.emote(k.lov, 'worried', { dur: 6, react: false });
      yield s.say(k.lov, 'Houston, we\'ve had a problem. We\'ve had a Main B Bus undervolt.', { dur: 6.2, mood: 'worried' });
      yield s.narrate('(In the 1995 movie the line became "Houston, we have a problem." This is what the air-to-ground tape really says.)', { dur: 6.4 });
      // Houston sees the numbers drop
      s.cut(CAM.eecom[0], CAM.eecom[1], 40);
      s.emote(k.liebergot, 'shocked', { dur: 6, react: false });
      s.pose(k.liebergot, 'facepalm');
      (k.ctrls || []).forEach((a) => s.emote(a, 'worried', { dur: 5, react: false }));
      yield s.narrate('Flight controllers see the oxygen and electrical readings fall. Within seconds, the spacecraft\'s power is draining.', { dur: 6.6 });
      s.pose(k.liebergot, null);
      // outside
      s.env(ENV_ORBIT);
      k.csm.visible = false;
      k.csmD.visible = true;
      k.alarmOn = false;
      s.cut([60, 7, 12], [0, 0, 14], 44);
      s.emitter({ rate: 60, target: k.csmD, offset: [6, 0, 11], vel: [9, 0, 0.5], spread: [2, 3, 3], life: [1.5, 4], size: [0.8, 3.4], color: ['#ffffff', '#cfe0ff'], drag: 0.2 });
      flash(s, [6, 0, 11], 30);
      s.stamp('Oxygen tank 2 has burst');
      s.camTo([40, 5, 22], [0, 0, 14], 8, { ease: 'sine' });
      yield s.narrate('A tank of liquid oxygen inside the service module has burst. The blast blows a panel off the side of the ship and ruptures the second oxygen tank, which also leaks.', { dur: 9 });
      s.env(ENV_INSIDE);
      k.lov.root.position.set(597.6, 2.6, -5);
      s.cut([603.5, 6.4, 1.6], [597.6, 5.2, -5.4], 50);
      s.emote(k.lov, 'worried', { dur: 6, react: false });
      yield s.quote('"...we are venting something out into the... into space."', 'Jim Lovell, looking out the window minutes later', { dur: 6.2 });
      s.env(ENV_ORBIT);
      s.cut([66, 8, 20], [0, 0, 16], 44);
      yield s.narrate('The command module runs on power made from that oxygen. With the oxygen gone, the fuel cells fail, and the Moon landing is cancelled. Now the only goal is to get home alive.', { dur: 9 });
      // Houston
      s.env(ENV_INSIDE);
      s.cut(CAM.flight[0], CAM.flight[1], 40);
      s.emote(k.lunney, 'determined', { dur: 8, react: false });
      yield s.narrate('Four teams of flight controllers work in shifts. Their plan: use the lunar module, Aquarius, as a lifeboat.', { dur: 7 });
    },
  });


  /* ---------- 3. The lifeboat ---------- */
  SCENES.push({
    title: 'Aquarius, the Lifeboat', when: 'April 14 – 15, 1970', where: 'Lunar module Aquarius · Houston',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env(ENV_ORBIT);
      st.planet({ kind: 'earth', r: 110, pos: [-1000, 420, -1700], spin: 0.5 });
      k.csm = P.csm({ lm: true, damaged: true });
      s.add(k.csm);
      k.cab = P.cabin({ wall: '#707682' });
      k.cab.position.set(800, 0, 0);
      cabinLights(k.cab, 12, 0.5);
      s.add(k.cab);
      k.co2 = 0.22;
      k.gauge = P.screen(6.4, 3.6, (c, w, h) => {
        c.fillStyle = '#0b1220'; c.fillRect(0, 0, w, h);
        c.fillStyle = '#9fd0ff'; c.font = '700 ' + Math.round(h * 0.17) + 'px Courier New, monospace'; c.textAlign = 'left';
        c.fillText('CO2 LEVEL', w * 0.07, h * 0.24);
        c.fillStyle = '#1c2a46'; c.fillRect(w * 0.07, h * 0.4, w * 0.86, h * 0.26);
        const v = Math.min(1, k.co2), col = v > 0.7 ? '#ff4a3a' : v > 0.45 ? '#ffc23a' : '#58d07a';
        c.fillStyle = col; c.fillRect(w * 0.07, h * 0.4, w * 0.86 * v, h * 0.26);
        c.fillStyle = '#f4f1e8'; c.fillRect(w * 0.07 + w * 0.86 * 0.7 - 2, h * 0.34, 4, h * 0.38);
        if (v > 0.7 && Math.floor(k.tt * 3) % 2 === 0) { c.fillStyle = '#ff4a3a'; c.font = '700 ' + Math.round(h * 0.16) + 'px Courier New, monospace'; c.fillText('WARNING', w * 0.07, h * 0.9); }
      }, 20);
      k.tt = 0;
      k.gauge.position.set(793.4, 6.8, -8.35);
      s.add(k.gauge);
      s.onUpdate((dt) => { k.tt += dt; k.gauge.userData.refresh(k.tt); });
      k.box = P.mailbox();
      k.box.position.set(800, 3.0, -0.6);
      k.box.scale.setScalar(0.6);
      s.add(k.box);
      k.box.userData.parts && Object.keys(k.box.userData.parts).forEach((n) => (k.box.userData.parts[n].visible = false));
      k.lov = s.cast('lovell', { pos: [797.2, 0, 2.8], heading: 180, pose: 'shiver' });
      k.swi = s.cast('swigert', { pos: [800, 0, 3.4], heading: 180, pose: 'shiver' });
      k.hai = s.cast('haise', { pos: [802.8, 0, 2.8], heading: 180, pose: 'shiver' });
      // Houston, with a workbench in front of the consoles
      houston(s, k, -800);
      k.bench = P.workbench(16, 6);
      k.bench.position.set(-800, 0, -32);
      s.add(k.bench);
      k.mb2 = P.mailbox();
      k.mb2.position.set(-800, 3.85, -32);
      k.mb2.scale.setScalar(0.5);
      s.add(k.mb2);
      const parts2 = k.mb2.userData.parts;
      Object.keys(parts2).forEach((n) => (parts2[n].visible = false));
      k.e1 = s.cast('eng1', { as: 'e1', pos: [-806, 0, -27], heading: 180, pose: 'work' });
      k.e2 = s.cast('eng2', { as: 'e2', pos: [-800, 0, -27], heading: 180, pose: 'think' });
      k.e3 = s.cast('eng3', { as: 'e3', pos: [-794, 0, -27], heading: 180, pose: 'work' });
      regions(s);
      s.cut([70, 10, 40], [0, 0, 28], 44);
    },
    run: function* (s) {
      const k = s.k;
      s.ambient('space', 0.3);
      s.stamp('April 14, 1970');
      s.camTo([54, 8, 34], [0, 0, 30], 9, { ease: 'sine' });
      yield s.narrate('Aquarius was built to land two men on the Moon and keep them alive for about two days. Now it has to carry three men for roughly four. To save power and water, the crew switches off nearly everything.', { dur: 10.4 });
      // cold cabin
      s.env(ENV_INSIDE);
      s.cut([800, 6.4, -8.2], [800, 5.5, 2.8], 48);
      s.emote(k.lov, 'worried', { dur: 8, react: false });
      s.emote(k.swi, 'tired', { dur: 8, react: false });
      s.emote(k.hai, 'sad', { dur: 8, react: false });
      s.stamp('Cold, thirsty and tired');
      yield s.narrate('Without heaters, the cabin falls to about 38 °F (3 °C). Drinking water is rationed to a few ounces a day. Haise runs a fever, and Lovell loses about 14 pounds before the trip is over.', { dur: 10 });
      // the carbon dioxide problem
      s.cut([800, 6.4, 7.6], [795, 6.6, -8.3], 50);
      s.sfx('beep2');
      s.anim(8, (p) => (k.co2 = 0.22 + 0.7 * p), 'sine');
      s.stamp('Carbon dioxide is rising');
      yield s.narrate('A bigger danger is the air. Their breathing is filling Aquarius with carbon dioxide, and its round filter canisters are almost full. The spare canisters from the command module are square, and do not fit.', { dur: 10.4 });
      // Houston
      s.cut([-800, 8.2, -39], [-800, 4.6, -29], 40);
      s.sfx('radio');
      s.emote(k.e1, 'think', { dur: 6 });
      s.emote(k.e2, 'determined', { dur: 6 });
      s.emote(k.e3, 'think', { dur: 6 });
      const parts2 = k.mb2.userData.parts;
      ['square', 'round'].forEach((n) => (parts2[n].visible = true));
      yield s.narrate('In Houston, engineers lay out only the things the crew has on board: plastic bags, a cardboard flight-plan cover, a suit hose and duct tape. Their job is to make a square filter fit a round hole.', { dur: 10 });
      ['cover', 'bag', 'hose', 'tape'].forEach((n) => (parts2[n].visible = true));
      s.sfx('click');
      s.emote(k.e1, 'joy', { dur: 4 });
      s.emote(k.e2, 'excited', { dur: 4 });
      s.emote(k.e3, 'happy', { dur: 4 });
      s.pose(k.e1, 'cheer', { dur: 2 });
      yield 3.4;
      // the crew builds it
      s.cut([800, 6.6, -8.2], [800, 4.8, 2], 48);
      k.box.userData.parts && ['square', 'round'].forEach((n) => (k.box.userData.parts[n].visible = true));
      s.pose(k.swi, 'work');
      s.pose(k.hai, 'work');
      s.pose(k.lov, 'radio');
      s.sfx('radio');
      s.stamp('Building the "mailbox"');
      yield s.narrate('Houston reads the steps over the radio, and the crew builds the same device in space.', { dur: 5.4 });
      ['cover', 'bag', 'hose', 'tape'].forEach((n) => (k.box.userData.parts[n].visible = true));
      s.sfx('click');
      yield 1.6;
      s.cut([800, 6.4, 7.6], [795, 6.6, -8.3], 50);
      s.anim(6, (p) => (k.co2 = 0.92 - 0.72 * p), 'sine');
      s.sfx('chime');
      yield s.narrate('The crew nicknames it "the mailbox". Within hours the carbon dioxide level falls back to a safe range.', { dur: 7 });
      s.cut([800, 6.4, -8.2], [800, 5.5, 2.8], 48);
      s.pose(k.swi, 'shiver'); s.pose(k.hai, 'shiver'); s.pose(k.lov, 'shiver');
      s.emote(k.lov, 'smile', { dur: 5 });
      s.emote(k.swi, 'happy', { dur: 5 });
      s.emote(k.hai, 'smile', { dur: 5 });
      yield s.narrate('A fix built from tape, a bag and a book cover keeps three people breathing.', { dur: 5.6 });
    },
  });

  /* ---------- 4. Around the far side ---------- */
  SCENES.push({
    title: 'Around the Far Side', when: 'April 14 – 15, 1970', where: 'Behind the Moon',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env(ENV_ORBIT);
      k.moon = st.planet({ kind: 'moon', r: 1500, pos: [0, -1580, 0], spin: 0.3, detail: 60 });
      k.moon.rotation.z = Math.PI / 2;
      st.planet({ kind: 'earth', r: 150, pos: [-1100, 420, -2300], spin: 0.6 });
      k.csm = P.csm({ lm: true, damaged: true });
      k.csm.position.set(-300, 0, 0);
      k.csm.rotation.y = Math.PI / 2;
      s.add(k.csm);
      k.lm = k.csm.userData.lm;
      k.flame = flameCone(16, 4.4);
      k.flame.position.set(0, 1.4, 0);
      k.flame.visible = false;
      k.lm.add(k.flame);
      k.cab = P.cabin({ wall: '#707682' });
      k.cab.position.set(800, 0, 0);
      cabinLights(k.cab, 12, 0.55);
      s.add(k.cab);
      k.win = st.planet({ kind: 'moon', r: 420, pos: [800, 5.5, -520], spin: 0.5, detail: 40 });
      k.win.visible = false;
      k.lov = s.cast('lovell', { pos: [797, 0, -4.6], heading: 180, pose: 'hold' });
      k.hai = s.cast('haise', { pos: [803, 0, -4.6], heading: 180, pose: 'hold' });
      regions(s);
      s.cut([-60, 18, 170], [-280, 2, 20], 42);
    },
    run: function* (s) {
      const k = s.k;
      s.ambient('space', 0.3);
      s.stamp('Free return');
      const fly = s.anim(34, (p) => { k.csm.position.x = -300 + 600 * p; k.csm.position.y = 4 * Math.sin(p * 3); }, 'sine');
      s.camTo([-40, 12, 140], [-100, 0, 18], 9, { ease: 'sine' });
      yield s.narrate('Without a working main engine, Apollo 13 cannot stop at the Moon. Instead it will loop around the far side and let the Moon\'s gravity swing it back toward Earth. This path is called a "free return."', { dur: 10.4 });
      // looking out
      k.win.visible = true;
      s.env(ENV_INSIDE);
      s.cut([800, 6.6, 3.4], [800, 5.4, -9], 52);
      s.emote(k.lov, 'surprised', { dur: 7, react: false });
      s.emote(k.hai, 'love', { dur: 7, react: false });
      s.sfx('beep');
      yield s.narrate('On April 14 the ship passes about 160 miles (250 km) above the far side of the Moon, out of radio contact with Earth. Lovell and Haise look out at craters few people have ever seen.', { dur: 10 });
      k.win.visible = false;
      // the record
      s.env(ENV_ORBIT);
      s.cam.follow(k.csm, { offset: [-30, 22, 130], lookOffset: [0, 0, 0], smooth: 2, fov: 42 });
      s.stamp('Farthest from Earth · about 248,655 miles');
      yield s.narrate('A little later, Apollo 13 is about 248,655 miles (400,171 km) from home, farther than any humans had ever traveled. That record stood for more than 50 years.', { dur: 9 });
      yield fly;
      // the burn
      k.csm.position.set(-60, 0, 0);
      s.cam.cut([-120, 10, 110], [-40, 0, 36], 44);
      k.flame.visible = true;
      s.onUpdate((dt, t) => k.flame.scale.set(1, 0.85 + 0.3 * Math.sin(t * 40), 1));
      s.sfx('rumble');
      s.stamp('Engine burn · about 4 minutes');
      s.anim(14, (p) => { k.csm.position.x = -60 - 70 * p * p; });
      yield s.narrate('About two hours later, Aquarius fires its descent engine for roughly four minutes. The burn speeds up the trip so the ship can reach Earth sooner.', { dur: 9.4 });
      k.flame.visible = false;
      s.cam.cut([-60, 6, 70], [-1100, 420, -2300], 34);
      yield s.narrate('Earth is still more than a day and a half away.', { dur: 4.6 });
    },
  });

  /* ---------- 5. Home ---------- */
  const ENV_DUSK = { sky: ['#0d1430', '#7a5a8a'], stars: true, fog: ['#6a5a86', 900, 4200], sun: { dir: [-0.5, 0.35, 0.4], color: '#ffc58a', i: 0.55 }, hemi: { sky: '#8a8ed8', ground: '#5a4a6a', i: 0.5 }, shadow: 0 };
  const ENV_DAY = { sky: ['#3f84d0', '#cfe6f3'], stars: false, space: false, fog: ['#d3e8f2', 900, 3800], sun: { dir: [0.4, 0.8, 0.3], color: '#fff4dc', i: 0.72 }, hemi: { sky: '#e1efff', ground: '#6a8aa8', i: 0.55 }, shadow: 90 };
  SCENES.push({
    title: 'Odyssey Comes Home', when: 'April 17, 1970', where: 'Space · Houston · the South Pacific',
    setup(s) {
      const st = s.stage, k = (s.k = {});
      s.env(ENV_ORBIT);
      // space set, high above the ocean
      k.sp = new T.Group();
      k.sp.position.set(0, 5000, 0);
      s.add(k.sp);
      st.planet({ kind: 'earth', r: 380, pos: [-1300, 5300, -2000], spin: 0.5 });
      k.csm = P.csm({ lm: true, damaged: true });
      k.csm.position.set(0, 5000, 0);
      s.add(k.csm);
      k.lm = k.csm.userData.lm;
      k.sm = k.csm.userData.sm;
      // the cabin
      k.cab = P.cabin({ w: 20, h: 11, d: 16, wall: '#8a909b' });
      k.cab.position.set(600, 0, 0);
      cabinLights(k.cab, 11, 0.75);
      s.add(k.cab);
      k.lov = s.cast('lovell', { pos: [596, 0, 2.6], heading: 180, pose: 'sit' });
      k.swi = s.cast('swigert', { pos: [600, 0, 2.6], heading: 180, pose: 'sit' });
      k.hai = s.cast('haise', { pos: [604, 0, 2.6], heading: 180, pose: 'sit' });
      // Houston
      houston(s, k, -800, 'kerwin');
      // the ocean
      k.ocean = st.ocean({ size: 4400, y: -0.6, amp: 0.7, color: '#2a74b8' });
      k.cap = P.capsule();
      k.cap.position.set(0, 9000, 0);
      s.add(k.cap);
      k.chutes = P.parachutes(k.cap);
      k.chutes.visible = false;
      k.cap.add(k.chutes);
      k.plasma = new T.Group();
      const pl = flameCone(70, 11);
      pl.rotation.x = Math.PI;
      pl.position.y = 11;
      k.plasma.add(pl);
      k.plasma.add(B.sphere(7.2, '#ffb04a', { y: -1.6, scale: [1, 0.5, 1], unlit: true, opacity: 0.55, cast: false }));
      k.cap.add(k.plasma);
      k.plasma.visible = false;
      k.ship = P.ship({ number: '2', len: 420, w: 66 });
      k.ship.position.set(640, 0, -1000);
      k.ship.rotation.y = -0.6;
      s.add(k.ship);
      k.heli = P.helicopter();
      k.heli.position.set(-700, 90, 400);
      s.add(k.heli);
      // the carrier deck, off to the side
      k.deck = new T.Group();
      k.deck.position.set(0, 26, 2200);
      s.add(k.deck);
      k.deck.add(B.tbox(160, 3, 300, 'concrete', '#5a6067', { y: -1.5 }));
      k.deck.add(B.sign('2', 24, 20, { bg: '#5a6067', fg: '#f4f1e8', font: 'Lilita One, Arial Black, sans-serif', px: 18, x: -40, y: 0.1, z: 40, rx: -90 }));
      k.deck.add(B.tbox(40, 30, 70, 'metal', '#8a919a', { x: 66, y: 15, z: -10 }));
      k.deck.add(B.tbox(44, 4, 40, 'metal', '#6d747c', { x: 66, y: 31, z: -10 }));
      k.deck.add(B.sign('USS IWO JIMA', 30, 4, { bg: '#8a919a', fg: '#f4f1e8', px: 24, x: 45.6, y: 20, z: -10, ry: -90, font: 'Lilita One, Arial Black, sans-serif' }));
      for (let i = 0; i < 6; i++) k.deck.add(B.tbox(5, 4, 5, 'wood', '#9a7a4a', { x: 34 + (i % 3) * 6, y: 2, z: 30 + Math.floor(i / 3) * 6 }));
      const OUT = { outfit: 'flightsuit', shirt: SUIT, helmet: false };
      k.d1 = s.cast('lovell', { as: 'dl', pos: [-16, 26, 2208], heading: 90, look: OUT });
      k.d2 = s.cast('swigert', { as: 'ds', pos: [-20, 26, 2204], heading: 90, look: OUT });
      k.d3 = s.cast('haise', { as: 'dh', pos: [-20, 26, 2212], heading: 90, look: OUT });
      [k.d1, k.d2, k.d3].forEach((a) => (a.root.visible = false));
      k.s1 = s.cast('sailor1', { as: 's1', pos: [20, 26, 2204], heading: -90 });
      k.s2 = s.cast('sailor2', { as: 's2', pos: [20, 26, 2212], heading: -90 });
      k.s3 = s.cast('sailor1', { as: 's3', pos: [26, 26, 2208], heading: -90, look: { skin: '#d9a273', hair: 'crew' } });
      [k.s1, k.s2, k.s3].forEach((a) => (a.root.visible = false));
      regions(s);
      s.cut([66, 5010, 30], [0, 5000, 20], 44);
    },
    run: function* (s) {
      const k = s.k;
      s.ambient('space', 0.3);
      s.stamp('April 17, 1970');
      // power-up
      s.env(ENV_INSIDE);
      s.cut([600, 6.4, -7.2], [600, 4.6, 2.6], 48);
      [k.lov, k.swi, k.hai].forEach((a) => s.emote(a, 'determined', { dur: 8, react: false }));
      s.pose(k.swi, 'work');
      yield s.narrate('The command module, Odyssey, has been shut down and cold for days. Before landing, the crew must switch it back on with a new checklist that astronaut Ken Mattingly helped test in a simulator on the ground.', { dur: 10.4 });
      // service module separation
      s.env(ENV_ORBIT);
      s.cam.cut([40, 5006, 24], [0, 5000, 12], 46);
      s.stamp('Service module jettison');
      s.sfx('click');
      s.stage.world.attach(k.sm);
      s.anim(10, (p) => { k.sm.position.z = -7 * p - 22 * p * p; k.sm.rotation.z = 0.18 * p; });
      s.camTo([40, 5006, -18], [0, 5000, -12], 8, { ease: 'sine' });
      yield s.narrate('Hours before landing, the crew drops the service module. For the first time they can see the damage. Lovell reports that an entire panel on the side of the ship has been blown away.', { dur: 10 });
      // Aquarius goodbye
      s.cam.cut([46, 5010, 74], [0, 5000, 50], 44);
      s.stage.world.attach(k.lm);
      s.stamp('Goodbye, Aquarius');
      s.sfx('click');
      s.anim(10, (p) => { k.lm.position.z += 0.18 + p * 0.6; });
      yield s.quote('"She sure was a good ship."', 'Jim Lovell, on Aquarius', { dur: 4.2 });
      yield s.quote('"Farewell, Aquarius, and we thank you."', 'Jack Swigert', { dur: 4.6 });
      // reentry
      s.env(ENV_DUSK);
      k.plasma.visible = true;
      k.cap.rotation.set(0, 0, 0.9);
      s.cam.cut([64, 8990, 56], [-20, 9010, 0], 46);
      s.cam.follow(k.cap, { offset: [64, 8, 56], lookOffset: [0, 8, 0], smooth: 3, fov: 46 });
      s.sfx('rumble');
      s.shake(0.6, 8);
      s.onUpdate((dt, t) => { k.plasma.scale.set(1, 0.85 + 0.25 * Math.sin(t * 30), 1); });
      const fall = s.anim(12, (p) => { k.cap.position.set(-20 + 160 * p, 9000 - 340 * p, 0); });
      s.stamp('Re-entry · radio blackout');
      yield s.narrate('Odyssey hits the atmosphere at about 25,000 miles an hour. A glowing shell of hot gas blocks radio signals, and Mission Control can only wait.', { dur: 9 });
      yield fall;
      // Houston waits
      s.env(ENV_INSIDE);
      s.sfx('radio');
      s.cut(CAM.capcom[0], CAM.capcom[1], 40);
      s.emote(k.capcom, 'worried', { dur: 7, react: false });
      (k.ctrls || []).forEach((a) => s.emote(a, 'worried', { dur: 7, react: false }));
      yield s.narrate('The blackout is expected to last about three minutes. It runs on for about a minute and a half longer, while CAPCOM Joe Kerwin keeps calling the capsule.', { dur: 9 });
      // the answer
      s.cut([600, 6.4, -7.2], [600, 4.6, 2.6], 48);
      s.shake(0.5, 3);
      s.emote(k.swi, 'determined', { dur: 3, react: false });
      yield s.say(k.swi, 'Okay, Joe.', { dur: 2.6, mood: 'happy' });
      // chutes and splashdown
      s.env(ENV_DAY);
      k.plasma.visible = false;
      k.chutes.visible = true;
      k.cap.position.set(0, 520, 0);
      k.cap.rotation.set(0, 0, 0);
      s.cam.cut([90, 20, 190], [0, 330, 0], 48);
      s.cam.follow(k.cap, { offset: [96, -10, 190], lookOffset: [0, 52, 0], smooth: 1.4, fov: 50 });
      s.onUpdate((dt, t) => { k.cap.rotation.z = 0.07 * Math.sin(t * 0.9); k.cap.rotation.x = 0.05 * Math.sin(t * 0.7 + 1); });
      const down = s.anim(22, (p) => { k.cap.position.y = Math.max(0.4, 520 * Math.pow(1 - p, 1.5)); });
      s.sfx('whoosh');
      yield s.narrate('Three parachutes open, and Odyssey floats down toward the South Pacific.', { dur: 6 });
      yield s.narrate('Splashdown comes at about 12:07 p.m. in Houston (1:07 p.m. EST), only a few miles from the recovery ship USS Iwo Jima.', { dur: 7.4 });
      yield down;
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
      s.stamp('Splashdown');
      const hs = s.spin(k.heli.userData.rotor, 'y', 900);
      s.move(k.heli, { pos: [34, 40, 40] }, 6, 'out');
      yield 3.4;
      // Mission Control cheers
      s.env(ENV_INSIDE);
      s.cut(CAM.wide[0], CAM.wide[1], 50);
      s.sfx('cheer');
      [k.lunney, k.liebergot, k.capcom].concat(k.ctrls || []).forEach((a, i) => { s.emote(a, i % 2 ? 'joy' : 'excited', { dur: 9, react: false }); s.pose(a, 'cheer'); });
      yield s.narrate('In Houston, controllers who have been on the job for days cheer and hug. Their plan has worked.', { dur: 7 });
      s.cut(CAM.capcom[0], CAM.capcom[1], 40);
      // on deck
      s.env(ENV_DAY);
      hs.stop();
      s.cut([-22, 30.4, 2192], [-6, 28.4, 2207], 46);
      [k.d1, k.d2, k.d3].forEach((a) => (a.root.visible = true));
      [k.s1, k.s2, k.s3].forEach((a) => { a.root.visible = true; s.pose(a, 'cheer'); s.emote(a, 'excited', { dur: 9 }); });
      [k.d1, k.d2, k.d3].forEach((a, i) => s.walkTo(a, [-6 + i * 2.4, 2206 + i * 2.6], { speed: 3.2, face: 90 }));
      [k.d1, k.d2, k.d3].forEach((a) => s.emote(a, 'happy', { dur: 10, react: false }));
      s.stamp('USS Iwo Jima');
      s.sfx('cheer');
      yield s.narrate('Aboard the Iwo Jima, the crew is greeted by sailors. After nearly six days, all three astronauts are home. The mission lasted 5 days, 22 hours and 54 minutes.', { dur: 9.4 });
      yield s.narrate('Apollo 13 never reached the Moon. It is often called a "successful failure": a lunar landing that failed, and a rescue that worked.', { dur: 8.4 });
    },
  });

  B.registerStory({
    id: 'apollo13', title: 'Houston, We\'ve Had a Problem', subtitle: 'Apollo 13, April 1970', year: 1970, place: 'Florida · deep space · the Pacific',
    tagline: 'An explosion two days from the Moon, and the people who brought three astronauts home.', accent: '#ff8a4c', minutes: 6,
    summary: 'Ride along as an oxygen tank bursts on the way to the Moon, move into the lunar module lifeboat, watch engineers invent a filter from tape and a book cover, loop around the far side, and splash down safely.',
    thumb: { scene: 1, at: 22 },
    cast: CAST, scenes: SCENES,
    facts: [
      { when: 'April 11, 1970, 2:13 p.m. EST', text: 'Apollo 13 lifts off from Launch Complex 39A on a Saturn V. The crew: Jim Lovell (42), Jack Swigert (38) and Fred Haise (36). Swigert replaced Ken Mattingly about two days before launch after Mattingly was exposed to German measles. The second stage\'s center engine shuts down about two minutes early, and the other engines burn longer to compensate.' },
      { when: 'April 13, 1970, about 9:08 p.m. CST (about 56 hours into the flight)', text: 'A few minutes after Houston asks the crew to stir the cryogenic tanks, there is a loud bang. Swigert says, "Okay, Houston, we\'ve had a problem here." CAPCOM Jack Lousma answers, "This is Houston. Say again, please." Lovell repeats: "Houston, we\'ve had a problem. We\'ve had a Main B Bus undervolt."' },
      { when: 'The cause', text: 'The Apollo 13 Review Board found that damaged wire insulation inside oxygen tank 2 caught fire when the tank\'s fans were switched on. The tank burst, damaging the service module and tank 1. The fuel cells that made the command module\'s power and water lost their oxygen.' },
      { when: 'April 13 – 14', text: 'The crew powers down the command module Odyssey and moves into the lunar module Aquarius, which was designed to support two men for about two days. About five hours after the explosion, Aquarius\'s descent engine fires for roughly half a minute to put the ship back on a path that returns to Earth.' },
      { when: 'April 14', text: 'Apollo 13 swings around the far side of the Moon, about 158 miles (254 km) above the surface. At its farthest, the spacecraft is about 248,655 miles (400,171 km) from Earth: the greatest distance humans had ever been from home. About two hours after closest approach, a second descent-engine burn of roughly four minutes speeds the return.' },
      { when: 'April 15', text: 'Carbon dioxide in Aquarius climbs toward dangerous levels. Engineers in Houston design an adapter that lets square command-module filter canisters work in the lunar module\'s round system, using only items on board: plastic bags, cardboard, a suit hose and duct tape. The crew builds it by following instructions over the radio.' },
      { when: 'Days 4 – 5', text: 'The cabin cools to about 38 °F (3 °C). Water is rationed, Haise develops a fever, and Lovell loses about 14 pounds. The crew gets little sleep.' },
      { when: 'April 17, 1970', text: 'The crew jettisons the service module and sees that an entire panel is missing. They then jettison Aquarius and power up Odyssey using a checklist that Ken Mattingly helped test in a simulator on the ground.' },
      { when: 'April 17, 1970, about 12:07 p.m. CST', text: 'After a radio blackout longer than expected, Odyssey splashes down in the South Pacific about 4 miles (6 km) from USS Iwo Jima. The mission lasted 5 days, 22 hours and 54 minutes.' },
      { when: 'Afterward', text: 'NASA redesigns the oxygen tanks, removes their internal heater switches, and adds a third oxygen tank and an extra battery. Apollo 14 later flies to Fra Mauro, the site Apollo 13 never reached.' },
    ],
    imagined: [
      'Speech bubbles are used only for lines in the air-to-ground transcript (Swigert\'s "we\'ve had a problem here", Lousma\'s "Say again, please", Lovell\'s "Main B Bus undervolt" and Swigert\'s "Okay, Joe"). Quotation captions are shown for Lovell\'s remark about venting and for the farewells to Aquarius. Everything else is narration.',
      'The famous line "Houston, we have a problem" comes from the 1995 film Apollo 13. The real words are slightly different, and they are what you see here.',
      'Faces, gestures and body language are illustrated. The record shows what was said, not how anyone looked or felt, and the 3D cabins are roomier and simpler than the real spacecraft.',
      'The explosion is shown as a flash and a puff of gas. No one saw the tank burst. Lovell saw gas venting from a window, and the missing panel was seen only when the service module was dropped on April 17.',
      'The Houston control room is simplified, and the engineers and extra controllers at consoles are invented. Only Lousma, Liebergot, Lunney and Kerwin are real people shown at consoles, and where they sit is a guess. Several flight-director teams worked in shifts.',
      'The "mailbox" shown here is a simplified model. Distances, the sizes of the Moon and Earth, and the timing of burns are compressed for the screen.',
    ],
    sources: [
      'NASA, Apollo 13 Mission Report (MSC-02680)',
      'Report of the Apollo 13 Review Board ("Cortright report"), June 1970',
      'NASA, Apollo Flight Journal and air-to-ground transcripts, Apollo 13',
      'Smithsonian National Air and Space Museum, Apollo 13 collection',
      'Jim Lovell and Jeffrey Kluger, "Lost Moon" (1994)',
    ],
    epilogue: 'All three astronauts came home. Apollo 13 is often called a "successful failure".',
  });
})();
