# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""HTML for Home › Bins (W59, served at /bins): Bins out, the next collections, and each bin's rules."""

from .web_pages import APP_HEAD, _BASE_CSS, nav

BINS_PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Bins</title>""" + APP_HEAD + """
<style>""" + _BASE_CSS + """
@media (max-width:599px){body{padding-bottom:calc(140px + env(safe-area-inset-bottom))}}
.due{display:none;align-items:center;gap:12px;background:#10261a;border:1px solid #2fb36b;border-radius:10px;padding:12px;margin-bottom:12px}
.due.show{display:flex}.due b{flex:1;font-size:16px}
.due button{background:#2fb36b;border-color:#2fb36b;color:#06150c;font-weight:600;min-height:44px}
.nx{display:flex;gap:10px;align-items:center;padding:7px 0;border-top:1px solid #262626;font-size:14px}
.nx:first-child{border-top:0}.nx .d{width:96px;flex:none;color:#bbb}
.dot{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:5px;vertical-align:-1px}
.bin{border-top:1px solid #2a2a2a;padding:12px 0}.bin:first-child{border-top:0;padding-top:0}
.g{display:grid;grid-template-columns:1fr 1fr;gap:8px}@media (max-width:420px){.g{grid-template-columns:1fr}}
.bin label{display:block;font-size:12px;color:#9a9a9a;margin:6px 0 3px}
.bin input,.bin select,.top input{width:100%;background:#0d0d0d;color:#ddd;border:1px solid #3a3a3a;border-radius:6px;padding:8px;font-size:16px}
.sub{margin-top:8px;padding:8px;border:1px dashed #333;border-radius:8px}
.sub h4{margin:0 0 4px;font-size:13px;color:#bbb;font-weight:600}
.mv{display:flex;gap:6px;align-items:center;margin-top:6px}.mv input{flex:1}.mv span{color:#888}
.link{background:none;border:0;color:#7cc4ff;padding:6px 0;font-size:14px;cursor:pointer}
.wait{color:#e8c25a;font-size:13px;margin-top:6px}
details.sub summary{cursor:pointer;font-size:13px;color:#7cc4ff;list-style:none}
details.sub[open] summary{color:#bbb;font-weight:600}
.top{display:grid;grid-template-columns:1fr 1fr;gap:8px}.top label{font-size:12px;color:#9a9a9a}
.sw{display:flex;align-items:center;gap:8px;min-height:44px}
#msg{min-height:20px;color:#8fe0b0;margin-top:8px}#msg.bad{color:#f1a29d}
</style></head><body>
""" + nav("/bins") + """
<h1>Bins</h1>
<div class="due" id="due"><b id="dueText"></b><button onclick="binsOut()">Bins out</button></div>
<h2>Coming up</h2>
<div class="card" id="next"><p class="dim">Add your bins below.</p></div>
<h2>Your bins</h2>
<div class="card">
<p class="dim" style="margin-top:0">The board shows <b>BINS TONIGHT</b> the evening before, and <b>BIN DAY</b> on the
morning until 9am, until someone taps Bins out. Give each bin any collection date: the rest follow from it. Check
the list above against your council's calendar.</p>
<label class="sw"><input type="checkbox" id="on"> Show bin night on the board</label>
<div class="top"><div><label for="ev">Remind from (the day before)</label><input id="ev" type="time"></div>
<div><label for="ob">Out by (the council's time)</label><input id="ob" type="time"></div></div>
<div id="list" style="margin-top:12px"></div>
<button class="link" onclick="addBin()">+ Add a bin</button>
<div class="btns" style="margin-top:10px"><button class="go" onclick="save()">Save</button></div>
<div id="msg"></div>
</div>
<script>
const COLS=[['blue','Blue','#2866ff'],['brown','Brown','#965a28'],['black','Black (shown dark grey)','#6e6e78'],['grey','Grey','#a0a0aa'],
 ['green','Green','#28aa46'],['purple','Purple','#9646c8'],['red','Red','#dc2828'],['yellow','Yellow','#f0c81e']];
const HEX=Object.fromEntries(COLS.map(c=>[c[0],c[2]]));
let B={enabled:true,evening:'18:00',outBy:'06:30',list:[]};
const $=id=>document.getElementById(id);
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function note(t,bad){$('msg').textContent=t;$('msg').className=bad?'bad':''}
async function post(u,body){const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const j=await r.json().catch(()=>({}));if(!r.ok||j.ok===false)throw new Error(j.error||'Not saved');return j}
function day(iso){const d=new Date(iso+'T12:00');return d.toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short'})}
function every(n){return '<option value="1"'+(n==1?' selected':'')+'>Every week</option>'+[2,3,4].map(k=>'<option value="'+k+'"'+(n==k?' selected':'')+'>Every '+k+' weeks</option>').join('')}
function draw(){const L=$('list');L.innerHTML='';B.list.forEach((b,i)=>{const ch=(b.changes||[])[0]||{};const d=document.createElement('div');d.className='bin';
 d.innerHTML='<div class="g"><div><label>Name</label><input data-k="name" value="'+esc(b.name||'')+'" maxlength="24"></div>'+
 '<div><label>Colour</label><select data-k="colour">'+COLS.map(c=>'<option value="'+c[0]+'"'+(b.colour==c[0]?' selected':'')+'>'+c[1]+'</option>').join('')+'</select></div>'+
 '<div><label>How often</label><select data-k="every">'+every(b.every||1)+'</select></div>'+
 '<div><label>A collection date</label><input data-k="next" type="date" value="'+esc(b.next||'')+'"></div></div>'+
 '<details class="sub"'+(ch.from?' open':'')+'><summary>'+(ch.from?'A change from a date':'+ A change from a date (a new pattern, such as three-weekly)')+'</summary><div class="g"><div><label>From</label><input data-c="from" type="date" value="'+esc(ch.from||'')+'"></div>'+
 '<div><label>Then</label><select data-c="every">'+every(ch.every||b.every||1)+'</select></div>'+
 '<div><label>First collection after the change</label><input data-c="next" type="date" value="'+esc(ch.next||'')+'"></div></div>'+
 (ch.from&&!ch.next?'<div class="wait">Waiting for the new dates: this bin won\\'t show from '+day(ch.from)+' until you add the first one.</div>':'')+'</details>'+
 '<div class="sub"><h4>Moved collections (Christmas, bank holidays)</h4><div data-mv></div><button class="link" data-addmv>+ Add a moved collection</button></div>'+
 '<button class="link" style="color:#f1a29d" data-rm>Remove this bin</button>';
 const mv=d.querySelector('[data-mv]');(b.moved||[]).forEach((m,j)=>{const r=document.createElement('div');r.className='mv';
  r.innerHTML='<input type="date" data-f value="'+esc(m.from||'')+'"><span>to</span><input type="date" data-t value="'+esc(m.to||'')+'" title="Leave blank if it\\'s skipped"><button class="link" data-x>✕</button>';
  r.querySelector('[data-x]').onclick=()=>{grab();B.list[i].moved.splice(j,1);draw()};mv.append(r)});
 d.querySelector('[data-addmv]').onclick=()=>{grab();(B.list[i].moved=B.list[i].moved||[]).push({from:'',to:''});draw()};
 d.querySelector('[data-rm]').onclick=()=>{grab();B.list.splice(i,1);draw()};L.append(d)})}
function grab(){B.enabled=$('on').checked;B.evening=$('ev').value||'18:00';B.outBy=$('ob').value||'06:30';
 [...$('list').children].forEach((d,i)=>{const b=B.list[i];d.querySelectorAll('[data-k]').forEach(e=>b[e.dataset.k]=e.value);
  const c={};d.querySelectorAll('[data-c]').forEach(e=>c[e.dataset.c]=e.value);b.changes=c.from?[c]:[];
  b.moved=[...d.querySelectorAll('.mv')].map(r=>({from:r.querySelector('[data-f]').value,to:r.querySelector('[data-t]').value})).filter(m=>m.from)})}
function addBin(){grab();B.list.push({name:'',colour:'blue',every:2,next:''});draw()}
function show(st){const nx=$('next');nx.innerHTML='';if(!st.next.length){nx.innerHTML='<p class="dim">Add your bins below.</p>'}
 st.next.forEach(n=>{const r=document.createElement('div');r.className='nx';r.innerHTML='<span class="d">'+day(n.date)+'</span><span>'+
  n.bins.map(b=>'<span class="dot" style="background:'+HEX[b.colour]+'"></span>'+esc(b.name)).join(' &nbsp; ')+'</span>';nx.append(r)});
 const due=st.due;$('due').classList.toggle('show',!!due);if(due)$('dueText').textContent=(due.when==='tonight'?'Bins tonight: ':'Bin day: ')+due.bins.join(', ')}
async function load(){const j=await (await fetch('/api/bins')).json();B=Object.assign(B,j.bins||{});B.list=B.list||[];
 $('on').checked=B.enabled!==false;$('ev').value=B.evening||'18:00';$('ob').value=B.outBy||'06:30';draw();show(j.status)}
async function save(){grab();try{const j=await post('/api/bins',B);note('Saved');show(j.status);B=Object.assign(B,j.bins);draw()}catch(e){note(e.message,true)}}
async function binsOut(){try{const j=await post('/api/bins/out',{});show(j.status);note('Thanks: no more reminders for this collection')}catch(e){note(e.message,true)}}
load();
</script></body></html>"""
