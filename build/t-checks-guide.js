/* The power-on checks' one-at-a-time view, in a real browser: every check of every schematic is brought up on the map
   (no script errors, the probe markers its points call for, a sane zoom, no sideways scroll), then the hand-over is
   driven by hand: Pass moves on, a typed reading moves on after its pause, the one just done sits under the new one,
   the list below agrees, Back and Go back work.
     cd build && python3 site.py && (cd ../site && python3 -m http.server 8764 &)
     node t-checks-guide.js [http://localhost:8764]
   It should end with "bad 0". Not part of the site: site.py skips t-* files. */
let pw; try { pw = require('playwright'); } catch (e) { pw = require('/opt/npm-tools/node_modules/playwright'); }
const PROFS = [
  { model: 'E24', volts: '120', path: 'CW' }, { model: 'CP', volts: '120', path: 'SI' }, { model: 'GC', volts: '120', path: 'SI' },
  { model: 'GC', volts: '230', path: 'SI' }, { model: 'CP', volts: '230', path: 'CW' }, { model: 'GC', volts: '120', path: 'CW' },
  { model: 'GC', volts: '230', path: 'CW' }, { model: 'E24', volts: '120', path: 'CW', shelly: true }, { model: 'CP', volts: '230', path: 'CW', shelly: true },
  { model: 'E24', volts: '120', path: 'CW', tof: true }, null];
(async () => {
  const BASE = (process.argv[2] || 'http://localhost:8764').replace(/\/$/, '');
  const b = await pw.chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {});
  let bad = 0, seen = 0; const say = m => { bad++; console.log('BAD ' + m); };
  for (const [pi, prof] of PROFS.entries()) {
    const phone = pi % 3 === 1;
    const ctx = await b.newContext(phone ? { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, colorScheme: 'dark' } : { viewport: { width: 1280, height: 900 } });
    const p = await ctx.newPage(), errs = [], tag = prof ? JSON.stringify(prof) : 'nothing set';
    p.on('console', m => { if (m.type() === 'error' && !/favicon|404/.test(m.text())) errs.push(m.text()); });
    p.on('pageerror', e => errs.push('PAGEERR ' + e.message));
    await p.addInitScript(([prof]) => { try { if (prof) localStorage.setItem('gaggia-machine-v1', prof); } catch (e) {} }, [prof && JSON.stringify(prof)]);
    await p.goto(BASE + '/power-on-checks.html');
    await p.waitForSelector('#g-map svg');
    const ids = await p.$$eval('[data-gmap]', a => a.map(x => x.getAttribute('data-gmap')));
    for (const id of ids) {
      const r = await p.evaluate(async id => {
        document.querySelector('[data-gmap="' + id + '"]').click();
        await new Promise(r => setTimeout(r, 30));
        const svg = document.querySelector('#g-map svg'), now = document.getElementById('g-now');
        const pr = now.querySelectorAll('.gn-probes li').length, gone = now.querySelectorAll('.gn-gone').length;
        return { cid: (now.querySelector('.cid') || {}).textContent, marks: svg.querySelectorAll('.probes .pb').length, a: svg.querySelectorAll('.probes .pb-a').length, bb: svg.querySelectorAll('.probes .pb-b').length,
          rows: pr, gone, lit: svg.querySelectorAll('.run.sel').length, measure: !!now.querySelector('[data-gv]'), tof: !!svg.querySelector('[data-run="TOF"]'),
          names: [].map.call(svg.querySelectorAll('.pb-name'), t => t.textContent), cap: document.getElementById('g-cap').textContent, sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth };
      }, id);
      seen++;
      if (r.cid !== id) say(`${tag} ${id}: the card shows ${r.cid}`);
      if (r.measure && r.rows !== 2) say(`${tag} ${id}: a measuring check without its two probe lines`);
      if (r.measure && (!r.a && !r.bb)) say(`${tag} ${id}: no probe marked at all`);
      if (r.measure && r.rows === 2 && !r.gone && (!r.a || !r.bb)) say(`${tag} ${id}: a side with no marker (${r.a} A, ${r.bb} B) and no note saying it isn't drawn`);
      if (r.sw > r.cw + 1) say(`${tag} ${id}: sideways scroll ${r.sw} > ${r.cw}`);
      if (r.tof !== !!(prof && prof.tof)) say(`${tag} ${id}: ToFnLED cable ${r.tof ? 'shown' : 'missing'}`);
    }
    /* the hand-over, on a fresh run from the top */
    await p.evaluate(() => { document.querySelector('[data-gmap]').click(); });
    const step = async () => p.evaluate(() => ({ cur: (document.querySelector('#g-now .cid') || {}).textContent, prev: (document.querySelector('#g-prev .cid') || {}).textContent || '', num: !!document.querySelector('#g-now [data-gv]') }));
    let s = await step(), moved = 0, typed = 0;
    for (let i = 0; i < 14; i++) {
      const before = s.cur;
      if (!s.num) { await p.click('#g-now [data-gpf][data-v="pass"]'); await p.waitForTimeout(750); }
      else {
        const exp = await p.$eval('#g-now [data-gexp]', e => e.textContent);
        if (/^Expect OL/.test(exp)) { await p.click('#g-now [data-gol]'); await p.waitForTimeout(750); }
        else if (/under 1/.test(exp)) { await p.fill('#g-now [data-gv]', '0.3'); typed++; await p.waitForTimeout(600); const mid = await step(); if (mid.cur !== before) say(`${tag} ${before}: moved on before the typing pause`); await p.waitForTimeout(1000); }
        else { await p.click('#g-now [data-gnav="fwd"]'); await p.waitForTimeout(200); s = await step(); continue; }
      }
      s = await step();
      if (s.cur === before) say(`${tag} ${before}: a pass didn't bring up the next check`);
      else { moved++; if (s.prev !== before) say(`${tag}: after ${before} the "just checked" card shows "${s.prev}"`); }
      const row = await p.evaluate(id => document.querySelector('[data-item="' + id + '"]').getAttribute('data-r'), before);
      if (row !== 'pass') say(`${tag} ${before}: the list row reads "${row}" after a pass on the card`);
    }
    if (!typed) say(`${tag}: no typed reading was tried`);
    const was = s.cur; await p.click('#g-prev [data-ggo]'); await p.waitForTimeout(100); s = await step();
    if (s.cur === was) say(`${tag}: Go back to it did nothing`);
    await p.click('#g-now [data-gnav="back"]'); await p.waitForTimeout(100);
    /* a fail stays put and shows its fix */
    await p.evaluate(() => { const b = [].find.call(document.querySelectorAll('[data-gmap]'), x => x.getAttribute('data-gmap') === 'd1'); b.click(); });
    await p.fill('#g-now [data-gv]', '5'); await p.waitForTimeout(1700);
    const f = await p.evaluate(() => ({ cur: document.querySelector('#g-now .cid').textContent, fix: !document.querySelector('#g-now [data-gfix]').hidden, r: document.getElementById('g-now').getAttribute('data-r') }));
    if (f.cur !== 'd1' || !f.fix || f.r !== 'fail') say(`${tag}: a failing reading on d1 gave ${JSON.stringify(f)}`);
    if (errs.length) say(`${tag}: ${errs.join(' | ')}`);
    console.log(`${tag}${phone ? ' (phone, dark)' : ''}: ${ids.length} checks shown, ${moved} hand-overs`);
    await ctx.close();
  }
  console.log(`\n${seen} checks brought up, bad ${bad}`);
  await b.close(); process.exit(bad ? 1 : 0);
})();
