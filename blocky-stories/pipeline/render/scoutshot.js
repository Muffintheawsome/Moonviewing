const { chromium } = require('playwright');
const fs = require('fs');
const THREE_LOCAL = '/tmp/claude-0/s/693406363988/scratchpad/tools/node_modules/three/build/three.min.js';
const ROOT = 'file:///home/user/Moonviewing/blocky-stories/index.html';
const SC = '/tmp/claude-0/s/693406363988/scratchpad';
const STORY = process.argv[2], SPEC = process.argv[3], OUT = process.argv[4];
(async () => {
  const b = await chromium.launch({ args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--hide-scrollbars'] });
  const ctx = await b.newContext({ viewport:{width:1280,height:720}, deviceScaleFactor:1 });
  await ctx.route('**/cdnjs.cloudflare.com/**/three.min.js', r=>r.fulfill({path:THREE_LOCAL,contentType:'application/javascript'}));
  const p = await ctx.newPage();
  p.on('pageerror', e=>console.log('PAGEERR', e.message));
  await p.goto(ROOT + '#' + STORY);
  await p.waitForTimeout(3500);
  await p.addStyleTag({ content: `.hud-top,.controls,#drawer,#toast,.caption,#bubbles,.card-overlay{display:none!important}` });
  await p.evaluate(() => { window.requestAnimationFrame = () => 0; });
  fs.mkdirSync(`${SC}/vid/scout`, { recursive: true });
  for (const part of SPEC.split(';')) {
    const [sc, at] = part.split(',').map(Number);
    await p.evaluate(({ sc, at }) => {
      const d = window.__blocky.director;
      d.clearScene(); d.stage.reset();
      d.startScene(sc, true); d.beginRoutine(); d.simulate(at);
      d.stage.render();
    }, { sc, at });
    const f = `${SC}/vid/scout/${OUT}_s${sc}_t${String(at).padStart(3,'0')}.jpg`;
    fs.writeFileSync(f, await p.screenshot({ type:'jpeg', quality:82 }));
  }
  console.log('scouted', SPEC.split(';').length);
  await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
