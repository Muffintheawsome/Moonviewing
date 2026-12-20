const { chromium } = require('playwright');
const fs = require('fs');
const THREE_LOCAL = '/tmp/claude-0/s/693406363988/scratchpad/tools/node_modules/three/build/three.min.js';
const ROOT = 'file:///home/user/Moonviewing/blocky-stories/index.html';
const STORY = process.argv[2] || 'apollo13';
(async () => {
  const b = await chromium.launch({ args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'] });
  const ctx = await b.newContext({ viewport:{width:640,height:360}, deviceScaleFactor:1 });
  await ctx.route('**/cdnjs.cloudflare.com/**/three.min.js', r=>r.fulfill({path:THREE_LOCAL,contentType:'application/javascript'}));
  await ctx.route(/fonts\.(googleapis|gstatic)\.com/, r=>r.abort());
  const p = await ctx.newPage();
  p.on('pageerror', e=>console.log('PAGEERR', e.message));
  await p.goto(ROOT);
  await p.waitForTimeout(2500);
  const lines = await p.evaluate((storyId) => {
    const B = window.Blocky, d = window.__blocky.director;
    const story = B.stories.find(s=>s.id===storyId);
    d.autoNext = false;
    d.open(story, 0);
    d.update(1/60); d.update(1/60);            // force startScene so d.ctx exists
    const proto = Object.getPrototypeOf(d.ctx);
    const rec = [];
    const oN = proto.narrate, oS = proto.say;
    proto.narrate = function (text, o) {
      o = o || {};
      rec.push({ scene: d.sceneIndex, kind: o.kind === 'quote' ? 'quote' : 'narrate', who: o.who || null, cast: null, text: text });
      o.dur = 0.08; return oN.call(this, text, o);
    };
    proto.say = function (actor, text, o) {
      o = o || {};
      rec.push({ scene: d.sceneIndex, kind: 'say', who: actor.name, cast: actor.castId || actor.id, text: text, mood: o.mood || null });
      o.dur = 0.08; return oS.call(this, actor, text, o);
    };
    d.speed = 20;
    for (let i = 0; i < story.scenes.length; i++) {
      d.goScene(i);
      let guard = 0;
      while (d.state !== 'ended' && d.state !== 'finished' && guard++ < 4000) d.update(0.05);
    }
    return rec;
  }, STORY);
  fs.writeFileSync('/tmp/claude-0/s/693406363988/scratchpad/vid/lines_'+STORY+'.json', JSON.stringify(lines,null,1));
  const byScene = {};
  lines.forEach(l=>{ byScene[l.scene]=(byScene[l.scene]||0)+1; });
  console.log(STORY, 'lines:', lines.length, 'per scene:', JSON.stringify(byScene));
  console.log('speakers:', JSON.stringify([...new Set(lines.filter(l=>l.kind==='say').map(l=>l.cast+'='+l.who))]));
  console.log('quote whos:', JSON.stringify([...new Set(lines.filter(l=>l.kind==='quote').map(l=>l.who))]));
  await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
