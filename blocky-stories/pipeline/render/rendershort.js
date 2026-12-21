const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const THREE_LOCAL = '/tmp/claude-0/s/693406363988/scratchpad/tools/node_modules/three/build/three.min.js';
const ROOT = 'file:///home/user/Moonviewing/blocky-stories/index.html';
const SC = '/tmp/claude-0/s/693406363988/scratchpad';
const NAME = process.argv[2] || 'apollo13';
const FPS = 24, W = 1080, H = 1920;          // true vertical
const HIDE = `.hud-top,.controls,#drawer,#toast,.caption,#bubbles,.card-overlay,.stamp,#end,#fade{display:none!important}`;
(async () => {
  const edl = JSON.parse(fs.readFileSync(`${SC}/edl_${NAME}.json`, 'utf8'));
  const dir = `${SC}/vid/sframes_${NAME}`;
  fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
  const b = await chromium.launch({ args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--hide-scrollbars'] });
  const ctx = await b.newContext({ viewport:{width:W,height:H}, deviceScaleFactor:1 });
  await ctx.route('**/cdnjs.cloudflare.com/**/three.min.js', r=>r.fulfill({path:THREE_LOCAL,contentType:'application/javascript'}));
  const p = await ctx.newPage();
  p.on('pageerror', e=>console.log('PAGEERR', e.message));
  await p.goto(ROOT + '#' + edl.story);
  await p.waitForTimeout(3500);
  await p.addStyleTag({ content: HIDE });
  await p.evaluate(()=>{ window.requestAnimationFrame=()=>0; window.__blocky.state.names=false; });

  const t0 = Date.now(); let f = 0; const cuts = [];
  for (let i = 0; i < edl.beats.length; i++) {
    const bt = edl.beats[i];
    const n = Math.round(bt.dur * FPS);
    const fovK = bt.fovK == null ? 1.2 : bt.fovK;
    cuts.push(bt.t0);
    await p.evaluate(({ sc, at, shake }) => {
      const d = window.__blocky.director, st = window.__blocky.stage;
      d.clearScene(); st.reset(); d.startScene(sc, true); d.beginRoutine(); d.simulate(at);
      if (shake) st.rig.shake(shake[0], shake[1]);
    }, { sc: bt.scene, at: bt.at, shake: bt.shake || null });
    for (let k = 0; k < n; k++) {
      // dolly smoothly from 1.0 to bt.push across the shot: a true 3D push-in, no resampling
      const u = n > 1 ? k / (n - 1) : 0;
      const ease = u * u * (3 - 2 * u);
      const dolly = 1 + ((bt.push == null ? 0.95 : bt.push) - 1) * ease;
      await p.evaluate(({ fps, fovK, dolly }) => {
        const d = window.__blocky.director, st = window.__blocky.stage;
        d.step(1 / fps);
        const cam = st.camera, rig = st.rig;
        const v = cam.position.clone().sub(rig.look);
        cam.position.copy(rig.look).add(v.multiplyScalar(dolly));
        cam.lookAt(rig.look);
        cam.fov = rig.fov * 1.3 * fovK; cam.updateProjectionMatrix();
        st.render();
      }, { fps: FPS, fovK, dolly });
      fs.writeFileSync(path.join(dir, String(f++).padStart(5,'0') + '.jpg'), await p.screenshot({ type:'jpeg', quality:92 }));
    }
    console.log(`  beat ${i} s${bt.scene}@${bt.at} fov${fovK} -> ${n}f (${f})`);
  }
  fs.writeFileSync(`${SC}/vid/cuts_${NAME}.json`, JSON.stringify(cuts));
  console.log(`DONE ${f} frames = ${(f/FPS).toFixed(1)}s in ${((Date.now()-t0)/1000/60).toFixed(1)} min`);
  await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
