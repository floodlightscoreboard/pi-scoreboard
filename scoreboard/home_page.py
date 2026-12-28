# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Home (control-site redesign step 2): the page every visit starts on, the only one that changes the panel
now. The panel view drawn as dots from the board's own frames, the labelled Rail, a one-line headline, keys
with lamps that light only when the Pi confirms (the request model, design brief 8.2), your game or your
next game, a message box, modes and the power row. Data: /api/status (fast), /api/home (headline, game,
rotation), /frame.png?native=1."""
from .web_pages import APP_HEAD, _BASE_CSS, nav

HOME_CSS = r"""
body{max-width:760px}
[hidden]{display:none!important}
@media (min-width:600px) and (max-width:1023px){body{max-width:672px}}
@media (min-width:1024px){body{max-width:1392px}}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.sp{flex:1}
.n{font-variant-numeric:tabular-nums}
main.home{display:flex;flex-direction:column;gap:24px}
main.home>.colL,main.home>.colR{display:contents}
main.home section{margin:0}
.o1{order:1}.o2{order:2}.o3{order:3}.o4{order:4}.o5{order:5}.o6{order:6}.o7{order:7}.o8{order:8}.o9{order:9}.o10{order:10}.o11{order:11}
@media (min-width:1024px){
 main.home{display:grid;grid-template-columns:560px minmax(400px,1fr);gap:48px;align-items:start}
 main.home>.colL,main.home>.colR{display:flex;flex-direction:column;gap:28px;min-width:0}}
@media (min-width:1440px){main.home{grid-template-columns:640px minmax(400px,1fr)}}
h2.lab{font-size:15px;margin:0 0 8px;display:flex;align-items:center;gap:8px}
h2.lab a{font-size:13px;font-weight:600;color:var(--t2);text-decoration:none;min-height:44px;display:inline-flex;align-items:center}
/* bin night (W59): a strip under the headline while BINS TONIGHT or BIN DAY is up */
.binbar{display:flex;align-items:center;gap:10px;margin:8px 0 0;padding:8px 10px;border:1px solid #2f7a4f;border-radius:10px;background:#10261a;font-size:15px}
.binbar.callbar{border-color:#5a1a1e;background:#1c0b0d}
.binbar[hidden]{display:none}.binbar span{flex:1}.binbar button{min-height:40px}
/* the headline */
.hl{margin:0;font-size:27px;font-weight:700;line-height:1.1;letter-spacing:-.028em;text-wrap:balance}
.hl .you{color:var(--you)}
.hsub{margin:6px 0 0;font-size:14px;color:var(--t2);display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.hsub .live{color:var(--live);font-weight:700}
.hsub a{color:var(--t2)}
@media (min-width:1024px){.hl{font-size:40px}}
/* the panel view */
.led{display:block;width:100%;aspect-ratio:4/1;background:#000;border-radius:2px}
.nowl{display:flex;align-items:baseline;gap:10px;margin-top:12px;min-height:22px}
.nowl b{font-size:17px;font-weight:600;letter-spacing:-.015em;line-height:1.15;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.flag{font-size:12px;font-weight:600;color:var(--ink);border:1px solid var(--rule2);border-radius:4px;padding:1px 6px;white-space:nowrap}
.age{font-size:13px;color:var(--t3);white-space:nowrap}
.age.stale{color:var(--warn)}
.rail{display:flex;gap:3px;margin-top:10px;align-items:flex-start}
.rail .more{flex:none;align-self:center;padding:10px 0 0 6px;font-size:12px;color:var(--t3);white-space:nowrap}
.seg{position:relative;flex-basis:0;min-width:0;min-height:44px;border:0;background:none;padding:10px 0 0;text-align:left;color:var(--t3);border-radius:0;font-weight:400}
.seg::before{content:"";position:absolute;left:0;right:0;top:0;height:2px;background:var(--rule2)}
.seg.done::before{background:#55555C}
.seg span{display:block;font-size:12px;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding-right:4px}
.seg.cur span{color:var(--ink);font-weight:600}
.seg.sending::before{background:repeating-linear-gradient(90deg,var(--warn) 0 4px,transparent 4px 8px)}
.fill{position:absolute;left:0;right:0;top:0;height:2px;background:var(--ink);transform-origin:left;transform:scaleX(0)}
.fill.you{background:var(--you)}
button.seg:active{transform:none}
@media (hover:hover) and (pointer:fine){button.seg:hover{background:none}button.seg:hover span{color:var(--ink)}}
/* keys with lamps */
.remote{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.key{position:relative;min-height:52px;font-size:15px}
.key.sending,.ghost.sending,.chip.sending{border-style:dashed}
.key.failed,.ghost.failed{border-color:var(--against)}
.lamp{position:absolute;top:9px;right:9px;width:8px;height:8px;border-radius:50%;box-shadow:inset 0 0 0 1.5px var(--edge);transition:background-color .15s ease,box-shadow .15s ease}
.lamp.sending{box-shadow:inset 0 0 0 1.5px var(--warn)}
.lamp.on{background:var(--live);box-shadow:0 0 0 3px rgba(40,220,90,.18)}
.lamp.failed{background:var(--against);box-shadow:none}
.bright{display:flex;align-items:center;gap:12px;color:var(--t2);margin-top:6px}
.bright input{flex:1;min-width:0}
.bright .v{min-width:66px;display:flex;align-items:center;justify-content:flex-end;gap:7px;white-space:nowrap}
.bright .v b{color:var(--ink);font-size:15px}
.bright .v .lamp{position:static}
.brow{display:flex;align-items:center;gap:12px;margin-top:6px}.brow .bright{flex:1;min-width:0;margin-top:0}
.brow>button{flex:none;min-height:44px;padding:0 14px;font-size:14px}
.brow>button.off{border-color:var(--against);color:var(--against)}
.mrow{display:flex;align-items:center;gap:12px;min-height:52px}
.mrow label{font-weight:700;font-size:15px}
.mrow a{font-size:13px;font-weight:600;color:var(--t2);text-decoration:none;min-height:44px;display:inline-flex;align-items:center;white-space:nowrap}
.mrow select{min-height:44px;border-radius:999px;padding:0 14px;width:auto;min-width:0;max-width:52%;flex:0 1 auto}
.mrow select.sending{border-style:dashed}
/* your game */
.hero{display:flex;flex-direction:column;gap:12px}
.hero .glab{font-size:13px;color:var(--t2);margin:0;display:flex;gap:8px;align-items:center}
.hero .glab .live{color:var(--live);font-weight:700}
.fx{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:10px}
.side{display:flex;align-items:center;gap:10px;min-width:0}
.side.r{flex-direction:row-reverse;text-align:right}
.crest{width:44px;height:44px;border-radius:50%;display:grid;place-items:center;font-weight:700;font-size:15px;color:#fff;background:var(--s3);box-shadow:inset 0 0 0 2px rgba(255,255,255,.85);flex:none}
.crest.has{background:none;box-shadow:none;font-size:0;border-radius:0}
.crest.has img{width:100%;height:100%;object-fit:contain}
.crest:not(.has){background:var(--kc,var(--s3))}
.tm{font-size:20px;font-weight:700;letter-spacing:-.02em;line-height:1;min-width:0}
.tm small{display:block;font-size:12px;font-weight:500;letter-spacing:0;color:var(--t2);margin-top:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tm.you{color:var(--you)}
.mid{text-align:center}
.cd{font-size:28px;font-weight:600;letter-spacing:-.035em;line-height:1;white-space:nowrap}
.cd small{display:block;font-size:12px;font-weight:500;letter-spacing:0;color:var(--t2);margin-top:6px}
.big{font-size:44px;font-weight:700;letter-spacing:-.04em;line-height:.95;display:flex;gap:8px;align-items:baseline;justify-content:center}
.big .you{color:var(--you)}
.big i{font-style:normal;color:#5A5A62;font-size:34px}
@media (min-width:1024px){.tm{font-size:28px}.cd{font-size:42px}.big{font-size:64px}}
/* your game is live: the controls you need come first (brief 9.4: above the fold at 360 x 640) */
@media (max-width:1023px){body.islive #livehero{order:2}body.islive #remote{order:3}body.islive #panelv{order:4}}
body.islive #lglab{display:none}
@media (max-width:420px){.fx{gap:8px}.crest{width:36px;height:36px;font-size:13px}.side{gap:8px}.big{font-size:40px;gap:6px}.big i{font-size:28px}.tm{font-size:18px}}
.tvl{display:flex;align-items:baseline;gap:6px;font-size:14px;color:var(--t2);flex-wrap:wrap}
.tvl b{color:var(--ink);font-weight:600}
.saw{position:relative;overflow:hidden;width:100%;min-height:60px;border-radius:12px;border:0;background:var(--ink);color:#000;font-size:18px;font-weight:700}
.saw.sending{background:#C9C9C4}
.flash{position:absolute;inset:0;background:var(--you);mix-blend-mode:multiply;animation:fl .6s var(--out) forwards;pointer-events:none}
@keyframes fl{0%{opacity:.85}100%{opacity:0}}
.duo,.trio{display:grid;gap:8px}.duo{grid-template-columns:repeat(2,minmax(0,1fr))}.trio{grid-template-columns:repeat(3,minmax(0,1fr))}
.ghost{position:relative;min-height:48px;white-space:nowrap;font-size:14px}
.ghost .lamp{top:8px;right:8px}
.note{font-size:13px;color:var(--t3);margin:0}
/* message */
.msg{display:flex;gap:8px}
.msg input{flex:1;min-width:0}
.msg select{flex:none;min-height:48px;max-width:28%;color:var(--t2)}
.msg button{min-height:48px;padding:0 20px;background:var(--ink);border-color:var(--ink);color:#000;font-weight:700}
.msg button:disabled{background:var(--s3);border-color:var(--s3);color:var(--t2);opacity:1}
.msg button.sending{background:#C9C9C4;border-color:#C9C9C4}
.chips{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.chip{position:relative;min-height:44px;padding:0 13px;border-radius:999px;font-size:13px;color:var(--t2)}
.chip.on{background:var(--ink);color:#000;border-color:var(--ink)}
.dur{margin-top:10px;font-size:13px;color:var(--t2)}
/* the week strip */
.week{display:grid;grid-template-columns:repeat(7,minmax(44px,1fr));gap:3px;margin-top:2px;padding:4px 0 6px;overflow-x:auto;scrollbar-width:none;overscroll-behavior-x:contain}
.week::-webkit-scrollbar{display:none}
.day{position:relative;min-height:62px;border:0;border-radius:10px;background:none;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;color:var(--t2);padding:4px 0;font-weight:500}
.day:active{transform:scale(.97)}
.day small{font-size:12px;font-weight:500;color:inherit}
.day b{font-size:18px;font-weight:600;letter-spacing:-.02em;color:var(--ink);line-height:1}
.day .dots{display:flex;gap:3px;height:6px;margin-top:3px}
.day .dots i{width:5px;height:5px;border-radius:50%;background:#77777F}
.day .dots i.y{background:var(--you)}
.day.on{background:var(--ink);color:#3A3A41}.day.on b{color:#000}.day.on .dots i{background:#77777F}.day.on .dots i.y{background:#000}
.day.today::after{content:"";position:absolute;left:30%;right:30%;bottom:-5px;height:2px;border-radius:1px;background:var(--rule2)}
#wklist{margin-top:8px}
#wklist .you{color:var(--you)}
@media (hover:hover) and (pointer:fine){.day:hover:not(.on){background:var(--s2)}}
/* lists: coming up, all boards */
.list{display:flex;flex-direction:column}
.fr{display:grid;grid-template-columns:96px minmax(0,1fr) auto;align-items:center;gap:12px;min-height:56px;padding:8px 0;border-top:1px solid var(--rule)}
.fr:first-child{border-top:0}
.fr .t{font-size:13px;color:var(--t2)}
.fr .m{min-width:0}
.krow{display:grid;grid-template-columns:auto minmax(0,1fr) auto auto;gap:8px;align-items:center;margin:8px 0}
.krow .ghost{padding:0 14px}.krow .nxt{border-color:var(--gold,#ffbe28)}
.kmarks{display:flex;flex-wrap:wrap;gap:4px}.kmarks i{font-style:normal;font-weight:700}.kmarks .in{color:#28dc5a}.kmarks .out{color:#ff5a4a}
.fr .m b{display:block;font-weight:600;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fr .m small{display:block;font-size:12px;color:var(--t3)}
.fr.md{grid-template-columns:52px minmax(0,1fr) auto}.fr.md .t{font-size:14px}.fr.md.past .m b{color:var(--t2)}
#mdo h2{margin:0 0 4px;font-size:18px;font-weight:700;letter-spacing:-.02em}
.fr .onnow{font-size:12px;font-weight:700;color:var(--live)}
.sh{position:relative;min-height:44px;padding:0 26px 0 14px;border-radius:999px;font-size:13px;white-space:nowrap}
.sh .lamp{top:50%;right:11px;margin-top:-4px}
a.sh{display:inline-flex;align-items:center;justify-content:center;padding:0 16px;text-decoration:none;color:inherit;border:1px solid var(--rule)}
.pt{display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:10px;align-items:center;min-height:40px;border-top:1px solid var(--rule);font-size:15px}
.pt .n{color:var(--t2)}.pt b.n{color:inherit}.pt.lead{color:var(--you)}
/* the celebration that's just played, to share */
.sharebar{order:1;display:flex;align-items:center;gap:12px;min-height:56px;padding:8px 14px;margin:0 0 12px;border:1px solid var(--rule2);border-radius:12px;background:var(--s1);color:var(--ink);text-decoration:none}
.sharebar>span:first-child{flex:1;min-width:0}.sharebar b{display:block}.sharebar small{display:block;font-size:13px;color:var(--t3);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sharebar[hidden]{display:none}
.seenc{padding:16px;margin:0 0 12px;border:1px solid var(--rule2);border-radius:14px}.seenc[hidden]{display:none}.seenc h2{margin:0;font-size:18px;letter-spacing:-.02em}
.seenc p{margin:2px 0 14px;font-size:14px;color:var(--t2)}.seenc .note{margin:12px 0 0;font-size:13px}.seenc .note:empty{display:none}
.seg3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:2px;border-radius:10px;overflow:hidden}
.seg3 button{min-height:46px;margin:0;padding:0 4px;border:0;border-radius:0;background:var(--s3);font-size:14px}.seg3 button[aria-pressed=true]{background:var(--ink);color:#000}
#kgoing{width:100%;margin-top:8px}#kgoing[hidden]{display:none}.chs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}
/* almanac */
.alm{display:flex;align-items:center;gap:12px;padding:6px 0;text-decoration:none;color:inherit;min-height:48px}
.alm .tx{flex:1;font-size:14px;color:var(--t2)}
.alm .tx b{display:block;color:var(--ink)}
.alm .gold{color:var(--honour);font-size:13px;font-weight:700}
/* folded sections: what moves to Setup in the next step */
details.more{border-top:1px solid var(--rule)}
details.more>summary{display:flex;align-items:center;gap:8px;font-weight:600;list-style:none}
details.more>summary::-webkit-details-marker{display:none}
details.more>summary::after{content:"+";margin-left:auto;color:var(--t3);font-size:18px}
details.more[open]>summary::after{content:"\2212"}
details.more>div{padding:4px 0 16px;display:flex;flex-direction:column;gap:10px}
.folds>details.more>summary{min-height:60px}
.folds>details.more:last-of-type{border-bottom:1px solid var(--rule)}
.folds .st{flex:1;min-width:0}.folds .st b{display:block;font-weight:600}
.folds .st small{display:block;font-size:13px;font-weight:400;color:var(--t3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
h3.sub{font-size:14px;margin:8px 0 0}
body.islive #week{display:none}
a.more.tvl2{display:flex;align-items:center;gap:8px;min-height:44px;padding:10px 0;font-weight:600;text-decoration:none;border-top:1px solid var(--rule)}
a.more.tvl2 span:last-child{color:var(--t3);font-size:18px}
details.more .acts{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
details.more select,details.more input{max-width:100%}
#allb{display:flex;flex-wrap:wrap;gap:6px}
/* banners */
.ban{display:none;align-items:center;gap:12px;flex-wrap:wrap;padding:12px 14px;border:1px solid var(--rule2);border-radius:12px;background:var(--s1)}
.ban.show{display:flex}
.ban .tx{flex:1;min-width:200px;font-size:14px;color:var(--t2)}
.ban .tx b{color:var(--ink)}
.ban a.btn{display:inline-flex;align-items:center;min-height:44px;padding:0 16px;border-radius:10px;background:var(--ink);color:#000;font-weight:700;text-decoration:none}
/* Premium's extras, for an owner who hasn't picked how much of a show (showlevel.py) */
.showc{background:var(--s1);border:1px solid var(--rule2);border-radius:12px;overflow:hidden;max-width:520px}
.showc img{display:block;width:100%;height:auto;aspect-ratio:4/1;background:#000}
.showc .in{padding:13px 14px 14px}
.showc h2{margin:0;font-size:17px;font-weight:700;letter-spacing:-.01em;color:var(--ink)}
.showc p{margin:3px 0 13px;font-size:14px;color:var(--t2)}
.showc .duo{display:flex;gap:8px}
.showc .duo>*{flex:1;min-height:46px;border-radius:10px;font-size:15px}
.showc a.btn{display:flex;align-items:center;justify-content:center;background:var(--ink);color:#000;font-weight:700;text-decoration:none}
/* the status lamp in the masthead */
/* toast: one polite live region */
#toast{position:fixed;z-index:70;left:16px;right:16px;bottom:calc(84px + env(safe-area-inset-bottom));display:none;align-items:center;gap:12px;min-height:48px;padding:8px 8px 8px 16px;border-radius:12px;background:var(--s2);border:1px solid var(--rule2);font-weight:600;font-size:14px;box-shadow:0 12px 32px rgba(0,0,0,.6)}
#toast.show{display:flex;animation:ts .28s var(--out)}
#toast.bad{border-color:var(--against)}
#toast .tx{flex:1}
#toast button{min-height:36px;padding:0 12px;font-size:13px}
@keyframes ts{from{opacity:0;transform:translateY(10px)}}
@media (min-width:600px){#toast{left:auto;right:32px;bottom:28px;max-width:440px}}
@media (prefers-reduced-motion:reduce){.flash{animation:fade .2s ease forwards}#toast.show{animation:none}}
@keyframes fade{from{opacity:.6}to{opacity:0}}
"""

HOME_PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Scoreboard</title>""" + APP_HEAD + """
<style>""" + _BASE_CSS + HOME_CSS + """body.free .prem{display:none!important}
</style></head><body>
""" + nav("/") + """
<main class="home">
<div class="colL">
<div class="ban o1" id="newban" role="status"><span class="tx"><b>Updated to <span id="nbv"></span>.</b> <span id="nbt"></span></span>
<a class="btn" href="/health#new">What's new</a><button onclick="seenNew()">Got it</button></div>
<div class="ban o1" id="setupban"><span class="tx"><b>Welcome!</b> Pick your teams, where you are and what to show.</span>
<a class="btn" href="/setup">Set up the board</a></div>

<section class="o1" aria-label="Now">
<h1 class="hl" id="hl"><span id="hlp"></span><span class="you" id="hly"></span><span id="hlr">Loading…</span></h1>
<p class="hsub" id="hsub"></p>
<div class="binbar" id="binbar" hidden><span id="bintext"></span><button type="button" id="binout">Bins out</button></div>
<div class="binbar callbar" id="callbar" hidden><span id="calltext"></span><button type="button" id="callstop">Stop</button></div>
</section>

<section class="o1 showc prem" id="showc" aria-labelledby="showct" hidden><img id="showci" alt="A goal replay on the panel" width="768" height="192">
<div class="in"><h2 id="showct"></h2><p id="showcp"></p><div class="duo"><a class="btn" href="/show">Pick your show</a><button type="button" onclick="showLater()">Not now</button></div></div></section>

<section class="o2" id="panelv" aria-label="The panel">
<canvas class="led" id="led" role="img" aria-label="The LED panel"></canvas>
<div class="nowl"><b id="nowname"></b><span id="flags"></span><span class="sp"></span><span class="age" id="age">Live view</span></div>
<div class="rail" id="rail" role="group" aria-label="The rotation: tap a board to show it now"></div>
</section>

<a class="prem sharebar" id="shareb" href="/collection#latest" hidden><span><b>Share this <span id="sharew">goal</span></b><small id="shares"></small></span><span aria-hidden="true">›</span></a>
<section class="prem seenc o1" id="seenc" aria-labelledby="seenh" hidden>
<h2 id="seenh">How did you see it?</h2><p id="seent"></p>
<div class="seg3" role="group" aria-labelledby="seenh"><button data-how="there" onclick="saw(this)">I was there</button><button data-how="watched" onclick="saw(this)">Watched it</button><button data-how="missed" onclick="saw(this)">Missed it</button></div>
<p class="note" id="seenw"></p></section>
<section class="hero o3" id="livehero" aria-label="Your game" hidden>
<p class="glab" id="lglab"></p>
<div class="fx" id="lfx"></div>
<div id="kicks" class="prem" role="group" aria-label="The kicking competition" hidden></div>
<div class="tvl" id="tvl"></div>
<button class="saw prem" id="saw" onclick="saw()">Just saw it on TV</button>
<button class="saw" id="kwatched" onclick="recw(this)" hidden>Watched</button>
<div class="trio prem" id="tvkeys"><button class="ghost" id="kpause" onclick="tvPause()" aria-pressed="false"><span class="lamp" id="lpause" aria-hidden="true"></span><span id="pauselab">Pause</span></button>
<button class="ghost" id="kback" onclick="tvAct('back','back?seconds=30')">Back 30 s</button>
<button class="ghost" id="kcatch" onclick="tvAct('catch','live')">Catch up</button></div>
<p class="note prem" id="tvnote"></p>
</section>

<section class="o4" id="remote" aria-label="Remote">
<div class="remote">
<button class="key" id="knext" onclick="doNext()">Next</button>
<button class="key" id="khold" onclick="doHold()" aria-pressed="false"><span class="lamp" id="lhold" aria-hidden="true"></span>Hold</button>
<button class="key" id="kspoil" onclick="doSpoil()" aria-pressed="false"><span class="lamp" id="lspoil" aria-hidden="true"></span>Spoilers</button>
</div>
<div class="brow"><label class="bright"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"></circle><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M6.3 17.7l-1.4 1.4M19.1 4.9l-1.4 1.4"></path></svg>
<span class="vh">Brightness</span><input id="b" type="range" min="5" max="100" oninput="brMove()" onchange="brSend()"><span class="v n"><b id="bv"></b><span class="lamp" id="lb" aria-hidden="true"></span><span class="vh" id="bvh"></span></span></label>
<button type="button" id="kpower" onclick="doPower()">Screen off</button></div>
</section>

<section class="o4 prem" id="mdo" aria-labelledby="mdot" hidden><h2 id="mdot">Match day, in order</h2><div class="list" id="mdol"></div></section>

<section class="o4 modes prem" aria-label="Mode">
<div class="mrow"><label for="modesel">Mode</label><a href="/settings#modes">Edit modes</a><span class="sp"></span><select id="modesel" onchange="pickMode(this)"></select></div>
<p class="note" id="modewhy" hidden></p>
</section>

<section class="o6" aria-label="Message the panel">
<h2 class="lab">Message the panel</h2>
<div class="msg"><input id="msg" type="text" maxlength="120" placeholder="Dinner’s ready | come down" aria-label="Message for the panel. Type | where the second line should start." oninput="msgState()" onkeydown="if(event.key==='Enter'){event.preventDefault();sendMsg()}">
<select id="dur" aria-label="Show it for" onchange="DUR=+this.value"><option value="0">Usual</option><option value="60">1 min</option><option value="300">5 min</option><option value="900">15 min</option></select>
<button id="send" onclick="sendMsg()" disabled>Send</button></div>
</section>

</div>

<div class="colR">
<section class="hero o5" id="nexthero" aria-label="Your next game" hidden>
<p class="glab" id="nglab"></p>
<div class="fx" id="nfx"></div>
<div class="duo prem"><button class="ghost" id="krec" onclick="doRec()" aria-pressed="false"><span class="lamp" id="lrec" aria-hidden="true"></span><span id="reclab">I’m recording this</span></button>
<button class="ghost" id="kparty" onclick="doParty()" aria-pressed="false"><span class="lamp" id="lparty" aria-hidden="true"></span><span id="partylab">Watch party</span></button></div>
<button class="ghost prem" id="kgoing" onclick="going()" aria-pressed="false" hidden><span class="lamp" id="lgoing" aria-hidden="true"></span><span id="goinglab">I’m going</span></button>
</section>

<section class="o7" id="week" aria-label="This week" hidden>
<h2 class="lab">This week</h2>
<div class="week" id="wkdays" role="group" aria-label="Pick a day"></div>
<div class="list" id="wklist" aria-live="polite"></div>
</section>

<section class="o7 folds" aria-label="More">
<details class="more" id="rot"><summary><span class="st"><b>Rotation</b><small id="rots">The boards the panel goes round</small></span></summary><div>
<div class="list" id="queue"></div>
<p class="note">The rotation, as it usually runs. The Director can skip a board with nothing new.</p>
<h3 class="sub">All boards</h3>
<input id="bq" type="search" placeholder="Find a board" aria-label="Find a board" oninput="drawAll()">
<div id="allb"></div><a class="note" href="/gallery" style="display:inline-flex;align-items:center;min-height:44px">Every board as it last looked: Gallery</a></div></details>
<details class="more" id="extras"><summary><span class="st"><b>Extras</b><small id="exs">Watch party, recording, showcase and the Almanac</small></span></summary><div>
<a class="alm prem" href="/almanac" id="alm"><span class="tx"><b>Almanac</b><span id="almt">The board remembers every result it sees.</span></span><span class="gold" id="almg"></span></a>
<a class="alm prem" href="/collection"><span class="tx"><b>Collection</b><span>Stickers, celebrations to share and your year in sport.</span></span></a>
<a class="alm prem" href="/games" id="gamesl" hidden><span class="tx"><b>Your games</b><span>How you saw each one, and the grounds you’ve been to.</span></span></a>
<a class="alm prem" href="/whatif" id="whatifl" hidden><span class="tx"><b>What if?</b><span>Tap the results you’d like and watch the table move.</span></span></a>
<div class="prem" id="charts" hidden><h3 class="sub">Season chart</h3><p class="note">Your place, week by week. Play it on the board now:</p><div class="chs" id="chs"></div></div>
<section class="prem" id="predict" aria-label="Prediction league" hidden>
<h3 class="sub" id="prh">Prediction league</h3>
<div class="list" id="prlist"></div>
<div class="list" id="prtable"></div>
</section>
<details class="more prem"><summary>Watch party for another game</summary><div id="party"></div></details>
<details class="more prem"><summary>Recording</summary><div><div id="rec"></div>
<p class="note">Recording a game hides its result everywhere on the board (scores, tables, alerts, the match report) until you tap Watched, even days later.</p></div></details>
<details class="more" id="showcase"><summary>Showcase</summary><div>
<p class="note">A one-minute reel of the board’s best moments with made-up clubs, for filming or a shop window. It ends with a QR code to the project on GitHub.</p>
<div class="duo"><button class="ghost" id="kshow" onclick="doShowcase(false)">Play once</button>
<button class="ghost" id="kshowl" onclick="doShowcase(true)">Loop</button></div>
<p class="note">Play once counts down 3, 2, 1 first, so you can start recording. Loop runs until you tap Next.</p></div></details>
</div></details>
<a class="more tvl2 prem" href="/settings#tv">TV Sync settings<span class="sp"></span><span aria-hidden="true">›</span></a>
</section>
</div>
</main>
<div id="toast" role="status" aria-live="polite"><span class="tx" id="toastt"></span><span id="toastb"></span></div>
<script>
window.STAT_OWNED=true;
const $=id=>document.getElementById(id);
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
const REDUCE=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
let S=null,H=null,OFF=0,LAST_OK=Date.now(),PEND={},LIVE=false;
/* ---------------- toast: one polite live region ---------------- */
let TT=0;
function toast(t,bad,btns){const el=$('toast');$('toastt').textContent=t;const b=$('toastb');b.innerHTML='';
 for(const x of btns||[]){const e=document.createElement('button');e.textContent=x[0];e.onclick=()=>{hideToast();x[1]()};b.append(e)}
 el.className='show'+(bad?' bad':'');clearTimeout(TT);TT=setTimeout(hideToast,btns&&btns.length?6000:2800)}
function hideToast(){$('toast').className=''}
/* ---------------- the request model (brief 8.2) ----------------
   POST, then poll /api/status every 500 ms until it shows the change. Nothing claims success before that;
   after 4 s with no match it reverts and says so. */
const FAIL="The Pi didn't answer. Nothing changed.";
async function act(key,url,check,ok,opts){
 if(PEND[key]==='sending')return;opts=opts||{};PEND[key]='sending';paint();
 let r=null,txt='';
 try{r=await fetch(url,opts.body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(opts.body)}:{method:'POST'});txt=await r.text()}catch(e){r=null}
 if(r&&!r.ok){PEND[key]='failed';paint();toast(txt&&txt.length<120?txt.charAt(0).toUpperCase()+txt.slice(1):FAIL,true);setTimeout(()=>{delete PEND[key];paint()},3000);return}
 const t0=Date.now();
 while(Date.now()-t0<4000){await new Promise(z=>setTimeout(z,500));
  try{const s=await getStatus();if(r&&check(s,txt)){delete PEND[key];paint();if(ok)ok(s,txt);homeSoon();return}}catch(e){}}
 PEND[key]='failed';paint();toast(FAIL,true);setTimeout(()=>{delete PEND[key];paint()},3000)}
async function getStatus(){const r=await fetch('/api/status',{cache:'no-store'});const s=await r.json();S=s;OFF=Date.now()/1000-(s.time||Date.now()/1000);LAST_OK=Date.now();paint();return s}
function lampCls(k,on){return 'lamp'+(PEND[k]==='sending'?' sending':PEND[k]==='failed'?' failed':on?' on':'')}
function keyCls(base,k){return base+(PEND[k]==='sending'?' sending':PEND[k]==='failed'?' failed':'')}
/* ---------------- the remote ---------------- */
function doShowcase(loop){act(loop?'showl':'show','/api/showcase',s=>s.current==='showcase',
 ()=>toast(loop?'Showcase on a loop: tap Next to stop':'Showcase: 3, 2, 1…'),{body:{loop:loop}})}
function doNext(){const s0=S;act('next','/api/next',s=>s.now_seq!==s0.now_seq||s.current!==s0.current,()=>{})}
function doHold(){if(S&&S.hold){act('hold','/api/hold?off=1',s=>!s.hold,()=>toast('Released: back to the rotation'))}
 else act('hold','/api/hold',s=>!!s.hold,s=>toast('Holding “'+s.hold.label+'”'+(s.hold.until?' until '+s.hold.until:' until you release it'),false,
  [['15 min',()=>reHold(15)],['2 h',()=>reHold(120)],['Until I release it',()=>reHold(0)]]))}
function reHold(m){act('hold','/api/hold?minutes='+m,s=>!!s.hold&&(m===0?!s.hold.until:!!s.hold.until),s=>toast('Holding “'+s.hold.label+'”'+(s.hold.until?' until '+s.hold.until:' until you release it')))}
function doSpoil(){if(S&&S.spoiler){act('spoil','/api/spoiler?off=1',s=>!s.spoiler,()=>toast('Spoilers shown again'))}
 else act('spoil','/api/spoiler',s=>!!s.spoiler,s=>toast('Your teams’ scores hidden until '+s.spoiler.until,false,
  [['1 h',()=>reSpoil(1)],['6 h',()=>reSpoil(6)],['12 h',()=>reSpoil(12)]]))}
function reSpoil(h){act('spoil','/api/spoiler?hours='+h,s=>!!s.spoiler,s=>toast('Your teams’ scores hidden until '+s.spoiler.until))}
let BR_DRAG=false;
function brMove(){BR_DRAG=true;paint()}
function brSend(){const v=+$('b').value;BR_DRAG=false;act('bright','/api/brightness?value='+v,s=>s.brightness===v,null)}
function doPower(){const on=S&&S.screen;act('power','/api/screen?on='+(on?0:1),s=>!!s.screen===!on,()=>{if(on)toast('Screen off',false,[['Undo',()=>act('power','/api/screen?on=1',s=>!!s.screen,null)]])})}
/* ---------------- Show now (Rail, queue, all boards) ---------------- */
function showNow(i,title){const s0=S;act('show'+i,'/api/show?index='+i,s=>s.now_seq!==s0.now_seq&&(!title||s.now_title===title),()=>toast('Showing '+title))}
/* ---------------- modes ---------------- */
function setMode(k,name){act('mode'+k,'/api/profile?name='+encodeURIComponent(k),s=>s.profiles&&(k==='auto'?!s.profiles.manual:s.profiles.current===k),
 ()=>toast(k==='auto'?'Back to the schedule':name+' until the schedule changes or your next game',false,k==='auto'?[]:[['For 3 h',()=>setModeFor(k,name,3)],['Until morning',()=>setModeFor(k,name,untilMorning())]]))}
function setModeFor(k,name,h){act('mode'+k,'/api/profile?name='+encodeURIComponent(k)+'&hours='+h,s=>s.profiles&&s.profiles.current===k&&!!s.profiles.until,
 s=>toast(name+' until '+new Date(s.profiles.until*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})))}
function untilMorning(){const d=new Date(),m=new Date(d);m.setHours(8,0,0,0);if(m<=d)m.setDate(m.getDate()+1);return Math.max(1,Math.round((m-d)/36e5*10)/10)}
function pickMode(m){const o=m.options[m.selectedIndex];if(!o)return;m.dataset.k='';m.blur();setMode(o.value,o.textContent)}
/* ---------------- message ---------------- */
let DUR=0;
function msgState(){$('send').disabled=!$('msg').value.trim()&&PEND.msg!=='sending'}
function sendMsg(){const t=$('msg').value.trim();if(!t)return;let seen=false;
 act('msg','/api/message',s=>{if(s.message_waiting)seen=true;return s.current==='message'||(seen&&!s.message_waiting)},
  ()=>{$('msg').value='';msgState();toast('On the panel'+(DUR?' for '+(DUR<60?DUR+' s':DUR/60+' min'):''))},{body:{text:t,seconds:DUR}})}
/* ---------------- TV Sync (your game) ---------------- */
let FLASH=0;
async function saw(){if(PEND.saw==='sending')return;PEND.saw='sending';paint();if(navigator.vibrate)navigator.vibrate(10);
 let r=null,t='';try{r=await fetch('/api/tvsync/saw',{method:'POST'});t=await r.text()}catch(e){}
 delete PEND.saw;
 if(!r){PEND.saw='failed';paint();toast(FAIL,true);setTimeout(()=>{delete PEND.saw;paint()},3000);return}
 if(r.ok){FLASH++;const f=document.createElement('span');f.className='flash';$('saw').append(f);setTimeout(()=>f.remove(),700)}
 paint();toast(t||'Tap noted',!r.ok);getStatus()}
function tvPause(){const p=S&&S.tvsync&&S.tvsync.paused;act('pause','/api/tvsync/'+(p?'resume':'pause'),s=>!!(s.tvsync&&s.tvsync.paused)===!p,(s,t)=>toast(t))}
function tvAct(k,a){const sh=S&&S.tvsync?S.tvsync.shift||0:0;
 act(k,'/api/tvsync/'+a,s=>k==='catch'?!(s.tvsync.shift>0)&&!s.tvsync.paused:(s.tvsync.shift||0)>sh,(s,t)=>toast(t))}
/* ---------------- recording and watch party ---------------- */
function doRec(){const g=H&&H.game;if(!g)return;const on=(S.recording||[]).some(r=>r.id===g.id);
 if(on)act('rec','/api/watched?game='+encodeURIComponent(g.id),s=>!(s.recording||[]).some(r=>r.id===g.id),()=>toast(g.name+': results back'));
 else act('rec','/api/recording?game='+encodeURIComponent(g.id)+'&key='+encodeURIComponent(g.key)+'&name='+encodeURIComponent(g.name),
  s=>(s.recording||[]).some(r=>r.id===g.id),()=>toast(g.name+' hidden everywhere until you tap Watched'))}
function recw(b){act('recl','/api/watched?game='+encodeURIComponent(b.dataset.id),s=>!(s.recording||[]).some(r=>r.id===b.dataset.id),()=>toast('Watched. Its scores are back on the board'))}
function recr(b){act('recl','/api/recording?game='+encodeURIComponent(b.dataset.id)+'&key='+encodeURIComponent(b.dataset.key)+'&name='+encodeURIComponent(b.dataset.name),
 s=>(s.recording||[]).some(r=>r.id===b.dataset.id),null)}
let PARTY=null,PGAMES=null;
async function partyLoad(){try{PARTY=await (await fetch('/api/party')).json()}catch(e){return}drawParty();paint()}
async function doParty(){const g=H&&H.game;if(!g||PEND.party==='sending')return;const on=PARTY&&PARTY.on&&PARTY.game===g.id;
 PEND.party='sending';paint();
 try{const r=on?await fetch('/api/party/stop',{method:'POST'}):await fetch('/api/party/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:g.id,key:g.key,profile:true})});
  const j=await r.json().catch(()=>({}));
  if(!r.ok||j.ok===false){PEND.party='failed';paint();toast(j.error||FAIL,true);setTimeout(()=>{delete PEND.party;paint()},3000);return}
  const t0=Date.now();while(Date.now()-t0<4000){await partyLoad();if(!!(PARTY&&PARTY.on)===!on)break;await new Promise(z=>setTimeout(z,500))}
  delete PEND.party;if(!!(PARTY&&PARTY.on)!==!on){PEND.party='failed';toast(FAIL,true);setTimeout(()=>{delete PEND.party;paint()},3000)}
  else toast(on?'Watch party ended':'Watch party on: guests scan the code on the panel');paint();getStatus()}
 catch(e){PEND.party='failed';paint();toast(FAIL,true);setTimeout(()=>{delete PEND.party;paint()},3000)}}
async function partyGames(){const el=$('pgame');if(!el)return;el.innerHTML='<option>Loading games…</option>';
 try{PGAMES=await (await fetch('/api/party/games')).json()}catch(e){PGAMES=[]}
 el.innerHTML=PGAMES.length?PGAMES.map((g,i)=>'<option value="'+i+'">'+esc(g.label)+' - '+esc(g.comp)+' '+esc(g.when)+'</option>').join(''):'<option value="">No games in the next three days</option>'}
function drawParty(){const el=$('party');const p=PARTY||{};
 if(!p.on){if(el.dataset.mode==='off')return;el.dataset.mode='off';
  el.innerHTML='<p class="note">Guests scan a code on the panel and predict the score on their phones. The panel shows the leaderboard at half time and celebrates the winner at full time.</p>'+
   '<div class="acts"><select id="pgame" aria-label="Game" style="flex:1;min-width:0"></select><button class="go" onclick="partyStart()">Start</button></div>'+
   '<label class="note" style="display:flex;align-items:center;gap:8px;min-height:44px"><input type="checkbox" id="pprof" checked> Switch to the Watch party mode too</label>';
  partyGames();return}
 el.dataset.mode='on';const n=(p.guesses||[]).length,st=p.phase==='pre'?'predictions open until kick-off':(p.phase==='live'?'in play':'full time');
 el.innerHTML='<div><b>'+esc(p.left)+' v '+esc(p.right)+'</b> <span class="note">· '+st+' · '+n+' prediction'+(n===1?'':'s')+'</span></div>'+
  '<p class="note">Guest link (also in the code on the panel): <a href="'+esc((p.url||'').toLowerCase())+'" target="_blank">'+esc((p.url||'').toLowerCase())+'</a></p>'+
  (p.guesses||[]).slice(0,5).map(g=>'<div>'+esc(g.name)+' <b>'+g.l+'-'+g.r+'</b>'+(g.err==null?'':' <span class="note">'+(g.err===0?'exact':(g.right?g.err+' off':'wrong result'))+'</span>')+'</div>').join('')+
  '<div class="acts"><button onclick="partyPost(\\'/api/party/show\\')">Show it now</button><button class="bad" onclick="partyEnd()">End the party</button></div>'}
async function partyStart(){const i=$('pgame').value;if(i===''||!PGAMES||!PGAMES[i])return;const g=PGAMES[i];
 const r=await fetch('/api/party/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:g.id,key:g.key,profile:$('pprof').checked})});
 const j=await r.json().catch(()=>({}));if(!j.ok){toast(j.error||'Not started',true);return}$('party').dataset.mode='';partyLoad();getStatus()}
function partyEnd(){toast('End the watch party? Predictions are kept until the next one.',false,[['End it',()=>partyPost('/api/party/stop')]])}
async function partyPost(u){await fetch(u,{method:'POST'});$('party').dataset.mode='';partyLoad()}
/* ---------------- what's new, almanac ---------------- */
function newLoad(){fetch('/api/whatsnew').then(r=>r.json()).then(w=>{const u=w.unseen||[];$('newban').classList.toggle('show',u.length>0);if(!u.length)return;
 $('nbv').textContent=w.version;$('nbt').textContent=u.map(n=>n.title).join(' · ')}).catch(()=>{})}
function seenNew(){fetch('/api/whatsnew/seen',{method:'POST'}).then(()=>$('newban').classList.remove('show'))}
async function showLoad(){try{const s=await (await fetch('/api/showlevel',{cache:'no-store'})).json(),n=s.of-s.on;$('showc').hidden=!s.ask;if(!s.ask)return;
 if(!$('showci').getAttribute('src'))$('showci').src='/api/showlevel/picture.png?level=recommended';
 $('showct').textContent=n+(n===1?' extra is':' extras are')+' waiting';
 $('showcp').textContent=s.on?'You have '+s.on+' of '+s.of+' on. Your own mix stays as it is until you pick.':'They come with your Premium and they’re switched off. Pick how much you want'+(H&&H.game?' before the game.':'.')}catch(e){}}
function showLater(){fetch('/api/showlevel',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"later":true}'}).then(r=>{if(!r.ok)throw 0;$('showc').hidden=true;
 toast('It’s in Setup, Match day, when you want it')}).catch(()=>toast("The Pi didn't answer. Nothing changed.",true))}
function almLoad(){fetch('/api/almanac?brief=1').then(r=>r.json()).then(a=>{
 if(!a.enabled){$('almt').textContent='The Almanac is off (Setup › Boards and rotation).';$('almg').textContent='';return}
 const n=(a.today||[]).length;
 $('almt').textContent=n?a.today.map(m=>m.title).join(' · '):(a.results+' results remembered, '+a.memories_total+' memories');
 $('alm').querySelector('b').textContent=n?'On this day':'Almanac';$('almg').textContent=n?n+' moment'+(n>1?'s':'')+' today':'';ALMN=n;exSum()}).catch(()=>{})}
let SEENP='';
function drawYours(){const y=H&&H.yours,a=y&&y.ask;$('seenc').hidden=!a;if(a){const how=SEENP&&SEENP.startsWith(a.id+' ')?SEENP.split(' ')[1]:a.how;$('seent').textContent=a.title;$('seenc').dataset.id=a.id;
  for(const b of $('seenc').querySelectorAll('[data-how]'))b.setAttribute('aria-pressed',String(b.dataset.how===how));
  $('seenw').textContent=a.why&&!SEENP?a.why+', so it’s set to '+{there:'I was there',watched:'Watched it',missed:'Missed it'}[a.how]+'. Change it if that’s wrong.':''}
 $('gamesl').hidden=!(y&&y.games);$('whatifl').hidden=!(y&&y.whatif);const C=(y&&y.charts)||[];$('charts').hidden=!C.length;
 setHTML($('chs'),C.map((c,i)=>'<button onclick="chart('+i+',this)">'+esc(c.team)+(C.filter(x=>x.team===c.team).length>1?', '+esc(c.league):'')+'</button>').join(''));
 const g=H&&H.game,k=$('kgoing'),on=!!(g&&y&&y.going.includes(g.id));k.hidden=!(y&&y.there&&g&&g.state!=='live');k.setAttribute('aria-pressed',String(on));$('lgoing').className=lampCls('going',on);$('goinglab').textContent=on?'You’re going':'I’m going'}
async function yours(what,b){try{const r=await fetch('/api/games/'+what,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});return await r.json()}catch(e){return {ok:false,error:"The Pi didn't answer. Nothing changed."}}}
async function saw(b){const id=$('seenc').dataset.id,how=b.dataset.how;SEENP=id+' '+how;drawYours();const r=await yours('set',{id:id,how:how});if(!r.ok){SEENP='';drawYours();toast(r.error,true);return}
 toast(how==='there'&&H.yours.there?'Your ticket’s on the board':'Saved in Your games');setTimeout(()=>{SEENP='';loadHome()},2500)}
async function going(){const g=H&&H.game;if(!g)return;const on=!H.yours.going.includes(g.id);const r=await yours('going',{id:g.id,on:on,t:(g.start||0),name:g.left.name+' v '+g.right.name});
 if(!r.ok){toast(r.error,true);return}H.yours.going=on?H.yours.going.concat(g.id):H.yours.going.filter(x=>x!==g.id);drawYours();toast(on?'Your ticket goes up on the day':'Taken off')}
async function chart(i,b){const c=H.yours.charts[i];b.disabled=true;const r=await yours('chart',c);toast(r.ok?'Playing on the board':r.error,!r.ok);setTimeout(()=>{b.disabled=false},4000)}
let ALMN=0;function exSum(){const P=H&&H.predictions,b=[];if(ALMN)b.push('On this day: '+ALMN+' moment'+(ALMN>1?'s':''));if(P&&P.on)b.push('prediction league');
 const fr=S&&S.premium===false;$('exs').textContent=b.length?b.join(' · ')+(fr?' · showcase':' · watch party, recording, showcase'):(fr?'Showcase':'Watch party, recording, showcase and the Almanac')}
/* ---------------- Home's data ---------------- */
let HT=0;
async function loadHome(){try{H=await (await fetch('/api/home',{cache:'no-store'})).json()}catch(e){}paint()}
function homeSoon(){clearTimeout(HT);HT=setTimeout(loadHome,700)}
/* ---------------- painting ---------------- */
function crest(t){const l=esc((t.name||t.abbr||'?').charAt(0));
 if(t.crest)return '<span class="crest has" style="--kc:'+esc(t.color||'#202026')+'" aria-hidden="true"><img src="'+esc(t.crest)+'" alt="" decoding="async" onerror="crestFail(this)">'+l+'</span>';
 return '<span class="crest" style="background:'+esc(t.color||'#202026')+'" aria-hidden="true">'+l+'</span>'}
function crestFail(i){const p=i.parentNode;p.classList.remove('has');i.remove()}
function setHTML(e,h){if(e.dataset.k!==h){e.dataset.k=h;e.innerHTML=h}}
function teamBox(t,right){return '<div class="side'+(right?' r':'')+'">'+crest(t)+'<span class="tm'+(t.mine?' you':'')+'">'+esc(t.abbr)+'<small>'+esc(t.name)+'</small></span></div>'}
function cdText(g){if(!g.start)return['',''];const left=Math.max(0,Math.round(g.start-(Date.now()/1000-OFF)));
 if(g.days===0){const h=Math.floor(left/3600),m=Math.floor(left/60)%60,s=left%60;return[h+':'+String(m).padStart(2,'0')+':'+String(s).padStart(2,'0'),'to kick-off']}
 const d=Math.floor(left/86400),h=Math.floor(left/3600)%24;return[d+'d '+h+'h','to kick-off']}
function mmss(s){s=Math.round(s);return s>=60?Math.floor(s/60)+':'+String(s%60).padStart(2,'0'):s+' s'}
let RAILK='';
function paint(){if(!S)return;
 document.body.classList.toggle('free',S.premium===false);      /* no premium pack: its buttons aren't shown */
 const down=Date.now()-LAST_OK>10000;
 /* masthead lamp */
 const hh=(S&&S.health)||{level:'ok',text:'All good'};
 if(down)statLamp('down','No answer','the Pi is not answering');else statLamp(hh.level,hh.level==='ok'?'Pi':'Check',hh.text);
 const cl=S.oncall||{};$('callbar').hidden=!cl.on;if(cl.on)$('calltext').textContent=(cl.until?'On a call until '+cl.until:'On a call since '+cl.since)+(cl.waiting===1?'. One game to catch up on':cl.waiting>1?'. '+cl.waiting+' games to catch up on':'');
 /* headline: the Pi's own words, but the page knows at once about screen off, spoilers and no answer */
 let hd=H&&H.headline||{pre:'',you:'',rest:'',sub:''};
 if(down)hd={pre:'',you:'',rest:"The board isn't answering",sub:'Last frame '+Math.round((Date.now()-LAST_OK)/1000)+' s ago · <a href="/health">Health</a>',raw:true};
 else if(!S.screen)hd={pre:'',you:'',rest:'The panel is off',sub:'Until you turn it on'};
 else if(S.spoiler&&(!H||!H.headline||H.headline.level!=='spoiler'))hd={pre:'',you:'',rest:'Your teams’ scores are hidden',sub:'Spoiler mode · until '+S.spoiler.until};
 $('hlp').textContent=hd.pre||'';$('hly').textContent=hd.you||'';$('hlr').textContent=hd.rest||'';
 const lv=H&&H.headline&&H.headline.level==='live'&&!down&&S.screen&&!S.spoiler;
 if(hd.raw)$('hsub').innerHTML=hd.sub;else{const sub=hd.sub||'';$('hsub').innerHTML=lv&&sub.indexOf('LIVE')===0?'<span class="live">'+esc(sub.split(' · ')[0])+'</span><span>'+esc(sub.split(' · ').slice(1).join(' · '))+'</span>':'<span>'+esc(sub)+'</span>'}
 /* now line and flags */
 const live=H&&H.rotation&&H.rotation.what;LIVE=live==='live';
 $('nowname').textContent=!S.screen?'Screen off':LIVE?'Your live game':live==='matchday'?'Match day':(S.now_title||S.current||'');
 const fl=[];if(S.hold)fl.push('Held');if(S.spoiler)fl.push('Spoilers hidden');if(S.tvsync&&S.tvsync.paused)fl.push('Paused with your TV');if(S.message_waiting)fl.push('Message next');
 $('flags').innerHTML=fl.map(f=>'<span class="flag">'+esc(f)+'</span>').join(' ');
 const age=$('age');age.className='age n'+(down?' stale':'');age.textContent=down?'Last frame '+Math.round((Date.now()-LAST_OK)/1000)+' s ago':'Live view';
 /* keys */
 $('kshow').className=keyCls('ghost','show');$('kshowl').className=keyCls('ghost','showl');
 $('knext').className=keyCls('key','next');$('knext').setAttribute('aria-busy',String(PEND.next==='sending'));
 $('khold').className=keyCls('key','hold');$('lhold').className=lampCls('hold',!!S.hold);$('khold').setAttribute('aria-pressed',String(!!S.hold));
 $('kspoil').className=keyCls('key','spoil');$('lspoil').className=lampCls('spoil',!!S.spoiler);$('kspoil').setAttribute('aria-pressed',String(!!S.spoiler));
 const b=$('b');if(!BR_DRAG&&PEND.bright!=='sending'&&document.activeElement!==b)b.value=S.brightness;
 $('bv').textContent=b.value+'%';const same=+b.value===S.brightness;
 $('lb').className='lamp'+(PEND.bright==='sending'?' sending':PEND.bright==='failed'?' failed':same?' on':'');
 $('bvh').textContent=PEND.bright==='sending'?'Sending to the panel':same?'The panel is at '+S.brightness+'%':'Let go to send';
 /* power */
 $('kpower').textContent=PEND.power==='sending'?'Sending…':S.screen?'Screen off':'Turn on';$('kpower').className=keyCls(S.screen?'':'off','power');
 /* modes */
 const P=S.profiles;if(P){const m=$('modesel');const busy=Object.keys(PEND).some(x=>x.indexOf('mode')===0&&PEND[x]==='sending');
  const k=JSON.stringify([P.profiles,P.current,P.manual,busy]);if(m.dataset.k!==k&&document.activeElement!==m){m.dataset.k=k;
  m.innerHTML=(P.profiles||[]).map(o=>'<option value="'+esc(o.key)+'"'+(o.key===P.current?' selected':'')+'>'+esc(o.name)+'</option>').join('')+
   (P.manual?'<option value="auto">Back to the schedule</option>':'');m.className=busy?'sending':''}
  const mw=$('modewhy');if(mw){mw.hidden=!P.why;mw.textContent=P.why?'Match day by itself, for '+P.why+' (until 20 minutes after full time)':''}}
 /* message */
 const sd=$('send');sd.textContent=PEND.msg==='sending'?'Sending…':'Send';sd.className=PEND.msg==='sending'?'sending':'';msgState();
 /* the celebration to share */
 const sh=H&&H.share;$('shareb').hidden=!sh;if(sh){$('sharew').textContent=/^try/i.test(sh.title)?'try':/^goal/i.test(sh.title)?'goal':/^win/i.test(sh.title)?'win':'moment';$('shares').textContent=sh.title+'. '+sh.score}
 /* how you saw your last game; what can be played */
 drawYours();
 /* live hero and next game */
 const g=H&&H.game;const lh=$('livehero'),nh=$('nexthero');
 lh.hidden=!(g&&g.state==='live');document.body.classList.toggle('islive',!!(g&&g.state==='live'));nh.hidden=!(g&&g.state!=='live');
 if(g&&g.state==='live'){$('lglab').innerHTML='<span class="live">'+esc(g.label)+'</span><span>'+esc([g.league,g.tv].filter(Boolean).join(' · '))+'</span>';
  const hid=g.hidden||!!S.spoiler;const sc=hid?'<div class="mid"><div class="cd">Hidden</div></div>':'<div class="big n"><span class="'+(g.left.mine?'you':'')+'">'+esc(g.left.score||'0')+'</span><i>-</i><span class="'+(g.right.mine?'you':'')+'">'+esc(g.right.score||'0')+'</span></div>';
  setHTML($('lfx'),teamBox(g.left,false)+sc+teamBox(g.right,true));
  drawKicks(g.kicks);
  /* a game you're recording: you're not watching it live, so no TV keys; Watched is what you'll want */
  const rec=!!g.recorded;for(const id of ['saw','tvkeys','tvl','tvnote'])$(id).hidden=rec;
  const kw=$('kwatched');kw.hidden=!rec;kw.dataset.id=g.id;kw.className='saw'+(PEND.recl==='sending'?' sending':'');
  const tv=S.tvsync||{};const C=tv.comps||[];
  $('tvl').innerHTML='<span>TV Sync</span><b>'+esc(tv.label||'Off')+'</b><span class="sp"></span>'+C.map(c=>'<b class="n">'+esc(c.name)+' '+c.delay+' s</b>').join(' ');
  $('saw').className='saw'+(PEND.saw==='sending'?' sending':'');$('saw').firstChild.textContent=PEND.saw==='sending'?'Sending your tap…':'Just saw it on TV';
  $('kpause').className=keyCls('ghost','pause');$('lpause').className=lampCls('pause',!!tv.paused);$('kpause').setAttribute('aria-pressed',String(!!tv.paused));
  $('pauselab').textContent=tv.paused?'Resume '+mmss(tv.pausedFor||0):'Pause';
  $('kback').className=keyCls('ghost','back');$('kcatch').className=keyCls('ghost','catch');$('kcatch').disabled=!(tv.shift>0||tv.paused);
  const T=tv.taps||[];$('tvnote').textContent=tv.paused?'Your games wait where they are until you resume.':(tv.shift>0?mmss(tv.shift)+' behind as well as the delay. ':'')+(T.length?'Last taps against your TV: '+T.map(x=>(x.offset>0?'+':'')+Math.round(x.offset)).join(', ')+' s.':'')}
 else if(g){$('nglab').textContent=(g.days===0?'Today':'Your next game')+' · '+[g.league,g.tv].filter(Boolean).join(' · ');
  const cd=cdText(g);setHTML($('nfx'),teamBox(g.left,false)+'<div class="mid cd n"> <small>'+esc(g.label)+'</small></div>'+teamBox(g.right,true));
  const cm=$('nfx').querySelector('.cd');if(cm&&cm.firstChild)cm.firstChild.textContent=cd[0];
  const rec=(S.recording||[]).some(r=>r.id===g.id);$('krec').className=keyCls('ghost','rec');$('lrec').className=lampCls('rec',rec);$('krec').setAttribute('aria-pressed',String(rec));$('reclab').textContent=rec?'Recording':'I’m recording this';
  const pty=!!(PARTY&&PARTY.on&&PARTY.game===g.id);$('kparty').className=keyCls('ghost','party');$('lparty').className=lampCls('party',pty);$('kparty').setAttribute('aria-pressed',String(pty));$('partylab').textContent=pty?'Watch party on':'Watch party'}
 /* the Rail and the queue */
 drawRail();drawMatchDay();
 /* the folded sections */
 drawRec(S.recording,S.recordable);drawPredict();if(WK&&!WK.loading)drawWeek();$('setupban').classList.toggle('show',S.setup===false);
 if(JSON.stringify(S.boards)!==ALLK){ALLK=JSON.stringify(S.boards);drawAll()}}
let KICKK='';
function drawKicks(k){const el=$('kicks');el.hidden=!k;if(!k){KICKK='';return}
 const key=JSON.stringify([k,PEND.kick]);if(key===KICKK)return;KICKK=key;
 const row=s=>'<div class="krow"><b>'+esc(s.abbr)+' '+s.score+'</b><span class="kmarks" aria-label="'+s.marks.filter(Boolean).length+' of '+s.marks.length+'">'+s.marks.map(m=>'<i class="'+(m?'in':'out')+'">'+(m?'✓':'✕')+'</i>').join('')+
  '</span><button type="button" class="ghost'+(k.next===s.side&&!k.won?' nxt':'')+'" onclick="kick(\\''+s.side+'\\',1)">Good</button><button type="button" class="ghost" onclick="kick(\\''+s.side+'\\',0)">Missed</button></div>';
 el.innerHTML='<p class="note">'+(k.won?esc(k.won)+' win the kicking competition.':'Still level after extra time? Tap each kick as it’s taken: the panel shows it.')+'</p>'+k.sides.map(row).join('')+
  (k.count?'<button type="button" class="ghost" onclick="kick(\\'\\',0,1)">Undo the last kick</button>':'')}
async function kick(side,made,undo){if(PEND.kick==='sending')return;PEND.kick='sending';
 try{const r=await fetch('/api/kicks?'+(undo?'undo=1':'side='+side+'&made='+made),{method:'POST'});const j=await r.json();
  if(!j.ok)toast(j.error||'That didn’t reach the board');else if(H&&H.game){H.game.kicks=j.kicks}}catch(e){toast('That didn’t reach the board')}
 delete PEND.kick;paint();homeSoon()}
function drawPredict(){const P=H&&H.predictions;const el=$('predict');el.hidden=!(P&&P.on);exSum();if(!P||!P.on)return;
 $('prh').textContent='Prediction league '+(P.season||'');
 const R=P.rounds||[];
 const lh=R.length?R.map(r=>{const ko=new Date(r.start);return '<div class="fr"><span class="t n">'+esc(ko.toLocaleDateString([], {weekday:'short'})+' '+ko.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'}))+'</span><span class="m"><b>'+esc(r.label)+'</b><small>'+(r.n?r.n+' in':'No predictions yet')+'</small></span><a class="sh" href="'+esc(r.url)+'">Predict</a></div>'}).join('')
  :'<p class="note">The next game opens three days before kick-off.</p>';
 setHTML($('prlist'),lh);
 const T=P.table||[];
 const th=T.length?T.map((x,i)=>'<div class="pt'+(i===0||x.points===T[0].points?' lead':'')+'"><span class="n">'+(i===0||x.points!==T[i-1].points?i+1:'=')+'</span><span>'+esc(x.name)+' <small class="n">'+x.played+' played</small></span><b class="n">'+x.points+'</b></div>').join('')
  :'<p class="note">The table starts after the first game.</p>';
 setHTML($('prtable'),th)}
function drawRail(){const R=H&&H.rotation;if(!R)return;const items=R.items||[];
 let full=items.map(x=>({i:x.i,title:x.title,secs:x.secs}));let cur=full.findIndex(x=>x.i===R.current);
 if(R.what==='live'||R.what==='matchday'){full=[{i:-1,title:R.what==='live'?'Your live game':'Match day',secs:120,you:true}].concat(full);cur=0}
 const ahead=window.innerWidth<600?4:7;let list=full,more=0;
 if(full.length>ahead+2){const c=cur<0?0:cur;list=[];for(let n=-1;n<=ahead;n++){if(n<0&&c===0)continue;list.push(full[(c+n+full.length)%full.length])}
  cur=list.findIndex(x=>x===full[c]);more=full.length-list.length}
 const k=JSON.stringify([list,cur,PEND,more]);
 if(k!==RAILK){RAILK=k;
  $('rail').innerHTML=list.map((x,j)=>'<button class="seg'+(j===cur?' cur':j<cur?' done':'')+(PEND['show'+x.i]==='sending'?' sending':'')+'" style="flex-grow:'+Math.max(2,Math.round(x.secs))+'" data-i="'+x.i+'" data-t="'+esc(x.title)+'" aria-label="'+esc(x.title)+(j===cur?', on now':', show now')+'">'+(j===cur?'<i class="fill'+(x.you?' you':'')+'" id="rfill"></i>':'')+'<span>'+esc(x.title)+'</span></button>').join('')+(more?'<span class="more">+'+more+' more</span>':'');
  $('rail').querySelectorAll('.seg').forEach(b=>b.onclick=()=>{if(b.classList.contains('cur')||b.dataset.i==='-1')return;showNow(+b.dataset.i,b.dataset.t)});
  const q=[];let acc=0;
  if(cur>=0&&list[cur]){const el=R.since?Math.max(0,Date.now()/1000-OFF-R.since):0;acc=Math.max(0,list[cur].secs-el);q.push({i:list[cur].i,title:list[cur].title,when:'Now',now:true})}
  const fc=full.indexOf(list[cur]);for(let n=1;n<Math.min(full.length,5);n++){const x=full[((fc<0?0:fc)+n)%full.length];if(x.i<0)continue;q.push({i:x.i,title:x.title,when:'in about '+mmss(acc)});acc+=x.secs}
  const nx=q.find(x=>!x.now),nb=((S&&S.boards)||[]).filter(b=>b.on).length;
  $('rots').textContent=(nb?nb+' boards':'The boards the panel goes round')+(nx?' · next up '+nx.title+', '+nx.when:'');
  $('queue').innerHTML=q.length?q.map(x=>'<div class="fr"><span class="t n">'+esc(x.when)+'</span><span class="m"><b>'+esc(x.title)+'</b></span>'+(x.now?'<span class="onnow">ON NOW</span>':'<button class="sh'+(PEND['show'+x.i]==='sending'?' sending':'')+'" data-i="'+x.i+'" data-t="'+esc(x.title)+'"><span class="'+lampCls('show'+x.i,false)+'" aria-hidden="true"></span>Show now</button>')+'</div>').join(''):'<p class="note">Nothing in the rotation right now.</p>';
  $('queue').querySelectorAll('.sh').forEach(b=>b.onclick=()=>showNow(+b.dataset.i,b.dataset.t))}}
let MDK='';
function drawMatchDay(){const M=H&&H.matchday,k=JSON.stringify([M||0,PEND]);if(k===MDK)return;MDK=k;$('mdo').hidden=!M;if(!M)return;
 $('mdot').textContent=M.title;
 $('mdol').innerHTML=M.rows.map(r=>'<div class="fr md'+(r.state==='done'?' past':'')+'"><span class="t n">'+esc(r.at||'')+'</span><span class="m"><b>'+esc(r.name)+'</b><small>'+esc(r.sub||'')+'</small></span>'+
  (r.state==='now'?'<span class="onnow">ON NOW</span>':r.show?'<button class="sh'+(PEND['md'+r.id]==='sending'?' sending':'')+'" data-id="'+esc(r.id)+'" data-t="'+esc(r.name)+'" aria-label="Show '+esc(r.name)+(r.state==='done'?' again':' now')+'"><span class="'+lampCls('md'+r.id,false)+'" aria-hidden="true"></span>'+(r.state==='done'?'Show again':'Show now')+'</button>':'<span></span>')+'</div>').join('');
 $('mdol').querySelectorAll('.sh').forEach(b=>b.onclick=()=>{const s0=S;act('md'+b.dataset.id,'/api/matchday?show='+b.dataset.id,s=>s.now_seq!==s0.now_seq||s.current!==s0.current,()=>toast('Showing '+b.dataset.t))})}
function tickRail(){const R=H&&H.rotation;const f=$('rfill');if(!R||!f)return;const items=R.items||[];
 let secs=30;if(R.what==='board'){const it=items.find(x=>x.i===R.current);if(it)secs=it.secs}else return f.style.transform='scaleX(1)';
 const el=R.since?Math.max(0,Date.now()/1000-OFF-R.since):0;f.style.transform='scaleX('+(S&&S.hold?1:Math.min(1,el/Math.max(1,secs))).toFixed(4)+')'}
let ALLK='';
function drawAll(){const q=($('bq').value||'').toLowerCase();const el=$('allb');el.innerHTML='';
 for(const b of (S&&S.boards)||[]){if(!b.on||!(b.title+' '+b.kind).toLowerCase().includes(q))continue;
  const x=document.createElement('button');x.className='chip';x.textContent=b.title;if(S.now_title===b.title)x.classList.add('on');x.onclick=()=>showNow(b.i,b.title);el.append(x)}}
function drawRec(recd,can){const el=$('rec');let h='';
 for(const r of recd||[])h+='<div class="fr"><span class="t">Recorded</span><span class="m"><b>'+esc(r.name)+'</b><small>since '+esc(r.since)+'</small></span><button class="sh" data-id="'+esc(r.id)+'" onclick="recw(this)">Watched</button></div>';
 const ids=new Set((recd||[]).map(r=>r.id));
 for(const g of can||[])if(!ids.has(g.id))h+='<div class="fr"><span class="t">'+esc(g.when)+'</span><span class="m"><b>'+esc(g.name)+'</b></span><button class="sh" data-id="'+esc(g.id)+'" data-key="'+esc(g.key)+'" data-name="'+esc(g.name)+'" onclick="recr(this)">I’m recording this</button></div>';
 const k=h||'<p class="note">No games from your teams coming up.</p>';if(el.dataset.k!==k){el.dataset.k=k;el.innerHTML=k}}
/* ---------------- the week strip ---------------- */
let WK=null,WKD=null;
async function weekLoad(){try{WK=await (await fetch('/api/week',{cache:'no-store'})).json()}catch(e){return}
 if(WK.loading){setTimeout(weekLoad,4000);return}drawWeek()}
function drawWeek(){const D=(WK&&WK.days)||[];$('week').hidden=!D.length;if(!D.length)return;
 if(WKD==null||!D.some(d=>d.date===WKD)){const pick=(D[0].items.length?D[0]:null)||D.find(d=>d.you)||D.find(d=>d.items.length)||D[0];WKD=pick.date}
 const dh=D.map(d=>{const dots=(d.you?'<i class="y"></i>':'')+(d.other?'<i></i>':'');
  const aria=(d.today?'Today':d.dow)+' '+d.num+(d.you?', your teams play':d.other?', games you follow':', nothing you follow');
  return '<button class="day'+(d.date===WKD?' on':'')+(d.today?' today':'')+'" data-d="'+d.date+'" aria-pressed="'+(d.date===WKD)+'" aria-label="'+esc(aria)+'"><small>'+(d.today?'Today':esc(d.dow))+'</small><b class="n">'+d.num+'</b><span class="dots" aria-hidden="true">'+dots+'</span></button>'}).join('');
 if($('wkdays').dataset.k!==dh){setHTML($('wkdays'),dh);$('wkdays').querySelectorAll('.day').forEach(b=>b.onclick=()=>{WKD=b.dataset.d;drawWeek()})}
 const day=D.find(d=>d.date===WKD)||D[0];
 const when=x=>x.state==='in'?'<span class="onnow">LIVE</span>':x.state==='post'?'FT':esc(x.t);
 const lh=day.items.length?day.items.map(x=>'<div class="fr"><span class="t n">'+when(x)+'</span><span class="m">'+
  (x.kind==='you'?'<b><span class="'+(x.am?'you':'')+'">'+esc(x.a)+'</span> v <span class="'+(x.bm?'you':'')+'">'+esc(x.b)+'</span></b><small>'+esc(x.an+' v '+x.bn+' · '+x.comp)+'</small>'
   :'<b>'+esc(x.comp)+'</b><small>'+(x.n===1?'1 game':x.n+' games, the first at '+esc(x.t))+'</small>')+
  '</span><button class="sh" data-i="'+x.board+'" data-t="'+esc(x.title)+'"><span class="'+lampCls('show'+x.board,false)+'" aria-hidden="true"></span>Show board</button></div>').join('')
  :(WK.failed&&WK.comps&&WK.failed.length>=WK.comps?'<p class="note">ESPN hasn’t sent this week’s fixtures yet. The board asks again in a couple of minutes.</p>':'<p class="note">Nothing you follow. The panel runs the clock, tables and countdowns.</p>');
 if($('wklist').dataset.k!==lh){setHTML($('wklist'),lh);$('wklist').querySelectorAll('.sh').forEach(b=>b.onclick=()=>showNow(+b.dataset.i,b.dataset.t))}}
/* ---------------- the panel view: the board's own frames, drawn as dots ---------------- */
const LED=$('led'),off=document.createElement('canvas'),src=document.createElement('canvas');let FRAME=null,FNO='',FW=128,FH=32,DIRTY=true;
async function pullFrame(){if(document.hidden)return;
 try{const r=await fetch('/frame.png?native=1&since='+FNO,{cache:'no-store'});LAST_OK=Date.now();
  if(r.status===200){FNO=r.headers.get('X-Frame')||'';const bmp=await createImageBitmap(await r.blob());FW=bmp.width;FH=bmp.height;src.width=FW;src.height=FH;
   const c=src.getContext('2d');c.drawImage(bmp,0,0);FRAME=c.getImageData(0,0,FW,FH).data;DIRTY=true}}
 catch(e){}}
function drawLed(){if(!DIRTY&&!LED.dataset.b)return;const r=LED.getBoundingClientRect();if(!r.width)return;
 LED.style.aspectRatio=FW+'/'+FH;const dpr=Math.min(window.devicePixelRatio||1,2),W=Math.round(r.width*dpr),Hh=Math.round(W*FH/FW);
 const bk=S?(S.screen?S.brightness:0)+'':'';if(!DIRTY&&LED.dataset.b===bk&&LED.width===W)return;LED.dataset.b=bk;DIRTY=false;
 if(LED.width!==W||LED.height!==Hh){LED.width=W;LED.height=Hh}if(off.width!==W||off.height!==Hh){off.width=W;off.height=Hh}
 const x=off.getContext('2d');x.clearRect(0,0,W,Hh);const p=W/FW,rad=p*.4;
 x.fillStyle='rgba(255,255,255,0.05)';x.beginPath();for(let yy=0;yy<FH;yy++)for(let xx=0;xx<FW;xx++){const cx=(xx+.5)*p,cy=(yy+.5)*p;x.moveTo(cx+rad*.8,cy);x.arc(cx,cy,rad*.8,0,6.2832)}x.fill();
 const on=S?!!S.screen:true,k=Math.pow(Math.max(.05,(S?S.brightness:70)/100),.6);
 if(FRAME&&on){for(let yy=0;yy<FH;yy++)for(let xx=0;xx<FW;xx++){const j=(yy*FW+xx)*4,R=FRAME[j],G=FRAME[j+1],B=FRAME[j+2];if(R+G+B<24)continue;
  x.fillStyle='rgb('+(R*k|0)+','+(G*k|0)+','+(B*k|0)+')';x.beginPath();x.arc((xx+.5)*p,(yy+.5)*p,rad,0,6.2832);x.fill()}}
 const g=LED.getContext('2d');g.globalCompositeOperation='source-over';g.globalAlpha=1;g.filter='none';g.fillStyle='#000';g.fillRect(0,0,W,Hh);g.drawImage(off,0,0);
 if(on&&!REDUCE){g.globalCompositeOperation='lighter';g.globalAlpha=.26;g.filter='blur('+(p*1.1).toFixed(2)+'px)';g.drawImage(off,0,0);g.filter='none';g.globalAlpha=1;g.globalCompositeOperation='source-over'}
 LED.setAttribute('aria-label','The LED panel, showing '+($('nowname').textContent||'the board'))}
let FT=0;async function frameLoop(){await pullFrame();drawLed();FT=setTimeout(frameLoop,document.hidden?1000:125)}
window.addEventListener('resize',()=>{DIRTY=true});
document.addEventListener('visibilitychange',()=>{if(!document.hidden){DIRTY=true;getStatus().catch(()=>{});loadHome()}});
/* ---------------- start ---------------- */
setInterval(()=>{if(!document.hidden)getStatus().catch(()=>paint())},2000);
setInterval(()=>{if(!document.hidden)loadHome()},10000);
setInterval(()=>{tickRail();const g=H&&H.game;if(g&&g.state!=='live'&&g.days===0){const cd=cdText(g);const m=$('nfx').querySelector('.cd');if(m&&m.firstChild)m.firstChild.textContent=cd[0]}},250);
if(location.hash==='#msg')setTimeout(()=>{$('msg').scrollIntoView({block:'center'});$('msg').focus({preventScroll:true})},400);
weekLoad();setInterval(()=>{if(!document.hidden)weekLoad()},300000);
async function binLoad(){try{const j=await (await fetch('/api/bins',{cache:'no-store'})).json();const d=j.status&&j.status.due;
 $('binbar').hidden=!d;if(d)$('bintext').textContent=(d.when==='tonight'?'Bins tonight: ':'Bin day: ')+d.bins.join(', ')}catch(e){}}
$('binout').onclick=async()=>{try{await fetch('/api/bins/out',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});$('binbar').hidden=true}catch(e){}};
binLoad();setInterval(()=>{if(!document.hidden)binLoad()},60000);
$('callstop').onclick=()=>act('call','/api/oncall?off=1',s=>!(s.oncall&&s.oncall.on),()=>toast('Off the call'));
getStatus().catch(()=>{});loadHome().then(showLoad);frameLoop();almLoad();setInterval(almLoad,60000);newLoad();partyLoad();setInterval(partyLoad,15000);
</script></body></html>"""
