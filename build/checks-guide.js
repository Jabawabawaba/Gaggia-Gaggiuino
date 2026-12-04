  /* One check at a time, on the wiring map. The map for the schematic on show lights the wire the current check reads
     through and marks where the two probes go (checks-probes.js); a passing reading brings up the next check and
     moves the one just done under it. It reads and writes the same run as the list below, through setVal(), so the
     two always agree. The drawing and its terminal positions come from cmap/<schematic>.js (site.py files_cmap),
     fetched when first needed; without it the card still works and the map says why it's missing. */
  var GD=(function(){
    var KEYG='gaggia-checks-guide-v1',VCM='%%VCM%%',NS='http://www.w3.org/2000/svg',WHOLE=[0,0,1400,900];
    var box=$('guide'),mapEl=$('g-map'),nowEl=$('g-now'),prevEl=$('g-prev'),capEl=$('g-cap');
    /* a standalone copy of this page has no map files beside it: the list works alone there */
    if(!VCM){box.hidden=true;document.documentElement.classList.add('noguide');return {sync:function(){},show:function(){},cur:function(){return null}}}
    var cur=null,prev=null,seenSec=null,started=false,opt={auto:true,zoom:true},advT=null,mapKey=null,mapTof=null,svg=null,M=null,
      loading={},missing={},vb=null,raf=null,lastPts=[];
    try{var o0=JSON.parse(localStorage.getItem(KEYG)||'null');if(o0){if(o0.auto===false)opt.auto=false;if(o0.zoom===false)opt.zoom=false}}catch(e){}
    function save(){try{localStorage.setItem(KEYG,JSON.stringify(opt))}catch(e){}}
    function still(){return !!(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches)}
    function list(){var a=[];SECTIONS.forEach(function(s){s.items.filter(vis).forEach(function(it){a.push({it:it,sec:s})})});return a}
    function res(it){return result(it,run())}
    function find(L,id){for(var i=0;i<L.length;i++)if(L[i].it.id===id)return i;return -1}
    /* the next check with no result yet, looking on from one and around to the start */
    function nextTodo(L,from){var i=find(L,from),n=L.length;for(var k=1;k<=n;k++){var x=L[((i+k)%n+n)%n];if(x.it.id!==from&&res(x.it)==null)return x.it.id}return null}
    function first(L){var i;for(i=0;i<L.length;i++)if(res(L[i].it)==null)return L[i].it.id;for(i=0;i<L.length;i++)if(res(L[i].it)==='fail')return L[i].it.id;return null}

    /* ---------- what a check shows on the map ---------- */
    function probes(it){var f=PROBES[it.id];if(!f||!M)return null;try{return f(V(),M)}catch(e){return null}}
    function target(it,p){var t=p&&p.lit!=null?p.lit:(it.id in MAPS?MAPS[it.id]:'');if(typeof t==='function')t=t(V());return t||''}
    function q1(sel){return svg.querySelector(sel)}
    function attr(s){return String(s).replace(/["\\]/g,'\\$&')}
    function hasRun(id){return !!q1('.run[data-run="'+attr(id)+'"]')}
    function hasPart(id){return !!q1('.part[data-part="'+attr(id)+'"]')}
    /* the same targets a link to the wiring page takes (maplink.js): runs to light, parts to outline */
    function lit(t){
      var R={},P={},v=V();
      String(t||'').split(';').forEach(function(x){
        var i=x.indexOf(':');if(i<0)return;var k=x.slice(0,i),a=x.slice(i+1);
        if(k==='run')a.split('|').some(function(id){if(hasRun(id)){R[id]=1;return true}return false});
        else if(k==='runs')a.split(',').forEach(function(id){if(hasRun(id))R[id]=1});
        else if(k==='short')a.split(',').forEach(function(pre){v.runs.forEach(function(r){if(r.short&&r.short.indexOf(pre)===0&&hasRun(r.id))R[r.id]=1})});
        else if(k==='part')a.split('|').some(function(id){if(hasPart(id)){P[id]=1;return true}return false});
        else if(k==='layer'){var cls=a==='lv'?['s-LV','s-LVG','s-S']:a==='line'?['s-L','s-H']:['s-'+a];
          Array.prototype.forEach.call(svg.querySelectorAll('.run'),function(g){if(cls.some(function(c){return g.classList.contains(c)}))R[g.getAttribute('data-run')]=1})}
      });
      return {runs:R,parts:P};
    }
    function partBox(id){var r=id&&q1('.part[data-part="'+attr(id)+'"] .phit');if(!r)return null;return {x:+r.getAttribute('x'),y:+r.getAttribute('y'),w:+r.getAttribute('width'),h:+r.getAttribute('height')}}
    /* where a point sits on this drawing: [x, y, the side its wire leaves from, its part], or null when it isn't drawn */
    function where(q){
      if(!q.off){var t=M.tp[q.t];return t?[t[0],t[1],t[2],t[3]]:null}
      var b=partBox(q.near);if(!b)return null;
      return [b.x+b.w/2,q.at==='b'?b.y+b.h:q.at==='t'?b.y:b.y+b.h/2,null,q.near];
    }
    function points(p){var a=[];if(p)[['a',p.a],['b',p.b]].forEach(function(s){(s[1]||[]).forEach(function(q){var w=where(q);if(w)a.push({k:s[0],q:q,x:w[0],y:w[1],d:w[2],part:w[3]})})});return a}
    function drawn(q){return !!(svg&&M&&where(q))}

    /* ---------- the drawing ---------- */
    function fail(k){missing[k]=1;if(curKey()===k){mapEl.innerHTML='<p class="g-nomap">The map for this schematic didn\'t load, so the checks carry on without it. Reload the page to try again, or open the <a href="'+esc(mapHref('',{v:k}))+'">wiring page</a>.</p>';svg=null;M=null;mapKey=null;render(false)}}
    function fetchMap(k){
      if(loading[k]||missing[k])return;loading[k]=1;
      var s=document.createElement('script');s.src='cmap/'+k+'.js?v='+VCM;s.async=true;
      s.onload=function(){loading[k]=0;if(!(window.GCM&&window.GCM[k]))return fail(k);if(curKey()===k)sync(true)};
      s.onerror=function(){loading[k]=0;fail(k)};
      document.head.appendChild(s);
    }
    function mount(k,tof){
      M=window.GCM[k];mapEl.innerHTML=M.svg;svg=mapEl.querySelector('svg');mapKey=k;mapTof=tof;vb=null;
      /* the map only shows here: nothing on it is a tap target, and the optional ToFnLED shows once it's ticked in Your Gaggia */
      Array.prototype.forEach.call(svg.querySelectorAll('.jhit'),function(n){n.parentNode.removeChild(n)});
      if(!tof)Array.prototype.forEach.call(svg.querySelectorAll('[data-run="TOF"],[data-part="tof"],.j2bits'),function(n){n.parentNode.removeChild(n)});
      var ti=svg.querySelector('title');if(ti)ti.textContent='Wiring map, '+vlabel(k)+': the wire this check tests and where the two probes go.';
      var g=document.createElementNS(NS,'g');g.setAttribute('class','probes');svg.appendChild(g);
      svg.setAttribute('preserveAspectRatio','xMidYMid meet');
    }
    function ensureMap(){
      var k=curKey(),tof=!!(GM()&&GM().tof&&GM().tof());
      if(svg&&mapKey===k&&mapTof===tof)return true;
      if(window.GCM&&window.GCM[k]){mount(k,tof);return true}
      if(mapKey!==k){svg=null;M=null;mapKey=null;if(!missing[k])mapEl.innerHTML='<p class="g-nomap">Loading the map…</p>'}
      fetchMap(k);return false;
    }
    function el(name,cls,at){var n=document.createElementNS(NS,name);if(cls)n.setAttribute('class',cls);Object.keys(at||{}).forEach(function(k){n.setAttribute(k,at[k])});return n}
    /* the part of the drawing a check is about: its points, the wires it lights and the parts it outlines */
    function region(pts,t){
      var b=null;function add(x0,y0,x1,y1){b=b?[Math.min(b[0],x0),Math.min(b[1],y0),Math.max(b[2],x1),Math.max(b[3],y1)]:[x0,y0,x1,y1]}
      pts.forEach(function(p){add(p.x-78,p.y-64,p.x+78,p.y+64);var r=partBox(p.part);if(r&&r.w*r.h<=52000)add(r.x,r.y,r.x+r.w,r.y+r.h)});
      Object.keys(t.runs).forEach(function(id){var g=q1('.run[data-run="'+attr(id)+'"]');if(!g)return;
        Array.prototype.forEach.call(g.querySelectorAll('.wire'),function(w){try{var r=w.getBBox();add(r.x,r.y,r.x+r.width,r.y+r.height)}catch(e){}})});
      Object.keys(t.parts).forEach(function(id){var r=partBox(id);if(r)add(r.x,r.y,r.x+r.w,r.y+r.h)});
      return b;
    }
    function fit(b){
      var cw=mapEl.clientWidth||600,ch=mapEl.clientHeight||400,A=cw/ch;
      if(!b||!opt.zoom)return WHOLE;
      var pad=44,x0=b[0]-pad,y0=b[1]-pad,w=b[2]-b[0]+2*pad,h=b[3]-b[1]+2*pad;
      if(w<520){x0-=(520-w)/2;w=520}
      if(h<330){y0-=(330-h)/2;h=330}
      if(w/h<A){var nw=h*A;x0-=(nw-w)/2;w=nw}else{var nh=w/A;y0-=(nh-h)/2;h=nh}
      if(w>=1400*.92||h>=900*.92)return WHOLE;
      x0=Math.max(-30,Math.min(x0,1430-w));y0=Math.max(-24,Math.min(y0,924-h));
      return [x0,y0,w,h];
    }
    function scaleOf(v){var cw=mapEl.clientWidth||600,ch=mapEl.clientHeight||400;return Math.max(v[2]/cw,v[3]/ch)}
    function setVB(to){
      if(raf){cancelAnimationFrame(raf);raf=null}
      var from=vb;vb=to;
      if(!from||still()||!('requestAnimationFrame' in window)){svg.setAttribute('viewBox',to.join(' '));return}
      var t0=null,D=380;
      function step(ts){
        if(t0==null)t0=ts;var u=Math.min(1,(ts-t0)/D),e=u<.5?2*u*u:1-Math.pow(-2*u+2,2)/2;
        svg.setAttribute('viewBox',from.map(function(f,i){return (f+(to[i]-f)*e).toFixed(1)}).join(' '));
        raf=u<1?requestAnimationFrame(step):null;
      }
      raf=requestAnimationFrame(step);
    }
    /* the two probe markers: a ring on the exact spot, and a lettered badge with a short name set off to one side
       where it covers nothing else that's marked. Sizes follow the zoom, so they read the same on a phone. */
    function drawProbes(pts,v){
      var g=q1('g.probes');while(g.firstChild)g.removeChild(g.firstChild);
      var s=Math.max(.75,Math.min(3.6,scaleOf(v))),R=7*s,BR=10.5*s,F=12*s,placed=[];
      function over(r,o){return r[0]<o[2]&&r[2]>o[0]&&r[1]<o[3]&&r[3]>o[1]}
      function hit(r){
        if(r[0]<v[0]+3*s||r[1]<v[1]+3*s||r[2]>v[0]+v[2]-3*s||r[3]>v[1]+v[3]-3*s)return true;
        return placed.some(function(o){return over(r,o)});
      }
      pts.forEach(function(p){placed.push([p.x-R-s,p.y-R-s,p.x+R+s,p.y+R+s])});
      pts.forEach(function(p){
        var name=p.q.s,tw=name.length*F*.57+5*s;
        var base=p.d==='u'?-90:p.d==='d'?90:p.d==='l'?180:p.d==='r'?0:null;
        /* off the part's corners first (clear of the part and of the wire leaving it), then beside the wire, then over the part */
        var angs=base==null?[-90,90,0,180,-45,-135,45,135]:[base+45,base-45,base+90,base-90,base+135,base-135,base+180,base];
        /* the first spot that covers no other marker and stays in view; better still, one that also stays off the
           part the point is on, so the part's own lettering can still be read */
        var hb=partBox(p.part),host=hb?[hb.x,hb.y,hb.x+hb.w,hb.y+hb.h]:null,best=null,clear=null,fallback=null;
        [30,44,60,78,98].some(function(rr){
          return angs.some(function(a){
            var c=Math.cos(a*Math.PI/180),sn=Math.sin(a*Math.PI/180),cx=p.x+c*rr*s,cy=p.y+sn*rr*s;
            return (Math.abs(c)<.3?[1,-1]:[c>0?1:-1]).some(function(side){
              var r=side>0?[cx-BR-s,cy-BR-s,cx+BR+4*s+tw,cy+BR+s]:[cx-BR-4*s-tw,cy-BR-s,cx+BR+s,cy+BR+s],o={cx:cx,cy:cy,side:side,r:r};
              if(!fallback)fallback=o;
              if(hit(r))return false;
              if(!clear)clear=o;
              if(host&&over(r,host))return false;
              best=o;return true;
            });
          });
        });
        best=best||clear||fallback;placed.push(best.r);
        var gg=el('g','pb pb-'+p.k+(p.q.off?' pb-off':''));
        var dx=best.cx-p.x,dy=best.cy-p.y,len=Math.sqrt(dx*dx+dy*dy)||1;
        gg.appendChild(el('line','pb-lead',{x1:(p.x+dx/len*R).toFixed(1),y1:(p.y+dy/len*R).toFixed(1),x2:best.cx.toFixed(1),y2:best.cy.toFixed(1),'stroke-width':(1.6*s).toFixed(2)}));
        gg.appendChild(el('circle','pb-pulse',{cx:p.x,cy:p.y,r:R.toFixed(1),'stroke-width':(2*s).toFixed(2)}));
        gg.appendChild(el('circle','pb-halo',{cx:p.x,cy:p.y,r:R.toFixed(1),'stroke-width':(6*s).toFixed(2)}));
        var ring=el('circle','pb-ring',{cx:p.x,cy:p.y,r:R.toFixed(1),'stroke-width':(3*s).toFixed(2)});
        if(p.q.off)ring.setAttribute('stroke-dasharray',(3.2*s).toFixed(1)+' '+(2.4*s).toFixed(1));
        gg.appendChild(ring);
        gg.appendChild(el('circle','pb-badge',{cx:best.cx.toFixed(1),cy:best.cy.toFixed(1),r:BR.toFixed(1),'stroke-width':(1.5*s).toFixed(2)}));
        var lt=el('text','pb-let',{x:best.cx.toFixed(1),y:(best.cy+F*.36).toFixed(1),'text-anchor':'middle','font-size':F.toFixed(1)});lt.textContent=p.k.toUpperCase();gg.appendChild(lt);
        var nm=el('text','pb-name',{x:(best.cx+best.side*(BR+4*s)).toFixed(1),y:(best.cy+F*.35).toFixed(1),'text-anchor':best.side>0?'start':'end','font-size':F.toFixed(1),'stroke-width':(3.6*s).toFixed(2)});
        nm.textContent=name;gg.appendChild(nm);
        g.appendChild(gg);
      });
    }
    function paint(){
      if(!svg||!M)return;
      var it=cur&&ITEMS[cur]&&vis(ITEMS[cur])?ITEMS[cur]:null,p=it?probes(it):null,t=it?lit(target(it,p)):{runs:{},parts:{}};
      var pts=points(p),nr=Object.keys(t.runs).length,np=Object.keys(t.parts).length,on={};
      Object.keys(t.parts).forEach(function(id){on[id]=1});
      Object.keys(t.runs).forEach(function(id){(M.ends[id]||[]).forEach(function(pid){on[pid]=1})});
      pts.forEach(function(q){if(q.part)on[q.part]=1});
      var focus=!!(nr||np||pts.length);
      svg.classList.toggle('dim',!!nr);svg.classList.toggle('gsoft',!nr&&focus);
      Array.prototype.forEach.call(svg.querySelectorAll('.run'),function(g){var id=g.getAttribute('data-run');g.classList.toggle('sel',!!t.runs[id]);g.classList.toggle('off',!!nr&&!t.runs[id])});
      Array.prototype.forEach.call(svg.querySelectorAll('.tag'),function(g){g.classList.toggle('off',!!nr&&!t.runs[g.getAttribute('data-run')])});
      Array.prototype.forEach.call(svg.querySelectorAll('.part'),function(g){var id=g.getAttribute('data-part');g.classList.toggle('off',focus&&!on[id]);g.classList.toggle('sel',!!t.parts[id])});
      Array.prototype.forEach.call(svg.querySelectorAll('.stk'),function(g){g.classList.toggle('on',!!(on[g.getAttribute('data-part')]&&on[g.getAttribute('data-to')]))});
      var v=fit(focus?region(pts,t):null);
      lastPts=pts;drawProbes(pts,v);setVB(v);
      /* what the map is showing, in words */
      var bits=[];
      if(!it)bits.push('The whole map.');
      else{
        if(nr)bits.push(V().path==='SI'?'The lit wire'+(nr===1?' is':'s are')+' the install\'s part of what this check reads through. A stock-wiring map doesn\'t draw the machine\'s own wires in between.':nr===1?'The lit wire is the one this check reads through.':'The lit wires are the path this check reads through.');
        else if(pts.length)bits.push('No single wire to light for this check: the two points are what matter.');
        else if(np)bits.push('The outlined part is the one to look at.');
        else bits.push('Nothing to mark on the map for this check.');
        if(pts.some(function(q){return q.q.off}))bits.push('A dashed ring sits beside a part and isn\'t an exact spot.');
        var gone=[];if(p)(p.a||[]).concat(p.b||[]).forEach(function(q){if(!where(q))gone.push(q.s)});
        if(gone.length)bits.push('Not on this drawing: '+gone.join(', ').toLowerCase()+'.');
      }
      capEl.textContent=bits.join(' ');
      var lk=$('g-open');if(lk){var tt=it?target(it,p):'';lk.href=mapHref(tt,{v:curKey(),label:it?it.id+': '+val(it.t):''})}
    }

    /* ---------- the cards ---------- */
    function reading(it){var v=run().vals[it.id]||{};if(it.type==='check')return '';return v.ol?'OL':(v.v!=null?v.v+' '+(v.u||'Ω'):'')}
    function side(p,k){
      var a=p[k]||[],sum=p[k+'n'];
      var txt=sum||a.map(function(q){return q.n}).join(', then ');
      var gone=svg&&M?a.filter(function(q){return !where(q)}):[];
      return '<li><span class="pbk '+k+'" aria-hidden="true">'+k.toUpperCase()+'</span><span><span class="vh">Probe '+k.toUpperCase()+': </span>'+esc(txt)+(gone.length&&gone.length===a.length?' <span class="gn-gone">(not on this drawing)</span>':'')+'</span></li>';
    }
    function controls(it){
      var v=run().vals[it.id]||{},rs=res(it);
      if(it.type==='check')return '<button type="button" class="pf" data-gpf="'+it.id+'" data-v="pass" aria-pressed="'+(v.m==='pass')+'">Pass</button><button type="button" class="pf" data-gpf="'+it.id+'" data-v="fail" aria-pressed="'+(v.m==='fail')+'">Fail</button>';
      var u=v.u||'Ω';
      return '<span class="read"><label class="vh" for="gv-'+it.id+'">Reading for '+esc(val(it.t))+'</label><input id="gv-'+it.id+'" data-gv="'+it.id+'" type="number" inputmode="decimal" min="0" step="any" placeholder="—" value="'+(v.v!=null&&!v.ol?v.v:'')+'"'+(v.ol?' disabled':'')+'>'+
        '<label class="vh" for="gu-'+it.id+'">Unit</label><select id="gu-'+it.id+'" data-gu="'+it.id+'"'+(v.ol?' disabled':'')+'>'+Object.keys(UNITS).map(function(k){return '<option'+(k===u?' selected':'')+'>'+k+'</option>'}).join('')+'</select></span>'+
        '<button type="button" class="olbtn" data-gol="'+it.id+'" aria-pressed="'+(!!v.ol)+'">OL</button>'+
        '<span class="res '+(rs||'')+'" data-gres>'+(rs==='pass'?'Pass':rs==='fail'?'Fail':'—')+'</span>';
    }
    function fwd(rs){return rs==='pass'?'Next check':'Skip for now'}
    function nowHtml(L){
      var i=find(L,cur);
      if(i<0){
        var f=L.filter(function(x){return res(x.it)==='fail'}),todo=L.filter(function(x){return res(x.it)==null}).length;
        if(!f.length&&!todo)return '<div class="gn-top"><span class="gn-pos">All '+L.length+' checks</span></div><div class="gn-title">Every check passed</div><p class="i-how">Covers on, nothing failed. Plug into a '+esc(outlet())+' and carry on with Phase 5 of the runbook.</p><div class="gn-nav"><button type="button" class="gbtn" data-gnav="last">Back to the last check</button></div>';
        return '<div class="gn-top"><span class="gn-pos">Nothing left to do first time round</span></div><div class="gn-title">'+f.length+' check'+(f.length===1?'':'s')+' failed</div><p class="i-how">Fix each one, then check it again. The machine stays unplugged until all of them pass.</p><div class="gn-fails">'+f.map(function(x){return '<button type="button" class="gbtn" data-ggo="'+x.it.id+'"><span class="cid">'+x.it.id+'</span>'+esc(val(x.it.t))+'</button>'}).join('')+'</div>';
      }
      var x=L[i],it=x.it,s=x.sec,rs=res(it),p=probes(it),isNew=seenSec!==s.id;
      var tags=(it.tags||[]).map(function(t){return '<span class="tag'+(/ON$/.test(t)?' on':'')+'">'+esc(t)+'</span>'}).join('');
      return '<div class="gn-top"><span class="gn-pos">Check '+(i+1)+' of '+L.length+'</span><span class="gn-sec'+(isNew?' new':'')+'">'+(isNew&&started?'New section: ':'')+esc(s.name)+'</span></div>'+
        '<p class="gn-intro">'+esc(val(s.intro))+'</p>'+
        '<div class="gn-title"><span class="cid">'+it.id+'</span>'+esc(val(it.t))+'</div>'+
        setLine(it)+
        (val(it.how)?'<p class="i-how">'+esc(val(it.how))+'</p>':'')+
        (p?'<ul class="gn-probes" aria-label="Where the probes go">'+side(p,'a')+side(p,'b')+'</ul>':'')+
        '<div class="i-tags">'+tags+(it.type!=='check'?'<span class="exp" data-gexp>'+esc(expText(it,run()))+'</span>':'')+'</div>'+
        '<div class="gn-in">'+controls(it)+'</div>'+
        '<p class="fix" data-gfix'+(rs==='fail'&&it.fix?'':' hidden')+'>'+esc(fixText(it))+'</p>'+
        '<div class="gn-nav"><button type="button" class="gbtn" data-gnav="back"'+(i===0?' disabled':'')+'>Back</button><button type="button" class="gbtn'+(rs==='pass'?' primary':'')+'" data-gnav="fwd">'+fwd(rs)+'</button>'+
        '<a class="gn-inlist" href="#'+it.id+'" data-ginlist="'+it.id+'">See it in the list</a></div>';
    }
    function prevHtml(L){
      if(!prev||find(L,prev)<0||prev===cur)return '';
      var it=ITEMS[prev],rs=res(it),rd=reading(it);
      return '<div class="k">Just checked</div><div class="gp-row"><div class="gp-t"><span class="cid">'+it.id+'</span>'+esc(val(it.t))+'</div>'+
        '<div class="gp-r">'+(rd?'<span class="gp-read">'+esc(rd)+'</span>':'')+'<span class="res '+(rs||'')+'">'+(rs==='pass'?'Pass':rs==='fail'?'Fail':'—')+'</span><button type="button" class="linkbtn" data-ggo="'+it.id+'">Go back to it</button></div></div>';
    }
    function tools(){
      Array.prototype.forEach.call(box.querySelectorAll('[data-gzoom]'),function(b){b.setAttribute('aria-pressed',String((b.getAttribute('data-gzoom')==='1')===opt.zoom))});
      var a=$('g-auto');if(a)a.checked=opt.auto;
    }
    /* draw the cards afresh; anim plays the hand-over from one check to the next */
    function render(anim){
      var L=list(),hadFocus=nowEl.contains(document.activeElement);
      nowEl.innerHTML=nowHtml(L);prevEl.innerHTML=prevHtml(L);prevEl.hidden=!prevEl.innerHTML;
      var i=find(L,cur);if(i>=0)seenSec=L[i].sec.id;
      nowEl.setAttribute('data-r',cur&&ITEMS[cur]?(res(ITEMS[cur])||''):'');
      if(anim&&!still()){[nowEl,prevEl].forEach(function(n){n.classList.remove('gin');void n.offsetWidth;n.classList.add('gin')})}
      if(anim&&hadFocus){var f=nowEl.querySelector('[data-gv]:not([disabled]),[data-gpf][data-v="pass"],[data-gnav="fwd"],[data-ggo]');if(f)try{f.focus({preventScroll:true})}catch(e){f.focus()}}
      tools();
    }
    /* a value changed somewhere: bring the card's verdict up to date without rebuilding what's being typed in */
    function refresh(){
      var it=cur&&ITEMS[cur];
      if(!it||!nowEl.querySelector('[data-gnav="fwd"]')){render(false);return}
      var rs=res(it),v=run().vals[it.id]||{},inside=nowEl.contains(document.activeElement);
      nowEl.setAttribute('data-r',rs||'');
      var r=nowEl.querySelector('[data-gres]');if(r){r.className='res '+(rs||'');r.textContent=rs==='pass'?'Pass':rs==='fail'?'Fail':'—'}
      var fx=nowEl.querySelector('[data-gfix]');if(fx)fx.hidden=!(rs==='fail'&&it.fix);
      var ex=nowEl.querySelector('[data-gexp]');if(ex)ex.textContent=expText(it,run());
      var fw=nowEl.querySelector('[data-gnav="fwd"]');if(fw){fw.textContent=fwd(rs);fw.classList.toggle('primary',rs==='pass')}
      if(!inside){
        var inp=nowEl.querySelector('[data-gv]'),u=nowEl.querySelector('[data-gu]'),ol=nowEl.querySelector('[data-gol]');
        if(inp){inp.value=v.v!=null&&!v.ol?v.v:'';inp.disabled=!!v.ol}if(u){u.value=v.u||'Ω';u.disabled=!!v.ol}if(ol)ol.setAttribute('aria-pressed',String(!!v.ol));
        Array.prototype.forEach.call(nowEl.querySelectorAll('[data-gpf]'),function(b){b.setAttribute('aria-pressed',String(b.getAttribute('data-v')===v.m))});
      }
      prevEl.innerHTML=prevHtml(list());prevEl.hidden=!prevEl.innerHTML;
    }
    /* the list's own row for a check, after the card changed its value */
    function rowSync(id){
      var v=run().vals[id]||{},inp=$('v-'+id),u=$('u-'+id);
      if(inp){inp.value=v.v!=null&&!v.ol?v.v:'';inp.disabled=!!v.ol}if(u){u.value=v.u||'Ω';u.disabled=!!v.ol}
      Array.prototype.forEach.call(document.querySelectorAll('[data-ol="'+id+'"]'),function(b){b.setAttribute('aria-pressed',String(!!v.ol))});
      Array.prototype.forEach.call(document.querySelectorAll('[data-pf="'+id+'"]'),function(b){b.setAttribute('aria-pressed',String(b.getAttribute('data-v')===v.m))});
    }

    /* ---------- moving on ---------- */
    function go(id,anim){clearTimeout(advT);advT=null;nowEl.classList.remove('going','quick');cur=id;started=true;render(anim);if(ensureMap())paint()}
    function advance(){
      var L=list(),from=cur;if(from&&find(L,from)>=0)prev=from;
      go(nextTodo(L,from),true);
    }
    /* after a value went in on the card: a pass moves on by itself, at once for a button and after a pause for typing */
    function settle(id,quick){
      clearTimeout(advT);advT=null;nowEl.classList.remove('going','quick');
      if(!opt.auto||cur!==id||res(ITEMS[id])!=='pass')return;
      nowEl.classList.add('going');if(quick)nowEl.classList.add('quick');
      advT=setTimeout(function(){advT=null;nowEl.classList.remove('going','quick');if(cur===id&&res(ITEMS[id])==='pass')advance()},quick?520:1300);
    }
    function sync(full){
      if(full){
        var L=list();
        if(!cur||find(L,cur)<0)cur=first(L);
        if(prev&&find(L,prev)<0)prev=null;
        render(false);if(ensureMap())paint();
      }else refresh();
    }

    box.addEventListener('input',function(e){
      var id=e.target.getAttribute('data-gv');if(!id)return;
      var t=e.target.value;
      if(t==='')setVal(id,{v:null});else{var n=Number(t);if(!isFinite(n)||n<0)return;setVal(id,{v:n,ol:null})}
      rowSync(id);settle(id,false);
    });
    box.addEventListener('change',function(e){
      var id=e.target.getAttribute('data-gu');if(id){setVal(id,{u:e.target.value});rowSync(id);settle(id,false);return}
      if(e.target.id==='g-auto'){opt.auto=e.target.checked;save();if(!opt.auto){clearTimeout(advT);advT=null;nowEl.classList.remove('going','quick')}}
    });
    box.addEventListener('keydown',function(e){
      if(e.key!=='Enter'||!e.target.getAttribute||!e.target.getAttribute('data-gv'))return;
      e.preventDefault();if(cur&&res(ITEMS[cur])==='pass')advance();
    });
    box.addEventListener('click',function(e){
      var b=e.target.closest('[data-gol]');
      if(b){var id=b.getAttribute('data-gol'),on=b.getAttribute('aria-pressed')!=='true';b.setAttribute('aria-pressed',String(on));
        var inp=$('gv-'+id),u=$('gu-'+id);if(inp){inp.disabled=on;if(on)inp.value=''}if(u)u.disabled=on;
        setVal(id,on?{ol:true,v:null}:{ol:null});rowSync(id);settle(id,true);return}
      var pf=e.target.closest('[data-gpf]');
      if(pf){var pid=pf.getAttribute('data-gpf'),pv=pf.getAttribute('data-v'),c=(run().vals[pid]||{}).m,nx=c===pv?null:pv;
        Array.prototype.forEach.call(nowEl.querySelectorAll('[data-gpf]'),function(x){x.setAttribute('aria-pressed',String(x.getAttribute('data-v')===nx))});
        setVal(pid,{m:nx});rowSync(pid);settle(pid,true);return}
      var nv=e.target.closest('[data-gnav]');
      if(nv){var L=list(),i=find(L,cur),k=nv.getAttribute('data-gnav');
        if(k==='back'&&i>0)go(L[i-1].it.id,true);
        else if(k==='fwd')advance();
        else if(k==='last'&&L.length)go(L[L.length-1].it.id,true);
        return}
      var gg=e.target.closest('[data-ggo]');if(gg){go(gg.getAttribute('data-ggo'),true);return}
      var z=e.target.closest('[data-gzoom]');if(z){opt.zoom=z.getAttribute('data-gzoom')==='1';save();tools();paint();return}
      var il=e.target.closest('[data-ginlist]');
      if(il){e.preventDefault();var row=$(il.getAttribute('data-ginlist'));if(row){row.scrollIntoView({block:'center',behavior:still()?'auto':'smooth'});row.classList.add('hit');setTimeout(function(){row.classList.remove('hit')},2600)}}
    });
    var rz=null;window.addEventListener('resize',function(){clearTimeout(rz);rz=setTimeout(function(){if(svg)paint()},160)});
    /* from the list: bring a check up on the map */
    function show(id){if(!ITEMS[id]||!vis(ITEMS[id]))return;go(id,true);box.scrollIntoView({block:'start',behavior:still()?'auto':'smooth'})}
    return {sync:sync,show:show,cur:function(){return cur}};
  })();
