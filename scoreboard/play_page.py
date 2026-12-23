# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""HTML for Home › Games (/play: who's playing, what's on, the house table) and for a phone that has scanned the code
on the board (/g/<code>: who you are, then the game's own buttons). Both draw the same thing: what room.py says is on.
The other games' buttons come with the pack (gamepages.py)."""

from . import premium
from .web_pages import APP_HEAD, _BASE_CSS, nav

CSS = """
.sub{color:var(--t2);font-size:14px;margin:0 0 14px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 6px}
.chip{min-height:44px;padding:0 16px;border-radius:22px;background:none;border:1px solid var(--rule2);font-size:14px;font-weight:600}
.chip.on{background:var(--ink);border-color:var(--ink);color:#000}.chip i{font-style:normal;font-weight:700;margin-right:6px}
.chip.x{border-color:#5A2A27;color:var(--against)}
.link{border:0;background:none;color:var(--t2);padding:0;font-size:14px;text-decoration:underline;text-underline-offset:3px}
.gm{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:center;min-height:64px;border-top:1px solid var(--rule)}
.gm:first-of-type{border-top:0}
.gm .w{background:none;border:0;border-radius:0;padding:10px 0;text-align:left;min-height:64px}.gm .w:active{transform:none}
.gm .w b{display:block;font-size:15px;font-weight:600}.gm .w small{display:block;font-weight:400;color:var(--t2);margin-top:2px}
.gm .w small u{text-underline-offset:3px;text-decoration-color:var(--rule2)}
.op{padding:0 0 16px}.op label,.fl{display:block;font-size:13px;color:var(--t2);margin:10px 0 6px}
.op input,.op select,.wide{width:100%}
.seg{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:2px;border-radius:10px;overflow:hidden}
.seg button{border:0;border-radius:0;background:var(--s2);padding:0 4px;font-size:14px;min-height:46px}.seg button:active{transform:none}
.seg button.on{background:var(--ink);color:#000}
.keys{display:grid;gap:6px}.keys button{border:0;border-radius:8px;background:var(--s2);padding:0 4px;font-size:16px;min-height:48px}
.keys button.go{background:var(--ink)}
.big1{width:100%;min-height:52px;border-radius:12px;font-size:16px}
.pl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:0 0 12px}
.pl>div{border:1px solid var(--rule2);border-radius:12px;padding:10px 12px;min-width:0}.pl>div.on{border-color:var(--you)}
.pl .a{display:flex;justify-content:space-between;gap:8px;font-size:14px}.pl .a b{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.pl .a span{color:var(--t2);white-space:nowrap}
.pl strong{display:block;font-size:34px;font-weight:700;letter-spacing:-.02em;line-height:1.2;font-variant-numeric:tabular-nums}.pl .on strong{color:var(--you)}
.pl small{display:block;color:var(--t2);font-size:12px}
.say{min-height:44px;font-size:14px;margin:0 0 12px}.say b{display:block}.say span{color:var(--t2)}
.slots{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:14px 0}
.slots div{border-bottom:2px solid var(--rule2);padding-bottom:6px}.slots span{display:block;font-size:12px;color:var(--t2)}.slots b{display:block;min-height:25px;font-size:18px}
.tot{text-align:center;font-size:44px;font-weight:700;letter-spacing:-.02em;line-height:1.1;margin:16px 0 10px;font-variant-numeric:tabular-nums}
.bar{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 0;padding:14px 0 0;border-top:1px solid var(--rule)}.bar button{flex:1 1 auto}
.note{background:var(--s2);border-radius:12px;padding:12px 14px;font-size:14px;margin:0 0 14px}.note button{margin-top:10px;width:100%}
table.ht{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
.ht th,.ht td{padding:9px 0 9px 8px;border-top:1px solid var(--rule);text-align:right;white-space:nowrap}.ht th:first-child{text-align:left;padding-left:0;font-weight:600}
.ht thead th{border-top:0;font-weight:500;color:var(--t2)}
.hx{overflow-x:auto}
#toast{position:fixed;left:16px;right:16px;bottom:calc(84px + env(safe-area-inset-bottom));z-index:70;max-width:560px;margin:0 auto;background:var(--s3);border:1px solid var(--rule2);
 border-radius:12px;padding:12px 14px;font-size:14px;opacity:0;pointer-events:none;transition:opacity .15s ease}#toast.show{opacity:1}#toast.bad{border-color:var(--against)}
"""

JS = r"""
const $=id=>document.getElementById(id);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let V=null,U={},dev='',alive=true,tt=0;
try{dev=localStorage.getItem('sbPhone')||'';if(!dev){dev=Math.random().toString(36).slice(2,14);localStorage.setItem('sbPhone',dev)}}catch(e){dev=Math.random().toString(36).slice(2,14)}
const R={},OPTS={},SUM={},MORE=[];
function toast(t,bad){const e=$('toast');e.textContent=t;e.className='show'+(bad?' bad':'');clearTimeout(tt);tt=setTimeout(()=>{e.className=''},bad?4200:2200)}
const j=o=>esc(JSON.stringify(o));
/* a button: what it says, what it does (a: to the game, s: to the room, u: on this page only) */
const btn=(t,o,cls,more)=>'<button type="button" class="'+(cls||'')+'"'+(o.a?' data-a="'+j(o.a)+'"':'')+(o.s?' data-s="'+j(o.s)+'"':'')+(o.u?' data-u="'+j(o.u)+'"':'')+(o.sure?' data-sure="'+esc(o.sure)+'"':'')+(more?' '+more:'')+'>'+t+'</button>';
const seg=(list,now,make)=>'<div class="seg">'+list.map(x=>btn(esc(x[1]),make(x[0]),x[0]===now?'on':'','aria-pressed="'+(x[0]===now)+'"')).join('')+'</div>';
const cap=n=>esc(n);
const list=a=>a.length<2?a.join(''):a.slice(0,-1).join(', ')+' and '+a[a.length-1];
/* put a page together without losing what's being typed */
function paint(el,html){if(!el||el._h===html)return;const at=document.activeElement,keep={};let sel=null;
 el.querySelectorAll('input[id],select[id],textarea[id]').forEach(i=>{keep[i.id]=i.type==='checkbox'?i.checked:i.value});
 if(at&&at.id&&el.contains(at)){sel=[at.id,null,null];try{sel[1]=at.selectionStart;sel[2]=at.selectionEnd}catch(e){}}
 el._h=html;el.innerHTML=html;
 for(const k in keep){const i=$(k);if(!i||i.dataset.fresh!==undefined)continue;if(i.type==='checkbox')i.checked=keep[k];else i.value=keep[k]}
 if(sel&&$(sel[0])){$(sel[0]).focus();try{$(sel[0]).setSelectionRange(sel[1],sel[2])}catch(e){}}}
function set(v){if(v.gone){alive=false;V=null;gone(v.error);return}if(V&&v.ver<V.ver&&V.ver-v.ver<1e6)return;V=v;draw()}
async function send(b){try{const r=await fetch(HOST?'/api/play':'/api/play/act',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.assign({device:dev,code:CODE},b))});
  const v=await r.json();if(!r.ok||v.ok===false)throw new Error(v.error||'Not done');set(v);return true}catch(e){toast(e.message==='Failed to fetch'?'The board didn’t answer':e.message,true);return false}}
const act=a=>send({do:'act',a:a});
async function poll(){let bad=0;for(;;){if(!alive)return;if(document.hidden){await new Promise(r=>setTimeout(r,400));continue}
 try{const q=(HOST?'/api/play?':'/api/play/view?code='+encodeURIComponent(CODE)+'&')+'device='+dev+'&since='+(V?V.ver:0);const v=await (await fetch(q,{cache:'no-store'})).json();bad=0;set(v)}
 catch(e){bad++;await new Promise(r=>setTimeout(r,Math.min(5000,600*bad)))}}}
/* the open line, for games you play with your thumb */
let ws=null,wsT=0;const heard={};
function line(){if(ws&&ws.readyState<2)return ws;if(Date.now()-wsT<1500)return ws;wsT=Date.now();
 try{ws=new WebSocket('ws'+location.protocol.slice(4)+'//'+location.host+'/api/play/line?device='+dev+(HOST?'&host=1':'')+'&code='+encodeURIComponent(CODE));
  ws.onmessage=e=>{const k=e.data.split(':')[0];if(heard[k])heard[k](e.data)}}catch(e){ws=null}return ws}
setInterval(()=>{if(ws&&ws.readyState===1)ws.send('p:0')},10000);
function say(m){if(ws&&ws.readyState===1){ws.send(m);return}line();fetch(HOST?'/api/play':'/api/play/act',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({device:dev,code:CODE,do:'live',m:m})}).catch(()=>{})}
document.addEventListener('click',e=>{const t=e.target.closest('[data-a],[data-s],[data-u]');if(!t||t.disabled)return;if(t.dataset.sure&&!confirm(t.dataset.sure))return;
 if(t.dataset.u){Object.assign(U,JSON.parse(t.dataset.u));draw()}if(t.dataset.a)act(JSON.parse(t.dataset.a));if(t.dataset.s)send(JSON.parse(t.dataset.s))});

/* ---- darts */
OPTS.darts=o=>'<label>Start from</label>'+seg([[501,'501'],[301,'301'],[701,'701'],[170,'170']],o.start||501,v=>({u:{opt:Object.assign({},o,{start:v})}}))+
 '<label>Best of</label>'+seg([1,3,5,7,9,11].map(n=>[n,String(n)]),o.best||5,v=>({u:{opt:Object.assign({},o,{best:v})}}));
SUM.darts=o=>'Best of '+(o.best||5)+' leg'+((o.best||5)===1?'':'s')+', '+(o.start||501);
const bedName=b=>b==='BULL'?'Bull':b==='0'?'Miss':b;
R.darts=g=>{const total=U.dm==='total',m=U.mul||'';const n=g.darts.length;
 let h='<div class="pl">'+g.players.map((p,i)=>'<div class="'+(i===g.who&&!g.won?'on':'')+'"><div class="a"><b>'+esc(p.n)+'</b><span>'+(i===g.who&&!g.won?'to throw':'')+'</span></div><strong>'+p.left+'</strong><small>'+(g.players.length>1||g.to>1?p.legs+(p.legs===1?' leg, ':' legs, '):'')+'averaging '+p.av+'</small></div>').join('')+'</div>';
 h+='<p class="say" aria-live="polite"><b>'+(g.won?esc(g.won)+(g.players.length>1?' wins':' is done'):g.need.length?'To finish: '+g.need.map(bedName).join(', '):(g['in']<=170?'No finish from '+g['in']+' with '+(3-n)+(n===2?' dart':' darts'):''))+'</b><span>'+esc(g.msg)+'</span></p>';
 if(g.used)h+='<p class="fl">Darts it took to finish</p>'+seg([[1,'1'],[2,'2'],[3,'3']],g.used,v=>({a:{do:'used',n:v}}))+'<div style="height:14px"></div>';
 if(g.won)return h+btn('Play again',{s:{do:'start',game:'darts',names:g.players.map(p=>p.n).slice(1).concat(g.players[0].n),opts:{start:g.start,best:g.best}}},'go big1')+'<div style="height:8px"></div>'+btn('Undo the last one',{a:{do:'undo'}},'big1');
 h+=seg([['each','Each dart'],['total','Just the total']],U.dm||'each',v=>({u:{dm:v,typed:''}}));
 if(total){h+='<div class="tot" aria-live="polite">'+(U.typed||'0')+'</div><div class="keys" style="grid-template-columns:repeat(3,minmax(0,1fr))">'+['1','2','3','4','5','6','7','8','9'].map(d=>btn(d,{u:{typed:((U.typed||'')+d).slice(0,3)}})).join('')+
  (U.typed?btn('Clear',{u:{typed:''}}):btn('Undo',{a:{do:'undo'}},'',g.undo?'':'disabled'))+btn('0',{u:{typed:((U.typed||'')+'0').slice(0,3)}})+'<button type="button" class="go" onclick="dartTotal()">Enter</button></div>';return h}
 h+='<div class="slots">'+[0,1,2].map(i=>'<div><span>Dart '+(i+1)+'</span><b>'+(g.darts[i]?bedName(g.darts[i]):'')+'</b></div>').join('')+'</div>'+
  seg([['','Single'],['D','Double'],['T','Treble']],m,v=>({u:{mul:v}}))+'<div class="keys" style="grid-template-columns:repeat(5,minmax(0,1fr));margin-top:10px">'+
  Array.from({length:20},(_,i)=>'<button type="button" onclick="dart(\''+m+(i+1)+'\')">'+(i+1)+'</button>').join('')+'</div><div class="keys" style="grid-template-columns:repeat(4,minmax(0,1fr));margin-top:6px">'+
  '<button type="button" onclick="dart(\'25\')">25</button><button type="button" onclick="dart(\'BULL\')">Bull</button><button type="button" onclick="dart(\'0\')">Miss</button>'+btn('Undo',{a:{do:'undo'}},'',g.undo?'':'disabled')+'</div>';return h};
function dart(b){U.mul='';act({do:'dart',b:b})}
function dartTotal(){const n=parseInt(U.typed||'',10);U.typed='';if(isNaN(n)){draw();return}act({do:'total',n:n}).then(()=>draw())}

function whoami(){return '<p class="fl">Who are you?</p><div class="chips">'+V.names.filter(n=>!V.seated.includes(n)||n===V.me).map(n=>btn(esc(n),{s:{do:'me',name:n}},'chip'+(n===V.me?' on':''))).join('')+'</div>'+
 '<div style="display:flex;gap:8px;margin:10px 0 0"><input id="mynm" class="wide" maxlength="10" autocomplete="nickname" placeholder="Somebody else"><button type="button" style="flex:none" onclick="me()">That’s me</button></div>'}
function me(){const n=$('mynm').value.trim();if(n)send({do:'me',name:n}).then(ok=>{if(ok)U.who=false;draw()})}
"""

HOST_JS = r"""
function gone(){}
const label=k=>(V.catalog.find(c=>c.key===k)||{}).title||k;
const optOf=k=>U.game===k&&U.opt?U.opt:(V.opts[k]||{});
function addName(){const n=$('newnm').value.trim();if(!n)return;send({do:'add',name:n}).then(ok=>{if(ok){const a=V.names.find(x=>x.toLowerCase()===n.toLowerCase());U.sel=(U.sel||[]).filter(x=>x!==a).concat(a||[]);U.adding=false;draw()}})}
function pickName(n){const s=U.sel||[];U.sel=s.includes(n)?s.filter(x=>x!==n):s.concat(n);draw()}
function startGame(k){send({do:'start',game:k,names:U.sel||[],opts:optOf(k)}).then(ok=>{if(ok){U.game='';window.scrollTo(0,0)}})}
function draw(){if(!V)return;if(!U.sel)U.sel=(V.last||[]).slice();U.sel=U.sel.filter(n=>V.names.includes(n));const g=V.game;$('now').hidden=!g;$('pick').hidden=!!g;
 if(g){$('ttl').textContent=g.title;let h='';
  if(V.waiting)h+='<div class="note">Your team’s on, so this is waiting. It comes back at half time or full time.'+btn('Put it on now anyway',{s:{do:'front',anyway:true}})+'</div>';
  else if(V.resting)h+='<div class="note">Nobody’s touched this for a while, so the board has gone back to its boards.'+btn('Put it back on the board',{s:{do:'front'}})+'</div>';
  if(g.needme&&(!V.me||U.who))h+=whoami();else{if(g.needme)h+='<p class="sub">This phone is '+esc(V.me)+'. '+btn('Change',{u:{who:true}},'link')+'</p>';h+=R[g.key]?R[g.key](g):''}
  paint($('game'),h);
  paint($('bar'),(g.phones?btn('Show the code',{s:{do:'code',title:g.title}}):'')+btn(g.over?'Finish':'End this game',Object.assign({s:{do:'end'}},g.over?{}:{sure:'End this game? What’s been played so far is lost.'})));
  if(g.fast)line();return}
 $('ttl').textContent='Games';
 paint($('names'),'<div class="chips">'+V.names.map(n=>{const i=U.sel.indexOf(n);return U.edit?btn('Remove '+esc(n),{s:{do:'drop',name:n},sure:'Take '+n+' off the list? Their results stay in the house table.'},'chip x'):'<button type="button" class="chip'+(i>=0?' on':'')+'" aria-pressed="'+(i>=0)+'" onclick="pickName(this.dataset.n)" data-n="'+esc(n)+'">'+(i>=0&&U.sel.length>1?'<i>'+(i+1)+'</i>':'')+esc(n)+'</button>'}).join('')+
  (U.edit?'':btn('Add a name',{u:{adding:!U.adding}},'chip'))+'</div>'+(U.adding&&!U.edit||!V.names.length?'<div style="display:flex;gap:8px;margin:8px 0"><input id="newnm" data-fresh class="wide" maxlength="10" autocomplete="off" placeholder="First name" onkeydown="if(event.key===\'Enter\')addName()"><button type="button" onclick="addName()">Add</button></div>':'')+
  (V.names.length?btn(U.edit?'Done':'Edit the list',{u:{edit:!U.edit,adding:false}},'link'):'<p class="dim" style="margin:0">Add everybody who plays at your house. It’s only kept on the board.</p>'));
 const row=c=>{const o=optOf(c.key),open=U.game===c.key;return '<div class="gm">'+(OPTS[c.key]?btn('<b>'+esc(c.title)+'</b><small><u>'+esc(SUM[c.key]?SUM[c.key](o):c.about)+'</u></small>',{u:open?{game:'',opt:null}:{game:c.key,opt:Object.assign({},V.opts[c.key]||{})}},'w','aria-expanded="'+open+'"'):'<span class="w"><b>'+esc(c.title)+'</b><small>'+esc(c.about)+'</small></span>')+
   (c.setup?btn('Set up',{u:open?{game:'',opt:null}:{game:c.key,opt:Object.assign({},V.opts[c.key]||{})}}):'<button type="button" aria-label="Start '+esc(c.title)+'" onclick="startGame(\''+c.key+'\')">Start</button>')+'</div>'+(open&&OPTS[c.key]?'<div class="op">'+OPTS[c.key](o)+'</div>':'')};
 const here=V.catalog.filter(c=>!c.premium&&c.key!=='draft'&&c.key!=='sweep');
 paint($('games'),here.map(row).join('')+'<div class="gm"><span class="w"><b>Quiz night</b><small>Teams, rounds and a timer</small></span><button type="button" aria-label="Quiz night" onclick="location.href=\'/quiz\'">Open</button></div>'+
  (V.pack?'':'<div class="gm"><span class="w"><b>More games</b><small>Pool, table tennis, the arcade, penalties, draft night, sweepstakes and guests are part of Premium, with darts that fly into the board</small></span><a class="go" href="__JOIN__" target="_blank" rel="noopener">Premium</a></div>'));
 paint($('more'),MORE.map(f=>f(row)).join(''));
 const T=V.table;$('househ').hidden=!T.rows.length;
 paint($('house'),T.rows.length?'<div class="hx"><table class="ht"><thead><tr><th scope="col"></th>'+T.games.map(x=>'<th scope="col">'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+T.rows.map(r=>'<tr><th scope="row">'+esc(r.name)+'</th>'+r.cells.map(x=>'<td>'+(x||'-')+'</td>').join('')+'</tr>').join('')+'</tbody></table></div><p class="dim">Won and lost, this year</p>':'')}
poll();
"""

GUEST_JS = r"""
function gone(t){$('ttl').textContent='That code has finished';paint($('game'),'<p class="sub">'+esc(t||'Scan the one on the board.')+'</p>')}
function draw(){if(!V)return;const g=V.game;
 $('ttl').textContent=g?g.title:'You’re in';let h='';
 if(!V.me||U.who)h=whoami();
 else{h='<p class="sub">You’re '+esc(V.me)+'. '+btn('Change',{u:{who:true}},'link')+'</p>';
  if(!g)h+='<p class="sub">Nothing’s on just now. Leave this open: it wakes up when a game starts.</p>';
  else if(V.waiting)h+='<div class="note">Their team’s on, so this is waiting. It comes back at half time or full time.</div>';
  if(g&&R[g.key]){h+=R[g.key](g)}}
 paint($('game'),h);if(window.visit)paint($('visit'),U.who?'':visit());if(g&&g.fast)line()}
document.addEventListener('click',e=>{const t=e.target.closest('[data-s]');if(t&&t.dataset.s.includes('"me"'))U.who=false},true);
poll();
"""


def _page(host: bool) -> str:
    from .licence import JOIN_URL
    css, js = premium.attr("gamepages", "CSS") or "", premium.attr("gamepages", "JS") or ""
    if host:
        body = nav("/play") + """
<h1 id="ttl">Games</h1>
<div id="now" hidden><div id="game"></div><div id="bar" class="bar"></div></div>
<div id="pick"><p style="font-weight:700;margin:0 0 8px">Who's playing?</p><div id="names" style="margin:0 0 20px"></div>
<div id="games"></div><div id="more"></div>
<h2 id="househ" hidden>House table</h2><div id="house"></div></div>
"""
        own = "const HOST=true,CODE='';" + JS + js + HOST_JS.replace("__JOIN__", JOIN_URL)
        head = APP_HEAD
    else:
        body = """<main style="max-width:480px;margin:0 auto"><h1 id="ttl" style="margin-top:20px">Hello</h1><div id="game"></div><div id="visit"></div></main>"""
        own = "const HOST=false,CODE=(location.pathname.split('/')[2]||'').toUpperCase();" + JS + js + GUEST_JS
        head = '<meta name="theme-color" content="#000000">'
    return ("""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Games</title>""" + head + "<style>" + _BASE_CSS + CSS + css + "</style></head><body>\n" + body
            + '<div id="toast" role="status"></div>\n<script>' + own + "</script></body></html>")


PLAY_PAGE = _page(True)
GUEST_PAGE = _page(False)
