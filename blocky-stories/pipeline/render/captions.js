const { chromium } = require('playwright');
const fs = require('fs');
const SC = '/tmp/claude-0/s/693406363988/scratchpad';
const NAME = process.argv[2] || 'apollo13';
(async () => {
  const edl = JSON.parse(fs.readFileSync(`${SC}/edl_${NAME}.json`, 'utf8'));
  const dir = `${SC}/vid/caps_${NAME}`;
  fs.rmSync(dir, { recursive:true, force:true }); fs.mkdirSync(dir, { recursive:true });
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport:{width:1080,height:460}, deviceScaleFactor:1 });
  const p = await ctx.newPage();
  await p.setContent(`<!doctype html><html><head>
  <link href="https://fonts.googleapis.com/css2?family=Lilita+One&family=Rubik:wght@500;700&display=swap" rel="stylesheet">
  <style>
    html,body{margin:0;background:transparent;height:460px;}
    #c{display:flex;align-items:flex-start;justify-content:center;height:460px;padding:0 54px;box-sizing:border-box;}
    .t{font:700 60px/1.22 Rubik,system-ui,sans-serif;color:#fff;text-align:center;
       text-shadow:0 5px 0 rgba(0,0,0,.92),0 0 26px rgba(0,0,0,.95),0 0 60px rgba(0,0,0,.7);
       -webkit-text-stroke:2.5px rgba(0,0,0,.55);}
    .who{display:block;font:700 30px/1.3 Rubik,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#ffc83d;margin-bottom:12px;-webkit-text-stroke:0;}
    em{font-style:normal;color:#ffd96b;}
  </style></head><body><div id="c"><div class="t" id="t"></div></div></body></html>`, { waitUntil:'load' });
  try { await p.evaluate(()=>document.fonts.ready); } catch(e){}
  await p.waitForTimeout(900);

  for (let i = 0; i < edl.beats.length; i++) {
    const bt = edl.beats[i];
    if (!bt.text) continue;
    const who = bt.voice && bt.voice !== 'narrator' ? ({swigert:'Jack Swigert',lovell:'Jim Lovell',lousma:'Houston',armstrong:'Neil Armstrong',aldrin:'Buzz Aldrin',duke:'Houston',collins:'Michael Collins',wilbur:'Wilbur Wright',orville:'Orville Wright'})[bt.voice] : null;
    // emphasise the numbers / key nouns a little
    let base = bt.text.trim().replace(/^["\u201c]+/, '').replace(/["\u201d]+$/, '');
    let html = base.replace(/(thirty-eight degrees|successful failure|mailbox|oxygen tank|two days|far side of the Moon|boulders|one small step|twelve seconds|Twelve seconds|a hundred and twenty feet|wind tunnel|fifty-nine seconds|a minute of fuel)/g, '<em>$1</em>');
    if (who) html = `"${html}"`;
    await p.evaluate(({ html, who }) => {
      document.getElementById('t').innerHTML = (who ? `<span class="who">${who}</span>` : '') + html;
    }, { html, who });
    await p.waitForTimeout(40);
    fs.writeFileSync(`${dir}/${String(i).padStart(2,'0')}.png`, await p.screenshot({ omitBackground:true }));
  }
  // title card
  await p.setViewportSize({ width:1080, height:1920 });
  await p.setContent(`<!doctype html><html><head>
  <link href="https://fonts.googleapis.com/css2?family=Lilita+One&family=Rubik:wght@500;700&display=swap" rel="stylesheet">
  <style>html,body{margin:0;background:transparent;height:1920px}
  .w{height:1920px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px}
  h1{margin:0;font:400 170px/0.95 'Lilita One',sans-serif;color:#fff;letter-spacing:.01em;
     text-shadow:0 9px 0 rgba(0,0,0,.9),0 0 70px rgba(0,0,0,.9)}
  .k{font:700 40px/1 Rubik,sans-serif;letter-spacing:.34em;text-transform:uppercase;color:#ff8a4c;
     text-shadow:0 4px 0 rgba(0,0,0,.9),0 0 30px rgba(0,0,0,.9)}
  .s{font:700 44px/1.3 Rubik,sans-serif;color:#fff;opacity:.95;text-shadow:0 4px 0 rgba(0,0,0,.9)}
  </style></head><body><div class="w"><span class="k">${edl.kicker}</span><h1>${edl.title}</h1><span class="s">A true story</span></div></body></html>`, { waitUntil:'load' });
  try { await p.evaluate(()=>document.fonts.ready); } catch(e){}
  await p.waitForTimeout(900);
  fs.writeFileSync(`${dir}/title.png`, await p.screenshot({ omitBackground:true }));
  console.log('captions written');
  await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
