# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""HTML for the control page's Setup screen (served at /setup)."""

from .code_sheet import CODE_SHEET
from .web_pages import APP_HEAD, NAV_CSS, nav

SETUP_PAGE = r"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Set up the scoreboard</title>""" + APP_HEAD + r"""
<style>
:root{--bg:#111;--card:#1b1b1b;--line:#2c2c2c;--text:#ddd;--dim:#8a8a8a;--accent:#2fb36b;--bad:#e5534b}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--text);font:15px/1.45 system-ui,sans-serif;margin:0;
 padding:max(16px,env(safe-area-inset-top)) 16px 90px;max-width:760px}
h1{font-size:20px;margin:0 0 4px} a{color:#7cc4ff}
.sub{color:var(--dim);font-size:13px;margin-bottom:14px}
.step{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px;margin-bottom:12px}
.step h2{font-size:16px;margin:0 0 4px;display:flex;align-items:center;gap:10px}
.n{display:inline-flex;width:24px;height:24px;border-radius:50%;background:#2a2a2a;color:#fff;font-size:13px;
 align-items:center;justify-content:center;flex:none}
.hint{color:var(--dim);font-size:13px;margin:0 0 10px}
label.l{display:block;font-size:13px;color:#bbb;margin:10px 0 4px}
input[type=text],input[type=search],input[type=number],select{background:#0d0d0d;color:var(--text);border:1px solid #3a3a3a;
 border-radius:6px;padding:9px 10px;font-size:16px;width:100%}
input:focus,select:focus{outline:2px solid #3d7bd9;border-color:transparent}
.row{display:flex;gap:8px;align-items:center}
.row>*{min-width:0}
button{background:#2a2a2a;color:#eee;border:1px solid #444;border-radius:6px;padding:9px 13px;font-size:15px;cursor:pointer}
button:hover{background:#333}
button.go{background:var(--accent);border-color:var(--accent);color:#06150c;font-weight:600}
.chips{display:flex;flex-wrap:wrap;gap:6px;min-height:8px}
.chip{display:inline-flex;align-items:center;gap:6px;background:#10261a;border:1px solid #2f7a4f;border-radius:16px;
 padding:5px 6px 5px 12px;font-size:14px;min-height:44px}
.chip button{background:none;border:0;color:#9cc;padding:0 6px;font-size:16px;line-height:1}
.chip small{color:#8fbf9f}
.chip.rv{background:#101b2b;border-color:#2f5a8f}.chip.rv button{color:#9cc4ff}
.seg{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}
.seg label{display:flex;align-items:center;gap:6px;min-height:44px;border:1px solid #3a3a3a;border-radius:999px;padding:6px 14px;
 font-size:14px;cursor:pointer}
.seg label:has(input:checked){border-color:var(--accent);color:#8fe0b0;background:#10261a}
.seg label:has(input[value=rival]:checked){border-color:#2f5a8f;color:#9cc4ff;background:#101b2b}
.list button.rv{border-color:#2f5a8f;color:#9cc4ff}
.empty{color:var(--dim);font-size:14px}
.list{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;max-height:260px;overflow:auto}
.list button{padding:7px 11px;font-size:14px}
.list button.on{border-color:var(--accent);color:#8fe0b0}
.res{display:flex;flex-direction:column;gap:6px;margin-top:8px}
.res button{text-align:left}
.res small{color:var(--dim)}
.picked{margin-top:8px;color:#8fe0b0;font-size:14px}
.grp{margin:10px 0 2px;font-size:12px;letter-spacing:.05em;text-transform:uppercase;color:var(--dim)}
.cb{display:flex;align-items:center;gap:10px;min-height:44px;padding:6px 0;border-top:1px solid #242424}
.cb:first-of-type{border-top:0}
.cb input{width:20px;height:20px;accent-color:var(--accent);flex:none}
.cb span{flex:1}
.cb em{font-style:normal;color:#8fbf9f;font-size:12px}
.bar{position:fixed;left:0;right:0;bottom:0;background:#151515;border-top:1px solid #2a2a2a;
 padding:10px 16px max(10px,env(safe-area-inset-bottom));display:flex;gap:10px;align-items:center}
.bar .msg{flex:1;font-size:14px;color:#bbb}
@media (max-width:599px){.bar{bottom:calc(65px + env(safe-area-inset-bottom))}html body{padding-bottom:calc(170px + env(safe-area-inset-bottom))}}
.bar .msg.err{color:var(--bad)} .bar .msg.ok{color:#8fe0b0}
.lay{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
.lay label{display:flex;flex-direction:column;gap:6px;border:1px solid #333;border-radius:8px;padding:8px;cursor:pointer;background:#151515}
.lay label.on{border-color:var(--accent);background:#10261a}
.lay input{position:absolute;opacity:0;pointer-events:none}
.lay .pic{display:grid;gap:2px;align-self:center;margin:4px 0}
.lay .pic i{display:block;background:#2f3a33;border:1px solid #4d6b58;border-radius:2px}
.lay label.on .pic i{background:#2a6b45;border-color:#8fe0b0}
.lay span{font-size:13px;line-height:1.3}
.lay small{color:var(--dim);font-size:12px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:0 10px}
@media (max-width:420px){.two{grid-template-columns:1fr}}
.cb.inline{border-top:0;padding:10px 0 0}
.done{display:none;background:#10261a;border:1px solid var(--accent);border-radius:10px;padding:14px;margin-bottom:12px}
.done.show{display:block}
""" + NAV_CSS + r"""
</style></head><body>
""" + nav("/setup") + r"""
<h1>Set up the scoreboard</h1>
<div class="sub">Five quick steps. You can come back and change any of it later, here or in Setup.</div>
<div class="done" id="done"><b>All set.</b> <span id="donemsg"></span> <a href="/">Back to the board</a></div>

<section class="step" aria-labelledby="h0s"><h2 id="h0s"><span class="n">1</span>Your panel</h2>
<p class="hint">How your LED panels are put together. Each box is one panel, as you look at the front.
Now: <b id="psize"></b>.</p>
<div class="lay" id="lay" role="radiogroup" aria-label="Panel layout"></div>
<div class="two">
<div><label class="l" for="hat">What the panel plugs into</label><select id="hat"></select></div>
<div><label class="l" for="pi">Raspberry Pi</label><select id="pi">
<option value="pi4">Pi 4 or Pi 400</option><option value="pi3">Pi 3</option><option value="zero2">Pi Zero 2 W</option></select></div>
<div><label class="l" for="pitch">LED pitch (how far apart the LEDs are)</label><select id="pitch"></select></div>
</div>
<p class="hint" style="margin-top:4px">To find the pitch, measure one 64x32 panel's width: 128 mm = P2, 160 mm = P2.5,
192 mm = P3, 256 mm = P4, 320 mm = P5. The board uses it to keep text readable from where you sit.</p>
<label class="cb inline"><input type="checkbox" id="upside"><span>The picture comes out upside down (the panels are
mounted the other way up)</span></label>
<div class="row" style="margin-top:10px"><button id="ptest">Show the panel test</button>
<span class="hint" style="margin:0">Numbers each panel with an arrow pointing up. Shows how the board is set up now;
after you save a new layout the board restarts, then try it again.</span></div>
<p class="hint" style="margin:8px 0 0">The Raspberry Pi 5 isn't supported by the LED library yet.</p>
</section>

<section class="step" aria-labelledby="h1s"><h2 id="h1s"><span class="n">2</span>Your teams and rivals</h2>
<p class="hint">Your teams are picked out in tables and scores, get the celebrations, a countdown to their next
match and the match-day show. Up to 8.</p>
<div class="chips" id="chips"></div>
<p class="hint" style="margin:12px 0 6px"><b style="color:#9cc4ff">Rivals</b> (optional, up to 8): playing one is a
derby (a gold match day), you get a banner in blue when one falls behind or loses, and the Director gives
their games a little more time.</p>
<div class="chips" id="rchips"></div>
<div class="seg" role="radiogroup" aria-label="Add teams to">
<label><input type="radio" name="mode" value="team" checked> Add to your teams</label>
<label><input type="radio" name="mode" value="rival"> Add to rivals</label></div>
<label class="l" for="comp">Add a team from</label>
<select id="comp"><option value="">Choose a competition...</option></select>
<input id="tq" type="search" placeholder="Find a team..." style="margin-top:8px;display:none" aria-label="Find a team">
<div class="list" id="tlist" aria-live="polite"></div>
</section>

<section class="step" aria-labelledby="h2s"><h2 id="h2s"><span class="n">3</span>Where you are</h2>
<p class="hint">For the weather board and the time zone. A town or village is enough. Places from OpenStreetMap (&copy; OpenStreetMap contributors); weather from MET Norway.</p>
<div class="row"><input id="pq" type="search" placeholder="e.g. Northampton" aria-label="Town or village">
<button id="pgo">Search</button></div>
<div class="res" id="pres" aria-live="polite"></div>
<div class="picked" id="ppick"></div>
<label class="l" for="plabel">Place name shown on the weather board</label>
<input id="plabel" type="text" maxlength="24">
<label class="l" for="datef">Dates</label>
<select id="datef"><option value="auto" id="dauto">Automatic</option>
<option value="uk">UK: Sat 24 Oct, 24/10</option><option value="us">US: Sat Oct 24, 10/24</option></select>
<p class="hint" style="margin-top:4px">Automatic writes dates the US way for a place in the US, and the UK way anywhere else.</p>
</section>

<section class="step" aria-labelledby="h3s"><h2 id="h3s"><span class="n">4</span>What to show</h2>
<p class="hint">Tick the boards you want. Competitions your teams play in are ticked for you. Order and speeds
are on the Settings page.</p>
<div id="boards"></div>
</section>

<section class="step" aria-labelledby="h4s"><h2 id="h4s"><span class="n">5</span>Extras</h2>
<div id="fplw"><label class="l" for="fpl">Fantasy Premier League team ID (optional)</label>
<input id="fpl" type="number" inputmode="numeric" placeholder="e.g. 1234567">
<p class="hint" style="margin-top:4px">The number in the address of your FPL Points page:
fantasy.premierleague.com/entry/<b>1234567</b>/event/7. Leave empty to switch the FPL board off.</p></div>
<div id="welw"><label class="l" for="wel">Welcome message</label>
<input id="wel" type="text" maxlength="60" placeholder="Welcome to|the Clubhouse">
<p class="hint" style="margin-top:4px">Put | where the second line starts.</p></div>
<label class="l" for="six">Your Six Nations team</label>
<select id="six"></select>
<p class="hint" style="margin-top:8px">Spotify needs a one-off login on the Pi: see <a href="/guide#board-spotify">the guide</a>.</p>
<div id="pinw"><label class="l" for="spin">Control page PIN (optional)</label>
<input id="spin" type="password" inputmode="numeric" maxlength="8" autocomplete="new-password" placeholder="4 to 8 digits">
<p class="hint" style="margin-top:4px">Keeps visitors on your Wi-Fi off this page. Each phone asks for it once.
Leave empty for no PIN; you can set or change it later in Settings &rsaquo; Advanced.</p></div>
<p class="hint" id="pinon" hidden>This page has a PIN. Change or remove it in Settings &rsaquo; Advanced.</p>
</section>

<div class="bar"><span class="msg" id="msg" role="status"></span><button class="go" id="save">Save and finish</button></div>
""" + CODE_SHEET + r"""<script>
let S=null,TEAMS=[],RIVALS=[],PLACE=null,TL=[],CL={};
function mode(){const m=document.querySelector('input[name=mode]:checked');return m?m.value:'team'}
const $=id=>document.getElementById(id);
function el(tag,attrs,...kids){const e=document.createElement(tag);for(const k in attrs||{}){
 if(k==='class')e.className=attrs[k];else if(k.startsWith('on'))e[k]=attrs[k];else e.setAttribute(k,attrs[k])}
 for(const c of kids)if(c!=null)e.append(c);return e}
function say(t,cls){const m=$('msg');m.textContent=t;m.className='msg'+(cls?' '+cls:'')}
function chips(){const c=$('chips');c.innerHTML='';
 if(!TEAMS.length)c.append(el('span',{class:'empty'},'No teams yet.'));
 TEAMS.forEach((t,i)=>c.append(el('span',{class:'chip'},t.name,t.league&&S.picker?el('small',{},' '+(leagueName(t.league)||'')):null,
  el('button',{'aria-label':'Remove '+t.name,onclick:()=>{TEAMS.splice(i,1);chips();drawTeams()}},'×'))));}
function rchips(){const c=$('rchips');c.innerHTML='';
 if(!RIVALS.length)c.append(el('span',{class:'empty'},'No rivals yet.'));
 RIVALS.forEach((n,i)=>c.append(el('span',{class:'chip rv'},n,
  el('button',{'aria-label':'Remove rival '+n,onclick:()=>{RIVALS.splice(i,1);rchips();drawTeams()}},'×'))))}
function leagueName(k){for(const g of S.picker)for(const l of g.leagues)if(l.key===k)return l.name;return ''}
function tick(league){for(const k of (CL[league]||[league])){
 const b=document.querySelector('#boards input[data-league="'+k+'"]');if(b)b.checked=true}}
function drawTeams(){const q=$('tq').value.toLowerCase(),L=$('tlist');L.innerHTML='';
 for(const t of TL){if(q&&!t.name.toLowerCase().includes(q))continue;
  const have=TEAMS.some(x=>x.name.toLowerCase()===t.name.toLowerCase());
  const rival=RIVALS.some(x=>x.toLowerCase()===t.name.toLowerCase());
  L.append(el('button',{class:have?'on':(rival?'rv':''),onclick:()=>{if(have||rival)return;
   if(mode()==='rival'){if(RIVALS.length>=8){say('Up to 8 rivals','err');return}
    RIVALS.push(t.name);rchips();drawTeams();return}
   if(TEAMS.length>=8){say('Up to 8 teams','err');return}
   TEAMS.push({name:t.name,league:$('comp').value});tick($('comp').value);chips();drawTeams()}},
   (have?'✓ ':rival?'⚑ ':'')+t.name))}}
for(const r of document.querySelectorAll('input[name=mode]'))r.onchange=()=>drawTeams();
$('comp').onchange=async()=>{const k=$('comp').value;$('tlist').innerHTML='';TL=[];$('tq').style.display='none';
 if(!k)return;$('tlist').append(el('span',{class:'empty'},'Loading teams...'));
 try{const r=await fetch('/api/setup/teams?league='+encodeURIComponent(k));TL=await r.json();
  $('tq').style.display=TL.length>12?'':'none';$('tq').value='';
  if(!TL.length){$('tlist').innerHTML='';$('tlist').append(el('span',{class:'empty'},"Couldn't get the teams - is the Pi online?"));return}
  drawTeams()}catch(e){$('tlist').innerHTML='';$('tlist').append(el('span',{class:'empty'},"Couldn't get the teams."))}};
$('tq').oninput=drawTeams;
let TYPED=false;$('pq').oninput=()=>{TYPED=true};
async function findPlace(){const q=$('pq').value.trim();const R=$('pres');R.innerHTML='';if(q.length<2)return;
 R.append(el('span',{class:'empty'},'Searching...'));
 try{const r=await fetch('/api/setup/places?q='+encodeURIComponent(q));const L=await r.json();R.innerHTML='';
  if(!L.length){R.append(el('span',{class:'empty'},'Nothing found - try the nearest town.'));return}
  for(const p of L)R.append(el('button',{onclick:()=>{PLACE=p;TYPED=false;R.innerHTML='';$('plabel').value=p.name.slice(0,24);showPlace()}},
   p.name,' ',el('small',{},p.area+(p.timezone?' · '+p.timezone:''))))}
 catch(e){R.innerHTML='';R.append(el('span',{class:'empty'},"Couldn't search - is the Pi online?"))}}
$('pgo').onclick=findPlace;$('fpl').oninput=()=>tickKind('fpl',!!$('fpl').value.trim());$('pq').onkeydown=e=>{if(e.key==='Enter')findPlace()};
function tickKind(k,on){const c=document.querySelector('#boards input[data-kind="'+k+'"]');if(c)c.checked=on}
function autoDates(){const us=PLACE&&!PLACE.keep?PLACE.country==='US':S.dateAuto==='us';
 $('dauto').textContent='Automatic (now '+(us?'US: Sat Oct 24':'UK: Sat 24 Oct')+')'}
function showPlace(){autoDates();if(PLACE&&!PLACE.keep)tickKind('weather',true);$('ppick').textContent=PLACE?'✓ '+(PLACE.name||$('plabel').value)+(PLACE.area?', '+PLACE.area:'')+
 (PLACE.timezone?' · time zone '+PLACE.timezone:''):''}
function boards(){const B=$('boards');B.innerHTML='';let g='';
 for(const b of S.boards){if(b.group!==g){g=b.group;B.append(el('div',{class:'grp'},g))}
  const cb=el('input',{type:'checkbox','data-i':b.index,'data-league':b.league||'','data-kind':b.kind});cb.checked=b.on;
  B.append(el('label',{class:'cb'},cb,el('span',{},b.title),b.kind==='weather'?el('em',{},'uses step 3'):
   b.kind==='fpl'?el('em',{},'needs a team ID'):null))}}
let PANEL=null;
function pic(p){const tw=Math.round(p.pw*0.45),th=Math.round(p.ph*0.45),cols=p.w/p.pw,rows=p.h/p.ph;const d=el('span',{class:'pic'});
 d.style.gridTemplateColumns='repeat('+cols+','+tw+'px)';for(let i=0;i<cols*rows;i++){const b=el('i');b.style.width=tw+'px';b.style.height=th+'px';d.append(b)}return d}
function drawPanel(){const P=S.panel;$('psize').textContent=P.size+' dots'+(P.preset?'':' (a layout of your own)');
 const L=$('lay');L.innerHTML='';
 const opts=P.presets.concat(P.preset?[]:[{key:'',label:'Keep my own layout ('+P.size+')',w:0}]);
 for(const p of opts){const r=el('input',{type:'radio',name:'lay',value:p.key});r.checked=(p.key===PANEL.preset);
  const lab=el('label',{class:r.checked?'on':''},r,p.w?pic(p):el('span',{class:'pic'},''),el('span',{},p.label,p.use?el('br'):'',p.use?el('small',{},p.use):''));
  r.onchange=()=>{PANEL.preset=p.key;for(const x of L.querySelectorAll('label'))x.classList.remove('on');lab.classList.add('on')};
  L.append(lab)}
 $('hat').innerHTML='';for(const [k,n] of P.hats){const o=el('option',{value:k},n);if(k===P.hat)o.selected=true;$('hat').append(o)}
 $('pi').value=P.pi;$('pitch').innerHTML='';
 for(const v of P.pitches){const o=el('option',{value:v},'P'+v+' ('+v+' mm)');if(v===P.pitch)o.selected=true;$('pitch').append(o)}
 $('upside').checked=P.upside}
$('ptest').onclick=async()=>{await fetch('/api/testcard',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({card:'panel'})});
 say('The panel test is on the board for a minute.','ok')};
async function load(again){S=await (await fetch('/api/setup')).json();
 if(S.code){if(!again&&await atBoard())return load(true);       /* set up already, and a phone the board doesn't know */
  $('save').disabled=true;$('ptest').disabled=true;say('Nothing to show without the code from the board. Go back to Setup, or open this page again to type it.','err');return}CL=S.countdownLeagues||{};
 PANEL={preset:S.panel.preset};drawPanel();
 TEAMS=S.teams.slice();chips();RIVALS=(S.rivals||[]).slice();rchips();
 for(const g of S.picker){const og=el('optgroup',{label:g.group});for(const l of g.leagues)og.append(el('option',{value:l.key},l.name));$('comp').append(og)}
 if(S.place&&S.place.lat!=null){PLACE={name:S.place.label,area:'',lat:S.place.lat,lon:S.place.lon,timezone:S.place.timezone,keep:true};
  $('plabel').value=S.place.label;showPlace()}
 boards();$('fplw').style.display=S.hasFpl?'':'none';$('fpl').value=S.fpl||'';
 $('welw').style.display=S.hasWelcome?'':'none';$('wel').value=S.welcome||'';
 $('six').append(el('option',{value:''},'None'));for(const t of S.sixTeams){const o=el('option',{value:t},t);if(t===S.six)o.selected=true;$('six').append(o)}
 $('datef').value=S.dateFormat||'auto';autoDates();
 $('pinw').hidden=!!S.pinSet;$('pinon').hidden=!S.pinSet;
 if(!S.done)say('Nothing is saved until you tap Save.')}
$('save').onclick=async()=>{
 const on={};for(const c of document.querySelectorAll('#boards input'))on[c.dataset.i]=c.checked;
 const body={teams:TEAMS,rivals:RIVALS,boards:on,six:$('six').value,
  panel:{preset:PANEL.preset,hat:$('hat').value,pi:$('pi').value,pitch:+$('pitch').value,upside:$('upside').checked}};
 if(PLACE&&!PLACE.keep)body.place={lat:PLACE.lat,lon:PLACE.lon,label:$('plabel').value.trim()||PLACE.name,timezone:PLACE.timezone,country:PLACE.country||''};
 else if(PLACE&&$('plabel').value.trim()!==S.place.label)body.place={lat:PLACE.lat,lon:PLACE.lon,label:$('plabel').value.trim(),timezone:''};
 body.dateFormat=$('datef').value;
 if(S.hasFpl)body.fpl=$('fpl').value.trim();
 if(S.hasWelcome&&$('wel').value.trim())body.welcome=$('wel').value.trim();
 const newPin=S.pinSet?'':$('spin').value.trim();
 if(TYPED&&$('pq').value.trim()){say('Not saved yet: tap your town in the list in step 3, or clear the box','err');   /* typed, never picked: it was dropped without a word */
  $('pq').scrollIntoView({behavior:'smooth',block:'center'});if(!$('pres').querySelector('button'))findPlace();return}
 if(newPin&&!/^\d{4,8}$/.test(newPin)){say('The PIN is 4 to 8 digits','err');$('spin').focus();return}
 if(newPin&&!await atBoard()){say('Nothing saved. A PIN needs the code from the board: try again, or clear the PIN and save without one.','err');return}
 $('save').disabled=true;say('Saving...');
 try{const r=await fetch('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const j=await r.json();if(!r.ok||!j.ok)throw new Error(j.error||'not saved');
  if(newPin){const p=await fetch('/api/pin/set',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pin:newPin})});
   const pj=await p.json().catch(()=>({}));if(!p.ok||pj.ok===false)throw new Error('Saved, but the PIN wasn\'t set: '+(pj.error||'try Settings › Advanced'));
   S.pinSet=true;$('spin').value=''}
  say('Saved','ok');const next=()=>{location.href='/welcome?first=1'};
  if(j.panel||j.restart)setTimeout(async function back(n){             /* the board goes away for a moment: wait here, with the reason on show */
   try{if((await fetch('/api/status',{cache:'no-store'})).ok)return next()}catch(e){}
   if((n||0)<40)setTimeout(back,2000,(n||0)+1);else next()},8000);
  else setTimeout(next,500);
  $('donemsg').textContent=j.panel?'The board is restarting for the new panel settings, about 15 seconds. This page carries on by itself when it\'s back; then try the panel test.':
   j.restart?'The board is restarting for the new time zone, about 15 seconds. This page carries on by itself when it\'s back.':
   'The board shows the changes after the current board.';$('done').classList.add('show');window.scrollTo({top:0,behavior:'smooth'})}
 catch(e){say(e.message,'err')}finally{$('save').disabled=false}};
load();
</script></body></html>"""
