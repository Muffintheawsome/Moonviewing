/* rig.js
 * The blocky character: expressive faces, outfits with fabric patterns, a 13-joint
 * skeleton, a pose library, procedural walk/run/moon-hop/float gaits, emotions and
 * the Actor class.
 *
 * Joint conventions (degrees, symmetric left/right):
 *   arms / legs : [elevation, plane, twist]
 *       elevation = angle away from hanging straight down
 *       plane     = 0 forward, 90 out to the side, 180 backward, -90 across the body
 *   elbows / knees / ankles : single flex angle (elbow & knee bend, ankle toes-up)
 *   waist / neck / root     : [pitch (+ forward), yaw (+ turn left), roll (+ lean right)]
 *   pos : [x, y, z] pelvis offset in studs (crouching, bobbing, lying down)
 */
(function () {
  'use strict';
  const B = window.Blocky, T = THREE, R = B.RAD;
  const shade = B.shade;

  /* ======================= looks ======================= */
  B.defaultLook = () => ({
    skin: '#f0c49a', hair: 'short', hairColor: '#4a3020',
    outfit: 'casual', shirt: '#3f6fb5', shirtPattern: 'solid', shirtAccent: '',
    pants: '#2e3445', pantsPattern: 'solid', pantsAccent: '', shoes: '#1d1f27',
    emblem: 'none', emblemColor: '#ffd23f', belt: true,
    tie: '', hat: 'none', hatColor: '#2b2b2b',
    glasses: 'none', mustache: false, beard: false, back: 'none', backColor: '#b23a48',
    helmet: null, scale: 1, expression: 'smile',
  });
  B.SKIN_TONES = ['#fbdcc0', '#f0c49a', '#d9a273', '#b9814f', '#8d5a36', '#5f3b24', '#f7d44a', '#9ad1ff', '#a6e08b'];
  B.HAIR_STYLES = ['short', 'crew', 'sides', 'long', 'bun', 'mohawk', 'afro', 'bald'];
  B.HATS = ['none', 'flatcap', 'bowler', 'cap', 'beanie', 'tophat', 'crown', 'headset', 'commcap'];
  B.OUTFITS = ['tee', 'casual', 'suit', 'vest', 'shirttie', 'overalls', 'flightsuit', 'spacesuit'];
  B.OUTFIT_LABELS = {
    tee: 'T-shirt', casual: 'Long sleeves', suit: 'Suit & tie', vest: 'Vest', shirttie: 'Shirt & tie',
    overalls: 'Overalls', flightsuit: 'Flight suit', spacesuit: 'Space suit',
  };
  // Pick a readable second colour for a pattern when the user has not chosen one.
  B.autoAccent = function (c) {
    const col = new T.Color(c), lum = 0.3 * col.r + 0.59 * col.g + 0.11 * col.b;
    return lum < 0.45 ? shade(c, 2.1) : shade(c, 0.55);
  };

  /* ======================= faces ======================= */
  // Each expression is built from eyes + brows + mouth (+ effects), so a face can
  // blink or talk without losing its mood.
  const FACES = {
    smile: { e: 'dot', b: 'none', m: 'smile' },
    grin: { e: 'dot', b: 'soft', m: 'grin' },
    joy: { e: 'happy', b: 'none', m: 'laugh', x: ['blush'] },
    laugh: { e: 'squint', b: 'none', m: 'laugh', x: ['tears'] },
    excited: { e: 'star', b: 'raised', m: 'laugh' },
    proud: { e: 'happy', b: 'none', m: 'smile', x: ['blush'] },
    love: { e: 'heart', b: 'none', m: 'smile', x: ['blush'] },
    wink: { e: 'wink', b: 'none', m: 'smirk' },
    neutral: { e: 'dot', b: 'flat', m: 'line' },
    think: { e: 'dot', b: 'one', m: 'side' },
    determined: { e: 'dot', b: 'determined', m: 'line' },
    surprised: { e: 'wide', b: 'raised', m: 'o' },
    shock: { e: 'tiny', b: 'raised', m: 'open' },
    worried: { e: 'dot', b: 'worried', m: 'wavy', x: ['sweat'] },
    scared: { e: 'wide', b: 'raised', m: 'scream', x: ['sweat'] },
    angry: { e: 'dot', b: 'angry', m: 'frown', x: ['vein'] },
    sad: { e: 'dot', b: 'worried', m: 'frown' },
    cry: { e: 'wet', b: 'worried', m: 'frownOpen', x: ['tears'] },
    tired: { e: 'half', b: 'flat', m: 'line' },
    talk: { e: 'dot', b: 'none', m: 'talk' },
  };
  B.EXPRESSIONS = Object.keys(FACES).filter((k) => k !== 'talk');
  const CLOSED_MOUTH = ['smile', 'grin', 'line', 'wavy', 'smirk', 'side', 'frown'];
  const faceCache = new Map();
  B.faceTexture = function (skin, expr, talk, blink) {
    const key = [skin, expr, talk ? 1 : 0, blink ? 1 : 0].join('|');
    let t = faceCache.get(key);
    if (!t) {
      t = B.canvasTex(256, 256, (ctx) => drawFace(ctx, skin, FACES[expr] || FACES.smile, !!talk, !!blink));
      t.userData.shared = true;
      faceCache.set(key, t);
    }
    return t;
  };

  function drawFace(ctx, skin, f, talk, blink) {
    const ink = '#211a18';
    ctx.fillStyle = skin;
    ctx.fillRect(0, 0, 256, 256);
    // faint skin grain so faces are not perfectly flat
    const rnd = B.rng(5);
    for (let i = 0; i < 260; i++) { ctx.fillStyle = rnd() > 0.5 ? 'rgba(0,0,0,0.035)' : 'rgba(255,255,255,0.05)'; ctx.fillRect(rnd() * 256, rnd() * 256, 3, 3); }
    ctx.fillStyle = ink; ctx.strokeStyle = ink; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    const EX = [88, 168], EY = 108;
    const blob = (x, y, rx, ry, col) => { ctx.fillStyle = col; ctx.beginPath(); ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2); ctx.fill(); };
    const eyeDot = (x, rx, ry, hl) => { blob(x, EY, rx, ry, ink); ctx.fillStyle = '#fff'; ctx.fillRect(x + 2, EY - ry * 0.55, hl || 6, hl || 6); };
    const arc = (x, y, r, a0, a1, w) => { ctx.lineWidth = w || 9; ctx.strokeStyle = ink; ctx.beginPath(); ctx.arc(x, y, r, a0, a1); ctx.stroke(); };
    const seg = (a, b, c, d, w) => { ctx.lineWidth = w || 8; ctx.strokeStyle = ink; ctx.beginPath(); ctx.moveTo(a, b); ctx.lineTo(c, d); ctx.stroke(); };
    const star = (x, y, ro, ri, col) => { ctx.fillStyle = col; ctx.beginPath(); for (let i = 0; i < 10; i++) { const r = i % 2 ? ri : ro, a = -Math.PI / 2 + (i * Math.PI) / 5; (i ? ctx.lineTo : ctx.moveTo).call(ctx, x + Math.cos(a) * r, y + Math.sin(a) * r); } ctx.closePath(); ctx.fill(); };
    const heart = (x, y, s, col) => { ctx.fillStyle = col; ctx.beginPath(); ctx.moveTo(x, y + s); ctx.bezierCurveTo(x - s * 1.6, y - s * 0.2, x - s * 0.8, y - s * 1.3, x, y - s * 0.4); ctx.bezierCurveTo(x + s * 0.8, y - s * 1.3, x + s * 1.6, y - s * 0.2, x, y + s); ctx.fill(); };

    // eyes
    const eyes = blink ? 'line' : f.e;
    EX.forEach((x, i) => {
      switch (eyes) {
        case 'dot': eyeDot(x, 11, 20); break;
        case 'wide': blob(x, EY, 16, 28, '#fff'); ctx.strokeStyle = ink; ctx.lineWidth = 4; ctx.beginPath(); ctx.ellipse(x, EY, 16, 28, 0, 0, 7); ctx.stroke(); blob(x, EY + 2, 8, 12, ink); break;
        case 'tiny': blob(x, EY, 5, 7, ink); break;
        case 'line': seg(x - 14, EY + 6, x + 14, EY + 6, 9); break;
        case 'happy': arc(x, EY + 12, 15, Math.PI * 1.08, Math.PI * 1.92); break;
        case 'squint': seg(i ? x + 14 : x - 14, EY - 12, i ? x - 12 : x + 12, EY + 4, 9); seg(i ? x + 14 : x - 14, EY + 20, i ? x - 12 : x + 12, EY + 4, 9); break;
        case 'half': eyeDot(x, 11, 20); ctx.fillStyle = skin; ctx.fillRect(x - 18, EY - 24, 36, 24); seg(x - 15, EY, x + 15, EY, 8); break;
        case 'wink': if (i === 0) eyeDot(x, 11, 20); else arc(x, EY + 12, 15, Math.PI * 1.08, Math.PI * 1.92); break;
        case 'wet': eyeDot(x, 13, 22, 10); ctx.fillStyle = 'rgba(120,190,255,0.8)'; ctx.fillRect(x - 12, EY + 16, 24, 5); break;
        case 'heart': heart(x, EY, 13, '#e8334f'); break;
        case 'star': star(x, EY, 20, 8, '#ffd23f'); ctx.strokeStyle = '#a87900'; ctx.lineWidth = 2; ctx.stroke(); break;
        default: eyeDot(x, 11, 20);
      }
    });
    // brows
    const by = EY - 40;
    switch (f.b) {
      case 'flat': seg(72, by, 104, by); seg(152, by, 184, by); break;
      case 'soft': seg(72, by + 2, 104, by - 4, 6); seg(152, by - 4, 184, by + 2, 6); break;
      case 'worried': seg(72, by + 9, 104, by - 8); seg(152, by - 8, 184, by + 9); break;
      case 'determined': seg(72, by - 6, 104, by + 9); seg(152, by + 9, 184, by - 6); break;
      case 'angry': seg(70, by - 10, 106, by + 12, 10); seg(150, by + 12, 186, by - 10, 10); break;
      case 'raised': seg(72, by - 13, 104, by - 13); seg(152, by - 13, 184, by - 13); break;
      case 'one': seg(72, by + 2, 104, by + 2); seg(152, by - 15, 184, by - 6); break;
      default: break;
    }
    // mouth
    let m = f.m;
    if (talk && CLOSED_MOUTH.indexOf(m) >= 0) m = 'talk';
    switch (m) {
      case 'smile': arc(128, 150, 46, Math.PI * 0.2, Math.PI * 0.8); break;
      case 'grin':
        ctx.fillStyle = ink; ctx.beginPath(); ctx.arc(128, 162, 42, 0, Math.PI); ctx.closePath(); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.fillRect(92, 162, 72, 11); break;
      case 'laugh':
        ctx.fillStyle = ink; ctx.beginPath(); ctx.arc(128, 160, 46, 0, Math.PI); ctx.closePath(); ctx.fill();
        blob(128, 198, 20, 10, '#c4564f'); ctx.fillStyle = '#fff'; ctx.fillRect(88, 160, 80, 9); break;
      case 'line': seg(104, 188, 152, 188, 10); break;
      case 'wavy': ctx.lineWidth = 8; ctx.strokeStyle = ink; ctx.beginPath(); ctx.moveTo(98, 192); ctx.quadraticCurveTo(113, 176, 128, 192); ctx.quadraticCurveTo(143, 208, 158, 192); ctx.stroke(); break;
      case 'scream': blob(128, 196, 24, 28, ink); blob(128, 210, 14, 9, '#c4564f'); ctx.fillStyle = '#fff'; ctx.fillRect(110, 170, 36, 8); break;
      case 'o': blob(128, 192, 15, 20, ink); break;
      case 'open': blob(128, 192, 20, 14, ink); break;
      case 'talk': blob(128, 188, 22, 17, ink); blob(128, 197, 13, 7, '#c4564f'); break;
      case 'frown': arc(128, 228, 42, Math.PI * 1.2, Math.PI * 1.8); break;
      case 'frownOpen': ctx.fillStyle = ink; ctx.beginPath(); ctx.arc(128, 214, 30, Math.PI, 0); ctx.closePath(); ctx.fill(); break;
      case 'smirk': ctx.lineWidth = 9; ctx.strokeStyle = ink; ctx.beginPath(); ctx.moveTo(98, 186); ctx.quadraticCurveTo(138, 202, 164, 168); ctx.stroke(); break;
      case 'side': seg(110, 190, 154, 182, 9); break;
      default: break;
    }
    // effects
    (f.x || []).forEach((x) => {
      if (x === 'blush') { ctx.fillStyle = 'rgba(255,100,110,0.38)'; ctx.beginPath(); ctx.arc(56, 152, 17, 0, 7); ctx.arc(200, 152, 17, 0, 7); ctx.fill(); }
      if (x === 'sweat') { ctx.fillStyle = '#7cc6ff'; ctx.beginPath(); ctx.moveTo(206, 44); ctx.quadraticCurveTo(226, 74, 206, 82); ctx.quadraticCurveTo(186, 74, 206, 44); ctx.fill(); }
      if (x === 'tears') { ctx.fillStyle = 'rgba(110,185,255,0.85)'; [[74, 132], [182, 132]].forEach((p) => { ctx.fillRect(p[0], p[1], 10, 34); ctx.fillRect(p[0] - 3, p[1] + 30, 16, 8); }); }
      if (x === 'vein') { ctx.strokeStyle = '#e03030'; ctx.lineWidth = 5; [[196, 40, 212, 52], [212, 40, 196, 52]].forEach((p) => { ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(p[2], p[3]); ctx.stroke(); }); }
    });
  }

  /* ======================= outfits ======================= */
  const plain = (c) => B.fabricMat('solid', c);

  // Each outfit returns the material of every body part plus decorations.
  function outfitSpec(L) {
    const accS = L.shirtAccent || B.autoAccent(L.shirt), accP = L.pantsAccent || B.autoAccent(L.pants);
    const shirtM = B.fabricMat(L.shirtPattern, L.shirt, accS);
    const pantsM = B.fabricMat(L.pantsPattern, L.pants, accP);
    const skinM = B.skinMat(L.skin);
    const s = {
      pelvis: pantsM, torso: shirtM, upperArm: shirtM, foreArm: shirtM, hand: skinM, thigh: pantsM, shin: pantsM, shoe: plain(L.shoes),
      fat: 1, tfat: 1, deco: [], back: [], cuff: shade(L.shirt, 0.72), belt: L.belt !== false, emblem: true, soleColor: '#ece8dd', torsoColor: L.shirt,
    };
    const front = (w, h, c, y, o) => B.box(w, h, (o && o.d) || 0.05, c, Object.assign({ y: y, z: 0.5 * s.tfat + 0.02, cast: false }, o));
    switch (L.outfit) {
      case 'tee': s.foreArm = skinM; s.cuff = null; break;
      case 'suit':
        s.belt = false; s.cuff = '#f4f1ea'; s.emblem = false;
        s.deco.push(front(0.55, 1.1, '#f4f1ea', 0.2));
        if (L.tie) s.deco.push(front(0.2, 0.95, L.tie, 0.15, { z: 0.53 }));
        s.deco.push(front(0.1, 0.5, shade(L.shirt, 0.65), 0.0, { x: -0.38, z: 0.53, rz: 12 }));
        s.deco.push(front(0.1, 0.5, shade(L.shirt, 0.65), 0.0, { x: 0.38, z: 0.53, rz: -12 }));
        [-0.12, -0.5].forEach((y) => s.deco.push(front(0.1, 0.1, '#222', y, { x: 0.15, z: 0.54, d: 0.04 })));
        break;
      case 'vest':
        s.upperArm = s.foreArm = plain('#f2efe6'); s.cuff = '#d9d4c3';
        s.deco.push(front(0.2, 1.1, '#ffffff', 0.25, { z: 0.52 }));
        if (L.tie) s.deco.push(front(0.18, 0.85, L.tie, 0.3, { z: 0.54 }));
        s.deco.push(front(0.1, 0.1, '#222', -0.1, { x: 0.3, z: 0.54, d: 0.04 }));
        break;
      case 'shirttie':
        s.torso = s.upperArm = plain('#f4f2ec'); s.foreArm = skinM; s.cuff = null; s.emblem = false;
        s.deco.push(front(0.2, 1.0, L.tie || '#1b1b1f', 0.25, { z: 0.54 }));
        s.deco.push(front(0.34, 0.32, '#e4e1d8', 0.5, { x: 0.55, z: 0.53 }));
        s.deco.push(front(0.05, 0.3, '#2b4fd0', 0.58, { x: 0.5, z: 0.57, d: 0.03 }));
        break;
      case 'overalls':
        s.cuff = null;
        s.deco.push(front(1.05, 0.95, L.pants, -0.3, { z: 0.53 }));
        s.deco.push(front(0.25, 0.7, L.pants, 0.5, { x: -0.38, z: 0.53 }));
        s.deco.push(front(0.25, 0.7, L.pants, 0.5, { x: 0.38, z: 0.53 }));
        s.deco.push(front(0.12, 0.12, '#e8c35a', 0.8, { x: -0.38, z: 0.57, d: 0.03 }));
        s.deco.push(front(0.12, 0.12, '#e8c35a', 0.8, { x: 0.38, z: 0.57, d: 0.03 }));
        s.deco.push(front(0.5, 0.35, shade(L.pants, 0.8), -0.1, { z: 0.57, d: 0.03 }));
        break;
      case 'flightsuit':
        s.pelvis = s.torso = s.upperArm = s.foreArm = s.thigh = s.shin = shirtM; s.belt = false;
        s.shoe = plain('#e8e4da'); s.cuff = '#e8e4da'; s.soleColor = '#6a5a48';
        s.deco.push(front(0.5, 0.3, '#f4f4f4', 0.55, { x: 0.45, z: 0.53 }));
        s.deco.push(front(0.5, 0.3, '#d23b3b', 0.2, { x: -0.45, z: 0.53 }));
        s.deco.push(front(0.55, 0.2, shade(L.shirt, 0.7), -0.3, { z: 0.53, d: 0.04 }));
        break;
      case 'spacesuit':
        s.fat = 1.22; s.tfat = 1.18; s.belt = false; s.emblem = false; s.cuff = '#9aa1ad'; s.soleColor = '#3d4046';
        s.pelvis = s.torso = s.upperArm = s.foreArm = s.thigh = s.shin = plain('#f3f3f1');
        s.hand = plain('#cfd2d8'); s.shoe = plain('#7d838c');
        s.deco.push(front(0.9, 0.7, '#8d95a3', 0.1, { z: 0.6 * s.tfat, d: 0.2 }));
        [-0.25, 0, 0.25].forEach((x) => s.deco.push(front(0.1, 0.1, ['#e24b4b', '#58c26b', '#f1c232'][Math.round(x * 4) + 1], 0.1, { x: x, z: 0.72 * s.tfat, d: 0.06 })));
        s.deco.push(front(0.24, 0.3, '#d23b3b', 0.5, { x: 0.62, z: 0.62 * s.tfat, d: 0.06 }));
        s.deco.push(front(0.24, 0.16, '#2b4fd0', 0.7, { x: -0.62, z: 0.62 * s.tfat, d: 0.06 }));
        s.deco.push(front(1.6, 0.12, '#9aa1ad', -0.55, { z: 0.6 * s.tfat, d: 0.1 }));
        s.back.push(B.tbox(1.55, 2.1, 0.95, 'hull', '#ececea', { y: 0.05, z: -1.07 }));
        s.back.push(B.box(1.1, 0.3, 0.3, '#9aa1ad', { y: -0.95, z: -1.5 }));
        s.back.push(B.box(0.18, 0.5, 0.18, '#9aa1ad', { y: 0.95, z: -1.6, x: 0.5 }));
        break;
      default: break; // casual (long sleeves)
    }
    return s;
  }

  /* ======================= avatar ======================= */
  function hairParts(L) {
    const mat = B.hairMat(L.hairColor), out = [];
    const top = (w, h, d, y, z, x) => {
      const m = new T.Mesh(B.boxGeo(w, h, d), mat);
      m.position.set(x || 0, y, z || 0);
      m.castShadow = true;
      out.push(m);
      return m;
    };
    switch (L.hair) {
      case 'short':
        top(1.4, 0.3, 1.4, 0.72); top(1.4, 0.95, 0.2, 0.15, -0.62);
        top(0.12, 0.5, 1.0, 0.35, 0, 0.66); top(0.12, 0.5, 1.0, 0.35, 0, -0.66); top(1.4, 0.16, 0.12, 0.62, 0.66);
        break;
      case 'crew': top(1.38, 0.24, 1.38, 0.7); top(1.38, 0.5, 0.15, 0.4, -0.62); break;
      case 'sides':
        top(1.36, 0.8, 0.18, 0.2, -0.62); top(0.12, 0.55, 1.0, 0.3, 0, 0.66); top(0.12, 0.55, 1.0, 0.3, 0, -0.66);
        break;
      case 'long':
        top(1.4, 0.3, 1.4, 0.72); top(1.42, 2.1, 0.25, -0.2, -0.63); top(0.2, 1.4, 1.0, 0.0, 0, 0.7); top(0.2, 1.4, 1.0, 0.0, 0, -0.7);
        break;
      case 'bun': top(1.4, 0.3, 1.4, 0.72); top(1.4, 0.95, 0.2, 0.15, -0.62); top(0.6, 0.6, 0.6, 1.1, -0.2); break;
      case 'mohawk': top(0.3, 0.7, 1.4, 0.95); top(0.3, 0.5, 0.2, 0.2, -0.62); break;
      case 'afro': top(1.95, 1.5, 1.55, 0.5, -0.38); break;
      default: break;
    }
    return out;
  }

  function hatParts(L) {
    const c = L.hatColor, mat = B.fabricMat('solid', c), out = [];
    const add = (w, h, d, col, y, z, x) => {
      const m = col === c ? new T.Mesh(B.boxGeo(w, h, d), mat) : B.box(w, h, d, col);
      m.position.set(x || 0, y, z || 0);
      m.castShadow = true;
      out.push(m);
      return m;
    };
    switch (L.hat) {
      case 'flatcap': add(1.46, 0.32, 1.5, c, 0.78, 0.02); add(1.2, 0.08, 0.5, shade(c, 0.8), 0.64, 0.88); add(1.2, 0.05, 1.3, shade(c, 1.25), 0.95, 0.0); break;
      case 'bowler': add(1.34, 0.6, 1.34, c, 0.9); add(1.9, 0.08, 1.9, c, 0.62); add(1.36, 0.14, 1.36, '#161616', 0.72); break;
      case 'cap': add(1.42, 0.42, 1.42, c, 0.8); add(1.2, 0.08, 0.7, shade(c, 0.8), 0.62, 0.98); add(0.2, 0.1, 0.2, shade(c, 1.4), 1.04); break;
      case 'beanie': add(1.46, 0.55, 1.46, c, 0.85); add(0.35, 0.3, 0.35, shade(c, 1.3), 1.25); add(1.5, 0.14, 1.5, shade(c, 0.75), 0.64); break;
      case 'tophat': add(1.9, 0.1, 1.9, c, 0.64); add(1.25, 1.2, 1.25, c, 1.25); add(1.27, 0.2, 1.27, '#b23a48', 0.8); break;
      case 'crown':
        add(1.5, 0.35, 1.5, '#f6c93a', 0.78);
        [-0.5, 0, 0.5].forEach((x) => add(0.3, 0.35, 0.3, '#f6c93a', 1.1, 0, x));
        add(0.2, 0.2, 0.06, '#e03b4a', 0.78, 0.77);
        break;
      case 'headset':
        add(1.5, 0.1, 0.16, '#222', 0.7); add(0.2, 0.55, 0.5, '#222', 0.05, 0, 0.74); add(0.2, 0.55, 0.5, '#222', 0.05, 0, -0.74);
        add(0.6, 0.05, 0.05, '#222', -0.25, 0.7, 0.5);
        break;
      case 'commcap':
        add(1.5, 0.75, 1.5, '#f2efe6', 0.55, 0.0); add(0.22, 0.6, 0.6, '#d9d4c3', 0.0, 0.0, 0.78); add(0.22, 0.6, 0.6, '#d9d4c3', 0.0, 0.0, -0.78);
        add(0.6, 0.05, 0.05, '#222', -0.28, 0.72, 0.5); add(1.52, 0.1, 1.52, '#6b4a2d', 0.2);
        break;
      default: break;
    }
    return out;
  }

  let emblemGeo = null;
  function buildAvatar(L) {
    const S = outfitSpec(L);
    const f = S.fat, tf = S.tfat;
    const P = B.tpart;
    const j = {};
    const root = new T.Group();
    const hips = (j.root = new T.Group());
    hips.position.y = 2.2;
    root.add(hips);
    hips.add(P(1.9 * tf, 0.62, 1.0 * tf, S.pelvis, { y: 0.14 }));
    if (S.belt) {
      hips.add(B.box(1.93 * tf, 0.17, 1.03 * tf, '#2a2118', { y: 0.37, cast: false }));
      hips.add(B.box(0.34, 0.2, 0.05, '#d8b04a', { y: 0.37, z: 0.52 * tf, cast: false, shiny: 80 }));
    }

    const waist = (j.waist = new T.Group());
    waist.position.y = 0.45;
    hips.add(waist);
    const torso = P(1.95 * tf, 1.58, 1.0 * tf, S.torso, { y: 0.79 });
    waist.add(torso);
    S.deco.forEach((d) => torso.add(d));
    S.back.forEach((d) => torso.add(d));
    if (L.emblem && L.emblem !== 'none' && S.emblem) {
      emblemGeo = emblemGeo || new T.PlaneGeometry(1, 1);
      emblemGeo.userData.shared = true;
      const em = new T.Mesh(emblemGeo, B.emblemMat(L.emblem, L.emblemColor));
      em.scale.setScalar(L.outfit === 'overalls' ? 0.6 : 0.95);
      em.position.set(0, L.outfit === 'overalls' ? 0.6 : 0.15, 0.5 * tf + 0.04);
      torso.add(em);
    }
    if (L.back === 'backpack') waist.add(B.tbox(1.4, 1.5, 0.6, 'fabric', L.backColor, { y: 0.8, z: -0.85 * tf }));
    if (L.back === 'cape') waist.add(B.box(1.9 * tf, 2.5, 0.12, L.backColor, { y: 0.4, z: -0.58 * tf }));

    // neck + head
    const neck = (j.neck = new T.Group());
    neck.position.y = 1.58;
    waist.add(neck);
    neck.add(B.box(0.55, 0.26, 0.55, L.skin, { y: 0.04 }));
    const head = new T.Group();
    head.position.y = 0.72;
    neck.add(head);
    const hm = B.skinMat(L.skin);
    const faceMat = new T.MeshLambertMaterial({ map: B.faceTexture(L.skin, L.expression || 'smile') });
    const hmesh = new T.Mesh(B.boxGeo(1.3, 1.3, 1.3), [hm, hm, hm, hm, faceMat, hm]);
    hmesh.castShadow = true;
    head.add(hmesh);
    // ears
    head.add(B.box(0.1, 0.34, 0.24, L.skin, { x: 0.69, y: -0.05, cast: false }));
    head.add(B.box(0.1, 0.34, 0.24, L.skin, { x: -0.69, y: -0.05, cast: false }));
    j.head = head;
    if (L.helmet) {
      // open-front shell with a translucent gold visor, so faces (and emotions) stay readable
      const shell = '#f6f6f4';
      head.add(B.tbox(1.95, 0.24, 1.95, 'hull', shell, { y: 0.9, z: -0.02 }));
      head.add(B.tbox(0.2, 1.7, 1.9, 'hull', shell, { x: 0.86, y: 0.08, z: -0.02 }));
      head.add(B.tbox(0.2, 1.7, 1.9, 'hull', shell, { x: -0.86, y: 0.08, z: -0.02 }));
      head.add(B.tbox(1.95, 1.7, 0.22, 'hull', shell, { y: 0.08, z: -0.84 }));
      head.add(B.tbox(1.95, 0.2, 0.26, 'hull', shell, { y: 0.78, z: 0.9 }));
      head.add(B.box(1.7, 1.0, 0.1, '#d8a838', { y: 0.12, z: 0.98, shiny: 120, opacity: 0.3, cast: false }));
      head.add(B.box(0.35, 0.25, 0.1, '#e8c35a', { y: 0.62, z: 1.02, shiny: 120 }));
      head.add(B.box(1.75, 0.22, 1.75, '#9aa1ad', { y: -0.85 }));
    } else {
      hairParts(L).forEach((m) => head.add(m));
      hatParts(L).forEach((m) => head.add(m));
      if (L.glasses && L.glasses !== 'none') {
        const dark = L.glasses === 'sun';
        const col = dark ? '#111' : '#2a2a2e';
        [-0.31, 0.31].forEach((x) => head.add(B.box(0.46, 0.34, 0.05, col, { x: x, y: 0.1, z: 0.67, opacity: dark ? 0.9 : 0.4, cast: false })));
        head.add(B.box(1.0, 0.06, 0.06, '#2a2a2e', { y: 0.2, z: 0.67, cast: false }));
        head.add(B.box(0.06, 0.06, 0.6, '#2a2a2e', { x: 0.66, y: 0.2, z: 0.4, cast: false }));
        head.add(B.box(0.06, 0.06, 0.6, '#2a2a2e', { x: -0.66, y: 0.2, z: 0.4, cast: false }));
      }
      const hairM = B.hairMat(L.hairColor);
      if (L.mustache) { const m = new T.Mesh(B.boxGeo(0.62, 0.11, 0.08), hairM); m.position.set(0, -0.18, 0.67); head.add(m); }
      if (L.beard) { const m = new T.Mesh(B.boxGeo(1.0, 0.42, 0.1), hairM); m.position.set(0, -0.5, 0.67); head.add(m); }
    }

    // arms
    [['l', 1], ['r', -1]].forEach(([n, side]) => {
      const sh = (j[n + 'Arm'] = new T.Group());
      sh.position.set(side * (0.975 * tf + 0.42 * f + 0.02), 1.38, 0);
      waist.add(sh);
      sh.add(P(0.85 * f, 1.2, 0.85 * f, S.upperArm, { y: -0.4 }));
      const el = (j[n + 'Elbow'] = new T.Group());
      el.position.y = -0.95;
      sh.add(el);
      el.add(P(0.8 * f, 0.72, 0.8 * f, S.foreArm, { y: -0.26 }));
      if (S.cuff) el.add(B.box(0.84 * f, 0.1, 0.84 * f, S.cuff, { y: -0.58, cast: false }));
      el.add(P(0.72 * f, 0.46, 0.72 * f, S.hand, { y: -0.83 }));
      const hand = (j[n + 'Hand'] = new T.Group());
      hand.position.y = -0.95;
      el.add(hand);
    });

    // legs
    [['l', 1], ['r', -1]].forEach(([n, side]) => {
      const hp = (j[n + 'Leg'] = new T.Group());
      hp.position.set(side * (0.47 * f + 0.02), 0, 0);
      hips.add(hp);
      hp.add(P(0.92 * f, 1.05, 0.95 * f, S.thigh, { y: -0.5 }));
      const kn = (j[n + 'Knee'] = new T.Group());
      kn.position.y = -1.0;
      hp.add(kn);
      kn.add(P(0.88 * f, 0.92, 0.9 * f, S.shin, { y: -0.43 }));
      const an = (j[n + 'Ankle'] = new T.Group());
      an.position.y = -0.9;
      kn.add(an);
      an.add(P(0.92 * f, 0.26, 1.2 * f, S.shoe, { y: -0.13, z: 0.12 * f }));
      an.add(B.box(0.95 * f, 0.07, 1.23 * f, S.soleColor, { y: -0.285, z: 0.12 * f, cast: false }));
      an.add(B.box(0.55 * f, 0.04, 0.4 * f, '#f3f3f3', { y: 0.01, z: 0.34 * f, cast: false }));
    });
    return { root: root, j: j, faceMat: faceMat, skin: L.skin };
  }

  /* ======================= poses ======================= */
  const SYM = { arms: ['lArm', 'rArm'], elbows: ['lElbow', 'rElbow'], legs: ['lLeg', 'rLeg'], knees: ['lKnee', 'rKnee'], ankles: ['lAnkle', 'rAnkle'] };
  function expand(p) {
    const o = {};
    if (!p) return o;
    Object.keys(p).forEach((k) => { if (SYM[k]) SYM[k].forEach((n) => (o[n] = p[k])); });
    Object.keys(p).forEach((k) => { if (!SYM[k]) o[k] = p[k]; });
    return o;
  }
  const S = Math.sin;
  const POSES = {
    stand: {},
    wave: (t) => ({ rArm: [128, 38, 0], rElbow: 55 + 28 * S(t * 9), neck: [0, -12, 0], lArm: [4, 8, 0] }),
    waveBoth: (t) => ({ arms: [135, 30, 0], elbows: 40 + 25 * S(t * 8), neck: [-5, 0, 0] }),
    point: { rArm: [88, 6, 0], rElbow: 6, waist: [0, -6, 0] },
    pointUp: { rArm: [150, 10, 0], rElbow: 5, neck: [-20, 0, 0] },
    pointSide: { rArm: [90, 80, 0], rElbow: 4, neck: [0, -30, 0] },
    salute: { rArm: [135, 62, 0], rElbow: 128 },
    cheer: (t) => ({ arms: [155 + 8 * S(t * 8), 20, 0], elbows: 12, knees: 14 + 10 * S(t * 8), pos: [0, 0.3 * Math.abs(S(t * 8)), 0], neck: [-10, 0, 0] }),
    clap: (t) => ({ arms: [62, -8 + 10 * S(t * 12), 0], elbows: 72, neck: [6, 0, 0] }),
    think: { rArm: [58, -28, 0], rElbow: 135, lArm: [50, -35, 0], lElbow: 100, neck: [12, 8, 4] },
    shrug: (t) => ({ arms: [14, 30, 0], elbows: 85, neck: [0, 0, 6 * S(t * 2)], pos: [0, 0.05, 0] }),
    crossArms: { arms: [48, -38, 0], elbows: 122, neck: [4, 0, 0] },
    hipsHands: { arms: [16, 52, 0], elbows: 95 },
    handsBack: { arms: [-38, -14, 0], elbows: 20, waist: [2, 0, 0] },
    hold: { arms: [58, -8, 0], elbows: 68 },
    carry: { arms: [70, -4, 0], elbows: 48 },
    phone: { rArm: [40, 38, 0], rElbow: 148, neck: [0, 10, 6] },
    radio: { rArm: [55, 28, 0], rElbow: 150, neck: [0, 8, 5] },
    shade: { rArm: [118, -2, 0], rElbow: 128, neck: [-8, 0, 0] },
    sit: { pos: [0, -0.92, 0], legs: [90, 4, 0], knees: 92, ankles: 0, arms: [28, 6, 0], elbows: 30 },
    sitLean: { pos: [0, -0.92, 0], legs: [90, 4, 0], knees: 92, waist: [14, 0, 0], arms: [60, 6, 0], elbows: 70, neck: [10, 0, 0] },
    type: (t) => ({ pos: [0, -0.92, 0], legs: [90, 4, 0], knees: 92, arms: [52, 4, 0], elbows: 84 + 4 * S(t * 11), waist: [10, 0, 0], neck: [14, 0, 0] }),
    crouch: { pos: [0, -0.95, 0], legs: [78, 8, 0], knees: 128, ankles: -6, waist: [18, 0, 0], arms: [50, 8, 0], elbows: 40 },
    kneel: { pos: [0, -1.05, 0], lLeg: [80, 4, 0], lKnee: 95, rLeg: [0, 4, 0], rKnee: 135, waist: [14, 0, 0], arms: [40, 0, 0], elbows: 50 },
    lieProne: { root: [90, 0, 0], pos: [0, -1.5, 0], arms: [140, 14, 0], elbows: 55, legs: [0, 4, 0], knees: 4, neck: [-80, 0, 0] },
    lieBack: { root: [-90, 0, 0], pos: [0, -1.55, 0], arms: [5, 10, 0], elbows: 8 },
    lookUp: { neck: [-34, 0, 0], waist: [-4, 0, 0] },
    lookDown: { neck: [28, 0, 0], waist: [8, 0, 0] },
    bow: { waist: [42, 0, 0], neck: [8, 0, 0], arms: [12, 4, 0] },
    hammer: (t) => ({ rArm: [68 + 42 * S(t * 7), 4, 0], rElbow: 70 - 40 * S(t * 7), waist: [10, 0, 0], lArm: [30, -10, 0], lElbow: 60 }),
    crank: (t) => ({ rArm: [60 + 22 * S(t * 6), 4, 0], rElbow: 60 + 30 * Math.cos(t * 6), waist: [8 + 4 * S(t * 6), 0, 0], lArm: [20, 0, 0], lElbow: 40 }),
    work: (t) => ({ arms: [50 + 6 * S(t * 4), -2, 0], elbows: 80 + 10 * S(t * 4 + 1), waist: [16, 0, 0], neck: [14, 0, 0] }),
    shiver: (t) => ({ arms: [46, -34, 0], elbows: 126, pos: [0.04 * S(t * 38), -0.1, 0], waist: [8, 0, 3 * S(t * 33)], knees: 14, neck: [10, 0, 0] }),
    tired: { waist: [14, 0, 0], neck: [18, 0, 0], arms: [6, 6, 0], elbows: 12, pos: [0, -0.1, 0] },
    plantFlag: { arms: [86, -4, 0], elbows: 62, waist: [4, 0, 0] },
    jump: { arms: [150, 24, 0], elbows: 10, legs: [32, 4, 0], knees: 44, neck: [-8, 0, 0] },
    step: { rLeg: [-10, 0, 0], lLeg: [34, 0, 0], lKnee: 16, arms: [26, 18, 0], elbows: 24 },
    flyPilot: { root: [90, 0, 0], pos: [0, -1.5, 0], arms: [150, 4, 0], elbows: 70, legs: [0, 4, 0], knees: 2, neck: [-82, 0, 0] },
    climb: (t) => ({
      lArm: [100 + 55 * S(t * 4), 6, 0], rArm: [100 - 55 * S(t * 4), 6, 0], lElbow: 40, rElbow: 40,
      lLeg: [50 + 40 * S(t * 4 + 3.14), 4, 0], rLeg: [50 - 40 * S(t * 4 + 3.14), 4, 0], lKnee: 70, rKnee: 70, waist: [-4, 0, 0],
    }),
    float: (t) => ({
      pos: [0, 0.15 * S(t * 0.9), 0], root: [8 + 6 * S(t * 0.6), 6 * S(t * 0.4), 3 * S(t * 0.5)],
      arms: [34 + 6 * S(t * 0.8), 28, 0], elbows: 42 + 8 * S(t * 0.7), legs: [20 + 4 * S(t * 0.7), 6, 0], knees: 36, ankles: 20, neck: [-6, 0, 0],
    }),
    swim: (t) => ({ root: [64, 0, 0], pos: [0, -0.6, 0], arms: [150, 4, 0], elbows: 12, legs: [4, 4, 0], knees: 12 + 10 * S(t * 4), ankles: 30, neck: [-60, 0, 0] }),
    talk: (t) => ({
      rArm: [26 + 14 * S(t * 3.1), 24, 0], rElbow: 52 + 24 * S(t * 3.1 + 1), lArm: [16 + 7 * S(t * 2.3 + 2), 18, 0], lElbow: 36 + 14 * S(t * 2.3),
      neck: [2 * S(t * 4.4), 4 * S(t * 1.9), 0],
    }),
    dance: (t) => ({
      arms: [95 + 50 * S(t * 6), 28, 0], elbows: 30 + 40 * S(t * 6 + 1), pos: [0.25 * S(t * 3), -0.1 + 0.2 * Math.abs(S(t * 6)), 0],
      waist: [4, 14 * S(t * 3), 5 * S(t * 3)], legs: [10 * S(t * 6), 8 + 6 * S(t * 3), 0], knees: 24 + 20 * Math.abs(S(t * 6)), neck: [0, 10 * S(t * 3 + 1), 0],
    }),
    sleep: { pos: [0, -0.92, 0], legs: [90, 4, 0], knees: 92, waist: [22, 0, 0], neck: [32, 0, 0], arms: [20, 4, 0], elbows: 40 },
    // reaction poses used by emotions
    startle: { arms: [48, 32, 0], elbows: 70, waist: [-10, 0, 0], neck: [-6, 0, 0], pos: [0, 0.04, -0.3], legs: [6, 6, 0] },
    cower: { arms: [120, 8, 0], elbows: 130, pos: [0, -0.5, 0], waist: [20, 0, 0], neck: [10, 0, 0], knees: 40, legs: [30, 6, 0] },
    fists: (t) => ({ arms: [28, 24, 0], elbows: 100, waist: [8, 0, 0], neck: [6, 0, 0], pos: [0.02 * S(t * 30), 0, 0] }),
    worry: { rArm: [72, -12, 0], rElbow: 148, lArm: [48, -20, 0], lElbow: 110, neck: [8, 0, 0] },
    laughPose: (t) => ({ waist: [18 + 6 * S(t * 18), 0, 0], arms: [28, 16, 0], elbows: 60, pos: [0, 0.05 * S(t * 18), 0], neck: [-6, 0, 0] }),
    proud: { arms: [16, 52, 0], elbows: 95, waist: [-6, 0, 0], neck: [-10, 0, 0] },
    swoon: (t) => ({ arms: [75, 5, 0], elbows: 140, neck: [0, 0, 8 + 2 * S(t * 2)], waist: [0, 0, 3], pos: [0, 0.03 * S(t * 3), 0] }),
    facepalm: { rArm: [75, 2, 0], rElbow: 150, neck: [22, 0, 0], waist: [8, 0, 0] },
  };
  B.POSES = POSES;
  B.POSE_NAMES = Object.keys(POSES);

  // Faces that go with poses automatically (unless an emotion is set explicitly).
  const POSE_FACE = {
    cheer: 'joy', waveBoth: 'joy', dance: 'joy', think: 'think', salute: 'determined', shiver: 'worried', tired: 'tired', sleep: 'tired',
    plantFlag: 'determined', hammer: 'determined', crank: 'determined', work: 'determined', climb: 'determined', startle: 'surprised',
    cower: 'scared', fists: 'angry', worry: 'worried', laughPose: 'laugh', swoon: 'love', proud: 'proud', facepalm: 'sad', shrug: 'neutral',
    clap: 'grin', wave: 'grin', bow: 'smile',
  };

  // Emotions: a face + a body reaction.
  B.EMOTES = {
    happy: { face: 'joy', pose: 'cheer' }, laugh: { face: 'laugh', pose: 'laughPose' }, excited: { face: 'excited', pose: 'cheer' },
    proud: { face: 'proud', pose: 'proud' }, love: { face: 'love', pose: 'swoon' }, wink: { face: 'wink', pose: null },
    surprised: { face: 'surprised', pose: 'startle' }, shocked: { face: 'shock', pose: 'startle' }, scared: { face: 'scared', pose: 'cower' },
    worried: { face: 'worried', pose: 'worry' }, sad: { face: 'sad', pose: 'tired' }, cry: { face: 'cry', pose: 'tired' },
    angry: { face: 'angry', pose: 'fists' }, determined: { face: 'determined', pose: 'fists' }, tired: { face: 'tired', pose: 'tired' },
    thinking: { face: 'think', pose: 'think' }, smile: { face: 'smile', pose: null }, neutral: { face: 'neutral', pose: null },
  };
  B.EMOTE_NAMES = Object.keys(B.EMOTES);

  /* ---- gaits: procedural leg/arm cycles ---- */
  const GAITS = {
    walk: { ref: 4.4, stride: 4.4, hip: 28, knee: 46, ank: 12, arm: 26, el: [8, 18], lean: 3, twist: 6, bob: (p) => -0.22 * (0.5 - 0.5 * Math.cos(2 * p)) },
    trudge: { ref: 3.2, stride: 3.6, hip: 22, knee: 38, ank: 8, arm: 12, el: [14, 8], lean: 12, twist: 4, bob: (p) => -0.28 * (0.5 - 0.5 * Math.cos(2 * p)) - 0.05 },
    run: { ref: 11, stride: 8.5, hip: 52, knee: 100, ank: 10, arm: 48, el: [78, 22], lean: 14, twist: 10, bob: (p) => -0.22 + 0.55 * Math.abs(S(p)) },
    moon: { ref: 6, stride: 12, hip: 36, knee: 40, ank: 12, arm: 22, el: [18, 22], lean: 7, twist: 5, spread: 22, bob: (p) => 1.4 * Math.abs(S(p)) },
    march: { ref: 4.4, stride: 4.2, hip: 36, knee: 50, ank: 12, arm: 40, el: [12, 6], lean: 0, twist: 2, bob: (p) => -0.1 * (0.5 - 0.5 * Math.cos(2 * p)) },
  };
  B.GAIT_NAMES = Object.keys(GAITS);
  B.GAITS = GAITS;

  function cycle(g, ph, a) {
    const sL = S(ph), sR = S(ph + Math.PI), cL = Math.cos(ph), cR = Math.cos(ph + Math.PI);
    const kL = g.knee * Math.pow(Math.max(0, cL), 1.4), kR = g.knee * Math.pow(Math.max(0, cR), 1.4);
    const spread = (g.spread || 0) * a;
    return {
      lLeg: [g.hip * a * sL, 3, 0], rLeg: [g.hip * a * sR, 3, 0],
      lKnee: 4 + kL * a, rKnee: 4 + kR * a,
      lAnkle: g.ank * a * sL, rAnkle: g.ank * a * sR,
      lArm: [g.arm * a * sR, 6 + spread, 0], rArm: [g.arm * a * sL, 6 + spread, 0],
      lElbow: g.el[0] * Math.min(1, a * 1.2) + g.el[1] * a * (0.5 + 0.5 * sR),
      rElbow: g.el[0] * Math.min(1, a * 1.2) + g.el[1] * a * (0.5 + 0.5 * sL),
      waist: [g.lean * a, g.twist * a * sL, 0], neck: [-g.lean * a * 0.7, -g.twist * a * sL * 0.6, 0],
      pos: [0, g.bob(ph) * a, 0],
    };
  }

  function idle(t, seed) {
    const b = S(t * 1.7 + seed);
    return {
      waist: [1.2 * b, 0.8 * S(t * 0.5 + seed), 0], neck: [-0.8 * b, 2 * S(t * 0.4 + seed * 2), 0],
      arms: [3 + 0.8 * b, 7, 0], elbows: 6 + 1.5 * b, legs: [0, 3, 0], knees: 2, ankles: 0,
    };
  }

  /* ---- joint -> quaternion ---- */
  const AX = new T.Vector3(1, 0, 0), AY = new T.Vector3(0, 1, 0);
  const _a = new T.Quaternion(), _b = new T.Quaternion(), _e = new T.Euler();
  function ball(out, v, side) {
    v = v || [0, 0, 0];
    out.setFromAxisAngle(AY, (v[1] || 0) * R * side);
    out.multiply(_a.setFromAxisAngle(AX, -(v[0] || 0) * R));
    out.multiply(_b.setFromAxisAngle(AY, (v[2] || 0) * R * side));
    return out;
  }
  function hinge(out, v, sign) { return out.setFromAxisAngle(AX, sign * (v || 0) * R); }
  function eul(out, v) {
    v = v || [0, 0, 0];
    _e.set((v[0] || 0) * R, (v[1] || 0) * R, (v[2] || 0) * R, 'YXZ');
    return out.setFromEuler(_e);
  }
  const JOINTS = ['root', 'waist', 'neck', 'lArm', 'rArm', 'lElbow', 'rElbow', 'lLeg', 'rLeg', 'lKnee', 'rKnee', 'lAnkle', 'rAnkle'];
  function toQuat(out, name, v) {
    switch (name) {
      case 'root': case 'waist': case 'neck': return eul(out, v);
      case 'lArm': case 'lLeg': return ball(out, v, 1);
      case 'rArm': case 'rLeg': return ball(out, v, -1);
      case 'lKnee': case 'rKnee': return hinge(out, v, 1);
      default: return hinge(out, v, -1);
    }
  }

  /* ======================= actor ======================= */
  const _q = new T.Quaternion(), _v = new T.Vector3(), _w = new T.Vector3();
  const BLINKABLE = ['smile', 'grin', 'neutral', 'determined', 'worried', 'angry', 'sad', 'think', 'tired', 'proud', 'talk', 'scared'];

  class Actor {
    constructor(stage, id, o) {
      o = o || {};
      this.stage = stage;
      this.id = id;
      this.name = o.name || id;
      this.baseLook = Object.assign(B.defaultLook(), o.look || {});
      this.override = o.override || {};
      this.root = new T.Group();
      this.root.name = 'actor:' + id;
      this.heading = (o.heading || 0) * R;
      this.speed = 0;
      this.tgtSpeed = 0;
      this.phase = Math.random() * 6;
      this.gait = 'walk';
      this.cur = {};
      JOINTS.forEach((n) => (this.cur[n] = new T.Quaternion()));
      this.curPos = new T.Vector3();
      this.overlay = null;
      this.lookTarget = null;
      this.expression = 'smile';
      this.emotion = null;
      this.emotionT = 0;
      this.poseFace = null;
      this.talking = false;
      this.talkT = 0;
      this.blinkT = 1 + Math.random() * 3;
      this.blinkHold = 0;
      this.shownKey = '';
      this.held = {};
      this.smoothK = 14;
      this.fresh = true;
      this.seed = Math.random() * 10;
      this.t = 0;
      this.floating = false;
      this.inPlace = false;
      this.printsOn = false;
      this.stepCount = 0;
      this.build();
      this.root.rotation.y = this.heading;
    }
    get look() {
      const l = Object.assign({}, this.baseLook, this.override);
      if (l.helmet == null) l.helmet = l.outfit === 'spacesuit';
      return l;
    }
    build() {
      if (this.av) {
        Object.keys(this.held).forEach((h) => this.held[h].obj.parent && this.held[h].obj.parent.remove(this.held[h].obj));
        this.root.remove(this.av.root);
        B.dispose(this.av.root);
      }
      const L = this.look;
      this.av = buildAvatar(L);
      this.av.root.scale.setScalar(L.scale || 1);
      this.root.add(this.av.root);
      this.shownKey = '';
      Object.keys(this.held).forEach((h) => this.attach(h));
    }
    setLook(patch) { Object.assign(this.override, patch); this.build(); }
    setBaseLook(patch) { Object.assign(this.baseLook, patch); this.build(); }
    setHelmet(on) {
      this.baseLook.helmet = !!on;
      if (this.override.helmet !== undefined) delete this.override.helmet;
      this.build();
    }
    attach(hand) {
      const h = this.held[hand];
      const anchor = this.av.j[hand + 'Hand'];
      if (!h || !anchor) return;
      h.obj.position.set(h.offset[0], h.offset[1], h.offset[2]);
      h.obj.rotation.set((h.rot[0] || 0) * R, (h.rot[1] || 0) * R, (h.rot[2] || 0) * R);
      anchor.add(h.obj);
    }
    hold(obj, hand, offset, rot) {
      this.release(hand);
      this.held[hand] = { obj: obj, offset: offset || [0, -0.1, 0.35], rot: rot || [0, 0, 0] };
      this.attach(hand);
      return obj;
    }
    release(hand) {
      const h = this.held[hand];
      if (!h) return null;
      if (h.obj.parent) h.obj.parent.remove(h.obj);
      delete this.held[hand];
      return h.obj;
    }
    setPose(p, o) {
      o = o || {};
      if (p == null || p === 'stand') {
        this.overlay = null;
        this.poseFace = null;
      } else {
        const def = typeof p === 'string' ? POSES[p] : p;
        if (!def) throw new Error('Unknown pose: ' + p);
        this.overlay = { def: def, t: 0, name: typeof p === 'string' ? p : 'custom' };
        this.poseFace = typeof p === 'string' && this.autoFace !== false ? POSE_FACE[p] || null : null;
      }
      this.smoothK = o.blend ? 3 / Math.max(0.05, o.blend) : 14;
    }
    setFace(e) { this.expression = e || 'smile'; }
    /* Show an emotion on the face (and optionally for a limited time). */
    emote(name, dur) {
      const e = B.EMOTES[name];
      this.emotion = e ? e.face : name;
      this.emotionT = dur || 0;
    }
    lookAt(target) { this.lookTarget = target || null; }
    faceToward(p) {
      const v = B.toVec(p, _v);
      this.heading = Math.atan2(v.x - this.root.position.x, v.z - this.root.position.z);
      this.root.rotation.y = this.heading;
    }
    headWorld(out) {
      out = out || new T.Vector3();
      this.av.j.head.updateWorldMatrix(true, false);
      out.set(0, 1.0, 0);
      return this.av.j.head.localToWorld(out);
    }
    get currentFace() { return this.emotion || this.poseFace || this.expression; }

    update(dt) {
      this.t += dt;
      const t = this.t;
      const r = this.root;
      if (this.wantHeading != null) {
        const d = B.angleDiff(this.heading, this.wantHeading);
        this.heading += d * (1 - Math.exp(-9 * dt));
        if (Math.abs(d) < 0.01) { this.heading = this.wantHeading; if (!this.keepTurn) this.wantHeading = null; }
      }
      this.speed = B.damp(this.speed, this.tgtSpeed, 9, dt);
      if (this.speed > 0.02 && !this.inPlace) {
        r.position.x += Math.sin(this.heading) * this.speed * dt;
        r.position.z += Math.cos(this.heading) * this.speed * dt;
      }
      r.rotation.y = this.heading;

      const g = GAITS[this.gait] || GAITS.walk;
      const a = B.clamp(this.speed / g.ref, 0, 1.35);
      this.phase += dt * (this.speed / g.stride) * Math.PI * 2;
      let loco;
      if (this.floating) {
        loco = expand(POSES.float(t + this.seed));
        if (this.speed > 0.3) loco = Object.assign(loco, expand(POSES.swim(t)));
      } else {
        loco = a > 0.02 ? cycle(g, this.phase, a) : expand(idle(t, this.seed));
      }
      let pose = loco;
      if (this.overlay) {
        this.overlay.t += dt;
        const def = this.overlay.def;
        pose = Object.assign({}, loco, expand(typeof def === 'function' ? def(this.overlay.t, this) : def));
      } else if (this.talking && this.speed < 0.3 && !this.floating) {
        pose = Object.assign({}, loco, expand(POSES.talk(t)));
      }
      const neck = (pose.neck || [0, 0, 0]).slice();
      if (this.lookTarget) {
        B.toVec(this.lookTarget, _w);
        if (this.lookTarget.root) _w.y += 4.6 * ((this.lookTarget.look && this.lookTarget.look.scale) || 1);
        r.updateMatrixWorld(true);
        _v.copy(_w);
        r.worldToLocal(_v);
        const yaw = Math.atan2(_v.x, _v.z) / R;
        const pitch = -Math.atan2(_v.y - 4.6, Math.hypot(_v.x, _v.z)) / R;
        neck[1] = (neck[1] || 0) + B.clamp(yaw, -70, 70);
        neck[0] = (neck[0] || 0) + B.clamp(pitch, -35, 35);
      }
      pose.neck = neck;

      const k = this.fresh ? 1e6 : this.smoothK;
      const f = 1 - Math.exp(-k * dt);
      const j = this.av.j;
      JOINTS.forEach((n) => {
        toQuat(_q, n, pose[n]);
        this.cur[n].slerp(_q, f);
        j[n].quaternion.copy(this.cur[n]);
      });
      const p = pose.pos || [0, 0, 0];
      _v.set(p[0], p[1], p[2]);
      this.curPos.lerp(_v, this.fresh ? 1 : f);
      j.root.position.set(this.curPos.x, 2.2 + this.curPos.y, this.curPos.z);
      this.fresh = false;

      // ---- face: emotion > pose mood > base expression, plus blinking and talking ----
      if (this.emotionT > 0) {
        this.emotionT -= dt;
        if (this.emotionT <= 0) this.emotion = null;
      }
      this.blinkT -= dt;
      if (this.blinkT < 0) { this.blinkT = 2.4 + Math.random() * 3.2; this.blinkHold = 0.13; }
      const base = this.currentFace;
      let blink = false;
      if (this.blinkHold > 0) { this.blinkHold -= dt; blink = BLINKABLE.indexOf(base) >= 0; }
      let open = false;
      if (this.talking) {
        this.talkT += dt;
        open = S(this.talkT * 13 + S(this.talkT * 3.1) * 3) > 0.05;
      }
      const key = base + '|' + (open ? 1 : 0) + '|' + (blink ? 1 : 0);
      if (key !== this.shownKey) {
        this.av.faceMat.map = B.faceTexture(this.av.skin, base, open, blink);
        this.shownKey = key;
      }

      if (this.printsOn && this.speed > 0.8 && !this.floating) {
        const n = Math.floor(this.phase / Math.PI);
        if (n !== this.stepCount) {
          this.stepCount = n;
          const side = n % 2 ? 1 : -1;
          const sc = (this.look.scale || 1) * (this.look.outfit === 'spacesuit' ? 1.2 : 1);
          this.stage.addPrint(r.position.x + Math.cos(this.heading) * side * 0.5 * sc, r.position.z - Math.sin(this.heading) * side * 0.5 * sc, this.heading, sc);
        }
      }
    }
  }

  B.Actor = Actor;
  B.expandPose = expand;
})();
