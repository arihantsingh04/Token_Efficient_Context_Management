"""Self-contained interactive map of the repository graph (no external libraries).

Layout is deterministic and computed once: files are cards grouped into
cluster regions (files that import / call each other), symbols are rows inside
their file's card, import edges join card headers and call edges join symbol
rows. Nothing moves unless the user pans or zooms.
"""

TEMPLATE = r"""<!doctype html><html><head><meta charset="utf-8"><title>__TITLE__ - repo-context map</title>
<style>
:root{--bg:#0b1220;--panel:#111a2b;--line:#243049;--ink:#e6edf7;--muted:#8b98b0;--blue:#4f8ff7;--orange:#f2a93b;--green:#3ecf8e;--pink:#e879f9}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:13px/1.4 system-ui,Segoe UI,Roboto,sans-serif;overflow:hidden}
canvas{display:block;cursor:grab}canvas.drag{cursor:grabbing}
#hud{position:fixed;top:12px;left:12px;width:330px;background:rgba(17,26,43,.94);border:1px solid var(--line);border-radius:10px;padding:12px 14px;backdrop-filter:blur(6px)}
#hud h1{font-size:14px;margin:0 0 2px}#hud .sub{color:var(--muted);font-size:12px;margin-bottom:8px}
#q{width:100%;padding:7px 9px;background:#0b1220;color:#fff;border:1px solid var(--line);border-radius:6px;font-size:13px}
#results{margin-top:4px;max-height:220px;overflow:auto}
#results div{padding:4px 6px;border-radius:5px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#results div:hover{background:#1a2740}#results .t{color:var(--muted);font-size:11px;margin-right:6px}
#opts{display:flex;flex-wrap:wrap;gap:6px 12px;margin-top:10px;font-size:12px;color:var(--muted)}
#opts label{display:flex;align-items:center;gap:4px;cursor:pointer}
#opts button{background:#1a2740;color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:3px 9px;cursor:pointer;font-size:12px}
#legend{margin-top:10px;font-size:11.5px;color:var(--muted);line-height:1.7}
.sw{display:inline-block;width:18px;height:3px;vertical-align:middle;margin-right:5px;border-radius:2px}
#panel{position:fixed;top:12px;right:12px;width:360px;max-height:calc(100vh - 24px);overflow:auto;background:rgba(17,26,43,.96);border:1px solid var(--line);border-radius:10px;padding:12px 14px;display:none}
#panel h2{font-size:13px;margin:0 0 4px;word-break:break-all}#panel .k{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.05em;margin-top:10px}
#panel .sig{font:12px ui-monospace,Consolas,monospace;background:#0b1220;padding:6px 8px;border-radius:6px;white-space:pre-wrap;word-break:break-all;margin-top:4px}
#panel .doc{color:#c7d2e6;font-size:12px;margin-top:4px}
#panel ul{list-style:none;padding:0;margin:4px 0 0}#panel li{padding:3px 6px;border-radius:5px;cursor:pointer;font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#panel li:hover{background:#1a2740}#panel .close{float:right;color:var(--muted);cursor:pointer;font-size:16px;line-height:1}
#hint{position:fixed;bottom:10px;left:12px;color:var(--muted);font-size:11.5px}
</style></head><body>
<div id="hud"><h1>__TITLE__</h1><div class="sub">__STATS__</div>
<input id="q" placeholder="Search a file, class or function…  (Enter jumps to the first match)" autocomplete="off"><div id="results"></div>
<div id="opts">
<label><input type="checkbox" id="oImports" checked> imports</label>
<label><input type="checkbox" id="oCalls" checked> calls between files</label>
<label><input type="checkbox" id="oIntra"> calls inside a file</label>
<label><input type="checkbox" id="oFilesOnly"> files only</label>
<button id="fit">Fit all</button><button id="clear">Clear selection</button>
</div>
<div id="legend"><span class="sw" style="background:var(--blue)"></span>file imports file &nbsp; <span class="sw" style="background:var(--orange)"></span>function calls function<br>
■ class &nbsp; · function &nbsp; ▪ chunk &nbsp; <span style="color:var(--green)">●</span> most called (hub) &nbsp; <span style="color:var(--pink)">●</span> entry point<br>
Click a row for details. Selecting a node dims everything that is not connected to it.</div></div>
<div id="panel"><span class="close" id="pclose">×</span><div id="pbody"></div></div>
<div id="hint">drag to pan · wheel to zoom · Esc clears selection</div>
<canvas id="c"></canvas>
<script>
const DATA=__DATA__;
const cv=document.getElementById('c'),ctx=cv.getContext('2d');
const nodes=DATA.nodes,byId=new Map(nodes.map(n=>[n.id,n]));
const files=nodes.filter(n=>n.type==='file'),syms=nodes.filter(n=>n.type!=='file');
const symsOf=new Map(files.map(f=>[f.id,[]]));
syms.forEach(s=>{const a=symsOf.get(s.file);if(a)a.push(s)});
symsOf.forEach(a=>a.sort((x,y)=>(x.lines?x.lines[0]:0)-(y.lines?y.lines[0]:0)));
const links=DATA.links.map(l=>({type:l.type,s:byId.get(l.source),t:byId.get(l.target)})).filter(l=>l.s&&l.t&&l.type!=='contains');
links.forEach(l=>{l.intra=l.type==='calls'&&l.s.file===l.t.file});
nodes.forEach(n=>{n.in=[];n.out=[]});links.forEach(l=>{l.s.out.push(l);l.t.in.push(l)});
const hubs=new Set(DATA.hubs||[]),entries=new Set(DATA.entry_points||[]);
// big repositories: start with imports only, so the first view is a readable module map rather than a hairball
if(links.filter(l=>l.type==='calls'&&!l.intra).length>1500){document.getElementById('oCalls').checked=false;document.getElementById('hint').textContent='drag to pan · wheel to zoom · Esc clears selection · call edges are off by default in large repos; select a symbol to see its callers, or tick "calls between files"'}
// ---------- layout (deterministic) ----------
const ROW=15,HEAD=26,PADX=10,PADB=8,MINW=180,MAXW=320,GAP=26,CGAP=90,MAXROWS=40;
ctx.font='12px system-ui,sans-serif';const mw=t=>ctx.measureText(t).width;
const cards=[];const cardOf=new Map();
for(const f of files){const ss=symsOf.get(f.id)||[];const name=f.id.split('/').pop(),dir=f.id.includes('/')?f.id.slice(0,f.id.lastIndexOf('/')):'';
 let w=Math.max(mw(name)+70,mw(dir)+30);for(const s of ss)w=Math.max(w,mw(s.id.split('::').pop())+56);
 w=Math.min(MAXW,Math.max(MINW,w));const c={f,ss,name,dir,w,expanded:false,x:0,y:0};cards.push(c);cardOf.set(f.id,c)}
const rowsShown=c=>c.expanded||c.ss.length<=MAXROWS?c.ss.length:MAXROWS+1;
const cardH=c=>HEAD+rowsShown(c)*ROW+PADB;
const clusters=new Map();for(const c of cards){const k=c.f.cluster??0;if(!clusters.has(k))clusters.set(k,[]);clusters.get(k).push(c)}
const clist=[...clusters.entries()].map(([k,cs])=>({k,cs})).sort((a,b)=>b.cs.length-a.cs.length);
for(const cl of clist)cl.cs.sort((a,b)=>(b.f.in.length-a.f.in.length)||(b.ss.length-a.ss.length)||a.f.id.localeCompare(b.f.id));
function layout(){
 for(const cl of clist){const n=cl.cs.length,cols=Math.max(1,Math.ceil(Math.sqrt(n*1.4)));let x=0,y=0,rowH=0,maxX=0,i=0;
  for(const c of cl.cs){if(i>0&&i%cols===0){y+=rowH+GAP;x=0;rowH=0}c.x=x;c.y=y;x+=c.w+GAP;rowH=Math.max(rowH,cardH(c));maxX=Math.max(maxX,x-GAP);i++}
  cl.w=maxX+40;cl.h=y+rowH+56}
 const N=clist.length,cols=Math.max(1,Math.ceil(Math.sqrt(N*1.8)));let x=0,y=0,rowH=0,i=0;
 for(const cl of clist){if(i>0&&i%cols===0){y+=rowH+CGAP;x=0;rowH=0}cl.x=x;cl.y=y;for(const c of cl.cs){c.x+=x+20;c.y+=y+44}x+=cl.w+CGAP;rowH=Math.max(rowH,cl.h);i++}
 for(const c of cards){c.f._card=c;c.ss.forEach((s,j)=>{s._card=c;s._row=j})}}
layout();
function anchor(n,towardX){const c=n._card;if(!c)return null;if(n.type==='file')return{x:c.x+c.w/2,y:c.y+HEAD/2};
 const j=n._row;const shown=rowsShown(c);const vis=j<shown-(c.ss.length>MAXROWS&&!c.expanded?1:0)||c.expanded;
 const y=c.y+HEAD+(vis?j:Math.min(j,shown-1))*ROW+ROW/2;const x=(towardX===undefined||towardX>c.x+c.w/2)?c.x+c.w:c.x;return{x,y}}
// ---------- view ----------
let W,H,tx=0,ty=0,sc=1,drag=null,hover=null,sel=null,query='';
function resize(){W=cv.width=innerWidth;H=cv.height=innerHeight;draw()}addEventListener('resize',resize);
function bounds(){let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;for(const cl of clist){x0=Math.min(x0,cl.x);y0=Math.min(y0,cl.y);x1=Math.max(x1,cl.x+cl.w);y1=Math.max(y1,cl.y+cl.h)}return{x0,y0,x1,y1}}
function fit(){const b=bounds();sc=Math.min((W-40)/(b.x1-b.x0),(H-40)/(b.y1-b.y0),1.6);tx=W/2-sc*(b.x0+b.x1)/2;ty=H/2-sc*(b.y0+b.y1)/2;draw()}
function centerOn(n){const c=n._card;if(!c)return;const p=n.type==='file'?{x:c.x+c.w/2,y:c.y+HEAD/2}:{x:c.x+c.w/2,y:anchor(n).y};sc=Math.max(sc,1.1);tx=W/2-sc*p.x;ty=H/2-sc*p.y;draw()}
const opt=id=>document.getElementById(id).checked;
function related(n){const r=new Set([n]);for(const l of n.in)r.add(l.s);for(const l of n.out)r.add(l.t);if(n.type==='file')for(const s of (symsOf.get(n.id)||[])){r.add(s)}return r}
function visibleLink(l){if(l.type==='imports')return opt('oImports');if(l.intra)return opt('oIntra')&&!opt('oFilesOnly');return opt('oCalls')&&!opt('oFilesOnly')}
function curve(a,b,color,width,alpha){ctx.strokeStyle=color;ctx.lineWidth=width;ctx.globalAlpha=alpha;ctx.beginPath();ctx.moveTo(a.x,a.y);const dx=Math.abs(b.x-a.x),k=Math.max(30,dx*0.35);ctx.bezierCurveTo(a.x+(b.x>a.x?k:-k),a.y,b.x+(b.x>a.x?-k:k),b.y,b.x,b.y);ctx.stroke()}
function draw(){if(!W)return;ctx.setTransform(1,0,0,1,0,0);ctx.fillStyle='#0b1220';ctx.fillRect(0,0,W,H);ctx.setTransform(sc,0,0,sc,tx,ty);
 const rel=sel?related(sel):null;const q=query;const vx0=-tx/sc,vy0=-ty/sc,vx1=(W-tx)/sc,vy1=(H-ty)/sc;
 // cluster regions
 for(const cl of clist){ctx.fillStyle='rgba(148,163,184,.05)';ctx.strokeStyle='rgba(148,163,184,.18)';ctx.lineWidth=1;rr(cl.x,cl.y,cl.w,cl.h,14);ctx.fill();ctx.stroke();
  ctx.fillStyle='#8b98b0';ctx.font='600 13px system-ui,sans-serif';ctx.fillText(`Cluster ${cl.k+1} · ${cl.cs.length} file${cl.cs.length>1?'s':''}`,cl.x+16,cl.y+26)}
 // edges
 const filesOnly=opt('oFilesOnly');
 for(const l of links){if(!visibleLink(l))continue;const s=filesOnly?l.s._card.f:l.s,t=filesOnly?l.t._card.f:l.t;if(s===t)continue;
  const a=anchor(s,t._card.x+t._card.w/2),b=anchor(t,s._card.x+s._card.w/2);if(!a||!b)continue;
  if(Math.max(a.x,b.x)<vx0||Math.min(a.x,b.x)>vx1||Math.max(a.y,b.y)<vy0||Math.min(a.y,b.y)>vy1)continue;
  const on=rel&&(rel.has(l.s)||rel.has(l.t))&&(l.s===sel||l.t===sel||(sel.type==='file'&&(l.s.file===sel.id||l.t.file===sel.id||l.s===sel||l.t===sel)));
  const color=l.type==='imports'?'#4f8ff7':'#f2a93b';curve(a,b,color,on?2.2/sc+0.6:1/sc+0.3,rel?(on?0.95:0.05):(l.type==='imports'?0.45:0.28))}
 ctx.globalAlpha=1;
 // cards
 for(const c of cards){const h=cardH(c);if(c.x+c.w<vx0||c.x>vx1||c.y+h<vy0||c.y>vy1)continue;
  const fileOn=!rel||rel.has(c.f)||c.ss.some(s=>rel.has(s));const qm=q&&c.f.id.toLowerCase().includes(q);
  ctx.globalAlpha=rel&&!fileOn?0.25:1;ctx.fillStyle=c.f===sel||qm?'#1b2a47':'#131c2e';ctx.strokeStyle=c.f===sel?'#4f8ff7':c.f===hover?'#8b98b0':'#243049';ctx.lineWidth=c.f===sel?2:1;
  rr(c.x,c.y,c.w,filesOnly?HEAD+PADB:h,8);ctx.fill();ctx.stroke();
  ctx.fillStyle='#e6edf7';ctx.font='600 12px system-ui,sans-serif';ctx.fillText(c.name,c.x+PADX,c.y+17);
  if(c.dir){ctx.fillStyle='#8b98b0';ctx.font='10px system-ui,sans-serif';const dw=mw2(c.dir,10);ctx.fillText(c.dir,c.x+c.w-PADX-dw,c.y+17)}
  const imp=c.f.in.filter(l=>l.type==='imports').length;if(imp){ctx.fillStyle='#4f8ff7';ctx.font='10px system-ui,sans-serif';ctx.fillText(`↓${imp}`,c.x+PADX+mw2(c.name,12)+6,c.y+17)}
  ctx.strokeStyle='#243049';ctx.beginPath();ctx.moveTo(c.x,c.y+HEAD-4);ctx.lineTo(c.x+c.w,c.y+HEAD-4);ctx.stroke();
  if(filesOnly)continue;
  const shown=rowsShown(c);
  for(let j=0;j<shown;j++){const y=c.y+HEAD+j*ROW;
   if(!c.expanded&&c.ss.length>MAXROWS&&j===MAXROWS){ctx.fillStyle='#8b98b0';ctx.font='italic 11px system-ui,sans-serif';ctx.fillText(`+ ${c.ss.length-MAXROWS} more (click)`,c.x+PADX+12,y+11);break}
   const s=c.ss[j];const on=!rel||rel.has(s);const m=q&&s.id.toLowerCase().includes(q);
   if(s===sel||m){ctx.fillStyle=s===sel?'rgba(79,143,247,.25)':'rgba(242,169,59,.18)';ctx.fillRect(c.x+2,y+1,c.w-4,ROW-2)}
   ctx.globalAlpha=(rel&&!on)?0.25:1;
   const label=s.id.split('::').pop();ctx.fillStyle=s===hover?'#fff':'#c7d2e6';ctx.font=`${s.type==='class'?'600 ':''}11px ui-monospace,Consolas,monospace`;
   const glyph=s.type==='class'?'■':s.type==='chunk'?'▪':'·';ctx.fillStyle=hubs.has(s.id)?'#3ecf8e':entries.has(s.id)?'#e879f9':'#5b6b88';ctx.fillText(glyph,c.x+PADX,y+11);
   ctx.fillStyle=s===hover?'#fff':'#c7d2e6';ctx.fillText(label,c.x+PADX+12,y+11);
   const ca=s.in.filter(l=>l.type==='calls').length;if(ca){ctx.fillStyle='#8b98b0';ctx.font='9.5px system-ui,sans-serif';const t=`${ca}`;ctx.fillText(t,c.x+c.w-PADX-mw2(t,9.5),y+11)}
   ctx.globalAlpha=1}}
 ctx.globalAlpha=1}
const _m={};function mw2(t,px){ctx.font=`${px}px system-ui,sans-serif`;return ctx.measureText(t).width}
function rr(x,y,w,h,r){ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath()}
// ---------- hit testing ----------
function pick(ex,ey){const x=(ex-tx)/sc,y=(ey-ty)/sc;for(const c of cards){const h=opt('oFilesOnly')?HEAD+PADB:cardH(c);if(x<c.x||x>c.x+c.w||y<c.y||y>c.y+h)continue;
 if(y<c.y+HEAD||opt('oFilesOnly'))return{n:c.f,c};const j=Math.floor((y-c.y-HEAD)/ROW);if(!c.expanded&&c.ss.length>MAXROWS&&j===MAXROWS)return{more:c};const s=c.ss[j];return s?{n:s,c}:{n:c.f,c}}return null}
cv.onmousedown=e=>{drag={x:e.clientX,y:e.clientY,moved:false};cv.classList.add('drag')};
cv.onmousemove=e=>{if(drag){const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>2)drag.moved=true;tx+=dx;ty+=dy;drag.x=e.clientX;drag.y=e.clientY;draw()}
 else{const p=pick(e.clientX,e.clientY);const h=p&&p.n?p.n:null;if(h!==hover){hover=h;cv.style.cursor=h?'pointer':'grab';draw()}}};
cv.onmouseup=e=>{const wasDrag=drag&&drag.moved;drag=null;cv.classList.remove('drag');if(wasDrag)return;const p=pick(e.clientX,e.clientY);if(!p)return;
 if(p.more){p.more.expanded=true;layout();draw();return}select(p.n)};
cv.onwheel=e=>{e.preventDefault();const k=e.deltaY<0?1.12:1/1.12;const nx=(e.clientX-tx)/sc,ny=(e.clientY-ty)/sc;sc=Math.min(4,Math.max(0.05,sc*k));tx=e.clientX-nx*sc;ty=e.clientY-ny*sc;draw()};
addEventListener('keydown',e=>{if(e.key==='Escape'){select(null)}});
// ---------- selection + panel ----------
const panel=document.getElementById('panel'),pbody=document.getElementById('pbody');
function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;')}
function list(title,items,fmt){if(!items.length)return `<div class="k">${title} (0)</div>`;return `<div class="k">${title} (${items.length})</div><ul>${items.slice(0,40).map(n=>`<li data-id="${esc(n.id)}" title="${esc(n.id)}">${fmt(n)}</li>`).join('')}${items.length>40?`<li style="color:#8b98b0">… ${items.length-40} more</li>`:''}</ul>`}
function select(n){sel=n;if(!n){panel.style.display='none';draw();return}
 const c=n._card;let html=`<h2>${esc(n.id)}</h2>`;
 if(n.type==='file'){const ss=symsOf.get(n.id)||[];const imps=n.out.filter(l=>l.type==='imports').map(l=>l.t),impby=n.in.filter(l=>l.type==='imports').map(l=>l.s);
  html+=`<div style="color:#8b98b0">file · ${ss.length} symbols · cluster ${(n.cluster??0)+1}${n.lang?' · '+n.lang:''}</div>`;
  html+=list('Imports',imps,x=>esc(x.id))+list('Imported by',impby,x=>esc(x.id))+list('Symbols',ss,x=>`<span class="t">${x.type}</span>${esc(x.id.split('::').pop())}${x.lines?` <span class="t">L${x.lines[0]}-${x.lines[1]}</span>`:''}`)}
 else{const callers=n.in.filter(l=>l.type==='calls').map(l=>l.s),callees=n.out.filter(l=>l.type==='calls').map(l=>l.t);
  html+=`<div style="color:#8b98b0">${n.type} in <span data-id="${esc(n.file)}" style="cursor:pointer;color:#4f8ff7">${esc(n.file)}</span>${n.lines?` · lines ${n.lines[0]}–${n.lines[1]}`:''}${hubs.has(n.id)?' · <span style="color:#3ecf8e">hub</span>':''}${entries.has(n.id)?' · <span style="color:#e879f9">entry point</span>':''}</div>`;
  if(n.signature)html+=`<div class="sig">${esc(n.signature)}</div>`;if(n.doc)html+=`<div class="doc">${esc(n.doc)}</div>`;
  html+=list('Called by',callers,x=>`${esc(x.file.split('/').pop())} <span class="t">::</span>${esc(x.id.split('::').pop())}`)+list('Calls',callees,x=>`${esc(x.file.split('/').pop())} <span class="t">::</span>${esc(x.id.split('::').pop())}`)}
 pbody.innerHTML=html;panel.style.display='block';
 pbody.querySelectorAll('[data-id]').forEach(el=>el.onclick=()=>{const m=byId.get(el.dataset.id);if(m){select(m);centerOn(m)}});
 draw()}
document.getElementById('pclose').onclick=()=>select(null);
document.getElementById('clear').onclick=()=>{select(null);document.getElementById('q').value='';query='';results.innerHTML='';draw()};
document.getElementById('fit').onclick=fit;
['oImports','oCalls','oIntra','oFilesOnly'].forEach(id=>document.getElementById(id).onchange=draw);
// ---------- search ----------
const results=document.getElementById('results');
function search(v){query=v.trim().toLowerCase();results.innerHTML='';if(!query){draw();return}
 const hits=nodes.filter(n=>n.id.toLowerCase().includes(query)||(n.signature||'').toLowerCase().includes(query))
  .sort((a,b)=>(a.type==='file'?0:1)-(b.type==='file'?0:1)||a.id.length-b.id.length).slice(0,30);
 results.innerHTML=hits.map(n=>`<div data-id="${esc(n.id)}" title="${esc(n.id)}"><span class="t">${n.type}</span>${esc(n.id)}</div>`).join('')||'<div style="color:#8b98b0">no match</div>';
 results.querySelectorAll('[data-id]').forEach(el=>el.onclick=()=>{const m=byId.get(el.dataset.id);if(m){select(m);centerOn(m)}});draw()}
document.getElementById('q').oninput=e=>search(e.target.value);
document.getElementById('q').onkeydown=e=>{if(e.key==='Enter'){const first=results.querySelector('[data-id]');if(first)first.click()}};
resize();fit();
</script></body></html>"""
