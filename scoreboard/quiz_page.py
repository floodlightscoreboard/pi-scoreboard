# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""HTML for Home › Quiz (W44, served at /quiz): start a quiz, score it, time the rounds."""

from .web_pages import APP_HEAD, _BASE_CSS, nav

QUIZ_PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Quiz night</title>""" + APP_HEAD + """
<style>""" + _BASE_CSS + """
@media (max-width:599px){body{padding-bottom:calc(140px + env(safe-area-inset-bottom))}}
.t{display:flex;align-items:center;gap:8px;padding:9px 0;border-top:1px solid #262626}.t:first-child{border-top:0}
.t .n{flex:1;font-size:16px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.t .s{width:44px;text-align:right;font-size:20px;font-weight:700;font-variant-numeric:tabular-nums}
.t button{min-width:44px;min-height:44px;padding:0 8px}
.sw{display:inline-block;width:10px;height:22px;border-radius:3px;flex:none}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.row input{flex:1;min-width:120px;background:#0d0d0d;color:#ddd;border:1px solid #3a3a3a;border-radius:6px;padding:9px;font-size:16px}
.big{font-size:28px;font-weight:700;font-variant-numeric:tabular-nums;min-width:90px;text-align:center}
.tm button{min-height:44px}
#msg{min-height:20px;color:#8fe0b0;margin-top:8px}#msg.bad{color:#f1a29d}
.danger{color:#f1a29d}
</style></head><body>
""" + nav("/quiz") + """
<h1>Quiz night</h1>
<div id="setup">
<p class="dim">Type the teams in, then start: the panel shows the scores until you end the quiz.</p>
<div class="card"><div id="names"></div>
<button class="link" id="add" onclick="addName()">+ Another team</button>
<div class="row" style="margin-top:10px"><label for="rounds" class="dim">Rounds</label><input id="rounds" type="number" min="0" max="20" value="6" style="max-width:90px;flex:none"></div>
<div class="btns" style="margin-top:12px"><button class="go" onclick="start()">Start the quiz</button></div></div>
</div>
<div id="live" hidden>
<h2>Scores</h2><div class="card" id="teams"></div>
<h2>Round</h2>
<div class="card"><div class="row"><button onclick="act({do:'round',step:-1})" aria-label="Previous round">‹</button>
<span class="big" id="round"></span><button onclick="act({do:'round',step:1})" aria-label="Next round">›</button></div>
<div class="row" style="margin-top:10px"><input id="rname" placeholder="Round name, e.g. Music" maxlength="16"><button onclick="act({do:'name',name:document.getElementById('rname').value})">Set</button></div></div>
<h2>Timer</h2>
<div class="card tm"><div class="row"><span class="big" id="timer">–</span>
<button onclick="act({do:'timer',seconds:30})">30s</button><button onclick="act({do:'timer',seconds:60})">1m</button>
<button onclick="act({do:'timer',seconds:120})">2m</button><button onclick="act({do:'timer',seconds:180})">3m</button>
<button onclick="act({do:'stop'})">Stop</button></div></div>
<div class="btns" style="margin-top:12px"><button class="go" id="win" onclick="act({do:'winners'})">Show the winners</button>
<button class="danger" onclick="if(confirm('End the quiz? The scores are cleared next time you start one.'))act({do:'end'})">End the quiz</button></div>
</div>
<div id="msg"></div>
<script>
const COL=['#ff5a5a','#50a0ff','#5ad26e','#e6b428','#be6edc','#3cc8c8'];
const $=id=>document.getElementById(id);let Q=null,POLL=null;
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function note(t,bad){$('msg').textContent=t;$('msg').className=bad?'bad':''}
function addName(v){const n=$('names');if(n.children.length>=6)return;const i=document.createElement('div');i.className='row';i.style.marginTop='6px';
 i.innerHTML='<span class="sw" style="background:'+COL[n.children.length]+'"></span><input maxlength="14" placeholder="Team '+(n.children.length+1)+'" value="'+esc(v||'')+'">';n.append(i);$('add').hidden=n.children.length>=6}
async function act(b){try{const r=await fetch('/api/quiz',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});
 const j=await r.json();if(!r.ok||j.ok===false)throw new Error(j.error||'Not done');Q=j.quiz;draw();note('')}catch(e){note(e.message,true)}}
function start(){const names=[...$('names').querySelectorAll('input')].map(i=>i.value.trim()).filter(Boolean);act({do:'start',teams:names,rounds:+$('rounds').value||0})}
function draw(){if(!Q)return;$('setup').hidden=Q.on;$('live').hidden=!Q.on;if(!Q.on)return;
 const T=$('teams');T.innerHTML='';Q.teams.forEach((t,i)=>{const d=document.createElement('div');d.className='t';
  d.innerHTML='<span class="sw" style="background:'+COL[i]+'"></span><span class="n">'+esc(t.name)+'</span><span class="s">'+t.score+'</span>'+
  [-1,1,2,3].map(p=>'<button data-p="'+p+'">'+(p>0?'+':'−')+Math.abs(p)+'</button>').join('');
  d.querySelectorAll('button').forEach(b=>b.onclick=()=>act({do:'score',team:i,points:+b.dataset.p}));T.append(d)});
 $('round').textContent='Round '+Q.round+(Q.rounds?' of '+Q.rounds:'');
 $('timer').textContent=Q.timer==null?'–':(Q.timer>0?Math.floor(Q.timer/60)+':'+String(Q.timer%60).padStart(2,'0'):'Up');
 $('win').textContent=Q.winners?'Back to the scores':'Show the winners'}
async function load(){try{const j=await (await fetch('/api/quiz',{cache:'no-store'})).json();Q=j.quiz;draw()}catch(e){}}
for(let k=0;k<4;k++)addName();load();setInterval(()=>{if(!document.hidden&&Q&&Q.on)load()},1000);
</script></body></html>"""
