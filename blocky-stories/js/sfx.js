/* sfx.js
 * Tiny procedural sound: wind, sea, rocket rumble, radio beeps, thuds, chimes.
 * Nothing is loaded from the network. Audio starts only after the viewer turns sound on.
 */
(function () {
  'use strict';
  const B = window.Blocky;
  const sfx = (B.sfx = { enabled: false, ctx: null, master: null, ambNodes: [], bufs: {} });

  function makeNoise(ctx, brown) {
    const len = ctx.sampleRate * 2, buf = ctx.createBuffer(1, len, ctx.sampleRate), d = buf.getChannelData(0);
    let last = 0;
    for (let i = 0; i < len; i++) {
      const w = Math.random() * 2 - 1;
      if (brown) { last = (last + 0.02 * w) / 1.02; d[i] = last * 3.5; } else d[i] = w;
    }
    return buf;
  }
  sfx.init = function () {
    if (sfx.ctx) return true;
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return false;
      sfx.ctx = new AC();
      sfx.master = sfx.ctx.createGain();
      sfx.master.gain.value = 0.55;
      sfx.master.connect(sfx.ctx.destination);
      sfx.bufs.white = makeNoise(sfx.ctx, false);
      sfx.bufs.brown = makeNoise(sfx.ctx, true);
      return true;
    } catch (e) {
      return false;
    }
  };
  sfx.setEnabled = function (on) {
    if (on && !sfx.init()) return false;
    sfx.enabled = on;
    if (sfx.ctx) {
      if (on && sfx.ctx.state === 'suspended') sfx.ctx.resume();
      sfx.master.gain.value = on ? 0.55 : 0;
    }
    return on;
  };

  function noiseSrc(kind, loop) {
    const s = sfx.ctx.createBufferSource();
    s.buffer = sfx.bufs[kind || 'white'];
    s.loop = !!loop;
    return s;
  }
  function env(g, t, a, peak, d) {
    g.gain.cancelScheduledValues(t);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t + a + d);
  }
  function tone(freq, dur, type, vol, slide) {
    const c = sfx.ctx, t = c.currentTime, o = c.createOscillator(), g = c.createGain();
    o.type = type || 'sine';
    o.frequency.setValueAtTime(freq, t);
    if (slide) o.frequency.exponentialRampToValueAtTime(slide, t + dur);
    env(g, t, 0.01, vol || 0.2, dur);
    o.connect(g).connect(sfx.master);
    o.start(t);
    o.stop(t + dur + 0.05);
  }
  function burst(kind, dur, vol, lo, hi, type) {
    const c = sfx.ctx, t = c.currentTime, s = noiseSrc(kind), f = c.createBiquadFilter(), g = c.createGain();
    f.type = type || 'lowpass';
    f.frequency.setValueAtTime(hi || 800, t);
    if (lo) f.frequency.exponentialRampToValueAtTime(lo, t + dur);
    env(g, t, 0.01, vol || 0.3, dur);
    s.connect(f).connect(g).connect(sfx.master);
    s.start(t);
    s.stop(t + dur + 0.1);
  }

  sfx.play = function (name, o) {
    if (!sfx.enabled || !sfx.ctx) return;
    o = o || {};
    switch (name) {
      case 'beep': tone(2525, 0.22, 'sine', 0.12); break; // radio "Quindar" style tone
      case 'beep2': tone(2525, 0.22, 'sine', 0.1); setTimeout(() => sfx.enabled && tone(2525, 0.22, 'sine', 0.1), 330); break;
      case 'radio': burst('white', 0.35, 0.12, 1800, 4200, 'bandpass'); break;
      case 'click': tone(900, 0.04, 'square', 0.08); break;
      case 'thud': burst('brown', 0.35, 0.7, 60, 220); break;
      case 'step': burst('brown', 0.12, 0.25, 80, 400); break;
      case 'whoosh': burst('white', 0.9, 0.2, 200, 3000, 'bandpass'); break;
      case 'splash': burst('white', 1.3, 0.35, 300, 2500); break;
      case 'boom': burst('brown', 1.8, 0.9, 40, 600); break;
      case 'chime': tone(880, 0.9, 'sine', 0.16); setTimeout(() => sfx.enabled && tone(1320, 1.1, 'sine', 0.12), 160); break;
      case 'cheer': for (let i = 0; i < 6; i++) setTimeout(() => sfx.enabled && burst('white', 0.5, 0.12, 900, 2600, 'bandpass'), i * 130); break;
      case 'coin': tone(1400, 0.12, 'square', 0.07); setTimeout(() => sfx.enabled && tone(1900, 0.3, 'square', 0.07), 90); break;
      case 'engine': {
        const c = sfx.ctx, t = c.currentTime, d = o.dur || 3, os = c.createOscillator(), lfo = c.createOscillator(), lg = c.createGain(), g = c.createGain(), f = c.createBiquadFilter();
        os.type = 'sawtooth'; os.frequency.value = o.freq || 62;
        lfo.frequency.value = 17; lg.gain.value = 9; lfo.connect(lg).connect(os.frequency);
        f.type = 'lowpass'; f.frequency.value = 520;
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(o.vol || 0.18, t + 0.3); g.gain.setValueAtTime(o.vol || 0.18, t + d - 0.4); g.gain.exponentialRampToValueAtTime(0.0001, t + d);
        os.connect(f).connect(g).connect(sfx.master);
        os.start(t); lfo.start(t); os.stop(t + d + 0.1); lfo.stop(t + d + 0.1);
        break;
      }
      case 'rumble': {
        const c = sfx.ctx, t = c.currentTime, d = o.dur || 6, s = noiseSrc('brown', true), f = c.createBiquadFilter(), g = c.createGain();
        f.type = 'lowpass'; f.frequency.setValueAtTime(120, t); f.frequency.exponentialRampToValueAtTime(o.top || 900, t + d * 0.7);
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(o.vol || 0.9, t + d * 0.5); g.gain.exponentialRampToValueAtTime(0.0001, t + d);
        s.connect(f).connect(g).connect(sfx.master);
        s.start(t); s.stop(t + d + 0.1);
        break;
      }
      default: break;
    }
  };

  sfx.stopAmbient = function () {
    sfx.ambNodes.forEach((n) => { try { n.stop(); } catch (e) { /* already stopped */ } });
    sfx.ambNodes = [];
  };
  sfx.ambient = function (name, vol) {
    sfx.stopAmbient();
    if (!sfx.enabled || !sfx.ctx) return;
    vol = vol == null ? 0.3 : vol;
    const c = sfx.ctx, g = c.createGain();
    g.gain.value = vol;
    g.connect(sfx.master);
    const src = (kind, ftype, freq, q) => {
      const s = noiseSrc(kind, true), f = c.createBiquadFilter();
      f.type = ftype; f.frequency.value = freq; if (q) f.Q.value = q;
      s.connect(f); s.start();
      sfx.ambNodes.push(s);
      return f;
    };
    const lfo = (rate, depth, param) => {
      const o = c.createOscillator(), lg = c.createGain();
      o.frequency.value = rate; lg.gain.value = depth;
      o.connect(lg).connect(param); o.start();
      sfx.ambNodes.push(o);
    };
    if (name === 'wind') { const f = src('white', 'bandpass', 500, 0.7); f.connect(g); lfo(0.15, 260, f.frequency); }
    else if (name === 'sea') { const f = src('brown', 'lowpass', 400); f.connect(g); lfo(0.12, 250, f.frequency); }
    else if (name === 'space') { const f = src('brown', 'lowpass', 90); f.connect(g); }
    else if (name === 'hall') { const f = src('white', 'bandpass', 700, 0.4); const g2 = c.createGain(); g2.gain.value = 0.25; f.connect(g2).connect(g); }
    else if (name === 'shop') { const f = src('brown', 'lowpass', 220); f.connect(g); }
  };
})();
