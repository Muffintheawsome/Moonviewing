const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const THREE_LOCAL = '/tmp/claude-0/s/693406363988/scratchpad/tools/node_modules/three/build/three.min.js';
const ROOT = 'file:///home/user/Moonviewing/blocky-stories/index.html';
const SC = '/tmp/claude-0/s/693406363988/scratchpad';
const NAME = process.argv[2] || 'apollo13';
const FPS = 24, W = 1280, H = 720;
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
  await p.addStyleTag({ content: `.hud-top,.controls,#drawer,#toast,.caption,#bubbles,.card-overlay,.stamp,#end{display:none!important}` });
  await p.evaluate(() => { window.requestAnimationFrame = () => 0; window.__blocky.state.names = false; });

  const t0 = Date.now(); let f = 0;
  for (let i = 0; i < edl.beats.length; i++) {
    const bt = edl.beats[i];
    const n = Math.round(bt.dur * FPS);
    await p.evaluate(({ sc, at }) => {
      const d = window.__blocky.director;
      d.clearScene(); d.stage.reset();
      d.startScene(sc, true); d.beginRoutine(); d.simulate(at);
    }, { sc: bt.scene, at: bt.at });
    for (let k = 0; k < n; k++) {
      await p.evaluate(({ fps }) => { const d = window.__blocky.director; d.step(1/fps); d.stage.render(); }, { fps: FPS });
      fs.writeFileSync(path.join(dir, String(f++).padStart(5,'0') + '.jpg'), await p.screenshot({ type:'jpeg', quality:92 }));
    }
    console.log(`  beat ${i} s${bt.scene}@${bt.at} -> ${n} frames (${f} total)`);
  }
  console.log(`DONE ${f} frames = ${(f/FPS).toFixed(1)}s video in ${((Date.now()-t0)/1000/60).toFixed(1)} min`);
  await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
