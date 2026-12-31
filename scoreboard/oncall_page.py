# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""HTML for Home › On a call (W61, served at /oncall): how long you'll be, stop, and what it does."""

from .web_pages import APP_HEAD, _BASE_CSS, nav

ONCALL_PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>On a call</title>""" + APP_HEAD + """
<style>""" + _BASE_CSS + """
body{max-width:640px}[hidden]{display:none!important}
.how{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:0 0 14px}
.how button{min-height:56px;font-size:15px;font-weight:700}
.how button.on{background:var(--ink);border-color:var(--ink);color:#000}
.onnow{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:center;padding:14px;border:1px solid #5a1a1e;border-radius:10px;background:#1c0b0d}
.onnow.green{border-color:#1d6a3c;background:#0a1c11}
.onnow b{display:block;font-weight:700}.onnow small{font-size:14px;color:#d8b9bb}.onnow.green small{color:#b5d8c2}
.onnow button{min-height:44px;padding:0 18px;background:var(--ink);border-color:var(--ink);color:#000;font-size:15px;font-weight:700}
.f{margin:26px 0 18px}.f label{display:block;font-size:14px;font-weight:600;margin:0 0 6px}
.f input{width:100%;min-height:48px;font-size:16px}
.tk{display:grid;grid-template-columns:minmax(0,1fr) 24px;gap:12px;align-items:center;min-height:60px;border-top:1px solid var(--rule)}
.tk b{font-weight:600}.tk small{display:block;font-size:13px;color:var(--t2)}
.tk input{width:24px;height:24px;margin:0;accent-color:var(--ink)}
.cals{padding:0 0 10px 14px}.cals label{display:flex;gap:10px;align-items:center;min-height:40px;font-size:15px}.cals input{width:20px;height:20px;margin:0;accent-color:var(--ink)}
.cals p{margin:0;font-size:13px;color:var(--t2)}
details{margin-top:22px;border-top:1px solid var(--rule)}details summary{min-height:52px;display:flex;align-items:center;font-weight:600;cursor:pointer}
code{font-size:13px;word-break:break-all}
#msg{min-height:20px;margin-top:10px;font-size:14px;color:var(--t2)}#msg.bad{color:var(--against)}
</style></head><body>
""" + nav("/oncall") + """
<h1>On a call</h1>
<p class="dim">Tap how long you’ll be. The panel says so, whatever else is on, and counts it down.</p>
<div class="how" id="how" role="group" aria-label="How long">
<button type="button" data-m="15">15 minutes</button><button type="button" data-m="30">30 minutes</button>
<button type="button" data-m="60">1 hour</button><button type="button" data-m="">Until I stop</button></div>
<div class="onnow" id="onnow" role="status" hidden><span><b id="ot"></b><small id="os"></small></span><button type="button" id="stop">Stop</button></div>
<div id="msg" role="status"></div>
<div class="f"><label for="words">What it says</label><input id="words" type="text" maxlength="28" autocomplete="off" placeholder="On a call"></div>
<label class="tk" for="meetings"><span><b>Come on for meetings</b><small>When your calendar says you’re busy</small></span><input id="meetings" type="checkbox"></label>
<div class="cals" id="cals" hidden></div>
<label class="tk" for="comeIn"><span><b>Green light afterwards</b><small>COME IN, for a minute</small></span><input id="comeIn" type="checkbox"></label>
<label class="tk" for="holdGoals"><span><b>Hold goals until I’m done</b><small>They show once, when you finish</small></span><input id="holdGoals" type="checkbox"></label>
<details><summary>From an iPhone Focus or a Shortcut</summary>
<p class="dim">In Shortcuts, <b>Automation</b>, pick your Work Focus, <b>When turning on</b>, <b>Run immediately</b>, then <b>Get contents of URL</b> with Method POST:</p>
<p><code id="u1"></code></p><p class="dim">Do the same for <b>When turning off</b>:</p><p><code id="u2"></code></p>
<p class="dim">Add <code>?minutes=30</code> or <code>?until=11:30</code> to the first if you know how long. <a href="/guide#t-oncall">More in the Guide</a></p></details>
<script>
const $=id=>document.getElementById(id);let D=null,T0=0;
function note(t,bad){$('msg').textContent=t||'';$('msg').className=bad?'bad':''}
async function post(u,body){const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});
 const j=await r.json().catch(()=>({}));if(!r.ok||j.ok===false)throw new Error(j.error||"The Pi didn't answer. Nothing changed.");return j}
const goals=n=>n===1?' One game to catch up on.':n>1?' '+n+' games to catch up on.':'';
function show(d,all){D=d;const on=d.on,green=!on&&d.phase==='in';$('onnow').hidden=!on&&!green;$('onnow').classList.toggle('green',green);
 $('stop').textContent=green?'Done':'Stop';
 if(on){$('ot').textContent=d.until?'On until '+d.until:'On since '+d.since;
  $('os').textContent=(d.until?(d.minutes===1?'1 minute left.':d.minutes+' minutes left.'):'Until you stop it.')+(d.by==='meeting'?' From your calendar.':'')+goals(d.waiting)}
 else if(green){$('ot').textContent='Come in';$('os').textContent='Green for a minute.'+goals(d.waiting)}
 if(!all)return;const s=d.settings;if(document.activeElement!==$('words'))$('words').value=s.words==='ON A CALL'?'':s.words;
 for(const k of ['meetings','comeIn','holdGoals'])$(k).checked=s[k];
 const c=$('cals');c.innerHTML='';c.hidden=!s.meetings||(d.calendars.length===1);
 if(s.meetings&&!d.calendars.length){const p=document.createElement('p');p.innerHTML='Add a <a href="/settings">Calendar board</a> with your calendar’s link first.';c.append(p)}
 if(s.meetings&&d.calendars.length>1)d.calendars.forEach(n=>{const l=document.createElement('label'),i=document.createElement('input');i.type='checkbox';i.checked=!s.calendars.length||s.calendars.includes(n);
  i.onchange=()=>{const on=[...c.querySelectorAll('input')].filter(x=>x.checked).map(x=>x.dataset.n);if(!on.length){i.checked=true;note('Pick at least one calendar',true);return}
   set({calendars:on.length===d.calendars.length?[]:on})};i.dataset.n=n;l.append(i,document.createTextNode(n));c.append(l)})}
async function load(all){try{show(await (await fetch('/api/oncall',{cache:'no-store'})).json(),all)}catch(e){}}
async function set(v){try{show(await post('/api/oncall/settings',v),true);note('Saved')}catch(e){note(e.message,true);load(true)}}
document.querySelectorAll('#how button').forEach(b=>b.onclick=async()=>{document.querySelectorAll('#how button').forEach(x=>x.classList.toggle('on',x===b));
 const w=$('words').value.trim();try{show(await post('/api/oncall',{minutes:b.dataset.m||null,words:w}));note('On the panel now')}catch(e){b.classList.remove('on');note(e.message,true)}});
$('stop').onclick=async()=>{try{if(D&&!D.on){await fetch('/api/next',{method:'POST'});$('onnow').hidden=true}else show(await post('/api/oncall',{off:1}));
 document.querySelectorAll('#how button').forEach(x=>x.classList.remove('on'));note('')}catch(e){note(e.message,true)}};
$('words').onchange=()=>set({words:$('words').value.trim()||'On a call'});
for(const k of ['meetings','comeIn','holdGoals'])$(k).onchange=()=>set({[k]:$(k).checked});
$('u1').textContent=location.origin+'/api/oncall';$('u2').textContent=location.origin+'/api/oncall?off=1';
load(true);setInterval(()=>{if(!document.hidden)load(false)},5000);
</script></body></html>"""
