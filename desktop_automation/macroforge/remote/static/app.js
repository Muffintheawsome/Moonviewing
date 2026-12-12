/* MacroForge phone app (built for iPhone 14 Pro Max, works on any phone).
   No frameworks, no build step.  All text from the computer goes through textContent / text nodes. */
(() => {
  'use strict';

  const TOKEN_KEY = 'macroforge.token';
  const ACTIVE = ['preflight', 'countdown', 'running', 'paused', 'stopping'];
  const state = {
    token: null, connected: false, host: '', version: '', authError: '',
    tab: 'control', macroId: null,
    status: null, seq: 0, events: [], prompts: [], settings: {}, hotkeys: {},
    macros: [], spec: null, selectedId: '', run: { speed: '', repeat: 0, dry: false },
    macro: null, filter: '', shownPrompts: new Set(),
  };
  let refs = {};
  let pollTimer = null;

  /* ------------------------------------------------------------------ helpers */
  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
      else if (k === 'text') el.textContent = v;
      else if (v === true) el.setAttribute(k, '');
      else el.setAttribute(k, v);
    }
    for (const kid of kids.flat(2)) {
      if (kid === null || kid === undefined || kid === false) continue;
      el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    }
    return el;
  }
  const ICONS = {
    control: '<path d="M5 3l14 9-14 9z"/>',
    macros: '<path d="M4 6h16M4 12h16M4 18h10"/>',
    log: '<path d="M4 5h16v14H4zM8 9h8M8 13h6"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
    back: '<path d="M15 5l-7 7 7 7"/>', chev: '<path d="M9 5l7 7-7 7"/>',
  };
  function icon(name) {
    const t = document.createElement('template');
    t.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ''}</svg>`;
    return t.content.firstChild;
  }
  const $app = () => document.getElementById('app');
  const fmtTime = (s) => { s = Math.max(0, Math.round(s || 0)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
  const fmtClock = (ts) => new Date(ts * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : '');
  const isActive = () => !!state.status && ACTIVE.includes(state.status.state);

  function toast(message, kind) {
    const t = h('div', { class: 'toast ' + (kind || ''), role: 'status', text: message });
    document.body.append(t);
    setTimeout(() => t.remove(), kind === 'bad' ? 5000 : 2800);
  }

  async function api(path, opts = {}) {
    let res;
    try {
      res = await fetch(path, {
        method: opts.method || 'GET', cache: 'no-store',
        headers: { 'X-MacroForge-Token': state.token || '', 'Content-Type': 'application/json' },
        body: opts.body ? JSON.stringify(opts.body) : undefined,
      });
    } catch (e) {
      state.connected = false; applyLive();
      throw new Error('Cannot reach your computer. Is MacroForge running and are you on the same network?');
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* not JSON */ }
    if (res.status === 401 || res.status === 429) {
      if (res.status === 401) signOut((data && data.error) || 'The pairing token was not accepted.');
      throw new Error((data && data.error) || 'Not allowed.');
    }
    if (!res.ok) throw new Error((data && data.error) || `Error ${res.status}`);
    state.connected = true;
    return data;
  }
  const guard = (fn) => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message, 'bad'); } };

  /* ------------------------------------------------------------------ sheets */
  let sheetEl = null;
  function closeSheet() { if (sheetEl) { sheetEl.backdrop.remove(); sheetEl.sheet.remove(); sheetEl = null; } }
  function openSheet(title, body, { action, actionLabel } = {}) {
    closeSheet();
    const backdrop = h('div', { class: 'backdrop', onclick: closeSheet });
    const head = h('div', { class: 'sheet-head' }, h('h2', { text: title }),
      action ? h('button', { class: 'linkbtn', onclick: action, text: actionLabel || 'Done' }) : null,
      h('button', { class: 'linkbtn', onclick: closeSheet, text: action ? 'Cancel' : 'Close' }));
    const sheet = h('div', { class: 'sheet', role: 'dialog', 'aria-label': title },
      h('div', { class: 'grab' }), head, h('div', { class: 'sheet-body' }, body));
    document.body.append(backdrop, sheet);
    sheetEl = { backdrop, sheet };
    return sheet;
  }
  function askSheet(title, message, okLabel, danger) {
    return new Promise((resolve) => {
      const done = (v) => { closeSheet(); resolve(v); };
      const body = h('div', { class: 'stack' }, h('p', { text: message }),
        h('button', { class: 'btn ' + (danger ? 'stop' : 'primary'), onclick: () => done(true), text: okLabel }),
        h('button', { class: 'btn ghost', onclick: () => done(false), text: 'Cancel' }));
      openSheet(title, body);
      sheetEl.backdrop.onclick = () => done(false);
    });
  }
  function promptSheet(title, label, initial, okLabel) {
    return new Promise((resolve) => {
      const input = h('input', { type: 'text', value: initial || '', autocapitalize: 'sentences', maxlength: '120' });
      const done = (v) => { closeSheet(); resolve(v); };
      const body = h('div', { class: 'stack' }, h('div', { class: 'field' }, h('label', { text: label }), input),
        h('button', { class: 'btn primary', onclick: () => done(input.value.trim() || null), text: okLabel }));
      openSheet(title, body);
      sheetEl.backdrop.onclick = () => done(null);
      setTimeout(() => input.focus(), 150);
    });
  }

  /* ------------------------------------------------------------------ pairing */
  function signOut(message) {
    localStorage.removeItem(TOKEN_KEY);
    state.token = null; state.connected = false; state.authError = message || '';
    clearTimeout(pollTimer); closeSheet(); render();
  }
  function pairPage() {
    const input = h('input', { type: 'password', placeholder: 'Paste the pairing link or token', autocomplete: 'off',
      autocapitalize: 'off', autocorrect: 'off', spellcheck: 'false' });
    const connect = guard(async () => {
      let t = input.value.trim();
      const link = /[#&?]token=([A-Za-z0-9_-]+)/.exec(t);    // the desktop's "Copy pairing link" gives a whole URL
      if (link) t = link[1];
      if (!t) return;
      state.token = t;
      await api('/api/ping');
      localStorage.setItem(TOKEN_KEY, t);
      await start();
    });
    return h('div', { class: 'page' }, h('div', { class: 'pair' },
      h('img', { src: '/icon-180.png', alt: '' }),
      h('div', { class: 'title', text: 'Pair with your computer' }),
      h('p', { class: 'muted', text: 'On the computer open MacroForge → Settings → Phone app, then scan the QR code with the iPhone camera. Or paste the pairing link (or token) below.' }),
      state.authError ? h('div', { class: 'alert bad', text: state.authError }) : null,
      h('div', { class: 'field' }, input),
      h('button', { class: 'btn primary', onclick: connect, text: 'Connect' })));
  }

  /* ------------------------------------------------------------------ live status */
  const PILL = {
    idle: ['', 'Ready'], preflight: ['warn', 'Waiting for approval on the computer'], countdown: ['warn', 'Starting soon'],
    running: ['ok run', 'Running'], paused: ['warn', 'Paused'], stopping: ['bad', 'Stopping'],
    finished: ['ok', 'Finished'], stopped: ['warn', 'Stopped'], failed: ['bad', 'Failed'],
  };
  function applyLive() {
    const s = state.status;
    if (refs.dot) refs.dot.className = 'dot ' + (state.connected ? 'on' : 'off');
    if (refs.conn) refs.conn.textContent = state.connected ? (state.host || 'Connected') : 'Computer not reachable';
    if (!s) return;
    const active = isActive();
    if (refs.stopbar) {
      refs.stopbar.classList.toggle('show', active);
      refs.pause.textContent = s.state === 'paused' ? 'Resume' : 'Pause';
      refs.pause.disabled = s.state !== 'running' && s.state !== 'paused';
    }
    document.querySelectorAll('.page').forEach((p) => p.classList.toggle('has-stop', active));
    $app().classList.toggle('is-active', active);
    if (refs.pill) {
      const [cls, label] = PILL[s.state] || ['', s.state];
      refs.pill.className = 'pill ' + cls;
      refs.pillText.textContent = s.state === 'countdown' && s.countdown ? `Starting in ${s.countdown}` : label;
      refs.statusCard.hidden = s.state === 'idle';
      refs.name.textContent = (s.macro_name || '') + (s.dry_run ? '  (dry run)' : '');
      const known = typeof s.progress === 'number';
      refs.bar.classList.toggle('indeterminate', !known && s.state === 'running');
      refs.fill.style.width = known ? Math.round(s.progress * 100) + '%' : (s.state === 'running' ? '' : '0%');
      refs.stepline.textContent = s.steps_total
        ? `Step ${s.step || 0} of ${s.steps_total}` + (s.iterations_total ? ` · run ${s.iteration || 1} of ${s.iterations_total}` : (s.iteration ? ` · run ${s.iteration}` : ''))
        : '';
      refs.done.textContent = s.completed || 0;
      refs.elapsed.textContent = fmtTime(s.elapsed_s);
      refs.speed.textContent = cap(s.speed_mode || '—');
      refs.current.textContent = active || s.state === 'paused' ? (s.pause_reason || s.current_action || s.message || '') : (s.message || '');
      refs.start.disabled = active;
      refs.startHint.hidden = !active;
    }
    if (refs.log) renderLog();
  }

  function renderLog() {
    const box = refs.log;
    if (!box) return;
    const wasBottom = box.parentElement.scrollHeight - box.parentElement.scrollTop - box.parentElement.clientHeight < 80;
    box.replaceChildren(...state.events.filter((e) => e.kind !== 'action' || state.showSteps).slice(-200).map((e) =>
      h('div', {}, h('time', { text: fmtClock(e.ts) }), h('span', { class: e.level === 'warn' ? 'warn' : e.level === 'error' ? 'error' : '', text: e.message || e.kind }))));
    if (!state.events.length) box.append(h('div', { class: 'empty', text: 'Nothing has happened yet.' }));
    if (wasBottom) box.parentElement.scrollTop = box.parentElement.scrollHeight;
  }

  function handlePrompts() {
    for (const p of state.prompts) {
      if (state.shownPrompts.has(p.id)) continue;
      state.shownPrompts.add(p.id);
      const answer = guard(async (ok) => { await api(`/api/prompts/${p.id}`, { method: 'POST', body: { ok } }); closeSheet(); });
      openSheet(p.title || 'Confirmation needed', h('div', { class: 'stack' },
        h('p', { text: p.message }),
        p.details && p.details.length ? h('ul', {}, p.details.map((d) => h('li', { text: d }))) : null,
        h('button', { class: 'btn go', onclick: () => answer(true), text: 'Approve' }),
        h('button', { class: 'btn stop', onclick: () => answer(false), text: 'Decline' })));
    }
    // close the sheet if the question was answered on the computer
    if (sheetEl && !state.prompts.length && sheetEl.sheet.getAttribute('aria-label') === 'Confirmation needed') closeSheet();
  }

  async function poll() {
    clearTimeout(pollTimer);
    if (!state.token) return;
    try {
      const r = await api(`/api/status?since=${state.seq}`);
      state.status = r.status; state.settings = r.settings; state.hotkeys = r.hotkeys; state.prompts = r.prompts;
      for (const e of r.events) {
        state.seq = Math.max(state.seq, e.seq);
        state.events.push(e);
        if (!state.primed) continue;          // the first poll only catches up on history
        if (e.kind === 'notify' || e.kind === 'finished') toast(e.message, e.level === 'error' ? 'bad' : e.level === 'warn' ? '' : 'ok');
      }
      state.primed = true;
      if (state.events.length > 400) state.events.splice(0, state.events.length - 400);
      applyLive(); handlePrompts();
    } catch (e) { applyLive(); }
    if (!document.hidden && state.token) pollTimer = setTimeout(poll, isActive() ? 600 : 1800);
  }
  document.addEventListener('visibilitychange', () => { if (!document.hidden && state.token) poll(); });

  /* ------------------------------------------------------------------ run controls */
  const runMacro = guard(async (id, dry) => {
    if (!id) { toast('Choose a macro first.', 'bad'); return; }
    const body = { macro_id: id, dry_run: !!dry };
    if (state.run.speed) body.speed_mode = state.run.speed;
    if (state.run.repeat > 0) body.repeat_count = state.run.repeat;
    await api('/api/run', { method: 'POST', body });
    toast(dry ? 'Dry run started – nothing will be clicked.' : 'Started. A countdown runs on the computer first.', 'ok');
    state.tab = 'control'; state.macroId = null; render(); poll();
  });
  const stopNow = guard(async () => { await api('/api/stop', { method: 'POST' }); poll(); });
  const pauseResume = guard(async () => {
    await api(state.status && state.status.state === 'paused' ? '/api/resume' : '/api/pause', { method: 'POST' }); poll();
  });

  /* ------------------------------------------------------------------ Control tab */
  function seg(options, current, onPick) {
    return h('div', { class: 'seg', role: 'group' }, options.map(([v, label]) =>
      h('button', { class: v === current ? 'on' : '', 'aria-pressed': String(v === current), text: label, onclick: (ev) => {
        ev.currentTarget.parentElement.querySelectorAll('button').forEach((b) => { b.classList.remove('on'); b.setAttribute('aria-pressed', 'false'); });
        ev.currentTarget.classList.add('on'); ev.currentTarget.setAttribute('aria-pressed', 'true'); onPick(v);
      } })));
  }
  function toggle(checked, onChange, label) {
    return h('label', { class: 'switch', 'aria-label': label || 'toggle' },
      h('input', { type: 'checkbox', checked: checked, onchange: (e) => onChange(e.target.checked) }), h('span'));
  }
  function header(title, withConn) {
    refs.dot = h('span', { class: 'dot ' + (state.connected ? 'on' : 'off') });
    refs.conn = h('span', { text: state.connected ? (state.host || 'Connected') : 'Connecting…' });
    return [h('div', { class: 'title', text: title }), withConn ? h('div', { class: 'subtitle' }, refs.dot, refs.conn) : null];
  }
  const speeds = () => (state.spec ? state.spec.speeds.map((s) => [s.id, s.label]) : [['normal', 'Normal']]);

  function controlPage() {
    const page = h('div', { class: 'page' }, header('Control', true));
    const macro = state.macros.find((m) => m.id === state.selectedId);
    if (macro && !state.run.speed) state.run.speed = macro.speed_mode;

    // --- live status card
    refs.pillText = h('span');
    refs.pill = h('span', { class: 'pill' }, h('i'), refs.pillText);
    refs.name = h('div', { class: 'big-name' });
    refs.fill = h('div'); refs.bar = h('div', { class: 'bar' }, refs.fill);
    refs.stepline = h('div', { class: 'muted small' });
    refs.done = h('b'); refs.elapsed = h('b'); refs.speed = h('b');
    refs.current = h('div', { class: 'current mono' });
    refs.statusCard = h('div', { class: 'card', hidden: true }, refs.pill, refs.name, refs.bar, refs.stepline,
      h('div', { class: 'stats' },
        h('div', { class: 'stat' }, refs.done, h('span', { text: 'Done' })),
        h('div', { class: 'stat' }, refs.elapsed, h('span', { text: 'Elapsed' })),
        h('div', { class: 'stat' }, refs.speed, h('span', { text: 'Speed' }))),
      refs.current);

    // --- run card
    const select = h('select', { 'aria-label': 'Macro', onchange: (e) => {
      state.selectedId = e.target.value;
      const m = state.macros.find((x) => x.id === state.selectedId);
      state.run.speed = m ? m.speed_mode : '';
      render();
    } }, state.macros.length ? state.macros.map((m) => h('option', { value: m.id, text: `${m.name}  (${m.action_count})`, selected: m.id === state.selectedId }))
      : h('option', { value: '', text: 'No macros yet' }));
    const rep = h('input', { type: 'number', min: '0', max: '100000', value: String(state.run.repeat), inputmode: 'numeric', 'aria-label': 'Repeat count',
      onchange: (e) => { state.run.repeat = Math.max(0, parseInt(e.target.value || '0', 10) || 0); e.target.value = state.run.repeat; } });
    const bump = (d) => () => { state.run.repeat = Math.max(0, state.run.repeat + d); rep.value = state.run.repeat; };
    refs.start = h('button', { class: 'btn go idle-only', onclick: () => runMacro(state.selectedId, state.run.dry), text: '\u25B6\uFE0E  START AUTOMATION' });
    refs.startHint = h('div', { class: 'small muted', hidden: true, text: 'A macro is already running. Use STOP below to end it.' });

    page.append(refs.statusCard,
      h('div', { class: 'card idle-only' }, h('h3', { text: 'Run' }),
        h('div', { class: 'field' }, h('label', { text: 'Macro' }), select),
        h('div', { class: 'field' }, h('label', { text: 'Speed' }), seg(speeds(), state.run.speed || 'normal', (v) => { state.run.speed = v; })),
        h('div', { class: 'field' }, h('label', { text: 'Repeat (0 = as saved in the macro)' }),
          h('div', { class: 'stepper' }, h('button', { onclick: bump(-1), 'aria-label': 'Fewer', text: '−' }), rep,
            h('button', { onclick: bump(1), 'aria-label': 'More', text: '+' }))),
        h('div', { class: 'row' }, h('div', { class: 'grow' }, h('div', { text: 'Dry run' }), h('div', { class: 'small muted', text: 'Simulate only – nothing is clicked or typed' })),
          toggle(state.run.dry, (v) => { state.run.dry = v; }, 'Dry run'))),
      refs.start, refs.startHint);
    return page;
  }

  /* ------------------------------------------------------------------ Macros tab */
  async function loadMacros() {
    const r = await api('/api/macros');
    state.macros = r.macros;
    if (!state.macros.find((m) => m.id === state.selectedId)) state.selectedId = state.macros.length ? state.macros[0].id : '';
  }
  function macrosPage() {
    const list = h('div');
    const draw = () => {
      const q = state.filter.toLowerCase();
      const items = state.macros.filter((m) => !q || m.name.toLowerCase().includes(q));
      list.replaceChildren(...(items.length ? items.map((m) => h('button', { class: 'item', onclick: () => openMacro(m.id) },
        h('span', { class: 'ico', text: '⚡' }),
        h('span', { class: 'grow' }, h('div', { class: 't', text: m.name }), h('div', { class: 'small muted', text: `${m.action_count} actions · ${cap(m.speed_mode)}` })),
        h('span', { class: 'chev' }, icon('chev')))) : [h('div', { class: 'empty', text: state.macros.length ? 'No macros match.' : 'No macros yet. Tap “New macro”.' })]));
    };
    const search = h('input', { type: 'text', class: 'search', placeholder: 'Search macros', value: state.filter, 'aria-label': 'Search',
      oninput: (e) => { state.filter = e.target.value; draw(); } });
    draw();
    return h('div', {}, h('div', { class: 'page' }, header('Macros', true), search, list),
      h('button', { class: 'fab', text: '＋ New macro', onclick: guard(async () => {
        const name = await promptSheet('New macro', 'Name', '', 'Create');
        if (!name) return;
        const r = await api('/api/macros', { method: 'POST', body: { name } });
        await loadMacros(); openMacro(r.macro.id);
      }) }));
  }

  /* ------------------------------------------------------------------ Macro editor page */
  const openMacro = guard(async (id) => {
    state.macro = await api(`/api/macros/${id}`);
    state.macroId = id; render();
  });
  const applyOp = guard(async (body) => {
    const r = await api(`/api/macros/${state.macroId}/ops`, { method: 'POST', body });
    state.macro = r;
    if (r.problems && r.problems.length) toast('Saved, but: ' + r.problems[0], 'bad');
    const keep = document.querySelector('.page.pushed');
    const top = keep ? keep.scrollTop : 0;
    render();
    const again = document.querySelector('.page.pushed');
    if (again) again.scrollTop = top;
  });
  const saveMeta = guard(async (body) => {
    state.macro = await api(`/api/macros/${state.macroId}/meta`, { method: 'POST', body });
    await loadMacros();
  });

  function macroPage() {
    const d = state.macro, m = d.macro, running = isActive() && state.status.macro_id === m.id;
    const r = m.settings.repeat;
    const name = h('input', { type: 'text', value: m.name, maxlength: '120', 'aria-label': 'Macro name', onchange: (e) => saveMeta({ name: e.target.value }) });
    const desc = h('textarea', { 'aria-label': 'Description', placeholder: 'What does this macro do?', onchange: (e) => saveMeta({ description: e.target.value }) });
    desc.value = m.description || '';
    const rep = (key, label, type, extra) => h('div', { class: 'field' }, h('label', { text: label }),
      h('input', { type: 'number', value: String(r[key]), min: '0', step: type === 'float' ? '0.1' : '1', inputmode: 'decimal',
        onchange: (e) => saveMeta({ repeat: { [key]: type === 'float' ? parseFloat(e.target.value || '0') : parseInt(e.target.value || '0', 10) } }) }),
      extra ? h('div', { class: 'hint', text: extra }) : null);
    const modeSelect = h('select', { 'aria-label': 'Repeat mode', onchange: (e) => saveMeta({ repeat: { mode: e.target.value } }) },
      [['count', 'Repeat a number of times'], ['duration', 'Repeat for a set time'], ['infinite', 'Repeat until stopped']]
        .map(([v, l]) => h('option', { value: v, text: l, selected: r.mode === v })));
    const rows = d.rows.map((row) => actionRow(row, running));
    const errors = d.issues.filter((i) => i.level === 'error'), warns = d.issues.filter((i) => i.level === 'warning');
    const page = h('div', { class: 'page pushed' + (isActive() ? ' has-stop' : '') },
      h('div', { class: 'topbar' }, h('button', { class: 'linkbtn', onclick: () => { state.macroId = null; state.macro = null; render(); } }, icon('back'), ' Macros'),
        h('div', { class: 'grow' }), h('button', { class: 'linkbtn danger', text: 'Delete', onclick: guard(async () => {
          if (!(await askSheet('Delete macro?', `“${m.name}” will be moved to the trash on your computer (kept for 30 days).`, 'Delete macro', true))) return;
          await api(`/api/macros/${m.id}`, { method: 'DELETE' }); state.macroId = null; state.macro = null;
          await loadMacros(); render();
        }) })),
      h('div', { class: 'field' }, name), h('div', { class: 'field' }, desc),
      errors.length ? h('div', { class: 'alert bad' }, h('b', { text: 'Fix before running' }), h('ul', {}, errors.slice(0, 5).map((i) => h('li', { text: i.text })))) : null,
      d.risks.length ? h('div', { class: 'alert' }, h('b', { text: 'Safety review on the computer' }),
        h('div', { class: 'small', text: 'This macro will ask for approval on the computer before it runs:' }), h('ul', {}, d.risks.slice(0, 4).map((i) => h('li', { text: i.text })))) : null,
      running ? h('div', { class: 'alert', text: 'This macro is running. Stop it to edit.' }) : null,
      h('div', { class: 'btns' },
        h('button', { class: 'btn go small', disabled: !!errors.length || isActive(), text: '\u25B6\uFE0E Run', onclick: () => { state.selectedId = m.id; state.run.speed = m.settings.speed_mode; runMacro(m.id, false); } }),
        h('button', { class: 'btn small', disabled: !!errors.length || isActive(), text: 'Dry run', onclick: () => { state.selectedId = m.id; runMacro(m.id, true); } })),
      h('div', { class: 'card', style: null },
        h('h3', { text: 'Settings' }),
        h('div', { class: 'field' }, h('label', { text: 'Speed' }), seg(speeds(), m.settings.speed_mode, (v) => saveMeta({ speed_mode: v }))),
        h('div', { class: 'field' }, h('label', { text: 'Repeat' }), modeSelect),
        r.mode === 'count' ? rep('count', 'Times', 'int') : null,
        r.mode !== 'count' ? rep('max_duration_s', 'Maximum duration (seconds)', 'int', r.mode === 'infinite' ? 'Required unless unbounded runs are allowed on the computer.' : null) : null,
        rep('delay_between_s', 'Delay between repetitions (seconds)', 'float'),
        h('div', { class: 'field' }, h('label', { text: 'If an action fails' }),
          seg([['stop', 'Stop'], ['continue', 'Skip it']], m.settings.on_error, (v) => saveMeta({ on_error: v })))),
      h('div', { class: 'cat', text: `Actions (${m.actions.length})` }),
      rows.length ? rows : h('div', { class: 'empty', text: 'No actions yet.' }),
      h('button', { class: 'btn primary', disabled: running, text: '＋ Add action', onclick: () => addSheet(null) }),
      h('div', { class: 'stack' }, h('button', { class: 'btn ghost', text: 'Duplicate macro', onclick: guard(async () => {
        const r2 = await api(`/api/macros/${m.id}/duplicate`, { method: 'POST' }); await loadMacros(); state.macro = r2; render();
      }) })));
    return page;
  }

  function actionRow(row, locked) {
    const spec = specOf(row.type);
    const marker = row.marker === 'middle' || row.marker === 'close';
    return h('button', { class: 'item d' + Math.min(row.depth || 0, 4) + (row.enabled ? '' : ' off') + (marker ? ' marker' : '') + (row.problems.length ? ' bad' : ''),
      disabled: locked, onclick: () => actionSheet(row, spec), 'aria-label': row.summary },
      h('span', { class: 'ico', text: row.icon }),
      h('span', { class: 'grow' }, h('div', { class: 't', text: row.summary }),
        row.note ? h('div', { class: 'small muted ellipsis', text: row.note }) : null,
        row.problems.length ? h('div', { class: 'small', text: '⚠ ' + row.problems[0] }) : null),
      row.confirm ? h('span', { class: 'badge warn', text: 'ASKS' }) : null,
      h('span', { class: 'chev' }, icon('chev')));
  }
  const specOf = (type) => (state.spec ? state.spec.actions.find((a) => a.type === type) : null);

  function addSheet(afterId) {
    const body = h('div');
    const add = guard(async (type, params) => { closeSheet(); await applyOp({ op: 'add', type, after_id: afterId, params }); });
    body.append(h('div', { class: 'cat', text: 'Quick add' }),
      state.spec.presets.map((p) => h('button', { class: 'item', onclick: () => add(p.type, p.params) }, h('span', { class: 'grow', text: p.label }))));
    for (const cat of state.spec.categories) {
      const items = state.spec.actions.filter((a) => a.category === cat && a.block !== 'close' && !(a.block === 'middle' && false));
      if (!items.length) continue;
      body.append(h('div', { class: 'cat', text: cat }), items.map((a) => h('button', { class: 'item', onclick: () => add(a.type) },
        h('span', { class: 'ico', text: a.icon }), h('span', { class: 'grow' }, h('div', { text: a.label }), h('div', { class: 'small muted', text: a.description })))));
    }
    openSheet('Add action', body);
  }

  /* ----- action editing sheet (form generated from the action's spec) */
  function visible(field, draft) {
    if (!field.show_if) return true;
    return field.show_if[1].includes(draft[field.show_if[0]]);
  }
  function fieldControl(f, draft, rerender) {
    const set = (v) => { draft[f.name] = v; };
    if (f.kind === 'bool') return h('div', { class: 'row' }, h('div', { class: 'grow', text: f.label }), toggle(!!draft[f.name], (v) => { set(v); rerender(); }, f.label));
    if (f.kind === 'choice') {
      if (f.choices.length <= 3) return h('div', { class: 'field' }, h('label', { text: f.label }), seg(f.choices, draft[f.name], (v) => { set(v); rerender(); }));
      return h('div', { class: 'field' }, h('label', { text: f.label }), h('select', { onchange: (e) => { set(e.target.value); rerender(); } },
        f.choices.map(([v, l]) => h('option', { value: v, text: l, selected: draft[f.name] === v }))));
    }
    if (f.kind === 'multiline') {
      const t = h('textarea', { 'aria-label': f.label, oninput: (e) => set(e.target.value), autocapitalize: 'off', autocorrect: 'off', spellcheck: 'false' });
      t.value = draft[f.name] == null ? '' : draft[f.name];
      return h('div', { class: 'field' }, h('label', { text: f.label }), t, f.help ? h('div', { class: 'hint', text: f.help }) : null);
    }
    if (['int', 'float', 'coord'].includes(f.kind)) {
      const inp = h('input', { type: 'number', step: f.kind === 'int' ? '1' : 'any', 'aria-label': f.label,
        min: f.min === null ? null : String(f.min), max: f.max === null ? null : String(f.max),
        oninput: (e) => { const v = e.target.value; set(v === '' ? '' : Number(v)); } });
      inp.value = draft[f.name] == null ? '' : draft[f.name];
      return h('div', { class: 'field' }, h('label', { text: f.label + (f.suffix ? ` (${f.suffix.trim()})` : '') }), inp, f.help ? h('div', { class: 'hint', text: f.help }) : null);
    }
    const ro = f.kind === 'image';
    const inp = h('input', { type: 'text', 'aria-label': f.label, readonly: ro, autocapitalize: 'off', autocorrect: 'off', spellcheck: 'false',
      oninput: (e) => set(e.target.value) });
    inp.value = draft[f.name] == null ? '' : draft[f.name];
    return h('div', { class: 'field' }, h('label', { text: f.label }), inp,
      ro ? h('div', { class: 'hint', text: 'Images are captured on the computer.' }) : (f.help ? h('div', { class: 'hint', text: f.help }) : null));
  }

  function actionSheet(row, spec) {
    const action = state.macro.macro.actions.find((a) => a.id === row.id);
    if (!action) return;
    if (['launch_app', 'open_url', 'open_app'].includes(row.type)) {
      openSheet(row.label, h('div', { class: 'stack' }, h('p', { text: row.summary }),
        h('p', { class: 'muted', text: 'Steps that open websites, apps or programs can only be created, changed or removed on the computer – a safeguard in case this phone is lost.' })));
      return;
    }
    const draft = JSON.parse(JSON.stringify(action.params));
    const common = { note: action.note || '', delay: action.delay_after_ms == null ? '' : action.delay_after_ms, confirm: !!action.confirm, enabled: action.enabled !== false };
    const form = h('div');
    const fields = spec ? spec.fields : [];
    const draw = () => {
      form.replaceChildren(
        spec ? h('p', { class: 'muted small', text: spec.description }) : null,
        ...fields.filter((f) => visible(f, draft)).map((f) => fieldControl(f, draft, draw)),
        h('div', { class: 'cat', text: 'For every action' }),
        h('div', { class: 'row' }, h('div', { class: 'grow', text: 'Enabled' }), toggle(common.enabled, (v) => { common.enabled = v; }, 'Enabled')),
        h('div', { class: 'row' }, h('div', { class: 'grow' }, h('div', { text: 'Ask me before this step' }), h('div', { class: 'small muted', text: 'Approve on the phone or the computer' })),
          toggle(common.confirm, (v) => { common.confirm = v; }, 'Ask before')),
        h('div', { class: 'field' }, h('label', { text: 'Pause after this action (ms, empty = speed mode default)' }),
          h('input', { type: 'number', min: '0', value: String(common.delay), inputmode: 'numeric', oninput: (e) => { common.delay = e.target.value; } })),
        h('div', { class: 'field' }, h('label', { text: 'Note' }), h('input', { type: 'text', value: common.note, maxlength: '500', oninput: (e) => { common.note = e.target.value; } })));
    };
    draw();
    const isMarker = row.marker === 'middle' || row.marker === 'close';
    const save = guard(async () => {
      const body = { op: 'update', id: row.id, params: draft, note: common.note, confirm: common.confirm, enabled: common.enabled,
        delay_after_ms: common.delay === '' ? null : parseInt(common.delay, 10) };
      closeSheet(); await applyOp(body);
    });
    const tools = h('div', { class: 'stack' },
      h('div', { class: 'btns' },
        !isMarker ? h('button', { class: 'btn small', text: '▲ Move up', onclick: () => { closeSheet(); applyOp({ op: 'move', id: row.id, delta: -1 }); } }) : null,
        !isMarker ? h('button', { class: 'btn small', text: '▼ Move down', onclick: () => { closeSheet(); applyOp({ op: 'move', id: row.id, delta: 1 }); } }) : null),
      h('div', { class: 'btns' },
        h('button', { class: 'btn small', text: 'Add below…', onclick: () => { closeSheet(); addSheet(row.id); } }),
        !isMarker ? h('button', { class: 'btn small', text: 'Duplicate', onclick: () => { closeSheet(); applyOp({ op: 'duplicate', id: row.id }); } }) : null),
      h('button', { class: 'btn stop small', text: 'Delete action', onclick: () => { closeSheet(); applyOp({ op: 'delete', id: row.id }); } }));
    openSheet(row.label, h('div', {}, form, h('div', { class: 'cat', text: 'Arrange' }), tools), { action: save, actionLabel: 'Save' });
  }

  /* ------------------------------------------------------------------ Activity tab */
  function activityPage() {
    refs.log = h('div', { class: 'log' });
    const page = h('div', { class: 'page' }, header('Activity', true),
      h('div', { class: 'row' }, h('div', { class: 'grow' }, h('div', { text: 'Show every step' }), h('div', { class: 'small muted', text: 'Off = only important events' })),
        toggle(!!state.showSteps, (v) => { state.showSteps = v; renderLog(); }, 'Show every step')),
      refs.log);
    setTimeout(renderLog, 0);
    return page;
  }

  /* ------------------------------------------------------------------ Settings tab */
  function settingsPage() {
    const s = state.settings;
    let timer = null;
    const send = (key, v) => { s[key] = v; clearTimeout(timer); timer = setTimeout(guard(async () => { await api('/api/settings', { method: 'POST', body: { [key]: v } }); }), 400); };
    const slider = (key, label, min, max, step, fmt) => {
      const out = h('span', { class: 'muted', text: fmt(s[key] == null ? min : s[key]) });
      const inp = h('input', { type: 'range', min: String(min), max: String(max), step: String(step), 'aria-label': label,
        oninput: (e) => { out.textContent = fmt(+e.target.value); send(key, +e.target.value); } });
      inp.value = s[key] == null ? min : s[key];
      return h('div', { class: 'field' }, h('label', {}, label + ': ', out), inp);
    };
    const hk = state.hotkeys || {};
    // pynput notation ("<ctrl>+<alt>+s") -> something a person reads ("Ctrl + Alt + S")
    const pretty = (combo, fallback) => String(combo || fallback).replace(/[<>]/g, '').split('+').filter(Boolean)
      .map((k) => (k.length === 1 ? k.toUpperCase() : cap(k))).join(' + ');
    return h('div', { class: 'page' }, header('Settings', true),
      h('div', { class: 'card' }, h('h3', { text: 'Speed' }),
        slider('mouse_speed_pct', 'Mouse speed', 25, 400, 5, (v) => v + '%'),
        slider('typing_speed_pct', 'Typing speed', 25, 400, 5, (v) => v + '%'),
        slider('execution_delay_ms', 'Extra pause between actions', 0, 2000, 50, (v) => v + ' ms'),
        h('div', { class: 'small muted', text: 'These sliders apply to every macro, on top of its speed mode.' })),
      h('div', { class: 'card' }, h('h3', { text: 'Emergency stop' }),
        h('p', { text: 'The big red STOP button appears at the bottom whenever something is running, on every screen.' }),
        h('p', { class: 'small muted', text: `On the computer: ${pretty(hk.stop, 'ctrl+alt+s')} stops everything instantly; ${pretty(hk.pause, 'ctrl+alt+p')} pauses and resumes.` + (state.settings.failsafe_corner ? ' Slamming the mouse into a screen corner also stops it.' : '') })),
      h('div', { class: 'card' }, h('h3', { text: 'Add to Home Screen' }),
        h('p', { class: 'small', text: 'In Safari tap the Share button, then “Add to Home Screen”. MacroForge then opens full-screen like an app.' })),
      h('div', { class: 'card' }, h('h3', { text: 'Connection' }),
        h('div', { class: 'row' }, h('div', { class: 'grow', text: 'Computer' }), h('span', { class: 'muted', text: state.host || '—' })),
        h('div', { class: 'row' }, h('div', { class: 'grow', text: 'Version' }), h('span', { class: 'muted', text: state.version || '—' })),
        h('div', { class: 'small muted', text: 'Traffic on your Wi-Fi is not encrypted. Use this on a network you trust, or over a VPN.' })),
      h('button', { class: 'btn ghost', text: 'Disconnect this phone', onclick: () => signOut('') }));
  }

  /* ------------------------------------------------------------------ shell */
  function render() {
    refs = {};
    const root = $app();
    root.replaceChildren();
    if (!state.token) { root.append(pairPage()); return; }
    let page;
    if (state.macroId && state.macro) page = macroPage();
    else if (state.tab === 'macros') page = macrosPage();
    else if (state.tab === 'log') page = activityPage();
    else if (state.tab === 'settings') page = settingsPage();
    else page = controlPage();
    refs.stopbar = h('div', { class: 'stopbar', role: 'region', 'aria-label': 'Emergency controls' },
      refs.pause = h('button', { class: 'btn warn', text: 'Pause', onclick: pauseResume }),
      h('button', { class: 'btn stop', text: '■  STOP', onclick: stopNow }));
    const tabs = [['control', 'Control'], ['macros', 'Macros'], ['log', 'Activity'], ['settings', 'Settings']];
    const bar = h('nav', { class: 'tabbar', 'aria-label': 'Sections' }, tabs.map(([id, label]) =>
      h('button', { class: 'tab' + (state.tab === id && !state.macroId ? ' on' : ''), 'aria-current': state.tab === id && !state.macroId ? 'page' : null,
        onclick: () => { state.tab = id; state.macroId = null; state.macro = null; render(); } }, icon(id), h('span', { text: label }))));
    root.append(page, refs.stopbar, bar);
    applyLive();
  }

  async function start() {
    const ping = await api('/api/ping');
    state.host = ping.host; state.version = ping.version;
    const [spec] = await Promise.all([api('/api/spec'), loadMacros()]);
    state.spec = spec;
    render(); poll();
  }

  function offlinePage(message) {
    return h('div', { class: 'page' }, h('div', { class: 'pair' }, h('img', { src: '/icon-180.png', alt: '' }),
      h('div', { class: 'title', text: 'Cannot reach your computer' }),
      h('p', { class: 'muted', text: message }),
      h('p', { class: 'small muted', text: 'Make sure MacroForge is running on the computer, \u201CPhone app\u201D is enabled in its Settings, and this phone is on the same Wi-Fi.' }),
      h('button', { class: 'btn primary', text: 'Try again', onclick: () => boot() })));
  }

  async function boot() {
    clearTimeout(pollTimer);
    const m = /[#&]token=([^&]+)/.exec(location.hash);
    if (m) { state.token = decodeURIComponent(m[1]); history.replaceState(null, '', location.pathname); }
    else if (!state.token) state.token = localStorage.getItem(TOKEN_KEY);
    if (!state.token) { render(); return; }
    try { await start(); localStorage.setItem(TOKEN_KEY, state.token); }
    catch (e) {
      if (!state.token) return;                  // wrong token: signOut() already showed the pairing page
      $app().replaceChildren(offlinePage(e.message));
      pollTimer = setTimeout(boot, 5000);
    }
  }
  window.addEventListener('hashchange', () => { if (/[#&]token=/.test(location.hash)) boot(); });
  boot();
})();
