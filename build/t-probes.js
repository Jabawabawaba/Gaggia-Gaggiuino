/* The power-on checks' probe points (checks-probes.js) against the site's own circuit model (flow-model.js, the
   one behind the wiring map's Electricity flow). For every schematic and every check a reader of it sees:
     - every measuring check has two sides of probe points, and each point named on the drawing is a terminal of it;
     - the wires or part the check lights are on the drawing;
     - where the model can say, the two points behave as the check expects in the switch position its tags give:
       "under 1 Ω" means joined by wire and closed contacts alone, "OL" means not joined at all, a heater or coil
       reading means the points sit across that load, "OL or over 100 Ω" means not joined by wire alone.
   What the model can't see is listed as "by the drawing only": spots that aren't terminals (bare metal, the
   ST-Link), earth on stock wiring where the factory left none, and parts the model lumps together.

   Needs Node only. From build/, after python3 wiring_map.py:
     node t-probes.js          (add -v to list every check)
   It should end with "bad 0". Not part of the site: site.py skips t-* files. */
const fs = require('fs'), path = require('path'), cp = require('child_process');
const HERE = __dirname, rd = f => fs.readFileSync(path.join(HERE, f), 'utf8');
const VERBOSE = process.argv.includes('-v');
const WD = JSON.parse(cp.execFileSync('python3', ['-c', 'import json,addons;print(json.dumps(addons.expand(json.load(open("wiring-data.json")))))'], { cwd: HERE, maxBuffer: 1 << 26 }).toString());
const WM = JSON.parse(rd('wiring-maps.json'));
const tpl = rd('checks.tpl.html');
const a = tpl.indexOf('var SECTIONS=['), b = tpl.indexOf('\n  ];', a);
if (a < 0 || b < 0) throw new Error('SECTIONS not found in checks.tpl.html');
/* the page's own pieces, run here with the model never set (an unset model hides nothing) */
const ctx = new Function('WD', `
  var VARS=WD.variants,CURV=null;
  function ids(v,res){var out=[];res.forEach(function(re){v.runs.forEach(function(r){if(re.test(r.short)&&out.indexOf(r.id)<0)out.push(r.id)})});return out.join(', ')}
  function joinp(p){return p.filter(Boolean).join(', ')}
  function okWhen(when,v){if(!when)return true;return when.split(' ').every(function(tok){return tok.split('|').some(function(a){
    if(a==='SI'||a==='CW')return v.path===a;if(a==='GC'||a==='GCP')return v.fam===a;if(a==='120'||a==='230')return String(v.volts)===a;
    if(a==='SH')return !!v.shelly;if(a==='NOSH')return !v.shelly;return true})})}
  ${tpl.slice(a, b + 5)}
  ${rd('checks-map.js')}
  ${rd('checks-probes.js')}
  ${rd('flow-sim.js')}
  ${rd('flow-model.js')}
  return {SECTIONS:SECTIONS,MAPS:MAPS,PROBES:PROBES,FLOWM:FLOWM,okWhen:okWhen};
`)(WD);
const { SECTIONS, MAPS, PROBES, FLOWM, okWhen } = ctx;
const val = (x, v) => typeof x === 'function' ? x(v) : x;

/* ---- the model's own names for the drawing's terminals ---- */
const nt = t => String(t || '').toLowerCase().replace(/\s*\([^)]*\)\s*$/, '');
function aliasSI(t, fac, gc) {
  t = String(t || '').toLowerCase();
  if ((fac.moves || []).some(l => l.toLowerCase() === t)) return 'c:' + t;
  if (t === 'pa') return 'pf:out'; if (t === 'pump') return 'pump:A'; if (t === 'pump, with f') return 'pump:B';
  const m = /^(brew|steam) sw (\d)$/.exec(t); if (m) return gc ? 'hs:' + (m[1] === 'brew' ? 'Brew ' : 'Steam ') + m[2] : m[1] + m[2];
  if (t === 'steam sw p(3-4)') return 'hs:Steam P'; if (t === 'brew sw p(1-2)') return 'hs:Brew P';
  return t;
}
function facOf(key) { let f = WM[key].fac; if (f && f.same) f = WM[f.same].fac; return f || null; }
function nameMap(v, M, fac) {
  const mp = {}, gc = v.fam === 'GC';
  v.runs.forEach(r => { if (!r.term || !M.rt[r.id]) return; [0, 1].forEach(i => { const f = v.path === 'CW' ? nt(r.term[i]) : aliasSI(r.term[i], fac, gc); (mp[M.rt[r.id][i]] = mp[M.rt[r.id][i]] || []).push(f); }); });
  return mp;
}
/* which model state a check's tags ask for; a check with no switch tag has to hold with the power switch off and on */
function modesFor(it) {
  const t = it.tags || [], on = x => t.includes(x + ' ON'), off = x => t.includes(x + ' OFF');
  if (on('Brew') && on('Steam')) return ['water'];
  if (on('Brew')) return ['brew'];
  if (on('Steam')) return ['steam'];
  if (on('Power') || off('Brew') || off('Steam')) return off('Power') ? ['off'] : on('Power') || it.id[0] === 'f' ? ['on'] : ['off', 'on'];
  if (off('Power')) return ['off'];
  return ['off', 'on'];
}
function nets(model, extra, withLoads) {
  const par = {}; const find = x => { if (!(x in par)) par[x] = x; while (par[x] !== x) { par[x] = par[par[x]]; x = par[x]; } return x; };
  const uni = (p, q) => { par[find(p)] = find(q); };
  model.runs.forEach(r => uni(r.a, r.b)); (model.joins || []).forEach(j => uni(j[0], j[1])); (model.closed || []).forEach(c => uni(c.a, c.b));
  (extra || []).forEach(e => uni(e[0], e[1]));
  if (withLoads) (model.loads || []).forEach(l => { if (withLoads === true || withLoads.includes(l.id)) uni(l.a, l.b); });
  return { find, has: x => x in par };
}

let total = 0, bad = 0, elec = 0, drawn = 0; const lines = [];
function fail(key, id, msg) { bad++; lines.push(`BAD  ${key} ${id}: ${msg}`); }
Object.keys(WD.variants).forEach(key => {
  const v = WD.variants[key], M = WM[key], fac = facOf(key), svg = M.svg;
  const hasRun = id => svg.includes(`data-run="${id.replace(/&/g, '&amp;')}"`), hasPart = id => svg.includes(`data-part="${id}"`);
  const mp = nameMap(v, M, fac || {});
  const pick = FLOWM.pick(v, fac, false);
  /* earth on stock wiring: the factory's earth wires, which the flow model leaves out; a part's two earth spades are one piece of metal */
  const earth = [];
  if (v.path === 'SI' && fac) Object.keys(fac.runs).forEach(id => { const r = fac.runs[id]; if (r.sys === 'E' && r.n) earth.push([r.n[0].replace(/:[ab]$/, ''), r.n[1].replace(/:[ab]$/, '')]); });
  const noEarth = v.path === 'SI' && !earth.length;
  SECTIONS.forEach(s => s.items.filter(it => okWhen(it.when, v)).forEach(it => {
    total++;
    const f = PROBES[it.id], p = f ? f(v, M) : null;
    if (it.type !== 'check' && !p) return fail(key, it.id, 'a measuring check with no probe points');
    /* what it lights */
    let t = p && p.lit != null ? p.lit : (it.id in MAPS ? MAPS[it.id] : ''); if (typeof t === 'function') t = t(v); t = t || '';
    t.split(';').forEach(x => { const i = x.indexOf(':'); if (i < 0) return; const k = x.slice(0, i), arg = x.slice(i + 1);
      if (k === 'run' && !arg.split('|').some(hasRun)) fail(key, it.id, `lights run ${arg}, not on the drawing`);
      if (k === 'runs') arg.split(',').forEach(id => { if (!hasRun(id)) fail(key, it.id, `lights run ${id}, not on the drawing`); });
      if (k === 'part' && !arg.split('|').some(hasPart)) fail(key, it.id, `outlines part ${arg}, not on the drawing`);
      if (k === 'short' && !arg.split(',').some(pre => v.runs.some(r => r.short && r.short.indexOf(pre) === 0))) fail(key, it.id, `lights runs named ${arg}: none on the drawing`); });
    if (!p) return;
    if (!p.a || !p.a.length || !p.b || !p.b.length) return fail(key, it.id, 'needs a point on each side');
    const all = p.a.concat(p.b);
    for (const q of all) {
      if (!q.n || !q.s) return fail(key, it.id, 'a point with no name');
      if (!q.off && !M.tp[q.t]) return fail(key, it.id, `point ${q.t} isn't a terminal on this drawing`);
      if (!q.off && q.t === 'tof') return fail(key, it.id, 'a point on the optional ToFnLED');
    }
    const offs = all.filter(q => q.off).map(q => q.s);
    /* ---- the electrical test ---- */
    const why = [];
    if (offs.length) why.push('not a terminal: ' + offs.join(', '));
    const term = all.filter(q => !q.off);
    if (!pick) { lines.push(`     ${key} ${it.id}: by the drawing only (no circuit model for this schematic)`); drawn++; return; }
    const pairs = []; p.a.forEach(x => p.b.forEach(y => { if (!x.off && !y.off) pairs.push([x, y]); }));
    let tested = 0;
    modesFor(it).forEach(mode => {
      const model = pick.model(mode); if (!model) return;
      /* the cord is out: nothing electronic is driven, so the SSR, the PCB's outputs and a Shelly's relay are all open */
      model.closed = (model.closed || []).filter(c => !/^(ssr|pumpdrv|valvedrv|r1|relay)$/.test(c.id));
      const Z = nets(model, earth, false), ALL = nets(model, earth, true), EL = nets(model, earth, ['elemT', 'elemB']);
      const node = (q, N) => { const c = (mp[q.t] || []).concat([q.t]).filter(n => N.has(n)); return c.length ? c[0] : null; };
      pairs.forEach(([x, y]) => {
        const nx = node(x, ALL), ny = node(y, ALL);
        const isE = q => /^(sock:G|b:gnd|sol:gnd|cup|chassis)$/.test(q.t);
        if ((isE(x) || isE(y)) && noEarth && it.type === 'low') { why.push('no earth wires on this factory harness (retrofit, check a4)'); return; }
        if (it.type === 'tc') { if (!(x.t === 'J4:+' && y.t === 'J4:−')) fail(key, it.id, 'the thermocouple loop is read across J4 + and −'); else why.push('the thermocouple isn\'t in the model'); return; }
        if (it.type === 'open' || it.type === 'notshort') {
          /* a point the model doesn't know is joined to nothing in it */
          if (!nx || !ny) { tested++; return; }
          const N = it.type === 'open' ? ALL : Z;
          if (N.find(nx) === N.find(ny)) fail(key, it.id, `${x.s} and ${y.s} are joined in the model (${mode}), expected ${it.type === 'open' ? 'open' : 'no dead short'}`);
          tested++; return;
        }
        if (!nx || !ny) { why.push(`${!nx ? x.t : y.t} isn't a point in the model`); return; }
        if (it.type === 'low') {
          if (Z.find(nx) !== Z.find(ny)) fail(key, it.id, `${x.s} (${nx}) and ${y.s} (${ny}) aren't joined by wire in the model (${mode})`);
          tested++; return;
        }
        if (it.type === 'range') {
          /* 120 V: in parallel, so either element alone joins the two points. 230 V: in series, so it takes both. */
          const ET = nets(model, earth, ['elemT']), EB = nets(model, earth, ['elemB']), t1 = ET.find(nx) === ET.find(ny), b1 = EB.find(nx) === EB.find(ny);
          if (Z.find(nx) === Z.find(ny)) fail(key, it.id, 'the two element points are joined by wire');
          else if (EL.find(nx) !== EL.find(ny)) fail(key, it.id, 'the two points aren\'t across the elements');
          else if (v.volts === 230 ? (t1 || b1) : !(t1 && b1)) fail(key, it.id, v.volts === 230 ? 'the two points read one element, not both in series' : 'the two points don\'t read both elements in parallel');
          tested++; return;
        }
        if (it.type === 'coil') {
          const want = it.id === 'c5' ? 'pump' : 'valve', l = (model.loads || []).filter(o => o.id === want);
          const across = l.some(o => (Z.find(o.a) === Z.find(nx) && Z.find(o.b) === Z.find(ny)) || (Z.find(o.a) === Z.find(ny) && Z.find(o.b) === Z.find(nx)));
          if (!across) { if (it.id === 'c5' && model.pf) why.push('the model lumps the pump with its fuse'); else fail(key, it.id, `the two points aren't across the ${want}'s coil`); return; }
          tested++; return;
        }
      });
    });
    if (tested) elec++; else drawn++;
    if (VERBOSE || (!tested && why.length)) lines.push(`${tested ? 'ok  ' : '    '} ${key} ${it.id} [${it.type}] A: ${p.a.map(q => q.off ? '(' + q.s + ')' : q.t).join(' / ')}  B: ${p.b.map(q => q.off ? '(' + q.s + ')' : q.t).join(' / ')}${tested ? '' : '  by the drawing only'}${why.length ? '  (' + [...new Set(why)].join('; ') + ')' : ''}`);
  }));
});
console.log(lines.join('\n'));
console.log(`\n${total} checks across ${Object.keys(WD.variants).length} schematics: ${elec} tested against the circuit model, ${drawn} by the drawing only (visual checks included), bad ${bad}`);
process.exit(bad ? 1 : 0);
