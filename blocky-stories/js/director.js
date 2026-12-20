/* director.js
 * Runs a story: scene setup, the script generator, tasks, transitions and the
 * command API (`s`) that story scripts use to cast actors, move the camera,
 * narrate, walk, pose, animate props and trigger effects.
 */
(function () {
  'use strict';
  const B = window.Blocky, T = THREE, R = B.RAD;

  const NOOP_UI = {
    fade() {}, card() {}, cardHide() {}, caption() { return 0; }, captionClear() {},
    bubble() { return { remove() {} }; }, stamp() {}, frame() {}, sceneChanged() {}, storyEnded() {},
    clearScene() {}, playState() {}, error() {},
  };
  const GAIT_SPEED = { walk: 4.4, trudge: 3.2, run: 11, moon: 6, march: 4.4 };

  B.readTime = function (text, base) {
    const words = String(text).trim().split(/\s+/).length;
    return B.clamp((base == null ? 1.3 : base) + words * 0.36, 2.4, 16);
  };

  /* ======================= scene command API ======================= */
  class Ctx {
    constructor(director, story, scene) {
      this.d = director;
      this.stage = director.stage;
      this.story = story;
      this.scene = scene;
      this.cam = director.stage.rig;
      this.fx = director.stage.fx;
      this.printsOn = false;
      this.ambience = null;
    }
    get t() { return this.d.sceneTime; }
    task(o) {
      const t = new B.Task(o);
      this.d.tasks.push(t);
      return t;
    }

    /* ----- world ----- */
    env(o) { this.stage.look(o); }
    add(obj, o) {
      o = o || {};
      if (o.pos) B.toVec(o.pos, obj.position);
      if (o.rot) obj.rotation.set(o.rot[0] * R, o.rot[1] * R, o.rot[2] * R);
      if (o.scale) obj.scale.setScalar(o.scale);
      this.stage.add(obj, o.parent);
      return obj;
    }
    cast(id, o) {
      o = o || {};
      const def = this.story.cast[id];
      if (!def) throw new Error('Unknown cast member: ' + id);
      const override = (B.store.get('cast.' + this.story.id, {}) || {})[id] || {};
      const look = Object.assign({}, def.look, o.look);
      const a = new B.Actor(this.stage, o.as || id, { name: def.name, look: look, override: override, heading: o.heading || 0 });
      a.castId = id;
      const p = o.pos || [0, 0];
      a.root.position.set(p[0], p.length > 2 ? p[1] : 0, p.length > 2 ? p[2] : p[1]);
      a.printsOn = this.printsOn;
      a.role = def.role || '';
      if (o.pose) a.setPose(o.pose);
      if (o.face) a.setFace(o.face);
      if (o.gait) a.gait = o.gait;
      if (o.float) a.floating = true;
      this.stage.addActor(a);
      return a;
    }
    actor(id) { return this.stage.actors.get(id); }
    onUpdate(fn) { this.stage.updaters.push(fn); }
    footprints(color) {
      this.stage.enablePrints(color);
      this.printsOn = true;
      this.stage.actors.forEach((a) => (a.printsOn = true));
    }
    emit(o) { this.fx.emit(o); }
    emitter(o) { return this.fx.emitter(o); }

    /* ----- camera ----- */
    cut(pos, look, fov) { this.cam.cut(pos, look, fov); }
    camTo(pos, look, dur, o) {
      o = o || {};
      const rig = this.cam;
      const p1 = B.toVec(pos).clone(), l1 = B.toVec(look).clone();
      let p0, l0, f0;
      return this.task({
        dur: dur, easeFn: B.ease[o.ease || 'inOut'] || B.ease.inOut,
        start: () => { rig.mode = 'static'; p0 = rig.pos.clone(); l0 = rig.look.clone(); f0 = rig.fov; },
        update: (k) => {
          rig.pos.lerpVectors(p0, p1, k);
          rig.look.lerpVectors(l0, l1, k);
          if (o.fov) rig.fov = B.lerp(f0, o.fov, k);
        },
      });
    }
    follow(target, o) { this.cam.follow(target, o); }
    orbit(center, o) { this.cam.orbit(center, o); }
    shake(a, d) { this.cam.shake(a, d); }

    /* ----- words ----- */
    narrate(text, o) {
      o = o || {};
      const id = this.d.ui.caption({ text: text, who: o.who, kind: o.kind || 'narration' });
      const dur = o.dur || B.readTime(text);
      return this.task({ dur: dur, end: () => { if (!o.keep) this.d.ui.captionClear(id); }, onCancel: () => this.d.ui.captionClear(id) });
    }
    quote(text, who, o) { return this.narrate(text, Object.assign({ who: who, kind: 'quote' }, o)); }
    say(actor, text, o) {
      o = o || {};
      const h = this.d.ui.bubble(actor, text, o);
      actor.talking = true;
      const dur = o.dur || B.readTime(text, 1.0);
      if (o.mood) actor.emote(o.mood, dur + 0.3);
      return this.task({
        dur: dur,
        end: () => { h.remove(); actor.talking = false; },
        onCancel: () => { h.remove(); actor.talking = false; },
      });
    }
    stamp(text) { this.d.ui.stamp(text); }

    /* ----- actors ----- */
    walkTo(actor, p, o) { return this.walkPath(actor, [p], o); }
    walkPath(actor, pts, o) {
      o = o || {};
      const gait = o.gait || 'walk';
      const speed = o.speed || GAIT_SPEED[gait] || 4.4;
      const targets = pts.map((p) => B.toVec(p).clone());
      let i = 0;
      const face = o.face;
      return this.task({
        start: () => { actor.gait = gait; actor.keepTurn = false; },
        step: (dt) => {
          if (i >= targets.length) return true;
          const tg = targets[i], pos = actor.root.position;
          const dx = tg.x - pos.x, dz = tg.z - pos.z, dist = Math.hypot(dx, dz);
          const last = i === targets.length - 1;
          if (dist < (last ? 0.2 : 0.7)) {
            i++;
            if (i >= targets.length) {
              actor.tgtSpeed = 0;
              if (face != null) actor.wantHeading = typeof face === 'number' ? face * R : Math.atan2(B.toVec(face).x - pos.x, B.toVec(face).z - pos.z);
              return true;
            }
            return false;
          }
          actor.wantHeading = Math.atan2(dx, dz);
          const turn = Math.abs(B.angleDiff(actor.heading, actor.wantHeading));
          let sp = speed * (turn > 1.0 ? 0.1 : 1);
          if (last) sp *= Math.max(0.3, Math.min(1, dist / 2));
          actor.tgtSpeed = sp;
          return false;
        },
        end: () => { actor.tgtSpeed = 0; },
        onCancel: () => { actor.tgtSpeed = 0; },
      });
    }
    turn(actor, to, o) {
      o = o || {};
      let want;
      if (typeof to === 'number') want = to * R;
      else {
        const v = B.toVec(to);
        want = Math.atan2(v.x - actor.root.position.x, v.z - actor.root.position.z);
      }
      return this.task({
        dur: o.dur || 0,
        start: () => { actor.wantHeading = want; actor.keepTurn = true; },
        step: () => Math.abs(B.angleDiff(actor.heading, want)) < 0.04 && !(o.dur > 0),
        end: () => { actor.keepTurn = false; actor.wantHeading = null; },
      });
    }
    pose(actor, name, o) {
      o = o || {};
      actor.setPose(name, o);
      const ov = actor.overlay;
      return this.task({
        dur: o.dur || 0,
        step: () => !o.dur,
        end: () => { if (o.dur && o.release !== false && actor.overlay === ov) actor.setPose(null, { blend: o.blend }); },
      });
    }
    /* Show an emotion: the face changes and the body reacts for `dur` seconds. */
    emote(actor, name, o) {
      o = o || {};
      const dur = o.dur || 2.4;
      const e = B.EMOTES[name] || { face: name, pose: null };
      actor.emote(name, dur + 0.2);
      let ov = null;
      if (o.react !== false && e.pose) {
        actor.setPose(e.pose, { blend: 0.25 });
        ov = actor.overlay;
      }
      return this.task({
        dur: dur,
        end: () => { if (ov && actor.overlay === ov) actor.setPose(null, { blend: 0.4 }); },
        onCancel: () => { if (ov && actor.overlay === ov) actor.setPose(null); },
      });
    }
    face(actor, e, o) {
      o = o || {};
      const prev = actor.expression;
      actor.setFace(e);
      return this.task({ dur: o.dur || 0, step: () => !o.dur, end: () => { if (o.dur) actor.setFace(prev); } });
    }
    lookAt(actor, target) { actor.lookAt(target); }
    jump(actor, h, dur) {
      const y0 = actor.root.position.y;
      return this.task({
        dur: dur || 0.7,
        update: (p) => { actor.root.position.y = y0 + 4 * h * p * (1 - p); },
        end: () => { actor.root.position.y = y0; },
      });
    }
    hold(actor, obj, hand, offset, rot) { return actor.hold(obj, hand || 'r', offset, rot); }

    /* ----- props ----- */
    move(obj, to, dur, ease) {
      const o = obj.root || obj;
      let p0, r0, s0;
      return this.task({
        dur: dur, easeFn: B.ease[ease || 'inOut'] || B.ease.inOut,
        start: () => { p0 = o.position.clone(); r0 = o.rotation.clone(); s0 = o.scale.clone(); },
        update: (k) => {
          if (to.pos) {
            const p = B.toVec(to.pos);
            if (to.pos.length === 2) p.y = p0.y;
            o.position.lerpVectors(p0, p, k);
          }
          if (to.rot) {
            o.rotation.set(
              B.lerp(r0.x, to.rot[0] * R, k), B.lerp(r0.y, to.rot[1] * R, k), B.lerp(r0.z, to.rot[2] * R, k)
            );
          }
          if (to.scale != null) o.scale.copy(s0).lerp(new T.Vector3(to.scale, to.scale, to.scale), k);
          if (to.heading != null && obj.root) { obj.heading = B.lerp(r0.y, to.heading * R, k); }
        },
      });
    }
    anim(dur, fn, ease) {
      return this.task({ dur: dur, easeFn: ease ? B.ease[ease] : null, update: (p, dt) => fn(p, dt) });
    }
    spin(obj, axis, dps) {
      const h = { on: true, dps: dps, stop() { this.on = false; } };
      this.stage.updaters.push((dt) => { if (h.on) obj.rotation[axis] += h.dps * R * dt; });
      return h;
    }
    sfx(name, o) { if (B.sfx) B.sfx.play(name, o); }
    ambient(name, vol) { if (B.sfx) B.sfx.ambient(name, vol); }
    wait(sec) { return this.task({ dur: sec }); }
  }

  /* ======================= director ======================= */
  class Director {
    constructor(stage) {
      this.stage = stage;
      this.ui = NOOP_UI;
      this.story = null;
      this.sceneIndex = -1;
      this.pending = null;
      this.ctx = null;
      this.tasks = [];
      this.routine = null;
      this.state = 'idle';
      this.stateT = 0;
      this.sceneTime = 0;
      this.paused = false;
      this.speed = 1;
      this.autoNext = true;
    }
    get sceneCount() { return this.story ? this.story.scenes.length : 0; }

    open(story, index) {
      this.story = story;
      this.goScene(index || 0);
    }
    goScene(i) {
      if (!this.story) return;
      this.pending = B.clamp(i, 0, this.story.scenes.length - 1);
      this.state = 'fadeOut';
      this.fadeT = this.sceneIndex < 0 ? 0 : 0.45;
      this.ui.fade(true);
    }
    next() { if (this.story && this.sceneIndex < this.sceneCount - 1) this.goScene(this.sceneIndex + 1); }
    prev() { if (this.story && this.sceneIndex > 0) this.goScene(this.sceneIndex - 1); }
    restartScene() { this.goScene(this.sceneIndex); }
    setPaused(p) { this.paused = p; this.ui.playState(p); }
    stop() {
      this.clearScene();
      this.story = null;
      this.sceneIndex = -1;
      this.state = 'idle';
      this.ui.fade(false);
    }

    clearScene() {
      if (this.routine) this.routine.cancel();
      this.routine = null;
      this.tasks.length = 0;
      this.ui.clearScene();
      if (B.sfx) B.sfx.stopAmbient();
    }

    startScene(i, silent) {
      this.clearScene();
      this.stage.reset();
      const sc = this.story.scenes[i];
      this.sceneIndex = i;
      this.sceneTime = 0;
      this.ctx = new Ctx(this, this.story, sc);
      try {
        sc.setup(this.ctx);
      } catch (e) {
        console.error(e);
        this.ui.error('Could not build this scene: ' + e.message);
      }
      if (!silent) {
        this.ui.sceneChanged(i);
        this.ui.card({ n: i + 1, total: this.sceneCount, title: sc.title, when: sc.when, where: sc.where });
      }
      this.state = 'card';
      this.stateT = 0;
    }

    beginRoutine() {
      const sc = this.story.scenes[this.sceneIndex];
      try {
        this.routine = new B.Routine(sc.run, this.ctx);
      } catch (e) {
        console.error(e);
        this.ui.error('Could not start this scene: ' + e.message);
      }
      this.state = 'playing';
    }

    simulate(seconds, dt) {
      dt = dt || 1 / 30;
      for (let t = 0; t < seconds; t += dt) this.step(dt);
    }

    /* advance the simulation by dt seconds of story time */
    step(dt) {
      this.sceneTime += dt;
      if (this.routine && !this.routine.done) {
        try {
          this.routine.update(dt);
        } catch (e) {
          console.error(e);
          this.routine.done = true;
          this.ui.error('Script error: ' + e.message);
        }
      }
      for (let i = 0; i < this.tasks.length; i++) {
        this.tasks[i].tick(dt);
      }
      this.tasks = this.tasks.filter((t) => !t.done);
      this.stage.update(dt);
    }

    update(realDt) {
      realDt = Math.min(realDt, 0.05);
      if (this.state === 'idle') {
        this.stage.update(this.paused ? 0 : realDt);
        return;
      }
      if (this.state === 'fadeOut') {
        this.fadeT -= realDt;
        if (this.fadeT <= 0) {
          this.startScene(this.pending);
          this.ui.fade(false);
        }
        return;
      }
      if (this.paused) { this.stage.rig.update(0); return; }
      const dt = realDt * this.speed;
      if (this.state === 'card') {
        this.step(dt);
        this.stateT += realDt;
        if (this.stateT > 2.6) {
          this.ui.cardHide();
          this.beginRoutine();
        }
        return;
      }
      if (this.state === 'playing') {
        this.step(dt);
        if (this.routine && this.routine.done) {
          /* leftover background tasks (long walks, loops) get a short grace period, then the scene ends */
          this.tailT = (this.tailT || 0) + dt;
          if (this.tasks.length === 0 || this.tailT > 3) {
            this.state = 'ended';
            this.stateT = 0;
          }
        } else this.tailT = 0;
        return;
      }
      if (this.state === 'ended') {
        this.step(dt);
        this.stateT += realDt;
        if (this.stateT > 1.2) {
          if (this.autoNext && this.sceneIndex < this.sceneCount - 1) this.goScene(this.sceneIndex + 1);
          else {
            this.state = 'finished';
            this.ui.storyEnded(this.sceneIndex >= this.sceneCount - 1);
          }
        }
        return;
      }
      if (this.state === 'finished') this.step(dt);
    }

    /* Render a still of a scene `at` seconds in, as a data URL. Used for story cards. */
    thumbnail(story, index, at, w, h) {
      const keepUi = this.ui, keepStory = this.story;
      this.ui = NOOP_UI;
      this.story = story;
      this.startScene(index, true);
      this.beginRoutine();
      this.simulate(at);
      const url = this.stage.snapshot(w, h);
      this.clearScene();
      this.stage.reset();
      this.ui = keepUi;
      this.story = keepStory;
      this.sceneIndex = -1;
      this.state = 'idle';
      return url;
    }
  }

  B.Director = Director;
})();
