# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""HTML for "How much of a show" (served at /show, 23 Dec 2026): Essential, Recommended or Full, with a picture
of each from the panel and the 60-second tour. Opened when Premium's pack has just been installed, and from
Home's card. Data: /api/showlevel, /api/showlevel/picture.png, /api/tour (showlevel.py, showme.py)."""

import json

from .showlevel import LEVELS
from .web_pages import APP_HEAD, _BASE_CSS, nav

ALT = {"essential": "The live card: Harbour City 1, Ironbridge 0", "recommended": "A goal replay: Dubois from 18 yards",
       "full": "The tifo spells out Come on Harbour"}

SHOW_PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Your show</title>""" + APP_HEAD + """
<style>""" + _BASE_CSS + """
body{max-width:620px}
[hidden]{display:none!important}
h1{margin:12px 0 8px}
.lede{margin:0 0 18px;color:var(--t2)}
.lvs{display:flex;flex-direction:column;gap:12px}
.lv{display:flex;flex-direction:column;width:100%;min-height:0;padding:0;text-align:left;font-weight:400;color:var(--ink);background:var(--s1);
 border:2px solid var(--rule);border-radius:12px;overflow:hidden}
.lv[aria-checked=true]{border-color:var(--ink)}
.lv:active{transform:none}
.lv img{display:block;width:100%;height:auto;aspect-ratio:4/1;background:#000;border-bottom:1px solid var(--rule)}
.lv .b{display:flex;flex-direction:column;gap:2px;padding:12px 14px 13px}
.lv .n{display:flex;align-items:center;justify-content:space-between;gap:10px}
.lv .n b{font-size:17px;font-weight:700;letter-spacing:-.01em}
.lv .n span{font-size:13px;color:var(--t2);font-variant-numeric:tabular-nums}
.lv small{font-size:14px;line-height:1.4;color:var(--t2)}
.acts{display:flex;flex-direction:column;gap:8px;margin-top:18px}
.acts button{min-height:52px;border-radius:12px;font-size:16px}
.acts .go{font-weight:700}
#tour{font-weight:600;background:var(--s1);border:1px solid var(--rule2)}
.done{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:52px;padding:0 8px 0 16px;background:var(--s2);
 border:1px solid var(--rule2);border-radius:12px;font-weight:600}
.done span{display:flex;align-items:center;gap:9px}
.done i{width:9px;height:9px;border-radius:50%;background:var(--live)}
.done button{min-height:44px;padding:0 12px;background:none;border:0;font-weight:700;text-decoration:underline;text-underline-offset:3px}
#msg{min-height:20px;margin:10px 0 0;font-size:14px;color:var(--t2)}#msg.bad{color:var(--against)}
.foot{margin:6px 0 0;font-size:13px;color:var(--t2)}.foot a{color:inherit}
</style></head><body>
""" + nav("/show") + """
<main>
<h1>Premium is on</h1>
<p class="lede" id="q">How much of a show do you want when your teams play?</p>
<div class="lvs" role="radiogroup" aria-labelledby="q">""" + "".join(
    '<button class="lv" type="button" role="radio" data-l="%s" aria-checked="%s"><img src="/api/showlevel/picture.png?level=%s" '
    'alt="%s" width="768" height="192"><span class="b"><span class="n"><b>%s</b><span>%s</span></span><small>%s</small></span></button>'
    % (lv["id"], "true" if lv["id"] == "recommended" else "false", lv["id"], ALT[lv["id"]], lv["name"], lv["count"], lv["pick"])
    for lv in LEVELS) + """</div>
<div class="acts">
<button class="go" id="go" type="button">Turn on Recommended</button>
<div class="done" id="done" role="status" hidden><span><i></i><b id="donet"></b></span><button type="button" id="undo">Undo</button></div>
<button type="button" id="tour">Play the 60-second tour on the panel</button>
</div>
<p id="msg" role="status" aria-live="polite"></p>
<p class="foot">Change it any time in <a href="/settings#match">Setup, Match day</a>.</p>
</main>
<script>
const NAMES=""" + json.dumps({lv["id"]: lv["name"] for lv in LEVELS}) + """;
const $=id=>document.getElementById(id),FAIL="The Pi didn't answer. Nothing changed.";
let PICK='recommended',ON=null,TOUR=false,BUSY=false;
function say(t,bad){$('msg').textContent=t||'';$('msg').className=bad?'bad':''}
async function post(u,b){let r;try{r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})})}catch(e){throw new Error(FAIL)}
 const j=await r.json().catch(()=>({}));if(!r.ok||j.ok===false)throw new Error(j.error||FAIL);return j}
function paint(){for(const b of document.querySelectorAll('.lv')){const on=b.dataset.l===PICK;b.setAttribute('aria-checked',String(on));b.tabIndex=on?0:-1}
 const same=ON===PICK;$('go').hidden=same;$('done').hidden=!same;$('donet').textContent=NAMES[ON]?NAMES[ON]+' is on':'';
 $('go').textContent=PICK==='essential'?'Keep it at Essential':'Turn on '+NAMES[PICK];
 $('tour').textContent=TOUR?'Stop the tour':'Play the 60-second tour on the panel'}
for(const b of document.querySelectorAll('.lv')){b.onclick=()=>{PICK=b.dataset.l;say('');paint()};
 b.onkeydown=e=>{const L=[...document.querySelectorAll('.lv')],i=L.indexOf(b),d={ArrowDown:1,ArrowRight:1,ArrowUp:-1,ArrowLeft:-1}[e.key];
  if(d){e.preventDefault();const n=L[(i+d+L.length)%L.length];n.onclick();n.focus()}}}
$('go').onclick=async()=>{if(BUSY)return;BUSY=true;$('go').disabled=true;const l=PICK;
 try{await post('/api/showlevel',{level:l});ON=l;say('')}catch(e){say(e.message,true)}BUSY=false;$('go').disabled=false;paint();if(ON===l)$('undo').focus()};
$('undo').onclick=async()=>{if(BUSY)return;BUSY=true;try{await post('/api/showlevel',{undo:true});ON=null;say('Put back as it was.')}catch(e){say(e.message,true)}BUSY=false;paint()};
$('tour').onclick=async()=>{const stop=TOUR;try{await post('/api/tour',{stop:stop});TOUR=!stop;say(stop?'':'On the panel now.')}catch(e){say(e.message,true)}paint()};
async function look(){try{const s=await (await fetch('/api/showlevel',{cache:'no-store'})).json();const t=s.showing==='tour';
 if(TOUR!==t){TOUR=t;if(!t&&$('msg').textContent==='On the panel now.')say('')}return s}catch(e){}}
look().then(s=>{if(s&&s.picked&&s.level===s.picked){ON=PICK=s.picked}paint()});
setInterval(()=>{if(!document.hidden)look().then(paint)},3000);
paint();
</script></body></html>"""
