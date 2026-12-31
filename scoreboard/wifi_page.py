# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The Wi-Fi's pages (W165, wifi.py):

- JOIN_PAGE, on the board's own hotspot: which Wi-Fi, its password, and what to look for on the board. It's the only
  page the hotspot has, and it's one page: once the board leaves to try a network the phone can't ask for another.
- WIFI_PAGE, Setup › Wi-Fi: what the board is on, the networks it knows, adding one before you go, and the switches.
- AWAY_PAGE: on somebody else's Wi-Fi, before a phone the board doesn't know can use the control page.

and what answers them (hot_get and hot_post on the hotspot, get and post for Setup)."""
from __future__ import annotations

import json
from urllib.parse import quote, urlparse

from .code_sheet import CODE_SHEET
from .web_pages import APP_HEAD, _BASE_CSS, FONT_CSS, TOKENS_CSS, BASELINE_CSS, nav
from .wifi_os import HOT_ADDRESS

_SIG = """function sig(n){const l=n>=67?3:n>=34?2:1,c=i=>i<=l?'var(--ink)':'#4A4A52';
 return '<svg width="22" height="18" viewBox="0 0 22 18" fill="none" stroke-width="2.4" stroke-linecap="round" aria-hidden="true">'+
 '<path d="M2 6.5a13 13 0 0 1 18 0" stroke="'+c(3)+'"/><path d="M5.4 10.2a8 8 0 0 1 11.2 0" stroke="'+c(2)+'"/><circle cx="11" cy="14.6" r="1.9" fill="'+c(1)+'"/></svg>'}
const strong=n=>n>=67?'Strong':n>=34?'Fair':'Weak';"""

_FIELDS = """.f{margin:0 0 14px}.f label{display:block;font-size:14px;font-weight:600;margin:0 0 6px}
.f input[type=text],.f input[type=password]{width:100%;min-height:52px;font-size:16px;padding:0 14px;border:1px solid var(--rule2);border-radius:10px;background:var(--s1);color:var(--ink);font-family:inherit}
.f .show{display:inline-flex;gap:10px;align-items:center;min-height:44px;font-size:14px;font-weight:400;color:var(--t2)}.f .show input{width:22px;height:22px;margin:0;accent-color:var(--ink)}
.go{width:100%;min-height:52px;font-size:16px;font-weight:700;background:var(--ink);border-color:var(--ink);color:#000}
#msg{min-height:20px;margin:12px 0 0;font-size:14px;color:var(--t2)}#msg.bad{color:var(--against)}
"""

# Nothing on this page comes from anywhere but the board: the phone has no internet while it's on the hotspot.
JOIN_PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="color-scheme" content="dark">
<title>Which Wi-Fi?</title>
<style>*{box-sizing:border-box}""" + FONT_CSS + TOKENS_CSS + BASELINE_CSS + """
body{max-width:520px;padding-top:24px}[hidden]{display:none!important}
.over{font-size:14px;color:var(--t2);margin:0 0 6px;min-height:20px}.back{min-height:44px;margin:-12px 0 0 -4px;padding:0 4px;border:0;background:none;color:var(--t2);font-size:14px}
h1{margin:0 0 8px;font-size:30px;font-weight:700;letter-spacing:-.02em;line-height:1.15;overflow-wrap:anywhere}
.lead{margin:0 0 18px;font-size:14px;color:var(--t2)}
.net{display:grid;grid-template-columns:22px minmax(0,1fr) auto;gap:14px;align-items:center;width:100%;min-height:60px;padding:6px 2px;border:0;border-top:1px solid var(--rule);border-radius:0;background:none;color:var(--ink);font-size:16px;text-align:left}
.net b{font-weight:600;overflow-wrap:anywhere}.net small{display:block;font-size:13px;color:var(--t2)}.net .ar{color:var(--t3);font-size:20px}
.net:disabled{opacity:1;cursor:default}.net:disabled b{color:var(--t2);font-weight:500}.net:disabled .ar{visibility:hidden}
.other{width:100%;margin-top:14px;min-height:48px;font-size:14px;font-weight:600}
.said{margin:0 0 18px;padding:12px 14px;border:1px solid #5a1a1e;border-radius:10px;background:#1c0b0d;font-size:15px}
.said b{display:block}
""" + _FIELDS + """
.what{display:flex;flex-direction:column;margin:0}.what div{display:grid;grid-template-columns:96px minmax(0,1fr);gap:12px;padding:12px 0;border-top:1px solid var(--rule)}
.what dt{color:var(--t2)}.what dd{margin:0}.fine{margin:14px 0 0;font-size:13px;color:var(--t2)}
</style></head><body><main>
<section id="s1"><p class="over">Your scoreboard</p><h1>Which Wi-Fi?</h1>
<div class="said" id="said" role="alert" hidden></div>
<p class="lead">These are the ones the board can hear from where it is.</p><div id="list"></div>
<button type="button" class="other" id="other">Not here? Type its name</button></section>
<section id="s2" hidden><button type="button" class="back" id="back">‹ Which Wi-Fi?</button><h1 id="nm"></h1>
<p class="lead" id="tip"></p><form id="f">
<div class="f" id="fn"><label for="n">Its name</label><input id="n" type="text" maxlength="32" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false"></div>
<div class="f" id="fp"><label for="p">Password</label><input id="p" type="password" maxlength="63" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false">
<label class="show" for="sh"><input id="sh" type="checkbox">Show it</label></div>
<button type="submit" class="go" id="go">Join</button></form><div id="msg" role="status"></div>
<p class="fine" id="fine">It goes straight to the board, and only the Pi itself can read it there. It’s never on the panel or in the log.</p></section>
<section id="s3" hidden><p class="over" id="nm3"></p><h1>Look at the board</h1>
<p class="lead">It’s joining now. Give it half a minute.</p>
<dl class="what"><div><dt>Connected</dt><dd id="yes"></dd></div>
<div><dt>Didn’t work</dt><dd>It says why, and its hotspot comes back with this page.</dd></div></dl></section>
</main><script>
const $=i=>document.getElementById(i);let D=null,P=null;""" + _SIG + """
const WHY={password:['That password wasn’t right','Try it again. Capitals count.'],refused:['The board couldn’t join','Check the password and try again. Capitals count.'],
 gone:['The board couldn’t see it','Move it closer to the router, or pick another.'],
 address:['The router didn’t answer','It let the board on but gave it no address. Try again, or pick another.'],failed:['The board couldn’t join','Try again, or pick another.']};
function on(s){for(const i of ['s1','s2','s3'])$(i).hidden=i!==s;scrollTo(0,0)}
function note(t,bad){$('msg').textContent=t||'';$('msg').className=bad?'bad':''}
const again=n=>!!(D&&n&&n.saved&&n.ssid===D.target&&(D.why==='password'||D.why==='refused'));
function pick(n){P=n;note('');$('fn').hidden=!!n;$('nm').textContent=n?n.ssid:'Another Wi-Fi';const free=n&&(n.security==='open'||n.saved&&!again(n));
 $('fp').hidden=!!free;$('fine').hidden=!!free;
 $('tip').textContent=again(n)?'That password didn’t work. If it’s been changed, type the new one.':n&&n.saved?'The board knows this one already.':free?'This one has no password, so anybody near can see what’s sent over it.':n?'The password is usually on the back of the router.':'Type them just as they are. Capitals count.';
 $('p').value='';on('s2');(n?(free?$('go'):$('p')):$('n')).focus()}
function show(d){D=d;const w=WHY[d.why];$('said').hidden=!w;if(w){$('said').innerHTML='<b></b><span></span>';$('said').firstChild.textContent=w[0]+(d.target?': '+d.target:'');$('said').lastChild.textContent=w[1]}
 const l=$('list');l.textContent='';for(const n of d.networks){const b=document.createElement('button');b.type='button';b.className='net';b.innerHTML=sig(n.signal)+'<span><b></b><small></small></span><span class="ar" aria-hidden="true">›</span>';
  b.querySelector('b').textContent=n.ssid;b.querySelector('small').textContent=n.cannot?'Can’t join: '+n.cannot:strong(n.signal)+'. '+(n.saved&&!again(n)?'The board knows it':n.security==='open'?'No password':'Needs its password');
  b.disabled=!!n.cannot;b.onclick=()=>pick(n);l.append(b)}
 if(!d.networks.length){const p=document.createElement('p');p.className='lead';p.textContent='None yet. Type its name instead.';l.append(p)}}
async function load(){try{show(await (await fetch('/api/hot',{cache:'no-store'})).json())}catch(e){}}
$('other').onclick=()=>pick(null);$('back').onclick=()=>on('s1');$('sh').onchange=()=>{$('p').type=$('sh').checked?'text':'password'};
$('f').onsubmit=async e=>{e.preventDefault();const ssid=P?P.ssid:$('n').value,password=$('p').value;note('Sending it to the board…');$('go').disabled=true;
 try{const r=await fetch('/api/hot/join',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ssid,password})});const j=await r.json();
  if(!j.ok)throw new Error(j.error);$('nm3').textContent=ssid;$('yes').textContent='The board shows its new address. Put your phone back on '+ssid+' and scan it.';on('s3')}
 catch(x){note(x instanceof TypeError?'The board didn’t answer. Is your phone still on its hotspot?':x.message,true)}$('go').disabled=false};
load();setInterval(()=>{if(!document.hidden&&!$('s1').hidden)load();else fetch('/api/hot',{cache:'no-store'}).then(r=>r.json()).then(d=>{if(!$('s3').hidden&&d.phase==='hotspot'&&d.why){show(d);on('s1')}}).catch(()=>{})},5000);
</script></body></html>"""

WIFI_PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Wi-Fi</title>""" + APP_HEAD + """
<style>""" + _BASE_CSS + """
body{max-width:640px}[hidden]{display:none!important}
.sv{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:center;min-height:60px;padding:8px 0;border-top:1px solid var(--rule)}
.sv b{font-weight:600;overflow-wrap:anywhere}.sv small{display:block;font-size:13px;color:var(--t2)}.sv .btns{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}
.sv button{min-height:44px;padding:0 16px;font-size:14px;font-weight:600}.now{font-size:14px;font-weight:600;color:var(--live)}
h2{margin:28px 0 10px;font-size:18px;letter-spacing:-.01em}
""" + _FIELDS + """
.tk{display:grid;grid-template-columns:minmax(0,1fr) 24px;gap:12px;align-items:center;min-height:64px;padding:8px 0;border-top:1px solid var(--rule)}
.tk b{font-weight:600}.tk small{display:block;font-size:13px;color:var(--t2)}.tk input{width:24px;height:24px;margin:0;accent-color:var(--ink)}
#tests{margin-top:28px}#try{min-height:48px;width:100%;font-weight:600}
</style></head><body>
""" + nav("/wifi") + """
<h1>Wi-Fi</h1><p class="dim" id="at">&nbsp;</p>
<div id="no" class="card" hidden></div>
<button type="button" class="go" id="unlock" hidden>Show me with the code on the board</button>
<div id="all" hidden><div id="list"></div>
<h2>Add one before you go</h2><p class="dim">It needn’t be near. The board joins it by itself when it gets there.</p>
<form id="f"><div class="f"><label for="n">Its name</label><input id="n" type="text" maxlength="32" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false"></div>
<div class="f"><label for="p">Its password</label><input id="p" type="password" maxlength="63" autocomplete="new-password" autocapitalize="none" autocorrect="off" spellcheck="false">
<label class="show" for="sh"><input id="sh" type="checkbox">Show it</label></div>
<button type="submit" class="go">Add</button></form><div id="msg" role="status"></div>
<div style="margin-top:24px"><label class="tk" for="hotspot"><span><b>Make a hotspot when there’s no Wi-Fi</b><small>So you can set it up from your phone anywhere</small></span><input id="hotspot" type="checkbox"></label>
<label class="tk" for="codeAway"><span><b>Ask for the code away from home</b><small>Before anybody can use this page on somebody else’s Wi-Fi. A PIN does the same</small></span><input id="codeAway" type="checkbox"></label></div>
<div id="tests"><button type="button" id="try">Try the hotspot now</button><p class="dim">The board leaves this Wi-Fi and shows its code, as it would at a friend’s. With nobody on the hotspot it’s back in about two minutes.</p></div>
<p class="dim"><a href="/guide#t-wifi">More in the Guide</a></p></div>
""" + CODE_SHEET + """<script>
const $=id=>document.getElementById(id);""" + _SIG + """
function note(t,bad){$('msg').textContent=t||'';$('msg').className=bad?'bad':''}
async function post(u,b){const r=await fetch('/api/wifi/'+u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});
 const j=await r.json().catch(()=>({}));if(!r.ok||j.ok===false)throw new Error(j.error||"The Pi didn't answer. Nothing changed.");return j}
const day=s=>{const d=new Date(s+'T12:00');return s&&!isNaN(d)?'Last used '+d.toLocaleDateString('en-GB',{day:'numeric',month:'long'}):'Not used yet'};
function show(d){$('at').textContent=d.address?(d.ssid?'':'On a cable, ')+'at http://'+d.address+(d.ssid&&d.signal!=null?'. '+strong(d.signal)+' signal.':'.'):'Not on a network.';
 $('at').textContent=$('at').textContent.replace(/^at/,'At');
 $('no').hidden=d.can;$('no').textContent=d.why||'';$('all').hidden=!d.can;const l=$('list');l.textContent='';
 for(const n of d.networks){const r=document.createElement('div');r.className='sv';r.innerHTML='<span><b></b><small></small></span><span class="btns"></span>';r.querySelector('b').textContent=n.ssid;
  r.querySelector('small').textContent=n.home?'Home':n.on?'Away from home':day(n.last);const b=r.querySelector('.btns');
  const add=(t,f)=>{const x=document.createElement('button');x.type='button';x.textContent=t;x.onclick=f;b.append(x)};
  if(n.on){const s=document.createElement('span');s.className='now';s.textContent='On it now';if(!n.home)add('This is home',()=>act('home',{ssid:n.ssid},'Saved'));else b.append(s)}
  else add('Forget',()=>{if(confirm('Forget '+n.ssid+'? The board will need its password to join it again.'))act('forget',{ssid:n.ssid},'Forgotten')});l.append(r)}
 $('hotspot').checked=d.hotspot;$('codeAway').checked=d.codeAway}
async function load(){const r=await fetch('/api/wifi',{cache:'no-store'}),d=await r.json();$('unlock').hidden=!d.code;if(d.code){$('at').textContent='The networks this board knows are only shown to phones it knows.';return}show(d)}
async function act(u,b,t){try{show(await post(u,b));note(t)}catch(e){note(e.message,true)}}
$('unlock').onclick=async()=>{if(await atBoard())load()};$('sh').onchange=()=>{$('p').type=$('sh').checked?'text':'password'};
$('f').onsubmit=async e=>{e.preventDefault();const n=$('n').value;try{show(await post('add',{ssid:n,password:$('p').value}));note('Added '+n+'. The board joins it when it’s near.');$('f').reset();$('p').type='password'}catch(x){note(x.message,true)}};
for(const k of ['hotspot','codeAway'])$(k).onchange=()=>act('settings',{[k]:$(k).checked},'Saved');
$('try').onclick=async()=>{if(!confirm('The board will leave this Wi-Fi, and this page will stop answering until it’s back. Go on?'))return;
 try{await post('try');note('Look at the board.')}catch(e){note(e.message,true)}};
load().catch(()=>{$('at').textContent="The Pi didn't answer."});
</script></body></html>"""

AWAY_PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Scoreboard</title>""" + APP_HEAD + """
<style>""" + _BASE_CSS + _FIELDS + """
main{max-width:360px;margin:12vh auto 0;text-align:center}
</style></head><body><main><h1>Is this your scoreboard?</h1>
<p class="dim">It’s away from home, so it asks each new phone for the code on the panel. Once only: this one is then remembered.</p>
<button type="button" class="go" id="b">Show the code</button></main>
""" + CODE_SHEET + """<script>
const b=document.getElementById('b');b.onclick=async()=>{if(await atBoard()){const n=new URLSearchParams(location.search).get('next')||'/';location.href=n.startsWith('/')&&!n.startsWith('//')?n:'/'}};
</script></body></html>"""


# ------------------------------------------------------------------ on the hotspot
def hot_get(handler, app, path: str):
    """Everything a phone on the hotspot asks for: the page, what's on it, or the way to it."""
    app.ctx.wifi.heard_phone()
    if path == "/api/hot":
        return handler._json(200, app.ctx.wifi.portal_info())
    host = (handler.headers.get("Host") or "").split(":")[0]
    if path.startswith("/fonts/"):
        return None                                      # (web.py has these)
    if path == "/" and host == HOT_ADDRESS:
        return handler._send(200, JOIN_PAGE.encode(), "text/html; charset=utf-8")
    # the phone's own "is there internet here?", or any address at all: here's the page instead
    handler.send_response(302)
    handler.send_header("Location", "http://%s/" % HOT_ADDRESS)
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", "0")
    handler.end_headers()
    return True


def hot_post(handler, app, path: str):
    app.ctx.wifi.heard_phone()
    if path != "/api/hot/join":
        return handler._json(404, {"ok": False, "error": "not on the hotspot"})
    b = handler._body()
    try:
        app.ctx.wifi.join(str(b.get("ssid") or ""), str(b.get("password") or ""))
    except ValueError as e:
        return handler._json(400, {"ok": False, "error": str(e)})
    return handler._json(200, {"ok": True})


# ------------------------------------------------------------------ Setup › Wi-Fi
def get(handler, app, path: str):
    if path == "/wifi":
        return handler._send(200, WIFI_PAGE.encode(), "text/html; charset=utf-8")
    if not handler._known():
        return handler._json(200, {"code": True})
    return handler._json(200, dict(app.ctx.wifi.info(), ok=True))


def post(handler, app, path: str):
    if not handler._here("Changing the Wi-Fi"):
        return None
    w, b, what = app.ctx.wifi, handler._body(), path.rsplit("/", 1)[1]
    try:
        if what == "add":
            w.add(str(b.get("ssid") or ""), str(b.get("password") or ""))
        elif what == "forget":
            w.forget(str(b.get("ssid") or ""))
        elif what == "home":
            if not w.set_home(str(b.get("ssid") or "")):
                raise ValueError("The board hasn't been on that one.")
        elif what == "settings":
            w.configure(b.get("hotspot") if isinstance(b.get("hotspot"), bool) else None,
                        b.get("codeAway") if isinstance(b.get("codeAway"), bool) else None)
        elif what == "try":
            w.try_now()
        else:
            return handler._json(404, {"ok": False, "error": "not found"})
    except ValueError as e:
        return handler._json(400, {"ok": False, "error": str(e)})
    except OSError:
        return handler._json(400, {"ok": False, "error": "The Pi's Wi-Fi didn't answer. Try again."})
    return handler._json(200, dict(w.info(), ok=True))


def locked(handler, path: str):
    """Away from home, and a phone the board doesn't know."""
    if path.startswith("/api/") or path.endswith((".png", ".csv", ".zip", ".txt")):
        return handler._json(401, {"ok": False, "locked": True, "error": "away from home, this board asks for the code on its panel"})
    handler.send_response(302)
    handler.send_header("Location", "/login?next=" + quote(path))
    handler.send_header("Content-Length", "0")
    handler.end_headers()
    return None
