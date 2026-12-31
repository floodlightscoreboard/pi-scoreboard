# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""HTML for Home › Scenes (W50, served at /scenes): leave one on for the evening, and when they come round by themselves."""

from .web_pages import APP_HEAD, _BASE_CSS, nav

SCENES_PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Scenes</title>""" + APP_HEAD + """
<style>""" + _BASE_CSS + """
body{max-width:720px}[hidden]{display:none!important}
.now{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:center;padding:14px;margin:0 0 16px;border:1px solid var(--rule2);border-radius:10px;background:var(--s1)}
.now b{display:block}.now small{font-size:14px;color:var(--t2)}.now button{min-height:44px;padding:0 18px;background:var(--ink);border-color:var(--ink);color:#000;font-weight:700}
.sc{padding:0 0 18px;margin:0 0 18px;border-bottom:1px solid var(--rule)}.sc:last-child{border:0;margin:0}
.sc img{display:block;width:100%;height:auto;aspect-ratio:4/1;background:#000;border-radius:2px}
.sc .r{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:center;margin-top:10px}
.sc b{display:block;font-size:16px}.sc small{display:block;font-size:13px;color:var(--t2)}
.sc button,.sc a.btn{min-height:44px;padding:0 16px;white-space:nowrap}.sc a.btn{display:inline-flex;align-items:center;border:1px solid var(--rule2);border-radius:10px;color:inherit;text-decoration:none;font-size:14px}
.sc.is button{background:var(--ink);border-color:var(--ink);color:#000}
.turn{display:flex;align-items:center;gap:8px;min-height:44px;font-size:14px;color:var(--t2)}.turn input{width:20px;height:20px;margin:0;accent-color:var(--ink)}
.opt{display:grid;grid-template-columns:24px minmax(0,1fr);gap:12px;align-items:center;min-height:60px;border-top:1px solid var(--rule)}
.opt input{width:22px;height:22px;margin:0;accent-color:var(--ink)}.opt b{font-weight:600}.opt small{display:block;font-size:13px;color:var(--t2)}
.tm{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:14px 0 0}.tm label{font-size:13px;color:var(--t2)}.tm input{width:100%;min-height:48px;font-size:16px;margin-top:4px}
#msg{min-height:20px;margin:10px 0;font-size:14px;color:var(--t2)}#msg.bad{color:var(--against)}
</style></head><body>
""" + nav("/scenes") + """
<h1>Scenes</h1>
<p class="dim">For evenings with nothing on. Put one up now and it stays until 5am or you stop it. A game of yours still takes over.</p>
<div class="now" id="now" role="status" hidden><span><b id="nt"></b><small>Until 5am, or your team’s next game</small></span><button type="button" id="stop">Stop</button></div>
<div id="msg" role="status"></div>
<div id="list"></div>
<h2>By themselves</h2>
<div role="radiogroup" aria-label="When scenes come round">
<label class="opt"><input type="radio" name="show" value="evening"><span><b>Now and then, then more later on</b><small id="t1"></small></span></label>
<label class="opt"><input type="radio" name="show" value="now"><span><b>Just now and then</b><small id="t2"></small></span></label>
<label class="opt"><input type="radio" name="show" value="off"><span><b>Off</b><small>Only when you put one up from here</small></span></label></div>
<div class="tm" id="tm"><label>Now and then from<input type="time" id="from"></label><label id="latel">More from<input type="time" id="late"></label></div>
<script>
const $=id=>document.getElementById(id);let D=null;
function note(t,bad){$('msg').textContent=t||'';$('msg').className=bad?'bad':''}
async function post(u,body){const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});
 const j=await r.json().catch(()=>({}));if(!r.ok||j.ok===false)throw new Error(j.error||"The Pi didn't answer. Nothing changed.");return j}
function show(d){const first=!D;D=d;const p=d.scenes.find(s=>s.key===d.picked);$('now').hidden=!p;if(p)$('nt').textContent=p.name+' is on';
 $('t1').textContent='One every ten minutes from '+d.from+', then most of the evening from '+d.late;$('t2').textContent='One every ten minutes from '+d.from;
 document.querySelectorAll('[name=show]').forEach(r=>r.checked=r.value===d.show);$('from').value=d.from;$('late').value=d.late;$('tm').hidden=d.show==='off';$('latel').hidden=d.show!=='evening';
 const L=$('list');if(first)d.scenes.forEach(s=>{const e=document.createElement('div');e.className='sc';e.id='s_'+s.key;
  e.innerHTML=(s.have?'<img alt="'+s.name+' on the panel" src="/api/scenes/'+s.key+'.png" width="768" height="192" loading="lazy">':'')+'<div class="r"><span><b>'+s.name+'</b><small></small></span>'+
   (s.have?'<button type="button"></button>':'<a class="btn" href="/health#premium">Premium</a>')+'</div>'+(s.have?'<label class="turn"><input type="checkbox"> Takes its turn by itself</label>':'');
  e.querySelector('small').textContent=s.about+(s.key==='window'&&s.have&&!d.place?'. Give the Weather board a place first':'');
  if(s.have){e.querySelector('button').onclick=()=>pick(s.key);e.querySelector('input').onchange=turns}L.append(e)});
 d.scenes.forEach(s=>{if(!s.have)return;const e=$('s_'+s.key),on=s.key===d.picked;e.classList.toggle('is',on);e.querySelector('button').textContent=on?'Stop':'Put it on';
  const t=e.querySelector('.turn');t.hidden=d.show==='off';t.querySelector('input').checked=s.on})}
async function load(){try{show(await (await fetch('/api/scenes',{cache:'no-store'})).json())}catch(e){}}
async function pick(k){try{show(await post('/api/scenes',D.picked===k?{off:1}:{scene:k}));note(D.picked?'On the panel':'')}catch(e){note(e.message,true)}}
$('stop').onclick=async()=>{try{show(await post('/api/scenes',{off:1}));note('')}catch(e){note(e.message,true)}};
async function set(v){try{show(await post('/api/scenes/settings',v));note('Saved')}catch(e){note(e.message,true);load()}}
function turns(){set({scenes:D.scenes.filter(s=>s.have&&$('s_'+s.key).querySelector('.turn input').checked).map(s=>s.key)})}
document.querySelectorAll('[name=show]').forEach(r=>r.onchange=()=>set({show:r.value}));
for(const k of ['from','late'])$(k).onchange=()=>{if($(k).value)set({[k]:$(k).value})};
load();setInterval(()=>{if(!document.hidden)load()},15000);
</script></body></html>"""
