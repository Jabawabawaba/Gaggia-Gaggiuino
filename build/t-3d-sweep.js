/* The 3D wiring view has to show exactly what the 2D map shows. This walks every drawing through every mode (layers,
   each wire and whole wire, each PCB socket, each part, New hardware, What stays, Electricity flow in each state, Out
   of the box, Compare) and checks the model against the drawing each time: which wires and parts are there, how
   visible each is, what is picked, how many carry current. Show the change, which in 3D is its own film, is scrubbed end
   to end and must hand the model back to the drawing when it's done.

   Needs Node with Playwright and Chromium. Build the site, serve it, then run:
     cd build && python3 site.py && (cd ../site && python3 -m http.server 8764 &)
     node t-3d-sweep.js [http://localhost:8764] [drawing 0-8]
   It should end with "bad 0". Not part of the site: site.py skips t-* files. */
const { chromium } = require('playwright');
const PROFS = [
  { model: 'E24', volts: '120', path: 'CW' }, { model: 'CP', volts: '120', path: 'SI' }, { model: 'GC', volts: '120', path: 'SI' },
  { model: 'GC', volts: '230', path: 'SI' }, { model: 'CP', volts: '230', path: 'CW' }, { model: 'GC', volts: '120', path: 'CW' },
  { model: 'GC', volts: '230', path: 'CW' }, { model: 'E24', volts: '120', path: 'CW', shelly: true }, { model: 'CP', volts: '230', path: 'CW', shelly: true },
  { model: 'E24', volts: '120', path: 'CW', tof: true }, { model: 'GC', volts: '120', path: 'SI', tof: true }];
(async () => {
  const BASE = /^https?:|^file:/.test(process.argv[2] || '') ? process.argv[2].replace(/\/$/, '') : 'http://localhost:8764', ix = /^\d+$/.test(process.argv[2] || '') ? process.argv[2] : process.argv[3];
  const only = ix != null ? [PROFS[+ix]] : PROFS;
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  let total = 0, badTotal = 0;
  for (const prof of only) {
    const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
    const p = await ctx.newPage();
    const errs = [];
    p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
    p.on('pageerror', e => errs.push('PAGEERR ' + e.message + ' ' + (e.stack || '').split('\n')[1]));
    await p.addInitScript(([prof]) => { try { localStorage.setItem('gaggia-machine-v1', prof); } catch (e) {} }, [JSON.stringify(prof)]);
    await p.goto(BASE + '/wiring.html');
    await p.waitForSelector('#mapsec:not([hidden])');
    await p.click('[data-m3d="1"]');
    await p.waitForSelector('#m3d canvas');
    await p.waitForTimeout(900);
    await p.evaluate(() => {
      window.__chk = function (tag) {
        const h = document.getElementById('m3d'), api = h.__w3d; api.sync(); const d = api.view._dbg();
        const root = document.querySelector('#mscroll svg'), stage = root.classList.contains('stage'), fac = root.classList.contains('fac'), bad = [];
        function eff(el) { let o = 1; for (let e = el; e && e.nodeType === 1; e = e.parentNode) { const cs = getComputedStyle(e); if (cs.display === 'none') return 0; o *= parseFloat(cs.opacity); if (e === root) break; } return o; }
        const seen = {}; let nw = 0, np = 0;
        root.querySelectorAll('.run,.frun').forEach(g => { const id = g.getAttribute('data-run'); const set = stage ? (g.parentNode.classList.contains('st-fw') ? 'F' : 'T') : (fac || g.classList.contains('frun') || g.classList.contains('fw') ? 'F' : 'T'); const k = set + ':' + id; seen[k] = 1; const o = d.WR[k]; if (!o) { bad.push('no3d ' + k); return; } const e = eff(g.querySelector('.wire')); if (e > .3) nw++; if (Math.abs(o.opT - e) > .02) bad.push('op ' + k + ' ' + o.opT.toFixed(2) + ' vs ' + e.toFixed(2));
          const sel = g.classList.contains('sel'); if (!!(o.st && o.st.sel) !== sel) bad.push('sel ' + k); });
        Object.keys(d.WR).forEach(k => { if (!seen[k] && k[0] !== 'S' && d.WR[k].opT > .01) bad.push('extra ' + k); });
        const sk = {}; root.querySelectorAll('.stk').forEach(q => { const k = 'S:' + q.getAttribute('data-part'); sk[k] = 1; const o = d.WR[k]; if (!o) bad.push('no3d ' + k); else if (Math.abs(o.opT - eff(q)) > .02) bad.push('op ' + k); });
        Object.keys(d.WR).forEach(k => { if (k[0] === 'S' && !sk[k] && d.WR[k].opT > .01) bad.push('extra ' + k); });
        const ps = {}, psel = {}; root.querySelectorAll('.part,.fpart').forEach(g => { const id = g.getAttribute('data-part'); ps[id] = Math.max(ps[id] || 0, eff(g)); if (g.classList.contains('sel')) psel[id] = 1; });
        Object.keys(ps).forEach(id => { const o = d.P[id]; if (!o) bad.push('nopart ' + id); else { if (ps[id] > .3) np++; if (Math.abs(o.opT - ps[id]) > .02) bad.push('pop ' + id + ' ' + o.opT.toFixed(2) + ' vs ' + ps[id].toFixed(2)); if (!!o.sel !== !!psel[id]) bad.push('psel ' + id); } });
        Object.keys(d.P).forEach(id => { const o = d.P[id]; if (!(id in ps) && !o.d.of && !o.d.tie && o.opT > .01 && !(o.d.ctx && Math.abs(o.opT - (o.d.cop || .22)) < .01)) bad.push('extra part ' + id); });
        /* a zip tie shows exactly as strongly as the strongest wire it holds */
        Object.keys(d.P).forEach(id => { const o = d.P[id]; if (!o.d.tie) return; let m = 0; Object.keys(d.WR).forEach(k => { const w = d.WR[k]; if (w.w.ties && w.w.ties.indexOf(id) >= 0) m = Math.max(m, w.opT); }); if (Math.abs(o.opT - m) > .02) bad.push('tie ' + id + ' ' + o.opT.toFixed(2) + ' vs ' + m.toFixed(2)); });
        // followers: the stock fuse on the boiler and the pump's fuse show exactly when the drawing shows them
        Object.keys(d.P).forEach(id => { const o = d.P[id]; if (!o.d.of) return; let best = 0; root.querySelectorAll('.part[data-part="' + o.d.of + '"]').forEach(g => { const q = g.querySelector(o.d.q); if (q) best = Math.max(best, eff(q)); }); if (Math.abs(o.opT - best) > .02) bad.push('follower ' + id + ' ' + o.opT + ' vs ' + best); });
        return { tag, bad, nw, np };
      };
    });
    const res = []; const chk = async tag => { const r = await p.evaluate(t => window.__chk(t), tag); res.push(r); return r; };
    const key = await p.evaluate(() => document.querySelector('#mscroll svg').getAttribute('data-map'));
    await chk('all');
    // layers
    const layers = await p.$$eval('#mchips [data-mlayer]', bs => bs.map(b => b.getAttribute('data-mlayer')));
    for (const l of layers) { await p.evaluate(l => document.querySelector('#mchips [data-mlayer="' + l + '"]').click(), l); await chk('layer ' + l); }
    // wire colors
    await p.evaluate(() => document.querySelector('[data-wc="draw"]').click()); await chk('wcol'); await p.evaluate(() => document.querySelector('[data-wc="sys"]').click());
    // every wire in the picker
    const opts = await p.$$eval('#m-wire option', os => os.map(o => o.value).filter(Boolean));
    for (const v of opts) { await p.selectOption('#m-wire', v); await chk('wire ' + v); }
    await p.evaluate(() => { const c = document.querySelector('[data-mclear]'); if (c) c.click(); });
    // sockets
    const js = await p.$$eval('#mjchips [data-mj]', bs => bs.map(b => b.getAttribute('data-mj')));
    for (const j of js) { await p.evaluate(j => document.querySelector('#mjchips [data-mj="' + j + '"]').click(), j); await chk('J ' + j); }
    await p.evaluate(() => { const c = document.querySelector('[data-mclear]'); if (c) c.click(); });
    // parts
    const parts = await p.$$eval('#mscroll .part', gs => gs.map(g => g.getAttribute('data-part')));
    for (const id of parts) { await p.evaluate(id => { const g = document.querySelector('#mscroll .part[data-part="' + id + '"]'); (g.querySelector('.phit') || g).dispatchEvent(new MouseEvent('click', { bubbles: true })); }, id); await chk('part ' + id); }
    await p.evaluate(() => { const c = document.querySelector('[data-mclear]'); if (c) c.click(); });
    // new hardware, what stays, flow
    for (const id of ['m-nhw', 'm-stw', 'm-flow']) {
      const vis = await p.evaluate(id => { const e = document.getElementById(id); return e && !e.hidden; }, id); if (!vis) continue;
      await p.evaluate(id => document.getElementById(id).click(), id); await p.waitForTimeout(60); await chk(id);
      if (id === 'm-flow') { const ms = await p.$$eval('#mflow [data-mfm]', bs => bs.map(b => b.getAttribute('data-mfm'))); for (const m of ms) { await p.evaluate(m => document.querySelector('#mflow [data-mfm="' + m + '"]').click(), m); await p.waitForTimeout(40); const r = await chk('flow ' + m);
          const fl = await p.evaluate(() => { const d = document.getElementById('m3d').__w3d.view._dbg(), st = d.state; const cur = [...document.querySelectorAll('#mscroll .ecur')].filter(g => g.classList.contains('run') || g.classList.contains('frun')).length; const f3 = Object.keys(st.wires).filter(k => st.wires[k].flow).length; const pulses = document.querySelectorAll('#mscroll .epulse').length, live = st.live ? st.live().length : 0; return { cur, f3, pulses, live }; });
          if (fl.cur !== fl.f3) r.bad.push('flow count ' + JSON.stringify(fl)); r.flow = fl; } }
      await p.evaluate(id => document.getElementById(id).click(), id); await p.waitForTimeout(40);
      if (id === 'm-stw') await p.evaluate(() => { const b = document.querySelector('[data-mview="mine"]'); if (b && !b.closest('[hidden]')) b.click(); });
    }
    // out of the box
    const hasBox = await p.evaluate(() => { const b = document.querySelector('[data-mview="box"]'); return !!b && !b.closest('[hidden]'); });
    if (hasBox) {
      await p.evaluate(() => document.querySelector('[data-mview="box"]').click()); await chk('box');
      const fo = await p.$$eval('#m-wire option', os => os.map(o => o.value).filter(Boolean));
      for (const v of fo) { await p.selectOption('#m-wire', v); await chk('fwire ' + v); }
      await p.evaluate(() => { const c = document.querySelector('[data-mclear]'); if (c) c.click(); });
      await p.evaluate(() => document.getElementById('m-stw').click()); await chk('box stw'); await p.evaluate(() => document.getElementById('m-stw').click());
      const fv = await p.evaluate(() => { const e = document.getElementById('m-flow'); return e && !e.hidden; });
      if (fv) { await p.evaluate(() => document.getElementById('m-flow').click()); await chk('box flow'); await p.evaluate(() => document.getElementById('m-flow').click()); }
      // compare three factory wires at three points each
      for (const v of [fo[0], fo[Math.floor(fo.length / 2)], fo[fo.length - 1]]) {
        await p.selectOption('#m-wire', v); await p.evaluate(() => document.querySelector('[data-mcmp]').click()); await p.waitForTimeout(120);
        await p.evaluate(() => document.querySelector('[data-cmpv="box"]').click()); await chk('cmp ' + v + ' box');
        await p.evaluate(() => { const A = document.getElementById('ma-scrub'); A.value = 450; A.dispatchEvent(new Event('input', { bubbles: true })); }); await chk('cmp ' + v + ' mid');
        await p.evaluate(() => document.querySelector('[data-cmpv="after"]').click()); await chk('cmp ' + v + ' after');
        await p.evaluate(() => document.getElementById('cmp-close').click());
      }
      await p.evaluate(() => { const c = document.querySelector('[data-mclear]'); if (c) c.click(); });
      // the change: in 3D it's its own film (wiring-3d-film.js), not a mirror of the 2D stage. Scrub it end to end: no
      // errors, wires part-drawn on the way, and Back to the map hands the model back to the drawing
      await p.evaluate(() => document.getElementById('m-play').click());
      await p.waitForFunction(() => window.W3DFilm && W3DFilm.last && !document.getElementById('mctl').hidden, null, { timeout: 20000 });
      await p.evaluate(() => document.getElementById('ma-pause').click());
      let parts = 0, nerr = errs.length;
      for (let i = 0; i <= 40; i++) {
        parts += await p.evaluate(i => {
          const A = document.getElementById('ma-scrub'); A.value = i * 25; A.dispatchEvent(new Event('input', { bubbles: true }));
          const v = document.getElementById('m3d').__w3d.view._dbg(); let n = 0;
          for (const k in v.WR) { const o = v.WR[k], c = o.mesh.geometry.drawRange.count; if (o.op > .012 && isFinite(c) && c > 0 && c < o.mesh.geometry.index.count) n++; }
          return n;
        }, i);
      }
      res.push({ tag: 'film ' + parts + ' part-drawn', bad: (parts ? [] : ['no wire was ever part-drawn']).concat(errs.length > nerr ? ['errors while scrubbing'] : []), nw: 0, np: 0 });
      await p.evaluate(() => document.getElementById('ma-skip').click()); await p.waitForTimeout(80);
      await p.evaluate(() => document.getElementById('ma-done').click()); await p.waitForTimeout(80); await chk('after play');
    }
    const bad = res.filter(r => r.bad.length);
    total += res.length; badTotal += bad.length;
    console.log(key, JSON.stringify(prof), 'states', res.length, 'bad', bad.length, errs.length ? 'ERRORS ' + errs.slice(0, 4).join(' | ') : '');
    bad.slice(0, 6).forEach(r => console.log('   ', r.tag, r.bad.slice(0, 5).join('; ')));
    const fl = res.filter(r => r.flow).map(r => r.tag.replace('flow ', '') + ':' + r.flow.cur + '/' + r.flow.pulses + '/' + r.flow.live).join(' '); if (fl) console.log('    flow cur/pulses/live now:', fl);
    await ctx.close();
  }
  console.log('TOTAL states', total, 'bad', badTotal);
  await b.close();
  process.exit(badTotal ? 1 : 0);
})();
