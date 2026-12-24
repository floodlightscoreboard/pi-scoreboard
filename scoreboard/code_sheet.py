# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The sheet that asks a phone for the code on the board (panelcode.py), for Health and both Setup pages.

    if(!await atBoard())return;      // true straight away on a phone the board knows, or when there's a PIN

It puts the code up as it opens, sends it as soon as there are six digits, and answers false if it's closed.
The pages keep it above their own script; it needs nothing of theirs.
"""

CODE_SHEET = r"""<style>
#codes{color:var(--ink);background:var(--s1);border:1px solid var(--rule2);border-radius:16px;padding:20px;width:min(360px,calc(100vw - 32px));
 box-sizing:border-box;box-shadow:0 24px 64px rgba(0,0,0,.7);margin:auto;inset:0}
#codes::backdrop{background:rgba(0,0,0,.72)}
#codes h2{margin:0 0 6px;font-size:19px;letter-spacing:-.02em}
#codes p{margin:0 0 14px;font-size:14px;line-height:1.5;color:var(--t2)}
#coden{display:block;width:100%;box-sizing:border-box;font-size:30px;font-weight:700;letter-spacing:.22em;text-align:center;
 font-variant-numeric:tabular-nums;padding:10px 0 10px .22em;min-height:60px}
#codem{min-height:21px;margin:10px 0 0;color:var(--t2)}#codem.no{color:var(--against)}
#codes .cb{display:flex;gap:10px;margin-top:14px}#codes .cb button{flex:1}
#codes .ft{margin:14px 0 0;font-size:13px;color:var(--t3)}
</style>
<dialog id="codes" aria-labelledby="codeh"><h2 id="codeh">Type the code on the board</h2>
<p id="codet">It's lit up there now. This shows you're in the room with it, not just on the same Wi-Fi.</p>
<input id="coden" type="text" inputmode="numeric" pattern="[0-9]*" autocomplete="off" maxlength="7" aria-label="The six-digit code on the board" aria-describedby="codem">
<p id="codem" role="status"></p>
<div class="cb"><button type="button" id="codex">Cancel</button><button type="button" id="codea" hidden>Show a new code</button></div>
<p class="ft">Once only: this phone or computer is then remembered.</p></dialog>
<script>
var atBoard=(()=>{const q=i=>document.getElementById(i),d=q('codes'),n=q('coden'),m=q('codem'),a=q('codea');let done=null,busy=false,tick=0;
 const say=(t,no)=>{m.textContent=t;m.className=no?'no':''};
 const ask=(u,b)=>fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})}).then(r=>r.json());
 function end(ok){clearInterval(tick);if(d.open)d.close();const f=done;done=null;if(f)f(ok)}
 function left(s){clearInterval(tick);const t0=Date.now();const p=()=>{const r=Math.round(s-(Date.now()-t0)/1000);
   if(r<=0){clearInterval(tick);say('That code has run out.',true);a.hidden=false}};tick=setInterval(p,1000)}
 async function show(){a.hidden=true;n.value='';say('');try{const j=await ask('/api/code/show');if(j.ok&&!j.needed)return end(true);
   if(!j.ok){say(j.error||'The board did not answer.',true);a.hidden=false;return}
   if(!j.panel)q('codet').textContent='This board has no panel here, so the code is in the window the board was started from.';
   left(j.seconds);n.focus()}catch(e){say("Couldn't reach the board.",true);a.hidden=false}}
 async function send(){const c=n.value.replace(/\D/g,'');if(c.length!==6||busy)return;busy=true;say('Checking…');
  try{const j=await ask('/api/code',{code:c});if(j.ok){end(true)}else{n.value='';say(j.error||'Not right.',true);a.hidden=!/run out|Too many/.test(j.error||'');n.focus()}}
  catch(e){say("Couldn't reach the board.",true)}busy=false}
 n.oninput=send;n.onkeydown=e=>{if(e.key==='Enter')send()};a.onclick=show;q('codex').onclick=()=>end(false);
 d.addEventListener('cancel',e=>{e.preventDefault();end(false)});
 return async()=>{try{const j=await (await fetch('/api/code',{cache:'no-store'})).json();if(!j.needed)return true}catch(e){return true}
  if(done)end(false);return new Promise(r=>{done=r;d.showModal();show()})}})();
</script>"""
