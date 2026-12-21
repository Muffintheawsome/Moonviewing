const { chromium } = require('playwright');
const fs = require('fs');
const THREE_LOCAL = '/tmp/claude-0/s/693406363988/scratchpad/tools/node_modules/three/build/three.min.js';
const ROOT = 'file:///home/user/Moonviewing/blocky-stories/index.html';
const SC = '/tmp/claude-0/s/693406363988/scratchpad';
const NAME = process.argv[2];
const HIDE = `.hud-top,.controls,#drawer,#toast,.caption,#bubbles,.card-overlay,.stamp,#end,#fade{display:none!important}`;
(async () => {
  const edl = JSON.parse(fs.readFileSync(`${SC}/edl_${NAME}.json`,'utf8'));
  const b = await chromium.launch({ args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--hide-scrollbars'] });
  const ctx = await b.newContext({ viewport:{width:540,height:960}, deviceScaleFactor:1 });
  await ctx.route('**/cdnjs.cloudflare.com/**/three.min.js', r=>r.fulfill({path:THREE_LOCAL,contentType:'application/javascript'}));
  const p = await ctx.newPage();
  p.on('pageerror', e=>console.log('PAGEERR', e.message));
  await p.goto(ROOT + '#' + edl.story);
  await p.waitForTimeout(3200);
  await p.addStyleTag({ content: HIDE });
  await p.evaluate(()=>{ window.requestAnimationFrame=()=>0; window.__blocky.state.names=false; });
  const dir = `${SC}/vid/beats_${NAME}`;
  fs.rmSync(dir,{recursive:true,force:true}); fs.mkdirSync(dir,{recursive:true});
  for (let i=0;i<edl.beats.length;i++){
    const bt=edl.beats[i];
    const fovK = bt.fovK==null?1.35:bt.fovK, dolly = bt.dolly==null?1.0:bt.dolly;
    await p.evaluate(({sc,at,fovK,dolly,mid})=>{
      const d=window.__blocky.director, st=window.__blocky.stage;
      d.clearScene(); st.reset(); d.startScene(sc,true); d.beginRoutine(); d.simulate(at+mid);
      const cam=st.camera, rig=st.rig;
      const v=cam.position.clone().sub(rig.look);
      cam.position.copy(rig.look).add(v.multiplyScalar(dolly));
      cam.lookAt(rig.look); cam.fov=rig.fov*1.3*fovK; cam.updateProjectionMatrix();
      st.render();
    },{sc:bt.scene,at:bt.at,fovK,dolly,mid:Math.min(1.5,(bt.dur||3)/2)});
    fs.writeFileSync(`${dir}/${String(i).padStart(2,'0')}.jpg`, await p.screenshot({type:'jpeg',quality:84}));
  }
  console.log(NAME,'beats',edl.beats.length);
  await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
