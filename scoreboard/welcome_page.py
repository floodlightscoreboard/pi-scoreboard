# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The title page (control-site redesign step 5), served at /welcome: "You're all set." after Finish setup, and
again from Setup › Replay the title page. An original LED player of your first team's sport (a footballer, a
rugby player, a quarterback, a basketball player, a hockey player, a batter, a golfer or a racing driver; about
70 x 95 dots, each with a role and a brightness) in that team's colours sweeps on once, beside the few facts the
board now knows and the panel as it looks right now: your welcome message, then the rotation. Data: /api/welcome
(the facts, the kit and the player), /frame.png?native=1."""
import json
import os

from .web_pages import APP_HEAD, FOUNDATION_CSS, LEDDOTS_JS

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "players", "soccer.json"), encoding="utf-8") as _f:
    ART = json.load(_f)

WELCOME_CSS = r"""
*{box-sizing:border-box}
[hidden]{display:none!important}
body{max-width:none;padding:0;margin:0;min-height:100dvh;overflow-x:hidden}
.wp{position:relative;min-height:100dvh;display:flex;flex-direction:column}
.top{position:absolute;z-index:2;left:0;right:0;top:0;display:flex;align-items:center;padding:calc(10px + env(safe-area-inset-top)) 16px 0}
.top .mark{font-weight:700;font-size:19px;letter-spacing:-.02em;color:var(--ink);text-decoration:none;min-height:44px;display:flex;align-items:center}
.poster{position:relative;width:100%;height:min(560px,66dvh);overflow:hidden}
.poster canvas{display:block;width:100%;height:100%}
.copy{position:relative;z-index:1;margin-top:-170px;padding:0 20px calc(28px + env(safe-area-inset-bottom));display:flex;flex-direction:column;gap:14px}
.kick{margin:0;font-size:13px;font-weight:700;color:var(--live);letter-spacing:.01em}
h1{margin:0;font-size:52px;font-weight:700;letter-spacing:-.04em;line-height:.98}
.lede{margin:0;font-size:16px;color:#D4D4D0;line-height:1.5;max-width:34ch}
.facts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:4px}
.facts div{border-top:1px solid var(--rule2);padding-top:10px}
.facts b{display:block;font-size:26px;font-weight:700;letter-spacing:-.03em;line-height:1}
.facts small{display:block;font-size:12px;color:var(--t2);margin-top:5px}
.pan{margin-top:6px;padding:12px;border:1px solid var(--rule2);border-radius:14px;background:var(--s1)}
.pan canvas{display:block;width:100%;aspect-ratio:4/1;background:#000;border-radius:2px}
.pan p{margin:10px 0 0;font-size:14px;color:var(--t2)}
.pan p b{display:block;color:var(--ink);font-size:15px}
a.go{display:flex;align-items:center;justify-content:center;min-height:56px;border-radius:12px;background:var(--ink);color:#000;font-weight:700;font-size:17px;text-decoration:none;margin-top:6px}
a.go:active{transform:scale(.98)}
.again{text-align:center;font-size:13px;color:var(--t3);margin:0}
.again a{color:var(--t2)}
.fade{opacity:0;transform:translateY(8px);animation:in .5s var(--out) forwards}
.d1{animation-delay:.55s}.d2{animation-delay:.7s}.d3{animation-delay:.85s}.d4{animation-delay:1s}
@keyframes in{to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.fade{animation:none;opacity:1;transform:none}}
@media (min-width:1024px){
 .wp{flex-direction:row;align-items:stretch}
 .top{right:auto;padding:24px 32px 0}
 .poster{width:min(52vw,760px);height:100dvh;flex:none}
 .copy{margin:0;flex:1;justify-content:center;padding:64px clamp(32px,6vw,96px);max-width:640px}
 h1{font-size:84px}.lede{font-size:18px}.facts b{font-size:34px}}
"""

WELCOME_PAGE = r"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>You're all set</title>""" + APP_HEAD + r"""
<style>""" + FOUNDATION_CSS + WELCOME_CSS + r"""</style></head><body>
<div class="wp">
<div class="top"><a class="mark" href="/">Scoreboard</a></div>
<div class="poster"><canvas id="poster" role="img" aria-label="A player drawn in LED dots"></canvas></div>
<main class="copy">
<p class="kick fade">Setup complete</p>
<h1 class="fade d1">You’re<br>all set.</h1>
<p class="lede fade d2" id="lede">The board knows your teams, your evenings and your TV. It takes it from here.</p>
<div class="facts fade d3" id="facts"></div>
<div class="pan fade d4"><canvas id="led" role="img" aria-label="The panel right now"></canvas>
<p id="pantext"><b>Look up: your welcome message is on the panel</b>Then it carries on with your rotation.</p></div>
<a class="go fade d4" href="/">Go to my board</a>
<p class="again fade d4">You can change any of this in <a href="/settings">Setup</a>.</p>
</main>
</div>
<script>""" + LEDDOTS_JS + r"""</script>
<script>
const $=id=>document.getElementById(id);
let ART=__ART__;
const REDUCE=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
const FIRST=new URLSearchParams(location.search).has('first');
const BASE={K:[214,160,120],R:[70,54,44],B:[236,236,240],Q:[96,96,104],L:[246,246,240],P:[44,44,50],E:[70,46,40],
 M:[176,180,188],T:[176,124,70],V:[40,44,54],N:[34,34,38]};
let KIT={S:[218,41,28],H:[242,242,242],W:[238,238,238],D:[78,78,86],O:[218,41,28]};
/* the palette: the fixed colours (this sport's ball, stick, visor...), your club's kit, then how this sport's kit
   differs - "S" (the shorts match the vest), "S:0.5" (a darker shade of it) or a colour of its own */
let PAL={};
function palette(){PAL=Object.assign({},BASE,ART.base||{},KIT);const k=ART.kit||{};
 for(const r in k){const v=k[r];if(typeof v==='string'){const p=v.split(':'),c=PAL[p[0]],f=p[1]?parseFloat(p[1]):1;if(c)PAL[r]=c.map(x=>x*f)}else PAL[r]=v}}
function colour(ch){return PAL[ch]||null}
/* each dot keeps its role (recoloured for your club) and its own brightness: 25 is the role's colour, above that it lifts towards white */
function lit(ch,l){const c=colour(ch);if(!c)return null;const b=parseInt(l,36)/25;return b<=1?c.map(v=>v*b):c.map(v=>v+(255-v)*(b-1)*.6)}
let T0=0,DONE=false;
function paint(ts){const el=$('poster');const r=el.getBoundingClientRect();if(!r.width)return;
 const desk=matchMedia('(min-width:1024px)').matches,Wc=r.width,Hc=r.height,aw0=ART.roles[0].length,pitch=desk?Math.max(6,Math.min(9,Wc/96)):Math.min(Math.max(4.4,Wc/80),Wc/(aw0+4));
 const cols=Math.floor(Wc/pitch),rows=Math.floor(Hc/pitch),dpr=Math.min(window.devicePixelRatio||1,2);
 if(el.width!==Math.round(Wc*dpr)||el.height!==Math.round(Hc*dpr)){el.width=Math.round(Wc*dpr);el.height=Math.round(Hc*dpr)}
 const g=el.getContext('2d');g.setTransform(dpr,0,0,dpr,0,0);g.fillStyle='#000';g.fillRect(0,0,Wc,Hc);
 const art=ART.roles,lv=ART.levels,ah=art.length,aw=art[0].length;
 const ox=desk?Math.round((cols-aw)/2)+2:cols-aw-2,oy=desk?Math.round((rows-ah)/2):Math.max(8,Math.round(rows*.08));
 /* the sweep: a diagonal front crosses the grid in 700 ms; dots flare white as it passes, then settle. Once. */
 const t=REDUCE?99:(ts-T0)/1000,span=cols+rows,front=t/.7*span,rad=pitch*.4;
 for(let y=0;y<rows;y++)for(let x=0;x<cols;x++){const cx=(x+.5)*pitch,cy=(y+.5)*pitch,ax=x-ox,ay=y-oy;
  const ch=ax>=0&&ay>=0&&ax<aw&&ay<ah?art[ay].charAt(ax):'.';const c=ch==='.'?null:lit(ch,lv[ay].charAt(ax));const d=front-(x+(rows-y));
  if(!c||d<0){g.fillStyle='rgba(255,255,255,0.055)';g.beginPath();g.arc(cx,cy,rad*.8,0,6.2832);g.fill();continue}
  const flare=REDUCE?0:Math.max(0,1-d/6);
  const fade=desk?1:Math.max(.26,Math.min(1,1-(cy-Hc*.55)/(Hc*.4)));    /* the lower part dims under the headline */
  g.fillStyle='rgb('+((c[0]+(255-c[0])*flare)*fade|0)+','+((c[1]+(255-c[1])*flare)*fade|0)+','+((c[2]+(255-c[2])*flare)*fade|0)+')';
  g.beginPath();g.arc(cx,cy,rad,0,6.2832);g.fill()}
 if(!REDUCE&&t<1.6){g.globalCompositeOperation='lighter';g.globalAlpha=.22;g.filter='blur('+(pitch*1.2)+'px)';g.drawImage(el,0,0,Wc,Hc);g.filter='none';g.globalAlpha=1;g.globalCompositeOperation='source-over'}
 if(t>1.6)DONE=true}
function loop(ts){paint(ts);if(!DONE)requestAnimationFrame(loop)}
function start(){T0=performance.now();DONE=false;requestAnimationFrame(loop)}
window.addEventListener('resize',()=>{DONE=false;requestAnimationFrame(ts=>{T0=ts-99999;loop(ts)})});
/* the panel as it looks right now: your welcome message, then the rotation */
let FNO='';async function panel(){if(!document.hidden&&window.LedDots){try{const r=await fetch('/frame.png?native=1&since='+FNO,{cache:'no-store'});
 if(r.status===200){FNO=r.headers.get('X-Frame')||'';const b=await createImageBitmap(await r.blob());const c=document.createElement('canvas');c.width=b.width;c.height=b.height;
  const x=c.getContext('2d');x.drawImage(b,0,0);LedDots.draw($('led'),{w:b.width,h:b.height,d:x.getImageData(0,0,b.width,b.height).data})}}catch(e){}}
 setTimeout(panel,document.hidden?1500:300)}
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
async function load(){let w={};try{w=await (await fetch('/api/welcome',{cache:'no-store'})).json()}catch(e){}
 if(w.art&&w.art.roles&&w.art.levels)ART=w.art;
 if(w.kit&&w.kit.S)KIT=w.kit;
 palette();
 $('poster').setAttribute('aria-label',(ART.label||'A player')+(w.kitTeam?', in '+w.kitTeam+' colours':'')+', drawn in LED dots');
 const f=[];if(w.teams!=null)f.push([w.teams,w.teams===1?'team followed':'teams followed']);if(w.boards!=null)f.push([w.boards,'boards in the loop']);
 if(w.night)f.push([w.night==='sunset'?'Sunset':w.night,'night begins']);
 $('facts').innerHTML=f.map(x=>'<div><b class="n">'+esc(x[0])+'</b><small>'+esc(x[1])+'</small></div>').join('');
 if(w.names&&w.names.length)$('lede').textContent='The board knows '+(w.names.length>1?w.names.slice(0,-1).join(', ')+' and '+w.names[w.names.length-1]:w.names[0])+', your evenings and your TV. It takes it from here.';
 if(!FIRST||!w.welcome)$('pantext').innerHTML=FIRST?'<b>Look up: the panel is starting your rotation</b>Your boards, as they come round.':'<b>The panel right now</b>Your rotation, as it runs.';
 start()}
palette();load();panel();
</script>
</body></html>"""

WELCOME_PAGE = WELCOME_PAGE.replace("__ART__", json.dumps(ART, separators=(",", ":")))
