/* ui.js
 * Everything the page does around the 3D stage: the story cards, the player HUD, captions and speech
 * bubbles, the Facts and Cast drawers, the camera controls and the Character Lab.
 * It implements the interface the Director expects (fade, card, caption, bubble, stamp, ...).
 */
(function () {
  'use strict';
  const B = window.Blocky, T = THREE;
  const $ = (id) => document.getElementById(id);

  /* ---------- tiny DOM helpers ---------- */
  function add(parent, c) {
    if (c == null || c === false) return;
    if (Array.isArray(c)) c.forEach((x) => add(parent, x));
    else parent.appendChild(typeof c === 'string' || typeof c === 'number' ? document.createTextNode(String(c)) : c);
  }
  function h(tag, props) {
    const e = document.createElement(tag);
    if (props) {
      Object.keys(props).forEach((k) => {
        const v = props[k];
        if (v == null || v === false) return;
        if (k === 'class') e.className = v;
        else if (k === 'text') e.textContent = v;
        else if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), v);
        else e.setAttribute(k, v === true ? '' : v);
      });
    }
    for (let i = 2; i < arguments.length; i++) add(e, arguments[i]);
    return e;
  }
  const clamp = B.clamp;
  const cap = (s) => String(s).replace(/([A-Z])/g, ' $1').replace(/^./, (c) => c.toUpperCase());
  const rafThrottle = (fn) => {
    let queued = false, args;
    return function () {
      args = arguments;
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; fn.apply(null, args); });
    };
  };

  /* ---------- app state ---------- */
  const app = $('app');
  const canvas = $('stage');
  const stage = new B.Stage(canvas);
  const director = new B.Director(stage);
  const st = {
    view: 'home', story: null, free: false, names: true, sound: false, drawer: null, castSel: null,
    capSeq: 0, capCur: 0, wrapW: 1, wrapH: 1, thumbs: new Map(), thumbQueue: [], bubbles: new Set(), tags: new Map(),
  };
  const lab = { actor: null, floor: null, auto: true, poseObj: {}, split: false, poseName: '', gait: '', zeroG: false, timer: 0 };

  /* ---------- layout ---------- */
  function fit() {
    const r = $('stageWrap').getBoundingClientRect();
    if (r.width < 8 || r.height < 8) return;
    st.wrapW = r.width;
    st.wrapH = r.height;
    stage.resize(Math.round(r.width), Math.round(r.height));
  }
  if (window.ResizeObserver) new ResizeObserver(fit).observe($('stageWrap'));
  window.addEventListener('resize', fit);

  function setView(v) {
    st.view = v;
    app.dataset.view = v;
    ['home', 'player', 'lab'].forEach((n) => ($(n).hidden = n !== v));
    if (v !== 'player') {
      closeDrawer();
      $('end').hidden = true;
      ui.clearScene();
      $('card').classList.remove('show');
    }
    requestAnimationFrame(() => { fit(); requestAnimationFrame(fit); });
    if (v === 'home') window.scrollTo(0, 0);
  }
  function setHash(name) {
    try {
      if (location.hash.replace(/^#/, '') === name) return;
      if (name) location.hash = name;
      else history.replaceState(null, '', location.pathname + location.search);
    } catch (e) { /* a sandboxed frame may refuse */ }
  }
  let toastTimer = 0;
  function toast(msg, ms) {
    const t = $('toast');
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (t.hidden = true), ms || 4200);
  }

  /* ======================= the Director's interface ======================= */
  const ui = {
    story: null,
    fade(on) { $('fade').classList.toggle('on', !!on); },
    card(c) {
      $('cardKicker').textContent = 'Scene ' + c.n + ' of ' + c.total + (c.when ? ' · ' + c.when : '');
      $('cardTitle').textContent = c.title;
      $('cardWhere').textContent = c.where || '';
      $('card').classList.add('show');
      $('card').setAttribute('aria-hidden', 'false');
    },
    cardHide() {
      $('card').classList.remove('show');
      $('card').setAttribute('aria-hidden', 'true');
    },
    caption(c) {
      const box = $('caption');
      $('capWho').textContent = c.who || '';
      $('capWho').hidden = !c.who;
      $('capText').textContent = c.text;
      box.dataset.kind = c.kind || 'narration';
      box.hidden = false;
      st.capCur = ++st.capSeq;
      return st.capCur;
    },
    captionClear(id) {
      if (id === st.capCur) $('caption').hidden = true;
    },
    bubble(actor, text) {
      const el = h('div', { class: 'bubble' }, h('b', { text: actor.name }), h('span', { text: text }));
      $('bubbles').appendChild(el);
      const item = { actor: actor, el: el, remove() { el.remove(); st.bubbles.delete(item); } };
      st.bubbles.add(item);
      return item;
    },
    stamp(text) {
      const s = $('stamp');
      s.textContent = text;
      s.hidden = false;
      s.classList.remove('show');
      void s.offsetWidth;
      s.classList.add('show');
      clearTimeout(ui._stampT);
      ui._stampT = setTimeout(() => { s.hidden = true; s.classList.remove('show'); }, 4200);
    },
    sceneChanged(i) {
      const story = st.story;
      if (!story) return;
      $('hudScene').textContent = 'Scene ' + (i + 1) + ' of ' + story.scenes.length + ' · ' + story.scenes[i].title;
      [].forEach.call($('pips').children, (p, k) => {
        p.setAttribute('aria-selected', k === i ? 'true' : 'false');
        p.classList.toggle('done', k < i);
      });
      $('end').hidden = true;
      if (st.free) stage.rig.grab();
      if (st.drawer === 'cast') renderCast();
    },
    storyEnded(last) {
      if (!last) { toast('Scene finished. Press next to continue.'); return; }
      const story = st.story;
      $('endTitle').textContent = story.title;
      $('endText').textContent = story.epilogue || '';
      $('end').hidden = false;
      $('btnReplay').focus({ preventScroll: true });
    },
    clearScene() {
      st.bubbles.forEach((b) => b.el.remove());
      st.bubbles.clear();
      st.tags.forEach((el) => el.remove());
      st.tags.clear();
      $('caption').hidden = true;
      $('stamp').hidden = true;
    },
    playState(p) {
      const b = $('btnPlay');
      b.innerHTML = p ? '&#9654;' : '&#10074;&#10074;';
      b.setAttribute('aria-label', p ? 'Play' : 'Pause');
    },
    error(msg) { toast(msg, 7000); },

    /* per-frame: pin bubbles and name tags to the actors they belong to */
    frame() {
      if (st.view !== 'player') return;
      const W = st.wrapW, H = st.wrapH, v = new T.Vector3();
      const proj = (actor, up) => {
        if (!actor.av || !shown(actor.root)) return null;
        actor.headWorld(v);
        v.y += up;
        v.project(stage.camera);
        if (v.z > 1 || v.z < -1) return null;
        return { x: (v.x * 0.5 + 0.5) * W, y: (-v.y * 0.5 + 0.5) * H };
      };
      st.bubbles.forEach((b) => {
        const p = proj(b.actor, 0.9);
        const w = b.el.offsetWidth || 200, ht = b.el.offsetHeight || 60;
        if (p && p.x > 8 && p.x < W - 8 && p.y > ht + 70 && p.y < H - 100) {
          const x = clamp(p.x, w / 2 + 10, W - w / 2 - 10);
          b.el.classList.remove('docked');
          b.el.style.transform = 'translate(' + x.toFixed(1) + 'px,' + (p.y - 6).toFixed(1) + 'px) translate(-50%,-100%)';
          b.el.style.setProperty('--tail', clamp(p.x - x, -w / 2 + 22, w / 2 - 22).toFixed(0) + 'px');
        } else {
          b.el.classList.add('docked');
          b.el.style.transform = 'translate(' + (W / 2).toFixed(1) + 'px,' + (Math.max(96, H * 0.2)).toFixed(1) + 'px) translate(-50%,0)';
        }
      });
      // name tags
      const live = new Set();
      if (st.names) {
        const counts = {};
        stage.actors.forEach((a) => { counts[a.name] = (counts[a.name] || 0) + 1; });
        const list = [];
        stage.actors.forEach((a) => {
          if (counts[a.name] > 1 || !a.av) return;
          const p = proj(a, 0.55);
          if (!p || p.x < 20 || p.x > W - 20 || p.y < 70 || p.y > H - 110) return;
          list.push({ a: a, p: p, d: a.root.position.distanceToSquared(stage.camera.position) });
        });
        list.sort((x, y) => x.d - y.d);
        list.slice(0, 6).forEach((it) => {
          let el = st.tags.get(it.a);
          if (!el) {
            el = h('div', { class: 'tag', text: it.a.name });
            $('bubbles').appendChild(el);
            st.tags.set(it.a, el);
          }
          el.style.display = '';
          el.style.transform = 'translate(' + it.p.x.toFixed(1) + 'px,' + it.p.y.toFixed(1) + 'px) translate(-50%,-100%)';
          live.add(it.a);
        });
      }
      st.tags.forEach((el, a) => {
        if (!live.has(a)) el.style.display = 'none';
        if (!stage.actors.has(a.id)) { el.remove(); st.tags.delete(a); }
      });
    },
  };
  director.ui = ui;
  function shown(o) {
    for (; o; o = o.parent) if (!o.visible) return false;
    return true;
  }

  /* ======================= home ======================= */
  const FOOT_ICON = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path fill="currentColor" d="M8 5v14l11-7z"/></svg>';
  function buildHome() {
    const wrap = $('cards');
    wrap.textContent = '';
    B.stories.forEach((story) => {
      const img = h('img', { alt: '', class: 'thumb-img', width: 640, height: 360 });
      const scenes = h('details', { class: 'scenes' }, h('summary', { text: story.scenes.length + ' scenes' }),
        h('ol', null, story.scenes.map((sc, i) => h('li', null, h('button', { type: 'button', class: 'linkish', onclick: () => openStory(story, i), text: sc.title })))));
      const card = h('article', { class: 'card', style: '--accent:' + story.accent },
        h('div', { class: 'thumb' }, img, h('span', { class: 'badge', text: story.year })),
        h('div', { class: 'card-body' },
          h('h2', { text: story.title }),
          h('p', { class: 'sub', text: story.subtitle }),
          h('p', { class: 'blurb', text: story.summary }),
          h('ul', { class: 'meta' }, h('li', { text: '~' + story.minutes + ' min' }), h('li', { text: story.scenes.length + ' scenes' }), h('li', { text: story.place })),
          h('div', { class: 'card-actions' },
            h('button', { class: 'btn primary', type: 'button', onclick: () => openStory(story, 0), 'aria-label': 'Play ' + story.title }, h('span', { class: 'ico' }), 'Play story'),
            h('button', { class: 'btn', type: 'button', onclick: () => openStory(story, 0, { facts: true }) }, 'Facts')),
          scenes));
      card.querySelector('.ico').innerHTML = FOOT_ICON;
      wrap.appendChild(card);
      st.thumbQueue.push({ img: img, story: story });
    });
    const labImg = h('img', { alt: '', class: 'thumb-img', width: 640, height: 360 });
    wrap.appendChild(h('article', { class: 'card lab-card', style: '--accent:#7cf0b0' },
      h('div', { class: 'thumb' }, labImg, h('span', { class: 'badge', text: 'Lab' })),
      h('div', { class: 'card-body' },
        h('h2', { text: 'Character Lab' }),
        h('p', { class: 'sub', text: 'Build a blocky character' }),
        h('p', { class: 'blurb', text: 'Pick a shirt, pants, hair and face, try every expression and walk, then pose the joints yourself and copy the pose as JSON.' }),
        h('div', { class: 'card-actions' }, h('button', { class: 'btn primary', type: 'button', onclick: () => openLab() }, 'Open the lab')))));
    st.thumbQueue.push({ img: labImg, lab: true });
  }
  /* Render the card pictures one at a time, only while the home page is showing. */
  function runThumbs() {
    if (st.view !== 'home' || director.state !== 'idle') return setTimeout(runThumbs, 400);
    const job = st.thumbQueue.shift();
    if (!job) return;
    try {
      job.img.src = job.lab ? labThumb() : director.thumbnail(job.story, job.story.thumb.scene, job.story.thumb.at, 640, 360);
      job.img.classList.add('ready');
    } catch (e) {
      console.error(e);
    }
    setTimeout(runThumbs, 40);
  }

  /* ======================= player ======================= */
  function buildPips(story) {
    const pips = $('pips');
    pips.textContent = '';
    story.scenes.forEach((sc, i) => {
      pips.appendChild(h('button', { class: 'pip', type: 'button', role: 'tab', 'aria-selected': 'false', 'aria-label': 'Scene ' + (i + 1) + ': ' + sc.title, title: sc.title, onclick: () => director.goScene(i) }, h('span', { text: i + 1 })));
    });
  }
  function openStory(story, idx, o) {
    o = o || {};
    director.stop();
    st.story = ui.story = story;
    setView('player');
    $('app').style.setProperty('--accent', story.accent);
    $('hudStory').textContent = story.title;
    buildPips(story);
    director.speed = +$('selSpeed').value || 1;
    director.setPaused(false);
    setFree(false);
    setHash(story.id);
    fit();
    director.open(story, idx || 0);
    if (o.facts) openDrawer('facts');
  }
  function goHome() {
    director.stop();
    st.story = ui.story = null;
    setView('home');
    setHash('');
    stage.reset();
    director.state = 'idle';
  }
  function setFree(on) {
    st.free = on;
    $('btnCam').setAttribute('aria-pressed', on ? 'true' : 'false');
    if (on) stage.rig.grab();
    else stage.rig.release();
  }

  $('btnBack').addEventListener('click', goHome);
  $('labBack').addEventListener('click', () => { closeLab(); goHome(); });
  $('btnMore').addEventListener('click', goHome);
  $('btnReplay').addEventListener('click', () => { $('end').hidden = true; director.open(st.story, 0); });
  $('btnFactsEnd').addEventListener('click', () => { $('end').hidden = true; openDrawer('facts'); });
  $('btnPlay').addEventListener('click', () => director.setPaused(!director.paused));
  $('btnPrev').addEventListener('click', () => { if (director.sceneIndex > 0) director.prev(); else director.restartScene(); });
  $('btnNext').addEventListener('click', () => director.next());
  $('selSpeed').addEventListener('change', (e) => (director.speed = +e.target.value || 1));
  $('btnCam').addEventListener('click', () => setFree(!st.free));
  $('btnNames').addEventListener('click', () => {
    st.names = !st.names;
    $('btnNames').setAttribute('aria-pressed', st.names ? 'true' : 'false');
  });
  $('btnSound').addEventListener('click', () => {
    const on = !st.sound;
    const ok = !B.sfx || B.sfx.setEnabled(on) !== false;
    st.sound = ok && on;
    if (on && !ok) toast('Sound is not available in this browser.');
    $('btnSound').setAttribute('aria-pressed', st.sound ? 'true' : 'false');
    $('btnSound').textContent = st.sound ? 'Sound on' : 'Sound off';
  });
  $('btnFacts').addEventListener('click', () => (st.drawer === 'facts' ? closeDrawer() : openDrawer('facts')));
  $('btnCast').addEventListener('click', () => (st.drawer === 'cast' ? closeDrawer() : openDrawer('cast')));
  $('drawerClose').addEventListener('click', closeDrawer);

  /* ---------- drawers ---------- */
  function openDrawer(kind) {
    const story = st.story;
    if (!story) return;
    st.drawer = kind;
    $('drawer').hidden = false;
    $('drawerTitle').textContent = kind === 'facts' ? 'The facts' : 'The cast';
    $('btnFacts').setAttribute('aria-pressed', kind === 'facts' ? 'true' : 'false');
    $('btnCast').setAttribute('aria-pressed', kind === 'cast' ? 'true' : 'false');
    if (kind === 'facts') renderFacts(story);
    else renderCast();
    $('drawerBody').scrollTop = 0;
    app.classList.add('drawer-open');
  }
  function closeDrawer() {
    st.drawer = null;
    $('drawer').hidden = true;
    $('btnFacts').setAttribute('aria-pressed', 'false');
    $('btnCast').setAttribute('aria-pressed', 'false');
    app.classList.remove('drawer-open');
  }
  function renderFacts(story) {
    const body = $('drawerBody');
    body.textContent = '';
    body.appendChild(h('p', { class: 'lead', text: story.tagline }));
    body.appendChild(h('h4', { text: 'What is on the record' }));
    body.appendChild(h('ol', { class: 'timeline' }, story.facts.map((f) => h('li', null, h('b', { text: f.when }), h('span', { text: f.text })))));
    body.appendChild(h('h4', { text: 'What is imagined' }));
    body.appendChild(h('ul', { class: 'plain' }, story.imagined.map((t) => h('li', { text: t }))));
    body.appendChild(h('h4', { text: 'Sources' }));
    body.appendChild(h('ul', { class: 'plain' }, story.sources.map((t) => h('li', { text: t }))));
  }

  /* ---------- cast drawer ---------- */
  function castOverrides() { return B.store.get('cast.' + st.story.id, {}) || {}; }
  function sceneActors(id) {
    const out = [];
    stage.actors.forEach((a) => { if (a.castId === id) out.push(a); });
    return out;
  }
  function effectiveLook(id) {
    const def = st.story.cast[id], inScene = sceneActors(id)[0];
    if (inScene) return inScene.look;
    return Object.assign(B.defaultLook(), def.look, castOverrides()[id] || {});
  }
  function renderCast() {
    const story = st.story, body = $('drawerBody');
    const ids = Object.keys(story.cast);
    if (!st.castSel || !story.cast[st.castSel]) st.castSel = ids[0];
    body.textContent = '';
    body.appendChild(h('p', { class: 'lead', text: 'Change anyone\'s clothes, hair and faces. Your changes are saved in this browser.' }));
    const list = h('div', { class: 'cast-list', role: 'listbox', 'aria-label': 'Cast members' });
    ids.forEach((id) => {
      const d = story.cast[id], inScene = sceneActors(id).length > 0, look = effectiveLook(id);
      list.appendChild(h('button', { type: 'button', class: 'cast-item' + (id === st.castSel ? ' sel' : '') + (inScene ? '' : ' away'), role: 'option', 'aria-selected': id === st.castSel ? 'true' : 'false', onclick: () => { st.castSel = id; renderCast(); } },
        h('i', { class: 'chip', style: 'background:' + (look.outfit === 'spacesuit' ? '#f3f3f1' : look.shirt) + ';border-color:' + (look.pants || '#333') }),
        h('span', null, h('b', { text: d.name }), h('em', { text: d.role }))));
    });
    body.appendChild(list);
    const id = st.castSel, def = story.cast[id];
    const panel = h('div', { class: 'cast-panel' });
    panel.appendChild(h('h4', { text: def.name }));
    if (!sceneActors(id).length) panel.appendChild(h('p', { class: 'note', text: 'Not on screen in this scene. Changes will show whenever they appear.' }));
    const faces = h('div', { class: 'chips' });
    ['happy', 'laugh', 'excited', 'proud', 'surprised', 'worried', 'sad', 'angry', 'determined', 'tired', 'thinking', 'wink'].forEach((n) => {
      faces.appendChild(h('button', { type: 'button', class: 'btn small', onclick: () => sceneActors(id).forEach((a) => a.emote(n, 2.8)), text: n }));
    });
    panel.appendChild(h('div', { class: 'field-group' }, h('span', { class: 'group-label', text: 'Try a face' }), faces));
    lookEditor(panel, {
      get: () => effectiveLook(id),
      apply: (patch) => {
        const ov = castOverrides();
        ov[id] = Object.assign(ov[id] || {}, patch);
        B.store.set('cast.' + story.id, ov);
        sceneActors(id).forEach((a) => a.setLook(patch));
      },
      reset: () => {
        const ov = castOverrides();
        delete ov[id];
        B.store.set('cast.' + story.id, ov);
        sceneActors(id).forEach((a) => { a.override = {}; a.build(); });
        renderCast();
      },
      randomize: true,
      rerender: renderCast,
      helmet: () => (castOverrides()[id] || {}).helmet,
    });
    body.appendChild(panel);
  }

  /* ---------- the look editor (used by the Cast drawer and the Lab) ---------- */
  const PALETTE = ['#e24b4b', '#f08a3c', '#f2c744', '#6cc36b', '#2f9d8f', '#3f6fb5', '#6a4fc2', '#c24fa4', '#f4f1e8', '#8a8f99', '#2e3445', '#4a3020'];
  const HAIR_COLORS = ['#1f1a16', '#4a3020', '#7a5a38', '#a68a5c', '#d9b86c', '#b5482f', '#7a7a7a', '#e8e4da', '#3f6fb5', '#c24fa4'];
  function randomLook() {
    const r = Math.random, pick = (a) => a[Math.floor(r() * a.length)];
    const outfits = ['tee', 'casual', 'suit', 'vest', 'shirttie', 'overalls'];
    const hsl = (hh, s, l) => '#' + new T.Color().setHSL(hh, s, l).getHexString();
    const out = pick(outfits), pat = () => (r() < 0.5 ? 'solid' : pick(B.PATTERNS));
    return {
      skin: pick(B.SKIN_TONES.slice(0, 6)), hair: pick(B.HAIR_STYLES), hairColor: pick(HAIR_COLORS),
      hat: r() < 0.3 ? pick(B.HATS.filter((x) => x !== 'none' && x !== 'headset')) : 'none', hatColor: hsl(r(), 0.55, 0.45),
      outfit: out, shirt: hsl(r(), 0.5 + r() * 0.3, 0.4 + r() * 0.2), shirtPattern: pat(), shirtAccent: '',
      pants: hsl(r(), 0.3 + r() * 0.3, 0.22 + r() * 0.2), pantsPattern: r() < 0.7 ? 'solid' : pick(['stripes', 'check', 'denim', 'cord', 'plaid']), pantsAccent: '',
      shoes: hsl(r(), 0.2, r() < 0.5 ? 0.15 : 0.85), emblem: r() < 0.4 ? pick(B.EMBLEMS) : 'none', emblemColor: pick(['#ffd23f', '#ffffff', '#e24b4b']),
      glasses: r() < 0.25 ? pick(['round', 'sun']) : 'none', mustache: r() < 0.15, beard: r() < 0.1, back: r() < 0.2 ? pick(['backpack', 'cape']) : 'none', backColor: hsl(r(), 0.6, 0.45),
      tie: hsl(r(), 0.6, 0.35), belt: r() < 0.8, helmet: null, scale: 1,
    };
  }
  function lookEditor(host, o) {
    const refresh = rafThrottle((patch) => o.apply(patch));
    const look0 = () => o.get();
    const group = (label, kids, cls) => h('div', { class: 'field-group' + (cls ? ' ' + cls : '') }, h('span', { class: 'group-label', text: label }), kids);
    const colorInput = (key, label, auto) => {
      const cur = look0()[key];
      const inp = h('input', { type: 'color', value: /^#[0-9a-f]{6}$/i.test(cur || '') ? cur : auto ? B.autoAccent(look0()[auto]) : '#888888', 'aria-label': label, oninput: (e) => refresh({ [key]: e.target.value }) });
      const wrap = h('label', { class: 'field color' }, h('span', { text: label }), inp);
      if (auto) wrap.appendChild(h('button', { type: 'button', class: 'btn small ghost', text: 'Auto', onclick: () => { o.apply({ [key]: '' }); inp.value = B.autoAccent(look0()[auto]); } }));
      return wrap;
    };
    const select = (key, label, values, labels) => h('label', { class: 'field' }, h('span', { text: label }),
      h('select', { onchange: (e) => o.apply({ [key]: e.target.value }) }, values.map((v) => h('option', { value: v, text: labels ? labels[v] : cap(v), selected: look0()[key] === v }))));
    const check = (key, label) => h('label', { class: 'field check' }, h('input', { type: 'checkbox', checked: !!look0()[key], onchange: (e) => o.apply({ [key]: e.target.checked }) }), h('span', { text: label }));
    const L = look0();
    const swatches = h('div', { class: 'swatches', role: 'radiogroup', 'aria-label': 'Skin tone' }, B.SKIN_TONES.map((c) => h('button', { type: 'button', role: 'radio', class: 'sw' + (L.skin === c ? ' on' : ''), style: 'background:' + c, 'aria-label': 'Skin ' + c, 'aria-checked': L.skin === c ? 'true' : 'false',
      onclick: (e) => { o.apply({ skin: c }); [].forEach.call(e.currentTarget.parentNode.children, (b) => { b.classList.remove('on'); b.setAttribute('aria-checked', 'false'); }); e.currentTarget.classList.add('on'); e.currentTarget.setAttribute('aria-checked', 'true'); } })));
    const size = h('label', { class: 'field' }, h('span', { text: 'Size' }), h('input', { type: 'range', min: 0.6, max: 1.4, step: 0.02, value: L.scale || 1, oninput: (e) => refresh({ scale: +e.target.value }) }));
    const hv = o.helmet ? o.helmet() : undefined, hsel = hv == null ? 'auto' : hv ? 'on' : 'off';
    const tri = h('label', { class: 'field' }, h('span', { text: 'Helmet' }),
      h('select', { onchange: (e) => o.apply({ helmet: e.target.value === 'auto' ? null : e.target.value === 'on' }) },
        [['auto', 'Automatic'], ['on', 'On'], ['off', 'Off']].map((x) => h('option', { value: x[0], text: x[1], selected: x[0] === hsel }))));
    host.appendChild(h('div', { class: 'editor' },
      group('Body', [swatches, size]),
      group('Head', [select('hair', 'Hair', B.HAIR_STYLES), colorInput('hairColor', 'Hair colour'), select('hat', 'Hat', B.HATS), colorInput('hatColor', 'Hat colour'), select('glasses', 'Glasses', ['none', 'round', 'sun']), check('mustache', 'Moustache'), check('beard', 'Beard')]),
      group('Shirt', [select('outfit', 'Outfit', B.OUTFITS, B.OUTFIT_LABELS), colorInput('shirt', 'Shirt colour'), select('shirtPattern', 'Pattern', B.PATTERNS), colorInput('shirtAccent', 'Pattern colour', 'shirt'), colorInput('tie', 'Tie colour'), select('emblem', 'Chest emblem', B.EMBLEMS), colorInput('emblemColor', 'Emblem colour')]),
      group('Pants and shoes', [colorInput('pants', 'Pants colour'), select('pantsPattern', 'Pattern', B.PATTERNS), colorInput('pantsAccent', 'Pattern colour', 'pants'), colorInput('shoes', 'Shoe colour'), check('belt', 'Belt')]),
      group('Extras', [select('back', 'On the back', ['none', 'backpack', 'cape']), colorInput('backColor', 'Back colour'), tri]),
      h('div', { class: 'editor-actions' },
        o.randomize ? h('button', { type: 'button', class: 'btn', onclick: () => { o.apply(randomLook()); o.rerender && o.rerender(); }, text: 'Randomise' }) : null,
        h('button', { type: 'button', class: 'btn ghost', onclick: () => o.reset(), text: 'Reset' }))));
  }

  /* ======================= camera: drag to orbit, wheel / pinch to zoom ======================= */
  (function cameraGestures() {
    const pts = new Map();
    let pinch = 0;
    canvas.addEventListener('pointerdown', (e) => {
      if (st.view === 'home') return;
      canvas.setPointerCapture(e.pointerId);
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      pinch = 0;
    });
    const end = (e) => { pts.delete(e.pointerId); pinch = 0; };
    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointercancel', end);
    canvas.addEventListener('pointermove', (e) => {
      const p = pts.get(e.pointerId);
      if (!p) return;
      const dx = e.clientX - p.x, dy = e.clientY - p.y;
      p.x = e.clientX; p.y = e.clientY;
      if (st.view === 'player' && !st.free && (Math.abs(dx) + Math.abs(dy)) > 0) setFree(true);
      if (st.view === 'lab' && !stage.rig.user) stage.rig.grab();
      const u = stage.rig.user;
      if (!u) return;
      if (pts.size === 1) {
        u.yaw -= dx * 0.006;
        u.pitch = clamp(u.pitch + dy * 0.005, -0.2, 1.4);
        lab.auto = lab.auto && st.view !== 'lab';
        if (st.view === 'lab' && $('labAuto')) $('labAuto').checked = false;
      } else if (pts.size === 2) {
        const a = [...pts.values()], d = Math.hypot(a[0].x - a[1].x, a[0].y - a[1].y);
        if (pinch) u.dist = clamp(u.dist * (pinch / d), 4, 3500);
        pinch = d;
      }
    });
    canvas.addEventListener('wheel', (e) => {
      if (st.view === 'home') return;
      e.preventDefault();
      if (st.view === 'player' && !st.free) setFree(true);
      const u = stage.rig.user;
      if (u) u.dist = clamp(u.dist * Math.exp(e.deltaY * 0.0011), 4, 3500);
    }, { passive: false });
  })();

  /* keyboard */
  document.addEventListener('keydown', (e) => {
    if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (st.view === 'player') {
      const plain = !e.target || e.target === document.body || e.target === canvas;
      if (e.key === ' ' && plain) { e.preventDefault(); director.setPaused(!director.paused); }
      else if (e.key === 'ArrowRight') director.next();
      else if (e.key === 'ArrowLeft') director.prev();
      else if (e.key === 'Escape') {
        if (st.drawer) closeDrawer();
        else if (!$('end').hidden) $('end').hidden = true;
      } else if (e.key === 'f' || e.key === 'F') setFree(!st.free);
    } else if (st.view === 'lab' && e.key === 'Escape') { closeLab(); goHome(); }
  });

  /* ======================= Character Lab ======================= */
  function labStage() {
    stage.reset();
    stage.look({ sky: ['#33449a', '#9bb8ff'], stars: false, fog: ['#6a7ccc', 120, 480], sun: { dir: [0.4, 0.9, 0.6], color: '#fff4e0', i: 0.95 }, hemi: { sky: '#e0e8ff', ground: '#6a6a88', i: 0.95 }, shadow: 30 });
    return stage.ground({ kind: 'tile', size: 260 });
  }
  function labDefault() {
    return { outfit: 'casual', shirt: '#e24b4b', shirtPattern: 'stripes', pants: '#2f4f8f', pantsPattern: 'solid', hair: 'short', hairColor: '#4a3020', emblem: 'star', emblemColor: '#ffd23f', skin: '#f0c49a' };
  }
  function labThumb() {
    labStage();
    const a = new B.Actor(stage, 'thumb', { name: 'thumb', look: Object.assign(labDefault(), { shirtPattern: 'hoops', emblem: 'rocket', hat: 'cap', hatColor: '#3f6fb5' }), heading: 24 });
    stage.addActor(a);
    a.setPose('wave');
    a.emote('happy', 5);
    for (let i = 0; i < 24; i++) stage.update(1 / 30);
    stage.rig.cut([4.6, 5.0, 12.5], [0, 4.0, 0], 34);
    const url = stage.snapshot(640, 360);
    stage.reset();
    return url;
  }
  function persistLab() {
    if (!lab.actor) return;
    const l = Object.assign({}, lab.actor.look);
    if (lab.actor.override.helmet === undefined) delete l.helmet;
    B.store.set('lab.look', l);
  }
  function openLab(data) {
    director.stop();
    st.story = ui.story = null;
    setView('lab');
    setHash('lab');
    lab.floor = labStage();
    const saved = (data && data.labLook) || B.store.get('lab.look', null) || labDefault();
    lab.actor = new B.Actor(stage, 'lab', { name: 'Brick', look: saved, heading: 0 });
    lab.actor.inPlace = true;
    stage.addActor(lab.actor);
    lab.poseObj = (data && data.labPose) || {};
    lab.split = !!(data && data.labSplit);
    lab.poseName = ''; lab.gait = ''; lab.zeroG = false;
    stage.rig.cut([0, 6.2, 24], [0, 4.4, 0], 38);
    stage.rig.grab();
    buildLab();
    if (Object.keys(lab.poseObj).length) lab.actor.setPose(JSON.parse(JSON.stringify(lab.poseObj)));
    stage.update(0.05);
  }
  function closeLab() {
    lab.actor = null;
    stage.rig.release();
    stage.reset();
  }
  function labUpdate(dt) {
    if (lab.auto && stage.rig.user) stage.rig.user.yaw += dt * 0.35;
    stage.update(dt);
  }
  function section(title, kids, open) {
    return h('details', { class: 'lab-sec', open: open ? true : null }, h('summary', { text: title }), h('div', { class: 'lab-sec-body' }, kids));
  }
  function btnRow(items, onpick, current) {
    const row = h('div', { class: 'chips' });
    items.forEach((n) => {
      const b = h('button', { type: 'button', class: 'btn small', 'aria-pressed': current && current() === n ? 'true' : 'false', text: n, onclick: () => { onpick(n); [].forEach.call(row.children, (c) => c.setAttribute('aria-pressed', current && current() === c.textContent ? 'true' : 'false')); } });
      row.appendChild(b);
    });
    return row;
  }
  function buildLab() {
    const box = $('labScroll');
    box.textContent = '';
    const a = lab.actor;
    // look
    const lookHost = h('div');
    lookEditor(lookHost, {
      get: () => a.look,
      apply: (patch) => { a.setLook(patch); persistLab(); },
      reset: () => { a.override = {}; a.baseLook = Object.assign(B.defaultLook(), labDefault()); a.build(); persistLab(); buildLab(); },
      randomize: true,
      rerender: buildLab,
      helmet: () => a.override.helmet,
    });
    box.appendChild(section('Look', lookHost, true));
    // faces
    const faces = btnRow(B.EXPRESSIONS, (n) => { a.emotion = null; a.setFace(n); a.poseFace = null; }, () => a.expression);
    const emotes = btnRow(B.EMOTE_NAMES, (n) => {
      const e = B.EMOTES[n];
      a.emote(n, 3.2);
      if (e.pose) {
        a.setPose(e.pose);
        clearTimeout(lab.timer);
        lab.timer = setTimeout(() => { if (lab.actor === a) applyLabPose(); }, 3200);
      }
    });
    box.appendChild(section('Faces', [h('span', { class: 'group-label', text: 'Expressions' }), faces, h('span', { class: 'group-label', text: 'Emotions (face and body)' }), emotes]));
    // movement
    const gaits = btnRow(['stand'].concat(B.GAIT_NAMES), (n) => {
      lab.gait = n === 'stand' ? '' : n;
      a.gait = n === 'stand' ? 'walk' : n;
      a.tgtSpeed = n === 'stand' ? 0 : B.GAITS[n].ref;
    }, () => lab.gait || 'stand');
    const poses = btnRow(['none'].concat(Object.keys(B.POSES).filter((n) => n !== 'stand')), (n) => {
      lab.poseName = n === 'none' ? '' : n;
      lab.poseObj = {};
      applyLabPose();
      buildPoseEditor.refresh && buildPoseEditor.refresh();
    }, () => lab.poseName || 'none');
    const zero = h('label', { class: 'field check' }, h('input', { type: 'checkbox', checked: a.floating, onchange: (e) => (a.floating = e.target.checked) }), h('span', { text: 'Zero gravity float' }));
    box.appendChild(section('Move', [h('span', { class: 'group-label', text: 'Walking (in place)' }), gaits, zero, h('span', { class: 'group-label', text: 'Ready-made poses' }), poses]));
    // joints
    box.appendChild(section('Pose the joints', buildPoseEditor()));
    // camera
    box.appendChild(section('Camera and floor', [
      h('label', { class: 'field check' }, h('input', { id: 'labAuto', type: 'checkbox', checked: lab.auto, onchange: (e) => (lab.auto = e.target.checked) }), h('span', { text: 'Turn slowly' })),
      h('label', { class: 'field check' }, h('input', { type: 'checkbox', checked: true, onchange: (e) => (lab.floor.visible = e.target.checked) }), h('span', { text: 'Show the floor' })),
      h('button', { type: 'button', class: 'btn small', text: 'Reset camera', onclick: () => { stage.rig.release(); stage.rig.cut([0, 6.2, 24], [0, 4.4, 0], 38); stage.rig.grab(); } }),
    ]));
  }
  function applyLabPose() {
    const a = lab.actor;
    if (!a) return;
    if (Object.keys(lab.poseObj).length) a.setPose(JSON.parse(JSON.stringify(lab.poseObj)));
    else if (lab.poseName) a.setPose(lab.poseName);
    else a.setPose(null);
  }

  /* joint sliders: every joint is [x, y, z] degrees or a single bend, written straight into a pose object */
  const JOINT_DEFS = {
    sym: [['arms', 3, -180, 180, 'Arms (both)'], ['elbows', 1, 0, 160, 'Elbows'], ['legs', 3, -90, 120, 'Legs (both)'], ['knees', 1, 0, 150, 'Knees'], ['ankles', 1, -40, 40, 'Ankles']],
    split: [['rArm', 3, -180, 180, 'Right arm'], ['lArm', 3, -180, 180, 'Left arm'], ['rElbow', 1, 0, 160, 'Right elbow'], ['lElbow', 1, 0, 160, 'Left elbow'], ['rLeg', 3, -90, 120, 'Right leg'], ['lLeg', 3, -90, 120, 'Left leg'], ['rKnee', 1, 0, 150, 'Right knee'], ['lKnee', 1, 0, 150, 'Left knee']],
    body: [['waist', 3, -60, 60, 'Waist'], ['neck', 3, -70, 70, 'Neck'], ['root', 3, -90, 90, 'Whole body tilt'], ['pos', 3, -3, 3, 'Move pelvis']],
  };
  const AXES = ['pitch', 'yaw', 'roll'];
  function buildPoseEditor() {
    const host = h('div', { class: 'pose-editor' });
    const out = h('textarea', { class: 'json', readonly: true, rows: 5, 'aria-label': 'Pose as JSON', spellcheck: 'false' });
    function show() { out.value = JSON.stringify(lab.poseObj); }
    function setVal(key, n, i, v) {
      const cur = lab.poseObj[key];
      if (n === 1) lab.poseObj[key] = v;
      else {
        const arr = Array.isArray(cur) ? cur.slice() : [0, 0, 0];
        arr[i] = v;
        lab.poseObj[key] = arr;
      }
      applyLabPose();
      show();
    }
    function build() {
      host.textContent = '';
      Object.keys(lab.poseObj).forEach((k) => { if (/^[rl][A-Z]/.test(k)) lab.split = true; });
      host.appendChild(h('label', { class: 'field check' }, h('input', { type: 'checkbox', checked: lab.split, onchange: (e) => { lab.split = e.target.checked; build(); } }), h('span', { text: 'Move left and right separately' })));
      const defs = (lab.split ? JOINT_DEFS.split : JOINT_DEFS.sym).concat(JOINT_DEFS.body);
      defs.forEach((d) => {
        const key = d[0], n = d[1], cur = lab.poseObj[key], g = h('div', { class: 'joint' }, h('span', { class: 'group-label', text: d[4] }));
        for (let i = 0; i < n; i++) {
          const v = n === 1 ? +cur || 0 : (Array.isArray(cur) ? +cur[i] || 0 : 0);
          const step = key === 'pos' ? 0.05 : 1;
          const read = h('output', { text: (+v).toFixed(step < 1 ? 2 : 0) });
          g.appendChild(h('label', { class: 'slider' }, h('span', { text: n === 1 ? 'bend' : key === 'pos' ? ['x', 'y', 'z'][i] : (/arm|leg/i.test(key) ? ['up', 'swing', 'twist'][i] : AXES[i]) }),
            h('input', { type: 'range', min: d[2], max: d[3], step: step, value: v, oninput: (e) => { read.textContent = (+e.target.value).toFixed(step < 1 ? 2 : 0); setVal(key, n, i, +e.target.value); } }), read));
        }
        host.appendChild(g);
      });
      const presets = Object.keys(B.POSES).filter((k) => typeof B.POSES[k] === 'object');
      host.appendChild(h('label', { class: 'field' }, h('span', { text: 'Start from' }),
        h('select', { onchange: (e) => { const p = B.POSES[e.target.value]; lab.poseObj = p ? JSON.parse(JSON.stringify(p)) : {}; lab.poseName = ''; applyLabPose(); build(); } },
          h('option', { value: '', text: 'Blank' }), presets.map((k) => h('option', { value: k, text: cap(k) })))));
      show();
      host.appendChild(out);
      const copy = h('button', { type: 'button', class: 'btn', text: 'Copy pose JSON', onclick: () => copyText(JSON.stringify(lab.poseObj), copy) });
      host.appendChild(h('div', { class: 'editor-actions' }, copy, h('button', { type: 'button', class: 'btn ghost', text: 'Clear', onclick: () => { lab.poseObj = {}; lab.poseName = ''; applyLabPose(); build(); } })));
      host.appendChild(h('p', { class: 'note', text: 'Paste the JSON into a story script as s.pose(actor, { ... }). Angles are in degrees.' }));
    }
    build();
    buildPoseEditor.refresh = build;
    return host;
  }
  function copyText(text, btn) {
    const done = (ok) => {
      const old = btn.textContent;
      btn.textContent = ok ? 'Copied!' : 'Press Ctrl+C on the selected text';
      setTimeout(() => (btn.textContent = old), 1800);
    };
    const fallback = () => {
      const ta = h('textarea', { 'aria-hidden': 'true', style: 'position:fixed;left:-999px;top:0' });
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      let ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      ta.remove();
      done(ok);
    };
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(() => done(true), fallback);
      else fallback();
    } catch (e) { fallback(); }
  }

  /* ======================= main loop ======================= */
  let last = performance.now();
  function loop(now) {
    requestAnimationFrame(loop);
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (st.view === 'home' || document.hidden) return;
    if (st.view === 'player') director.update(dt);
    else labUpdate(dt);
    stage.render();
    ui.frame();
  }

  /* ======================= start-up ======================= */
  function route() {
    const name = location.hash.replace(/^#/, '');
    if (!name) { if (st.view !== 'home') { closeLab(); goHome(); } return; }
    if (name === 'lab') { if (st.view !== 'lab') openLab(); return; }
    const story = B.stories.find((s) => s.id === name);
    if (story && !(st.view === 'player' && st.story === story)) openStory(story, 0);
  }
  window.addEventListener('hashchange', route);

  function snapshot() {
    return {
      view: st.view, story: st.story && st.story.id, scene: Math.max(0, director.sceneIndex), names: st.names, speed: $('selSpeed').value,
      labLook: lab.actor ? lab.actor.look : null, labPose: lab.poseObj, labSplit: lab.split,
    };
  }
  function start(d) {
    d = d || {};
    buildHome();
    if (d.names === false) $('btnNames').click();
    if (d.speed) $('selSpeed').value = d.speed;
    const story = B.stories.find((s) => s.id === d.story);
    const first = () => {
      if (d.view === 'player' && story) openStory(story, d.scene || 0);
      else if (d.view === 'lab') openLab(d);
      else if (location.hash.replace(/^#/, '')) route();
      else setView('home');
      ui.fade(false);
      requestAnimationFrame(loop);
      const ready = document.fonts && document.fonts.load ? Promise.race([document.fonts.load('20px "Lilita One"'), new Promise((r) => setTimeout(r, 1500))]) : Promise.resolve();
      ready.then(() => setTimeout(runThumbs, 200));
    };
    first();
  }
  window.__blocky = { stage: stage, director: director, ui: ui, lab: lab, state: st };
  const hot = window.claude && window.claude.hot;
  if (hot && hot.snapshot) hot.snapshot(snapshot);
  if (hot && hot.ready) hot.ready(start);
  else start((hot && hot.data) || {});
})();
