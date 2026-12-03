  /* Where the meter's two probes go for each power-on check, on that schematic's wiring map (checks-guide.js draws
     them; t-probes.js tests them against the circuit model in flow-model.js).
     PROBES[id](v, M) -> {a:[point], b:[point], lit:target}. v is the schematic (wiring-data.json), M its map data
     (wiring-maps.json: tp = where each terminal sits, rt = the two terminals each run lands on).
     A point is a terminal on the drawing, {t, n, s}, or a spot the drawing doesn't show, {off:1, near, at, n, s}:
     n is its full name for the check's card, s the short label on the map, near the part it's marked beside.
     Several points on one side are probed in turn. lit, when given, replaces the check's entry in checks-map.js as the
     wires or part to light. Every point follows its check's own title and text; the comments say where a terminal
     that the text doesn't name outright comes from. */
  var PROBES=(function(){
    function T(t,n,s){return {t:t,n:n,s:s||n}}
    function O(near,at,n,s){return {off:1,near:near,at:at,n:n,s:s||n}}
    /* the terminal a run lands on: the first run whose name matches, end 0 (frm) or 1 (to) */
    function rte(v,M,re,i){for(var k=0;k<v.runs.length;k++){var r=v.runs[k];if(re.test(r.short||'')&&M.rt[r.id])return M.rt[r.id][i]}return null}
    /* that end's own label on Plug-and-Play wiring (L3b, N1d, P1a): r.lab */
    function lab(v,re,i){for(var k=0;k<v.runs.length;k++){var r=v.runs[k];if(re.test(r.short||''))return (r.lab&&r.lab[i])||''}return ''}
    var POS={TL:'top-left',TR:'top-right',BL:'bottom-left',BR:'bottom-right'};
    function el(t,what,l){var k=String(t||'').slice(2);return T(t,what+(l?', the one '+l+' is on':'')+' ('+POS[k]+' on the drawing)','Element '+k)}
    var IL=T('sock:L','Inlet L pin','Inlet L'),IN=T('sock:N','Inlet N pin','Inlet N'),IE=T('sock:G','Inlet earth pin','Inlet earth'),
      J7G=T('J7:GND','J7 GND pin','J7 GND'),J10=T('J10:N','PCB J10 spade (N)','J10'),J11=T('J11:L','PCB J11 spade (L)','J11'),
      J12=T('J12:P','PCB J12 spade (P)','J12'),J13=T('J13:3','PCB J13 spade (3)','J13'),
      /* section f: the J7 and J9 plugs are off the board, and the plug's pins are probed */
      P7B=T('J7:B','B pin of the unplugged J7 plug','J7 B'),P7S=T('J7:S','S pin of the unplugged J7 plug','J7 S'),P7G=T('J7:GND','GND pin of the unplugged J7 plug','J7 GND'),
      SHO=T('sh:O','Shelly O terminal','Shelly O'),
      FRAME=O('chassis','c','Bare chassis metal: a screw head or a scratch-free bare spot on the frame','Bare frame metal'),
      BODY=O('boiler','c','Boiler body, bare metal','Boiler body'),
      STL=O('pcb','b','ST-Link GND pin (or the screen cable\'s GND pin, if no ST-Link is fitted)','ST-Link GND');
    function AB(a,b,lit){var o={a:[].concat(a),b:[].concat(b)};if(lit!=null)o.lit=lit;return o}
    function pair(a,b,lit){return function(){return AB(a,b,lit)}}
    function sbScrew(v,M){return T(M.rt.Sb[0],'The SSR load screw with wire Sb','SSR screw, Sb')}
    var each7='Each pin of the unplugged J7 plug in turn';
    return {
      /* ---- earth ---- */
      b1:pair(IE,FRAME),
      b2:pair(IE,T('b:gnd','Boiler earth spade','Boiler earth')),
      b3:pair(IE,T('sol:gnd','Valve earth spade','Valve earth')),
      b4:pair(IE,O('boiler','b','Group head, where the portafilter locks in','Group head')),
      b5:pair(IE,T('cup','The spade on the cup warmer\'s earth wire, with the plate lifted off','Cup warmer earth wire')),
      b6:pair(IE,J7G),
      b7:pair(T('J4:+','Either thermocouple wire, unclamped from J4','Thermocouple wire'),BODY),
      /* ---- components ---- */
      /* one element is the top pair or the bottom pair of pins on every drawing. At 230 V the two are in series: the
         link is TL to BR on the Plug-and-Play drawing (run B1a-B1b) and TL to BL on the Classic's stock drawing
         (factory wire F7), so the two pins left over are read. */
      c1:function(v,M){
        if(v.volts!==230)return AB(el('b:TL','One terminal of an element'),el('b:TR','The same element\'s other terminal'),'part:boiler');
        var k=v.path==='CW'?['b:BL','b:TR']:['b:TR','b:BR'];
        return AB(el(k[0],'An element terminal the short link isn\'t on'),el(k[1],'The other terminal the short link isn\'t on'),'part:boiler');
      },
      c2:pair(T('b:TL','Either element terminal','Element terminal'),BODY,'part:boiler'),
      c3:function(v){return v.path==='CW'?AB(T('rf:L','The resettable fuse\'s spade with L3a','Fuse, L3a'),T('rf:R','The resettable fuse\'s spade with L2c','Fuse, L2c'),'part:rf')
        :AB(T('b:fuseL','One end of the boiler\'s thermal fuse','Fuse end'),T('b:fuseR','The fuse\'s other end','Fuse end'),'part:boiler')},
      c4:function(v){
        if(v.path!=='CW')return AB(T('pf:in','One lead of the pump\'s thermal fuse','Pump fuse lead'),T('pf:out','The fuse\'s other lead','Pump fuse lead'),'part:pump');
        if(v.fam==='GCP')return AB(T('pump:B','P2a, on the pump\'s second spade','P2a'),T('n1a:fuse','P2b, where it plugs into N1a','P2b'),'runs:PF-P2a,PF-P2b');
        return AB(T('pump:B','The pump\'s second spade','Pump spade'),T('pf:tab','The tab N1a sits on','N1a tab'),'part:pump');
      },
      c5:pair(T('pump:A','One pump terminal, its lead off','Pump terminal'),T('pump:B','The other pump terminal, its lead off','Pump terminal'),'part:pump'),
      c6:pair(T('sol:L','One valve coil spade, its lead off','Valve coil spade'),T('sol:R','The other valve coil spade, its lead off','Valve coil spade'),'part:sol'),
      c7:pair(T('J4:+','One thermocouple wire, unclamped from J4','Thermocouple wire'),T('J4:−','The other thermocouple wire','Thermocouple wire'),'run:TC'),
      /* ---- shorts ---- */
      d1:pair(IL,IE),d2:pair(IN,IE),d3:pair(IL,J7G),d4:pair(IN,J7G),d5:pair(J12,IE),d6:pair(J13,IE),d7:pair(IL,IN),
      d8:pair(SHO,IE),d9:pair(SHO,J7G),d10:pair(SHO,IN),
      /* ---- paths, Plug-and-Play wiring: the element, valve and pump ends are the ones the named runs land on ---- */
      e1:pair(IL,J11),e2:pair(IL,J11),e3:pair(IN,J10),
      e4:function(v,M){return AB(T('ssr:L','The SSR load-side screw that holds L2a','SSR screw, L2a'),el(rte(v,M,/^Fuse left →/,1),'An element terminal on the fuse side',lab(v,/^Fuse left →/,1)))},
      e5:function(v,M){return AB(IN,el(rte(v,M,/^Element (TR|BR) → BN2/,0),'An element terminal on the neutral side',lab(v,/^Element (TR|BR) → BN2/,0)))},
      e6:function(v,M){return AB(J13,T(rte(v,M,/J13 3$/,0),'The valve coil spade V1a is on','Valve spade, V1a'))},
      e7:function(v,M){return AB(J12,T(rte(v,M,/J12 P$/,0),'The pump terminal P1a is on','Pump terminal, P1a'))},
      e8:function(v,M){return AB(T(rte(v,M,/^BN2 splice → Valve N/,1),'The valve\'s other spade, with N1f','Valve spade, N1f'),IN)},
      /* the pump's other terminal: the spade the fuse's lead is on (run PF-P2a on the Pro family) */
      e9:pair(T('pump:B','The pump\'s other terminal, the one its fuse\'s lead is on','Pump terminal'),IN),
      e30:pair(IL,T('sh:L','Shelly L terminal','Shelly L')),e31:pair(SHO,J11),e32:pair(IL,J11),
      e33:pair(IL,T('sh:SW','Shelly SW terminal','Shelly SW')),e34:pair(IL,T('sh:SW','Shelly SW terminal','Shelly SW')),e35:pair(IN,T('sh:N','Shelly N terminal','Shelly N')),
      /* ---- paths, stock wiring, Pro family. From the factory wires (factory-data.json): after the 184 °C fuse, line
         reaches element pins TR and BR (F12, F13); Pb is the pump end of the grey wire to the valve's right spade
         (F34); the valve's orange wire is on its left spade (F22). ---- */
      e11:pair(IL,J11),e12:pair(IL,J11),e13:pair(IN,J10),e14:pair(IN,J10),
      e15:function(v,M){return AB(IN,sbScrew(v,M))},
      e16:pair(IL,el('b:TR','An element terminal on the fuse side: top-right or bottom-right')),
      e17:pair(J13,T('sol:R','The valve coil spade on Pb\'s wire (the right spade on the drawing)','Valve spade, Pb\'s wire')),
      e18:function(v,M){return AB(J12,T(M.rt.P[1],'The pump terminal Pb came off, where wire P is now','Pump terminal, P'))},
      e19:pair(T('sol:L','The valve spade with the orange wire (the left spade on the drawing)','Valve spade, orange'),IN),
      /* ---- paths, stock wiring, original Classic. The valve's feed (orange at 120 V, light blue at 230 V) is on its
         left spade (F18, F17); its right spade is the neutral one. ---- */
      e21:pair(IL,J11),e22:pair(IL,J11),e23:pair(IN,J10),
      e24:function(v,M){return AB(IL,sbScrew(v,M))},
      e25:function(v){return v.volts===230?AB(IN,el('b:TR','The top-right element terminal')):AB(IN,el('b:BL','The bottom-left element terminal'))},
      e26:function(v){return AB(J13,T('sol:L','The valve coil spade on the '+(v.volts===230?'light blue':'orange')+' wire (the left spade on the drawing)','Valve spade, '+(v.volts===230?'light blue':'orange')))},
      e27:function(v,M){return AB(J12,T(M.rt.P[1],'The pump terminal Pb came off, where wire P is now','Pump terminal, P'))},
      e28:pair(T('sol:R','The valve\'s right spade','Valve right spade'),IN),
      /* ---- low-voltage inputs: plugs off, the plug's pins ---- */
      f1:pair(P7B,P7G),f2:pair(P7B,P7G),f3:pair(P7S,P7G),f4:pair(P7S,P7G),
      f5:pair(T('J9:R1','R1 pin of the unplugged J9 plug','J9 R1'),T('ssr:+','SSR + control terminal','SSR +')),
      f6:pair(T('J9:GND','GND pin of the unplugged J9 plug','J9 GND'),T('ssr:-','SSR − control terminal','SSR −')),
      f7:function(){return {a:[P7B,P7S,P7G],b:[FRAME],an:each7}},
      f8:function(v){return {a:[P7B,P7S,P7G],b:v.shelly?[IL,SHO,IN]:[IL,IN],an:each7,bn:v.shelly?'Inlet L, then the Shelly\'s O terminal, then inlet N':'Inlet L, then inlet N'}},
      f9:function(v){return {a:[P7B,P7S,P7G],b:v.shelly?[IL,SHO,IN]:[IL,IN],an:each7,bn:v.shelly?'Inlet L, then the Shelly\'s O terminal, then inlet N':'Inlet L, then inlet N'}},
      /* ---- covers on ---- */
      h2:pair(IE,O('cup','c','A bare spot on the cup warmer plate, away from its screws','Cup warmer plate')),
      h3:pair(IL,IE),h4:pair(IN,IE),h5:pair(IE,STL),
      h6:function(){return {a:[IL,IN],b:[STL],an:'Inlet L, then inlet N'}},
      h7:function(){return {a:[SHO],b:[IE,STL],bn:'Inlet earth, then the ST-Link GND pin'}}
    };
  })();
