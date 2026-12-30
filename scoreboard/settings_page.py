# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Setup (control-site redesign step 3), served at /settings: the rules the board keeps, in eight groups (Teams,
Boards and rotation, Modes, TV Sync, Panel look, Match day and alerts, Night and power, Advanced). Every setting
saves as you change it and says so in the group's saved line; each group has a "?" with its help. On a laptop
the panel preview is docked beside the groups; on a phone it sits at the top of Panel look.

Data: /api/settings (settings.describe: groups, sections, boards), /api/status, /api/profiles (Modes),
/frame.png?native=1 (the preview), /api/calibration and /api/testcard (Panel look), /api/tvsync (TV Sync)."""

from .code_sheet import CODE_SHEET
from .web_pages import APP_HEAD, _BASE_CSS, nav

SETUP_CSS = r"""
body{max-width:760px}
[hidden]{display:none!important}
@media (min-width:1024px){body{max-width:1392px}}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.sp{flex:1}
main.su{display:block}
.lede{margin:0 0 8px;color:var(--t2);font-size:14px}
.suL h1,.gh h1{margin:8px 0 4px}
#gname:focus{outline:none}
/* the index: eight groups */
.groups{display:flex;flex-direction:column;margin-top:8px}
.ptag{display:inline-block;margin-left:8px;padding:0 7px;border:1px solid var(--rule2);border-radius:10px;font-size:11px;font-weight:600;color:var(--t3);vertical-align:2px}
.sr.prem{opacity:.55}.sr.prem button,.sr.prem input,.sr.prem select{pointer-events:none}
.grp{display:flex;align-items:center;gap:4px;border-top:1px solid var(--rule)}
.grp:first-child{border-top:0}
.grp .gbtn{flex:1;min-width:0;display:flex;align-items:center;gap:14px;min-height:68px;padding:10px 0;border:0;background:none;
 text-align:left;border-radius:0;font-weight:400}
.grp .gbtn:active{transform:none}
.gi{width:40px;height:40px;border-radius:10px;background:var(--s2);display:grid;place-items:center;color:var(--ink);flex:none}
.gt{flex:1;min-width:0}
.gt b{display:block;font-size:16px;font-weight:700;letter-spacing:-.01em}
.gt small{display:block;font-size:13px;color:var(--t2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chev{color:var(--edge);flex:none}
.qb{width:44px;height:44px;min-height:44px;border-radius:50%;border:0;background:none;display:grid;place-items:center;color:var(--t2);padding:0;flex:none}
.qb span{width:24px;height:24px;border-radius:50%;border:1.5px solid #5A5A62;display:grid;place-items:center;font-size:13px;font-weight:700;line-height:1}
.again{display:flex;flex-direction:column;gap:8px;padding-top:16px;margin-top:8px;border-top:1px solid var(--rule)}
a.ghost,button.ghost{position:relative;min-height:48px;border-radius:10px;border:1px solid var(--rule2);background:none;font-weight:600;font-size:14px;
 display:flex;align-items:center;justify-content:center;gap:8px;text-decoration:none;color:var(--ink)}
/* a group's page */
.gbar{display:flex;align-items:center;gap:6px;min-height:52px}
.back{display:flex;align-items:center;gap:4px;min-height:44px;padding:0 8px 0 0;border:0;background:none;color:var(--t2);font-weight:600;font-size:15px}
.gh{display:flex;align-items:flex-start;gap:8px}
.gh .tt{flex:1;min-width:0}
.saved{display:flex;align-items:center;gap:7px;font-size:13px;color:var(--t2);min-height:22px;margin:2px 0 6px}
.saved i{width:7px;height:7px;border-radius:50%;background:var(--live);flex:none}
.saved.sending i{background:transparent;box-shadow:inset 0 0 0 1.5px var(--warn)}
.saved.failed{color:var(--against)}.saved.failed i{background:var(--against)}
.saved.idle i{background:transparent;box-shadow:inset 0 0 0 1.5px var(--edge)}
.gsec{margin-top:22px}
.gsec h2{margin:0 0 2px;font-size:13px;font-weight:700;color:var(--t2);letter-spacing:.01em}
.gsec h2 .fold{all:unset;display:flex;align-items:center;gap:8px;width:100%;min-height:36px;cursor:pointer}
.gsec h2 .fold::after{content:'';margin-left:auto;width:8px;height:8px;border-right:2px solid var(--t3);border-bottom:2px solid var(--t3);transform:rotate(45deg);transition:transform .15s}
.gsec.shut h2 .fold::after{transform:rotate(-45deg)}
.gsec.shut>:not(h2){display:none}
.gsec h2 .fold:focus-visible{outline:2px solid var(--live);outline-offset:2px;border-radius:4px}
.gsec>.note{margin:0 0 4px}
.note{margin:0;font-size:13px;color:var(--t3)}
.rows{display:flex;flex-direction:column}
.sr{display:flex;align-items:center;gap:12px;min-height:56px;padding:8px 0;border-top:1px solid var(--rule)}
.rows>.sr:first-child{border-top:0}
.sr .l{flex:1;min-width:0}
.sr .l b{display:block;font-weight:600;font-size:15px;line-height:1.3}
.sr .l small{display:block;font-size:13px;color:var(--t3);margin-top:1px}
.sr .l small.said{color:var(--t1)}.sr .l small.said:empty{display:none}.sr .l a.more{display:inline-block;padding:6px 0;font-size:13px}
.sr .l .err{display:block;font-size:13px;color:var(--against);margin-top:2px}
.sr .l .err:empty{display:none}
.sr.stack{flex-wrap:wrap}.sr.stack .ctl{flex-basis:100%}
.sr.stack select{max-width:none;width:100%}
.sr.flash{animation:fl 1.6s ease}
@keyframes fl{0%,40%{background:var(--s2)}100%{background:transparent}}
.sr select{max-width:52%;min-width:120px}
.sr input[type=number]{width:96px}
.sr input[type=text]{width:180px;max-width:50vw}
.sr input.k-duration{width:112px}
.wurl{display:block;font:13px/1.45 ui-monospace,Menlo,Consolas,monospace;color:var(--ink);background:#111114;border:1px solid var(--rule);border-radius:8px;padding:10px 12px;word-break:break-all;margin:6px 0}
.steps{margin:8px 0 0;padding-left:22px;font-size:15px;line-height:1.5}.steps li{margin:4px 0}.steps b{font-weight:600}
.wrow{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:8px 0}
.sr.stack input[type=text]{width:100%;max-width:none}
.sr input.bad,.sr select.bad{border-color:var(--against)}
.sr input.sending,.sr select.sending{border-style:dashed;border-color:var(--warn)}
.sw{position:relative;width:52px;height:44px;min-height:44px;border:0;background:none;flex:none;padding:0;border-radius:999px}
.sw::before{content:"";position:absolute;left:2px;top:8px;width:48px;height:28px;border-radius:999px;background:var(--s3);transition:background-color .2s ease}
.sw::after{content:"";position:absolute;top:11px;left:5px;width:22px;height:22px;border-radius:50%;background:#C9C9C4;transition:transform .2s var(--out),background-color .2s ease}
.sw.on::before{background:var(--live)}.sw.on::after{transform:translateX(20px);background:#fff}
.sw.sending::before{box-shadow:0 0 0 1.5px var(--warn)}.sw.failed::before{box-shadow:0 0 0 1.5px var(--against)}
.sw:active{transform:none}
@media (hover:hover) and (pointer:fine){button.sw:not(:disabled):hover{background:none}}
.seg2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px;padding:4px;border-radius:12px;background:var(--s2)}
.seg2 button{min-height:44px;border:0;border-radius:9px;background:none;font-weight:600;font-size:14px;color:var(--t2)}
.seg2 button.on{background:var(--ink);color:#000}
.seg2.three{grid-template-columns:repeat(3,minmax(0,1fr))}.seg2.three button{padding:0 2px}
.gsec h2+.seg2.three{margin-top:8px}
.count{margin:10px 0 0;min-height:42px;font-size:14px;color:var(--t2)}.count b{color:var(--ink);font-weight:700}
.wide{width:100%;min-height:46px;margin-top:8px;font-weight:600}
.lk .ct{font-size:13px;color:var(--ink);font-variant-numeric:tabular-nums;white-space:nowrap}.lk .ct.no{color:var(--t2)}
.lk small{color:var(--t2)}
.lk.one{min-height:52px}
/* Show me: the feature on the panel, and the same picture under its row */
.showme{flex:none;min-height:44px;padding:0 4px;border:0;background:none;font-size:13px;font-weight:700;text-decoration:underline;text-underline-offset:3px;white-space:nowrap}
.srw{border-top:1px solid var(--rule)}.rows>.srw:first-child{border-top:0}
.srw>.sr{border-top:0}
.nowp{padding:0 0 12px}
.nowp canvas{border:1px solid var(--rule2);border-radius:6px}
.nowp p{display:flex;align-items:center;gap:7px;margin:6px 0 0;font-size:13px;color:var(--t2)}
.nowp i{width:8px;height:8px;border-radius:50%;background:var(--live);flex:none}
.seg2 button.sending{outline:1.5px dashed var(--warn);outline-offset:-3px}
.calsl{display:grid;grid-template-columns:64px minmax(0,1fr) 52px;align-items:center;gap:10px;min-height:44px}
.calsl label{font-size:14px;font-weight:600}
.calsl input{width:100%;margin:0}
.calsl output{font-size:14px;color:var(--t2);text-align:right}
.link{border:0;background:none;color:var(--t2);font-weight:600;font-size:13px;min-height:44px;padding:0;align-self:flex-start;text-decoration:underline;text-underline-offset:3px}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{position:relative;min-height:44px;padding:0 26px 0 14px;border-radius:999px;border:1px solid var(--rule2);background:none;font-size:14px;font-weight:600;color:var(--ink)}
.chip.plain{padding:0 14px}
.chip .lamp{top:50%;right:11px;margin-top:-4px}
.chip.on{border-color:var(--ink)}
.chip.sending{border-style:dashed}.chip.failed{border-color:var(--against)}
.lamp{position:absolute;top:8px;right:8px;width:8px;height:8px;border-radius:50%;box-shadow:inset 0 0 0 1.5px var(--edge)}
.lamp.sending{box-shadow:inset 0 0 0 1.5px var(--warn)}
.lamp.on{background:var(--live);box-shadow:0 0 0 3px rgba(40,220,90,.18)}
.lamp.failed{background:var(--against);box-shadow:none}
.lk{display:flex;align-items:center;gap:12px;min-height:60px;padding:8px 0;border-top:1px solid var(--rule);text-decoration:none;color:inherit}
.rows>.lk:first-child{border-top:0}
.lk .l{flex:1;min-width:0}.lk b{display:block;font-weight:600}.lk small{display:block;font-size:13px;color:var(--t3)}
/* the preview */
.led{display:block;width:100%;aspect-ratio:4/1;background:#000;border-radius:2px}
.pvc{display:flex;align-items:center;gap:10px;margin-top:8px;font-size:13px;color:var(--t2);min-height:44px}
.pvc b{color:var(--ink);font-weight:600}
.pvc .nm{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.shw{position:relative;min-height:40px;padding:0 26px 0 14px;border-radius:999px;border:1px solid var(--rule2);background:none;font-size:13px;font-weight:600;white-space:nowrap;flex:none}
.shw .lamp{top:50%;right:11px;margin-top:-4px}
.shw.sending{border-style:dashed}
.dock{display:none}
/* teams */
.team{display:flex;flex-direction:column;gap:10px;padding:14px 0;border-top:1px solid var(--rule)}
.team:first-child{border-top:0;padding-top:4px}
.th{display:flex;align-items:center;gap:12px}
.crest{position:relative;width:40px;height:40px;border-radius:50%;display:grid;place-items:center;font-weight:800;font-size:13px;color:#fff;background:var(--s3);box-shadow:inset 0 0 0 2px rgba(255,255,255,.85);flex:none}
.crest img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;opacity:0}
.crest.has{background:none;box-shadow:none;color:transparent;border-radius:0}.crest.has img{opacity:1}
.th .nm{flex:1;min-width:0}
.th .nm input{width:100%;font-weight:700;border-color:transparent;background:none;padding-left:0;padding-right:0}
.th .nm input:focus{border-color:var(--rule2);background:var(--s1);padding-left:12px}
.trole{padding-left:52px}
.trole select{min-width:170px}
.th .x{width:44px;height:44px;min-height:44px;padding:0;border:0;background:none;color:var(--t3);font-size:22px;font-weight:400;flex:none}
.feats{display:flex;gap:6px;flex-wrap:wrap;padding-left:52px}
.team>.note{padding-left:52px}
@media (max-width:420px){.trole,.feats,.team>.note{padding-left:0}}
.ft{min-height:44px;padding:0 12px;border-radius:999px;border:1px solid var(--rule2);background:none;font-size:13px;font-weight:600;color:var(--t3);display:flex;align-items:center;gap:6px}
.ft{position:relative}
.ft i{width:7px;height:7px;border-radius:50%;box-shadow:inset 0 0 0 1.5px var(--edge)}
.ft.on{color:var(--ink);border-color:#55555C}.ft.on i{background:var(--live);box-shadow:none}
.ft.sending i{background:transparent;box-shadow:inset 0 0 0 1.5px var(--warn)}
.addr{display:flex;gap:8px;margin-top:12px}
.addr input{flex:1;min-width:0}
/* boards */
.bl{display:flex;flex-direction:column}
.bc{border-top:1px solid var(--rule)}
.bc:first-child{border-top:0}
.bh{display:flex;align-items:center;gap:6px;min-height:56px}
.bh .cr{width:32px;height:32px;flex:none;object-fit:contain}
.bh .cr.none{visibility:hidden}
.bh .t{flex:1;min-width:0;display:flex;flex-direction:column;justify-content:center;border:0;background:none;text-align:left;padding:6px 0;min-height:44px;font-weight:400;border-radius:0}
.bh .t:active{transform:none}
.bh .t b{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bh .t small{font-size:12px;color:var(--t3)}
.bc.off .t b{color:var(--t3)}
.mv{width:40px;height:44px;min-height:44px;padding:0;border:0;background:none;color:var(--t2);font-size:13px;flex:none}
.mv:disabled{opacity:.25}
.bb{padding:0 0 12px 0}
.bc.moved,.bc.added{background:var(--s2)}
.bf{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding-top:10px}
.bf .sure{flex-basis:100%;font-size:14px;color:var(--against)}
.bf .sure small{display:block;color:var(--t3)}
.addbar{display:flex;gap:8px;align-items:center;margin:8px 0}
.addbar input{flex:1;min-width:0}
#add{padding:12px 0 4px}
#add h3{font-size:15px;margin:0 0 8px}
.tygrp{font-size:13px;font-weight:700;color:var(--t2);margin:14px 0 6px}
.types{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:6px}
.ty{text-align:left;background:var(--s1);border:1px solid var(--rule2);border-radius:10px;padding:10px 12px;font-size:14px;font-weight:600}
.ty small{display:block;color:var(--t3);font-size:12px;margin-top:2px;font-weight:400}
.ty.on{border-color:var(--ink)}
.ask{margin-top:12px;display:grid;gap:8px}
.ask label{font-size:13px;color:var(--t2)}
.ask input,.ask select{width:100%}
.places button{display:block;width:100%;text-align:left;margin-top:4px}
#undo{position:sticky;bottom:calc(84px + env(safe-area-inset-bottom));display:none;align-items:center;gap:10px;background:var(--s2);border:1px solid var(--rule2);
 border-radius:12px;padding:8px 8px 8px 14px;font-size:14px;margin-top:10px;z-index:5}
#undo.show{display:flex}#undo span{flex:1}
/* modes */
.md{padding:12px 0;border-top:1px solid var(--rule)}
.md:first-child{border-top:0}
.md .ph{display:flex;align-items:center;gap:8px}
.md .ph input{flex:1;min-width:0;font-weight:700}
.md .tag{font-size:12px;color:var(--t3);border:1px solid var(--rule2);border-radius:10px;padding:1px 8px;white-space:nowrap}
.mg{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 12px;align-items:center;margin-top:8px}
.mg label{font-size:14px;color:var(--t2)}
.mg select,.mg input{width:150px}
.bsum{display:flex;align-items:center;gap:10px;margin-top:8px;font-size:14px;color:var(--t2)}
.bsum span{flex:1;min-width:0}
.sched{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:12px 0;border-top:1px solid var(--rule)}
.sched:first-child{border-top:0}
.sched input[type=time]{width:120px}
.days{display:flex;gap:4px;flex-wrap:wrap}
.days button{min-width:44px;padding:0 8px;min-height:40px;border-radius:8px;font-size:13px;color:var(--t3)}
.days button.on{color:var(--ink);border-color:var(--ink)}
/* PIN */
.pin{display:grid;gap:8px;margin-top:8px}
.pin label{font-size:13px;color:var(--t2)}
.pin input{width:100%}
/* help sheet */
.scrim{position:fixed;inset:0;z-index:80;background:rgba(0,0,0,.6)}
.sheet{position:fixed;z-index:81;left:0;right:0;bottom:0;max-height:80vh;overflow:auto;background:var(--s1);border-top:1px solid var(--rule2);
 border-radius:18px 18px 0 0;padding:10px 20px calc(28px + env(safe-area-inset-bottom));animation:up .32s var(--out)}
.sheet .grab{width:36px;height:4px;border-radius:2px;background:var(--rule2);margin:0 auto 12px}
.sheet .kick{font-size:12px;font-weight:700;color:var(--t2);margin:0}
.sheet h3{margin:2px 0 0;font-size:20px;font-weight:700;letter-spacing:-.02em}
.sheet p{margin:10px 0 0;color:#D4D4D0;font-size:15px;line-height:1.55}
.sheet .acts{display:flex;gap:8px;margin-top:18px}
.sheet .acts>*{flex:1}
@keyframes up{from{transform:translateY(100%)}}
@media (min-width:700px){.sheet{left:50%;right:auto;bottom:auto;top:50%;transform:translate(-50%,-50%);width:min(520px,calc(100% - 48px));
 border:1px solid var(--rule2);border-radius:16px;animation:none}.sheet .grab{display:none}}
/* toast */
#toast{position:fixed;z-index:70;left:16px;right:16px;bottom:calc(84px + env(safe-area-inset-bottom));display:none;align-items:center;gap:12px;min-height:48px;
 padding:8px 16px;border-radius:12px;background:var(--s2);border:1px solid var(--rule2);font-weight:600;font-size:14px;box-shadow:0 12px 32px rgba(0,0,0,.6)}
#toast.show{display:flex}#toast.bad{border-color:var(--against)}
@media (min-width:600px){#toast{left:auto;right:32px;bottom:28px;max-width:440px}#undo{bottom:16px}}
/* phone and tablet: the index, or one group */
@media (max-width:1023px){
 body.ingroup .suL{display:none}
 body:not(.ingroup) .suC{display:none}}
/* laptop: groups | the group | the docked preview */
@media (min-width:1024px){
 main.su{display:grid;grid-template-columns:300px minmax(0,1fr) 340px;gap:40px;align-items:start}
 .suL{position:sticky;top:16px}
 .grp .gbtn{min-height:60px;padding:8px 10px;margin:0 -10px;border-radius:10px}
 .grp.on .gbtn{background:var(--s2)}
 .grp .gt small{display:none}
 .grp.on .gt small{display:block}
 .back{display:none}body.insub .back{display:flex}
 .gbar{min-height:8px}
 .dock{display:block;position:sticky;top:16px}
 .dock .kick{margin:8px 0 10px;font-size:12px;font-weight:700;color:var(--t2)}
 .lookpv{display:none}}
@media (min-width:1440px){main.su{grid-template-columns:320px minmax(0,1fr) 420px}}
@media (hover:hover) and (pointer:fine){.grp .gbtn:hover{background:var(--s1)}.grp.on .gbtn:hover{background:var(--s2)}.lk:hover b{text-decoration:underline}}
@media (prefers-reduced-motion:reduce){.sheet{animation:none}.sr.flash{animation:none}}
"""

ICON = {
    "teams": "M12 3 5 6v5c0 4.4 3 8.2 7 10 4-1.8 7-5.6 7-10V6z",
    "boards": "M4 5h16v4H4zM4 11h16v4H4zM4 17h10v2H4z",
    "modes": "M4 7h10M18 7h2M4 17h4M12 17h8M14 4v6M8 14v6",
    "tv": "M3 6h18v12H3zM8 21h8M12 18v3",
    "look": "M5 5h2v2H5zM11 5h2v2h-2zM17 5h2v2h-2zM5 11h2v2H5zM11 11h2v2h-2zM17 11h2v2h-2zM5 17h2v2H5zM11 17h2v2h-2zM17 17h2v2h-2z",
    "match": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7l3.5 2.5-1.3 4h-4.4l-1.3-4z",
    "night": "M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z",
    "phones": "M8 2h8a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zM11 18h2",
    "adv": "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19 12h2M3 12h2M12 3v2M12 19v2M17 7l1.4-1.4M5.6 18.4 7 17M17 17l1.4 1.4M5.6 5.6 7 7",
}

SETTINGS_PAGE = r"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Setup</title>""" + APP_HEAD + r"""
<style>""" + _BASE_CSS + SETUP_CSS + r"""</style></head><body>
""" + nav("/settings") + r"""
<main class="su">
<div class="suL">
<h1>Setup</h1>
<p class="lede">Rules the board keeps. Each change saves as you make it and reaches the panel after the board that's showing.</p>
<div class="groups" id="groups"></div>
<div class="again"><a class="ghost" href="/setup">Run setup again</a><a class="ghost" href="/welcome">Replay the title page</a></div>
</div>
<div class="suC" id="gp">
<div class="gbar"><button class="back" id="back" type="button"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="m15 6-6 6 6 6"></path></svg><span id="backt">Setup</span></button></div>
<div class="gh"><div class="tt"><h1 id="gname" tabindex="-1">Setup</h1><p class="saved idle" id="saved" role="status"><i></i><span>Everything here is saved</span></p></div>
<button class="qb" id="gq" type="button"><span aria-hidden="true">?</span></button></div>
<div id="gbody"></div>
</div>
<aside class="dock" id="dock" aria-label="The panel">
<p class="kick" id="dkick">The panel</p>
<canvas class="led" id="ledD" role="img" aria-label="Preview of the panel"></canvas>
<div class="pvc"><span class="nm"><b id="dname">…</b> <span id="dsub">· on the panel now</span></span></div>
<p class="note" id="dnote">The preview stays beside every group, so a change and its effect are on screen together.</p>
</aside>
</main>
<div id="help" hidden><div class="scrim" id="hscrim"></div><div class="sheet" role="dialog" aria-modal="true" aria-labelledby="htitle">
<div class="grab"></div><p class="kick" id="hkick"></p><h3 id="htitle"></h3><div id="hbody"></div>
<div class="acts"><a class="ghost" id="hguide" href="/guide">Open in the Guide</a><button class="go" id="hdone" type="button">Done</button></div></div></div>
<div id="toast" role="status" aria-live="polite"></div>
""" + CODE_SHEET + r"""<script>
const $=id=>document.getElementById(id);
const FAIL="The Pi didn't answer. Nothing changed.";
const ICON=__ICON_JSON__;
const REDUCE=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
const DESK=window.matchMedia('(min-width:1024px)');
let D=null,ST=null,GID=null,PEND={},SAVED={},FROM_INDEX=false;
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function el(tag,attrs,...kids){const e=document.createElement(tag);for(const k in attrs||{}){const v=attrs[k];if(v==null||v===false)continue;
 if(k==='class')e.className=v;else if(k.startsWith('on'))e[k]=v;else e.setAttribute(k,v===true?'':v)}
 for(const c of kids)if(c!=null&&c!==false)e.append(c);return e}
function svg(d,s){const n='http://www.w3.org/2000/svg',e=document.createElementNS(n,'svg');e.setAttribute('width',s||20);e.setAttribute('height',s||20);
 e.setAttribute('viewBox','0 0 24 24');e.setAttribute('fill','none');e.setAttribute('stroke','currentColor');e.setAttribute('stroke-width','2');
 e.setAttribute('stroke-linecap','round');e.setAttribute('stroke-linejoin','round');e.setAttribute('aria-hidden','true');const p=document.createElementNS(n,'path');p.setAttribute('d',d);e.append(p);return e}
const CHEV='m9 6 6 6-6 6';
let TT=0;
function toast(t,bad,btns){const e=$('toast');e.innerHTML='';e.append(el('span',{style:'flex:1'},t));
 for(const [l,f] of btns||[])e.append(el('button',{onclick:()=>{e.className='';f()}},l));
 e.className='show'+(bad?' bad':'');clearTimeout(TT);TT=setTimeout(()=>e.className='',btns&&btns.length?6000:2800)}
/* ---------------- the saved line (one per group) ---------------- */
function mark(gid,state,extra){SAVED[gid]=Object.assign({state:state,at:Date.now()},extra||{});paintSaved()}
function paintSaved(){if(!GID)return;const s=SAVED[GID],e=$('saved');let t,c;
 if(!s){t='Everything here is saved';c='idle'}
 else if(s.state==='sending'){t='Saving…';c='sending'}
 else if(s.state==='failed'){t=s.msg===FAIL?'Not saved: the Pi didn’t answer':'Not saved: '+s.msg;c='failed'}
 else{const a=Math.max(1,Math.round((Date.now()-s.at)/1000));t='Saved '+(a<60?a+' s':Math.round(a/60)+' min')+' ago · '+(s.restart?'the board restarts to apply it':'on the panel after this board');c=''}
 e.className='saved '+c;e.lastChild.textContent=t}
setInterval(paintSaved,5000);
/* a request the Pi answers when it's done: 4 s or it didn't happen */
async function post(url,body,ms,again){const c=new AbortController(),t=setTimeout(()=>c.abort(),ms||4000);let r;
 try{r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{}),signal:c.signal})}
 catch(e){throw new Error(FAIL)}finally{clearTimeout(t)}
 let j={};try{j=await r.json()}catch(e){}
 if(j.code&&!again&&await atBoard())return post(url,body,ms,true);        /* a private setting, and a phone the board doesn't know */
 if(!r.ok||j.ok===false)throw new Error(j.error||'not saved');return j}
/* the request model for things the board shows: poll /api/status until it does */
async function getStatus(){const r=await fetch('/api/status',{cache:'no-store'});ST=await r.json();return ST}
async function act(key,url,check,ok){if(PEND[key]==='sending')return;PEND[key]='sending';repaint();let r=null,txt='';
 try{r=await fetch(url,{method:'POST'});txt=await r.text()}catch(e){r=null}
 if(r&&!r.ok){PEND[key]='failed';repaint();toast(txt&&txt.length<120?txt:FAIL,true);setTimeout(()=>{delete PEND[key];repaint()},3000);return}
 const t0=Date.now();
 while(r&&Date.now()-t0<4000){await new Promise(z=>setTimeout(z,500));try{const s=await getStatus();if(check(s,txt)){delete PEND[key];repaint();if(ok)ok(s,txt);return}}catch(e){}}
 PEND[key]='failed';repaint();toast(FAIL,true);setTimeout(()=>{delete PEND[key];repaint()},3000)}
function lamp(k,on){return 'lamp'+(PEND[k]==='sending'?' sending':PEND[k]==='failed'?' failed':on?' on':'')}
let RP=null;function repaint(){if(RP)RP()}
/* ---------------- settings ---------------- */
const DUR=/^\s*\d+(\.\d+)?\s*(ms|s|m|h|d)?\s*$/;
async function saveField(gid,f,value){mark(gid,'sending');
 try{const j=await post('/api/settings',{path:f.path,value:value});f.value=value;mark(gid,'ok',{restart:!!j.restart});if(saidFor(f.path))heardSaid();
  if(j.restart)toast('Saved. The board restarts to apply it (about 15 seconds)');sumsSoon();return true}
 catch(e){mark(gid,'failed',{msg:e.message});toast(e.message===FAIL?FAIL:'Not saved: '+e.message,true);return false}}
function noPack(k){return !!k&&!(D&&D.premium&&D.premium.installed)}
function ptag(){return el('span',{class:'ptag'},'Premium')}
/* how a setting that can be right or wrong is getting on: read again for a while after it's changed */
let SAID=[];const saidFor=p=>SAID.some(x=>x.path.split(',')[0]===p[0]);
function heardSaid(){for(const s of [2,5,12,30])setTimeout(async()=>{try{const d=await(await fetch('/api/settings')).json();
 for(const g of d.sections)for(const f of g.fields)if(f.said!==undefined)for(const x of SAID)if(x.path===String(f.path))x.n.textContent=f.said}catch(e){}},s*1000)}
function field(gid,f){
 const err=el('span',{class:'err'});const lab=el('div',{class:'l'},el('b',{},f.label,noPack(f.premium)?ptag():null),f.help?el('small',{},f.help):null,
  f.link?el('a',{class:'more',href:f.link[1],target:'_blank',rel:'noopener noreferrer'},f.link[0]):null,err);
 if(f.said!==undefined){const n=el('small',{class:'said',role:'status'},f.said);SAID=SAID.filter(x=>x.path!==String(f.path));SAID.push({path:String(f.path),n});lab.append(n)}
 const row=el('div',{class:'sr',id:f.path[0]==='boards'?null:(f.guide||null)});let ctl;
 if(f.kind==='bool'){ctl=el('button',{class:'sw'+(f.value?' on':''),role:'switch','aria-checked':String(!!f.value),'aria-label':f.label,type:'button'});
  ctl.onclick=async()=>{if(ctl.classList.contains('sending'))return;ctl.classList.add('sending');const v=!f.value;const ok=await saveField(gid,f,v);ctl.classList.remove('sending');
   if(ok){ctl.classList.toggle('on',v);ctl.setAttribute('aria-checked',String(v));if(f.onSaved)f.onSaved(v)}
   else{ctl.classList.add('failed');setTimeout(()=>ctl.classList.remove('failed'),3000)}}}
 else if(f.kind==='select'&&f.seg){ctl=el('div',{class:'seg2',role:'group','aria-label':f.label});row.classList.add('stack');
  for(const [v,t] of f.options){const b=el('button',{type:'button',class:v===f.value?'on':'','aria-pressed':String(v===f.value)},t);b.disabled=noPack(f.premium);
   b.onclick=async()=>{if(f.value===v||ctl.dataset.busy)return;ctl.dataset.busy=1;b.classList.add('sending');const ok=await saveField(gid,f,v);b.classList.remove('sending');delete ctl.dataset.busy;
    if(ok)for(const x of ctl.children){const on=x===b;x.className=on?'on':'';x.setAttribute('aria-pressed',String(on))}};ctl.append(b)}}
 else if(f.kind==='select'){ctl=el('select',{'aria-label':f.label});for(const [v,t] of f.options){const o=el('option',{value:v},t);if(v===f.value)o.selected=true;ctl.append(o)}
  if(f.options.some(o=>o[1].length>22))row.classList.add('stack');
  ctl.onchange=async()=>{const was=f.value;ctl.classList.add('sending');const ok=await saveField(gid,f,ctl.value);ctl.classList.remove('sending');if(!ok)ctl.value=was;else if(f.onSaved)f.onSaved(ctl.value)}}
 else if(f.hidden){ctl=el('button',{type:'button','aria-label':'Show '+f.label},f.kind==='list'?'Show them':'Show it');row.classList.add('stack');lab.append(el('small',{},(f.kind==='list'?'Hidden, because the links are private.':'Hidden, because it\'s private.')+' This asks for the code on the board, once.'));
  ctl.onclick=async()=>{if(await atBoard())location.reload()}}
 else{const num=f.kind==='int'||f.kind==='float';ctl=el('input',{type:num?'number':'text','aria-label':f.label,inputmode:num?'decimal':null,
   step:f.kind==='float'?'0.1':null,min:f.min,max:f.max,placeholder:f.kind==='duration'?'e.g. 50ms, 10s, 2m':(f.kind==='list'?'Separate with commas':null)});
  ctl.classList.add('k-'+f.kind);ctl.value=f.value==null?'':f.value;let last=ctl.value;
  const go=async()=>{if(ctl.value===last)return;err.textContent='';ctl.classList.remove('bad');
   if(f.kind==='duration'&&!DUR.test(ctl.value)){err.textContent='Use a number with ms, s, m, h or d, e.g. 50ms';ctl.classList.add('bad');return}
   ctl.classList.add('sending');const ok=await saveField(gid,f,num?Number(ctl.value):ctl.value);ctl.classList.remove('sending');
   if(ok)last=ctl.value;else{ctl.classList.add('bad');err.textContent=SAVED[gid]&&SAVED[gid].msg!==FAIL?SAVED[gid].msg:'Not saved. Try again.'}};
  ctl.onchange=go;ctl.onkeydown=e=>{if(e.key==='Enter')ctl.blur()};
  if(f.kind==='list'||(f.kind==='text'&&!/time|starts|ends|from/i.test(f.label)))row.classList.add('stack')}
 const wrap=el('div',{class:'ctl'},ctl);if(!row.classList.contains('stack'))wrap.style.display='contents';
 const key=f.path.join('.'),can=!noPack(f.premium)&&D.show&&D.show.samples.includes(key);
 if(noPack(f.premium)){row.classList.add('prem');ctl.disabled=true;ctl.setAttribute('aria-disabled','true')}
 row.append(lab,can?showBtn(key,f.label):'',wrap);
 return can?el('div',{class:'srw','data-show':key},row):row}
/* ---------------- Show me: on the panel now, with made-up teams (showme.py) ---------------- */
let SHOWING='',ASKED=0;
function showBtn(key,label){const b=el('button',{class:'showme',type:'button','aria-label':'Show me: '+label},'Show me');b.onclick=()=>showMe(key);return b}
async function showMe(key){const stop=SHOWING===key,was=SHOWING;SHOWING=stop?'':key;ASKED=Date.now();paintShow();
 try{await post(key==='tour'?'/api/tour':'/api/showme',stop?{stop:true}:{key:key})}
 catch(e){SHOWING=was;ASKED=0;paintShow();toast(e.message,true)}}
function paintShow(){for(const w of document.querySelectorAll('.srw')){const on=w.dataset.show===SHOWING,b=w.querySelector('.showme');let p=w.querySelector('.nowp');
  b.textContent=on?'Stop':'Show me';
  if(on&&!p){w.append(el('div',{class:'nowp'},el('canvas',{class:'led',role:'img','aria-label':'The panel now'}),el('p',{role:'status'},el('i',{'aria-hidden':'true'}),'On your panel now, with made-up teams')));drawLed(true)}
  else if(!on&&p)p.remove()}
 const t=$('tourb');if(t)t.textContent=SHOWING==='tour'?'Stop the tour':'Play the 60-second tour'}
function heardShow(){if(!ST||ST.showing_me===undefined)return;if(Date.now()-ASKED<4000&&ST.showing_me!==SHOWING)return;      /* (it's on its way) */
 if(ST.showing_me!==SHOWING){SHOWING=ST.showing_me;paintShow()}}
setInterval(()=>{if(SHOWING&&!document.hidden)getStatus().then(heardShow).catch(()=>{})},1000);
/* sections fold away (17 Dec 2026): tap a heading; the board remembers which are open in this browser */
function folds(){try{return JSON.parse(localStorage.getItem('setupFolds')||'{}')}catch(e){return {}}}
function foldable(box,title,first){const k=title,st=folds();const open=k in st?st[k]:!!first;
 const h=box.querySelector('h2');const b=el('button',{class:'fold',type:'button','aria-expanded':String(open)},title);
 h.textContent='';h.append(b);box.classList.toggle('shut',!open);
 b.onclick=()=>{const o=box.classList.toggle('shut');b.setAttribute('aria-expanded',String(!o));
  const s2=folds();s2[k]=!o;try{localStorage.setItem('setupFolds',JSON.stringify(s2))}catch(e){}};return box}
function section(gid,s,skip,first){const box=el('div',{class:'gsec'},el('h2',{},s.title),s.note?el('p',{class:'note'},s.note):null);
 const rows=el('div',{class:'rows'});for(const f of s.fields){if(skip&&skip(f))continue;rows.append(field(gid,f))}box.append(rows);
 return foldable(box,s.title,first)}
function secs(gid){const g=D.groups.find(x=>x.id===gid);return g.sections.map(t=>D.sections.find(s=>s.title===t)).filter(Boolean)}
/* ---------------- the index ---------------- */
function drawIndex(){const G=$('groups');G.innerHTML='';
 for(const g of D.groups){const go=el('button',{class:'gbtn',type:'button','aria-current':g.id===GID?'page':'false'},
   el('span',{class:'gi'},svg(ICON[g.id])),el('span',{class:'gt'},el('b',{},g.name,noPack(g.premium)?ptag():null),el('small',{},noPack(g.premium)?'Part of the Premium pack':(g.sum||''))),svg(CHEV,18));
  go.lastChild.classList.add('chev');go.onclick=()=>{FROM_INDEX=!DESK.matches;location.hash=g.id};
  const q=el('button',{class:'qb',type:'button','aria-label':'Help with '+g.name},el('span',{'aria-hidden':'true'},'?'));q.onclick=()=>help(g.id);
  G.append(el('div',{class:'grp'+(g.id===GID?' on':''),'data-g':g.id},go,q))}}
let SUMT=0;function sumsSoon(){clearTimeout(SUMT);SUMT=setTimeout(async()=>{try{const d=await (await fetch('/api/settings',{cache:'no-store'})).json();
 for(const g of d.groups){const o=D.groups.find(x=>x.id===g.id);if(o)o.sum=g.sum;const s=document.querySelector('.grp[data-g="'+g.id+'"] .gt small');if(s)s.textContent=g.sum}}catch(e){}},1200)}
/* ---------------- routing: #group or #group/setting ---------------- */
/* a phone that sleeps mid-task comes back to the same group (this browser only, for half an hour) */
const KEEP=30*60*1000;let FIRSTROUTE=true;
function lastGroup(){try{const v=JSON.parse(localStorage.getItem('setupGroup')||'null');return v&&Date.now()-v.t<KEEP?v.g:null}catch(e){return null}}
function keepGroup(g){try{if(g)localStorage.setItem('setupGroup',JSON.stringify({g:g,t:Date.now()}));else localStorage.removeItem('setupGroup')}catch(e){}}
function route(){if(!D)return;
 if(FIRSTROUTE){FIRSTROUTE=false;const lg=!location.hash&&lastGroup();if(lg&&D.groups.some(x=>x.id===lg)){history.replaceState(null,'','#'+lg)}}
 const h=decodeURIComponent(location.hash.slice(1)).split('/');let g=h[0];
 if(!D.groups.some(x=>x.id===g))g=DESK.matches?(GID||D.groups[0].id):null;
 const sub=g==='match'?subFor(h[1]):null;const changed=g!==GID||sub!==SUB;SUB=sub;GID=g;document.body.classList.toggle('insub',!!sub);document.body.classList.toggle('ingroup',!!g);if(location.hash||!DESK.matches)keepGroup(g&&location.hash?g:null);
 for(const e of document.querySelectorAll('.grp'))e.classList.toggle('on',e.dataset.g===g);
 for(const e of document.querySelectorAll('.grp .gbtn'))e.setAttribute('aria-current',e.parentNode.dataset.g===g?'page':'false');
 if(!g){document.title='Setup';return}
 if(changed)drawGroup();
 const t=h[1]&&h[1]!==sub&&document.getElementById(h[1]);
 if(t){const sh=t.closest('.gsec.shut');if(sh){const fb=sh.querySelector('.fold');if(fb)fb.click()}
  t.scrollIntoView({block:'center'});t.classList.remove('flash');void t.offsetWidth;t.classList.add('flash');const c=t.querySelector('button,select,input');if(c)c.focus({preventScroll:true})}
 else if(changed&&!DESK.matches){window.scrollTo(0,0);$('gname').focus({preventScroll:true})}}
window.onSetupHash=route;
window.addEventListener('hashchange',route);
$('back').onclick=()=>{if(SUB){if(FROM_MATCH){FROM_MATCH=false;history.back()}else location.hash='match';return}
 if(FROM_INDEX){FROM_INDEX=false;history.back()}else location.hash=''};
$('gq').onclick=()=>help(GID);
function drawGroup(){const g=D.groups.find(x=>x.id===GID),sb=SUB&&D.show.groups.find(x=>x.id===SUB),nm=sb?sb.name:g.name;
 document.title=nm+' · Setup';$('gname').textContent=nm;$('backt').textContent=sb?g.name:'Setup';
 $('gq').setAttribute('aria-label','Help with '+g.name);paintSaved();RP=null;
 const B=$('gbody');B.innerHTML='';
 if(noPack(g.premium)){B.append(el('div',{class:'gsec'},el('h2',{},g.name,ptag()),...(g.help||[]).map(t=>el('p',{class:'note'},t)),
  el('p',{class:'note'},el('b',{},'Part of the Premium pack.'),' Health › Updates says how to add it.')));dockMode();drawLed(true);return}
 (BUILD[g.id]||generic)(B,g);dockMode();drawLed(true);paintShow()}
function generic(B,g,noneOpen){secs(g.id).forEach((s,i)=>B.append(section(g.id,s,null,!noneOpen&&i===0)))}
/* ---------------- help ---------------- */
function help(gid){const g=D.groups.find(x=>x.id===gid);if(!g)return;$('hkick').textContent='Help · '+g.name;
 $('htitle').textContent={look:'Calibrating the panel',adv:'Control page PIN',modes:'Modes',tv:'TV Sync'}[g.id]||g.name;
 $('hbody').innerHTML=(g.help||[]).map(p=>'<p>'+esc(p)+'</p>').join('');$('hguide').href='/guide#'+g.guide;
 HOP=document.activeElement;$('help').hidden=false;$('hdone').focus()}
let HOP=null;function closeHelp(){$('help').hidden=true;if(HOP&&HOP.focus)HOP.focus()}
$('hdone').onclick=closeHelp;$('hscrim').onclick=closeHelp;
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('help').hidden){e.preventDefault();closeHelp()}});
/* ---------------- the preview: the board's own frames as dots, with the calibration on the sliders ---------------- */
let FR=null,FNO='',FW=128,FH=32,CAL=null,CARD=null;const off=document.createElement('canvas'),src=document.createElement('canvas');
function leds(){return [...document.querySelectorAll('canvas.led')].filter(c=>c.offsetParent)}
async function pull(){if(document.hidden||!leds().length)return;
 try{const r=await fetch('/frame.png?native=1&since='+FNO,{cache:'no-store'});
  if(r.status===200){FNO=r.headers.get('X-Frame')||'';const b=await createImageBitmap(await r.blob());FW=b.width;FH=b.height;src.width=FW;src.height=FH;
   const c=src.getContext('2d');c.drawImage(b,0,0);FR=c.getImageData(0,0,FW,FH).data;drawLed(true)}}catch(e){}}
function calv(){const c=CAL||{gamma:1,red:100,green:100,blue:100};return [c.gamma,c.red/100,c.green/100,c.blue/100]}
function drawLed(force){for(const cv of leds()){const r=cv.getBoundingClientRect();if(!r.width)continue;cv.style.aspectRatio=FW+'/'+FH;
 const dpr=Math.min(window.devicePixelRatio||1,2),W=Math.round(r.width*dpr),H=Math.round(W*FH/FW);
 if(!force&&cv.width===W)continue;if(cv.width!==W||cv.height!==H){cv.width=W;cv.height=H}if(off.width!==W||off.height!==H){off.width=W;off.height=H}
 const x=off.getContext('2d');x.clearRect(0,0,W,H);const p=W/FW,rad=p*.4;
 x.fillStyle='rgba(255,255,255,0.05)';x.beginPath();for(let yy=0;yy<FH;yy++)for(let xx=0;xx<FW;xx++){const cx=(xx+.5)*p,cy=(yy+.5)*p;x.moveTo(cx+rad*.8,cy);x.arc(cx,cy,rad*.8,0,6.2832)}x.fill();
 const [gm,lr,lg,lb]=calv(),f=v=>255*Math.pow(v/255,gm);
 if(FR){for(let yy=0;yy<FH;yy++)for(let xx=0;xx<FW;xx++){const j=(yy*FW+xx)*4,R=FR[j],G=FR[j+1],B=FR[j+2];if(R+G+B<12)continue;
  x.fillStyle='rgb('+(f(R)*lr|0)+','+(f(G)*lg|0)+','+(f(B)*lb|0)+')';x.beginPath();x.arc((xx+.5)*p,(yy+.5)*p,rad,0,6.2832);x.fill()}}
 const g=cv.getContext('2d');g.globalCompositeOperation='source-over';g.globalAlpha=1;g.filter='none';g.fillStyle='#000';g.fillRect(0,0,W,H);g.drawImage(off,0,0);
 if(!REDUCE){g.globalCompositeOperation='lighter';g.globalAlpha=.24;g.filter='blur('+(p*1.1).toFixed(2)+'px)';g.drawImage(off,0,0);g.filter='none';g.globalAlpha=1;g.globalCompositeOperation='source-over'}}}
let FT=0;async function frameLoop(){await pull();FT=setTimeout(frameLoop,document.hidden?1500:SHOWING?100:250)}
window.addEventListener('resize',()=>{drawLed(true);route()});
function dockMode(){const look=GID==='look';$('dkick').textContent=look?'Preview with your calibration':'The panel';
 $('dnote').textContent=look?'Calibration changes the preview as you drag. The panel takes it when you let go.':'The preview stays beside every group, so a change and its effect are on screen together.'}
function nowName(){const n=ST&&(ST.showing_me&&(ST.showing_me==='tour'?'The tour':'Show me')||ST.now_title||(ST.current==='message'?'A message':ST.current))||'…';for(const id of ['dname','lname']){const e=$(id);if(e)e.textContent=n}}
/* ---------------- the groups that aren't just a list of settings ---------------- */
const BUILD={};
/* Teams */
const ROLES=[['club','Club'],['national','National team'],['rival','Rival'],['golfer','Golfer']];
const SPORTS=[['','Any sport'],['soccer','Football'],['rugby','Rugby'],['football','NFL'],['basketball','NBA'],['hockey','NHL'],['baseball','MLB']];
const FEATS=[['live','Live game'],['matchDay','Match day'],['celebrate','Celebrations'],['tvSync','TV Sync'],['spoiler','Spoiler mode']];
BUILD.teams=(B,g)=>{const s=secs('teams')[0];const tf=s&&s.fields.find(f=>f.kind==='teams');if(!tf){generic(B,g);return}
 const cp=e=>({name:e.name,role:e.role,sport:e.sport||'',without:(e.without||[]).slice()});
 let rows=(tf.value||[]).map(cp);
 const box=el('div',{class:'gsec'},el('h2',{},'Your teams'),el('p',{class:'note'},'Each team lists what it switches on. Switch any of them off for that team only.'));
 const list=el('div',{class:'rows'});box.append(list);B.append(box);
 let busy=null;
 async function saveTeams(what){const v=rows.filter(r=>r.name.trim()).map(r=>{const o={name:r.name.trim(),role:r.role,without:r.without};if(r.sport)o.sport=r.sport;return o});
  busy=what;draw();const ok=await saveField('teams',tf,v);busy=null;if(ok){tf.value=v}else rows=(tf.value||[]).map(cp);draw();return ok}
 const sportWord=sp=>(SPORTS.find(x=>x[0]===sp)||['',''])[1];
 function initials(n){const w=n.trim().split(/\s+/);return ((w[0]||'?')[0]+(w[1]?w[1][0]:(w[0]||'')[1]||'')).toUpperCase()}
 function draw(){list.innerHTML='';rows.forEach((r,i)=>{
  const nm=el('input',{type:'text','aria-label':'Team name',value:r.name,autocomplete:'off'});nm.onchange=()=>{r.name=nm.value;saveTeams('n'+i)};
  const rl=el('select',{'aria-label':'Role for '+r.name});for(const [v,t] of ROLES){const o=el('option',{value:v},t);if(v===r.role)o.selected=true;rl.append(o)}
  rl.onchange=()=>{r.role=rl.value;saveTeams('r'+i)};
  const sp=el('select',{'aria-label':'Sport for '+r.name});for(const [v,t] of SPORTS){const o=el('option',{value:v},t);if(v===(r.sport||''))o.selected=true;sp.append(o)}
  sp.onchange=()=>{r.sport=sp.value;saveTeams('s'+i)};
  const x=el('button',{class:'x',type:'button','aria-label':'Remove '+r.name,title:'Remove'},'×');x.onclick=()=>{const was=r.name;rows.splice(i,1);saveTeams('x').then(ok=>{if(ok)toast('Removed '+was)})};
  const cr=el('span',{class:'crest','aria-hidden':'true'},initials(r.name||'?'));
  if(r.name.trim()&&r.role!=='golfer'){const im=el('img',{alt:'',decoding:'async',src:'/api/teamcrest.png?name='+encodeURIComponent(r.name.trim())+(r.sport?'&sport='+r.sport:'')});im.onload=()=>cr.classList.add('has');im.onerror=()=>im.remove();cr.append(im)}
  const card=el('div',{class:'team'},el('div',{class:'th'},cr,el('div',{class:'nm'},nm),x),el('div',{class:'trole'},rl,r.role==='golfer'?null:sp));
  if(r.role==='club'||r.role==='national'){const fs=el('div',{class:'feats',role:'group','aria-label':'What '+r.name+' switches on'});
   for(const [k,t] of FEATS){const on=!r.without.includes(k),key='f'+i+k;
    const c=el('button',{class:'ft'+(on?' on':'')+(busy===key?' sending':''),type:'button','aria-pressed':String(on)},el('i',{'aria-hidden':'true'}),t);
    c.onclick=()=>{if(busy)return;r.without=on?r.without.concat([k]):r.without.filter(z=>z!==k);saveTeams(key)};fs.append(c)}
   card.append(fs)}
  else card.append(el('p',{class:'note'},r.role==='rival'?'Rival watch, derby days and the Director':'Picked out on the golf boards'));
  list.append(card)});
  if(!rows.length)list.append(el('p',{class:'note'},'No teams yet. Add one below, or Run setup again to pick them from a list.'))}
 draw();
 const ai=el('input',{type:'text',placeholder:'Add a team, e.g. Northampton Saints','aria-label':'Add a team',autocomplete:'off'});
 const pick=el('div',{class:'addr',hidden:true,role:'group','aria-label':'Which team?'});
 function addOne(...hs){const add=hs.filter(h=>!rows.some(r=>r.name.toLowerCase()===h.name.toLowerCase()&&(r.sport||'')===(h.sport||'')));
  if(!add.length)return toast((hs[0].label||hs[0].name)+' is already one of your teams');
  for(const h of add)rows.push({name:h.name,role:h.role||'club',sport:h.sport||'',without:[]});
  saveTeams('add').then(ok=>{if(ok)toast('Added '+add.map(h=>h.label||h.name).join(' and '))})}
 const ab=el('button',{type:'button'},'Add');ab.onclick=async()=>{const n=ai.value.trim();if(!n)return;pick.hidden=true;pick.innerHTML='';
  let hits=[];try{hits=(await (await fetch('/api/teams/find?q='+encodeURIComponent(n))).json()).teams||[]}catch(e){}
  ai.value='';
  if(hits.length<2){addOne(hits[0]||{name:n,role:'club',sport:''});return}
  // the same name in two sports (England): which one - or both
  pick.append(el('span',{class:'note'},'Which '+hits[0].name+'?'));
  for(const h of hits)pick.append(el('button',{type:'button',onclick:()=>{pick.hidden=true;addOne(h)}},h.label));
  pick.append(el('button',{type:'button',onclick:()=>{pick.hidden=true;addOne(...hits)}},hits.length>2?'All':'Both'));
  pick.hidden=false;pick.querySelector('button').focus()};
 ai.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();ab.onclick()}};
 box.append(el('div',{class:'addr'},ai,ab),pick);
 for(const o of secs('teams').slice(1))B.append(section('teams',o))};
/* Boards and rotation */
let OPENB=new Set(),CAT=null,PICK=null;
BUILD.boards=(B,g)=>{
 const box=el('div',{class:'gsec',id:'boards-h'},el('h2',{},'Your boards'),el('p',{class:'note'},'Shown in this order, top to bottom. Open one for its own options.'));
 const ab=el('button',{class:'go',type:'button','aria-expanded':'false'},'+ Add a board');const q=el('input',{type:'search',placeholder:'Find a board','aria-label':'Find a board'});
 const add=el('div',{id:'add',hidden:true});const list=el('div',{class:'bl',id:'blist'});const undo=el('div',{id:'undo',role:'status'},el('span',{id:'undot'}),el('button',{type:'button',onclick:()=>boards('undo',{},'Put back')},'Undo'));
 box.append(el('div',{class:'addbar'},ab,q),add,list,undo);B.append(box);
 q.oninput=()=>{const v=q.value.toLowerCase();for(const c of list.children)c.hidden=!(c.dataset.q||'').includes(v)};
 ab.onclick=async()=>{if(!add.hidden){add.hidden=true;ab.setAttribute('aria-expanded','false');return}
  try{if(!CAT)CAT=await (await fetch('/api/boards/catalogue')).json()}catch(e){toast(FAIL,true);return}
  PICK=null;drawAdd();add.hidden=false;ab.setAttribute('aria-expanded','true');add.scrollIntoView({block:'nearest'})};
 foldable(box,'Your boards',true);generic(B,g,true);
 drawBoards()};
function drawBoards(){const list=$('blist');if(!list)return;list.innerHTML='';const n=D.boards.length;
 for(const b of D.boards){const on=b.fields[0],rest=b.fields.slice(1);
  const card=el('div',{class:'bc'+(on.value?'':' off'),'data-i':b.index,'data-q':(b.title+' '+b.kind).toLowerCase()});
  on.onSaved=v=>card.classList.toggle('off',!v);
  const sw=field('boards',on).querySelector('.sw');sw.setAttribute('aria-label',b.title+' on the board');
  const open=OPENB.has(b.index);
  const t=el('button',{class:'t',type:'button','aria-expanded':String(open)},el('b',{},b.title),el('small',{},b.kind+(rest.length?' · '+rest.length+' options':'')));
  const src=b.league?'/api/teamcrest.png?league='+encodeURIComponent(b.league):(b.team?'/api/teamcrest.png?name='+encodeURIComponent(b.team):'');
  const cr=el('img',{class:'cr'+(src?'':' none'),alt:'',loading:'lazy',width:32,height:32});
  if(src){cr.src=src;cr.onerror=()=>cr.classList.add('none')}
  const up=el('button',{class:'mv',type:'button','aria-label':'Move '+b.title+' up',disabled:b.index===0},'▲');
  const dn=el('button',{class:'mv',type:'button','aria-label':'Move '+b.title+' down',disabled:b.index===n-1},'▼');
  up.onclick=()=>move(b.index,-1);dn.onclick=()=>move(b.index,1);
  const body=el('div',{class:'bb',hidden:!open});const rows=el('div',{class:'rows'});for(const f of rest)rows.append(field('boards',f));body.append(rows,footer(b));
  t.onclick=()=>{const o=body.hidden;body.hidden=!o;t.setAttribute('aria-expanded',String(o));o?OPENB.add(b.index):OPENB.delete(b.index)};
  card.append(el('div',{class:'bh'},cr,t,up,dn,sw),body);list.append(card)}
 const u=$('undo');if(u){if(D.undo){$('undot').textContent='Removed '+D.undo+'.';u.classList.add('show')}else u.classList.remove('show')}}
function footer(b){const f=el('div',{class:'bf'});
 const dup=el('button',{type:'button',onclick:()=>boards('duplicate',{index:b.index},'Copied, just below')},'Duplicate');
 const hint=el('small',{class:'note'},'Or switch it off to keep its settings');
 const rm=el('button',{class:'bad',type:'button',onclick:()=>{rm.hidden=dup.hidden=hint.hidden=true;
  const sure=el('div',{class:'sure'},'Remove '+b.title+' from the board?',b.warn?el('small',{},b.warn):null);
  const yes=el('button',{class:'bad',type:'button',onclick:()=>boards('remove',{index:b.index},'Removed')},'Remove');
  const no=el('button',{type:'button',onclick:()=>{sure.remove();yes.remove();no.remove();rm.hidden=dup.hidden=hint.hidden=false;rm.focus()}},'Keep it');
  f.append(sure,yes,no);no.focus()}},'Remove');
 f.append(dup,rm,hint);return f}
async function reloadD(){D=await (await fetch('/api/settings',{cache:'no-store'})).json();drawIndex()}
async function boards(what,body,msg){mark('boards','sending');
 try{const j=await post('/api/boards/'+what,body);mark('boards','ok');const i=j.index;
  if(what==='remove')OPENB=new Set([...OPENB].filter(k=>k!==body.index).map(k=>k>body.index?k-1:k));
  else if(i!=null)OPENB=new Set([...OPENB].map(k=>k>=i?k+1:k).concat([i]));
  await reloadD();drawBoards();
  if(i!=null){const c=document.querySelector('.bc[data-i="'+i+'"]');if(c){c.classList.add('added');c.scrollIntoView({block:'center'});setTimeout(()=>c.classList.remove('added'),1600)}}
  toast(msg+(what==='remove'?'':' · on the panel after this board'));return j}
 catch(e){mark('boards','failed',{msg:e.message});toast(e.message,true);return null}}
async function move(i,dir){mark('boards','sending');
 try{await post('/api/settings/move',{index:i,dir:dir});mark('boards','ok');
  OPENB=new Set([...OPENB].map(k=>k===i?i+dir:(k===i+dir?i:k)));await reloadD();drawBoards();
  const c=document.querySelector('.bc[data-i="'+(i+dir)+'"]');if(c){c.classList.add('moved');c.scrollIntoView({block:'nearest'});
   const b=c.querySelectorAll('.mv')[dir<0?0:1];if(b&&!b.disabled)b.focus();setTimeout(()=>c.classList.remove('moved'),1200)}}
 catch(e){mark('boards','failed',{msg:e.message});toast(e.message,true)}}
function drawAdd(){const A=$('add');A.innerHTML='';A.append(el('h3',{},'What would you like to add?'));let gr='',grid=null;
 for(const t of CAT.types){if(t.group!==gr){gr=t.group;A.append(el('div',{class:'tygrp'},gr));grid=el('div',{class:'types'});A.append(grid)}
  grid.append(el('button',{class:'ty'+(PICK&&PICK.kind===t.kind?' on':''),type:'button','aria-pressed':String(!!(PICK&&PICK.kind===t.kind)),onclick:()=>{PICK={kind:t.kind};drawAdd()}},t.label,el('small',{},t.note)))}
 if(!PICK)return;const t=CAT.types.find(x=>x.kind===PICK.kind);const K=el('div',{class:'ask'});A.append(K);
 const go=el('button',{class:'go',type:'button',onclick:submit},'Add '+t.label.replace(/^an? /i,'').toLowerCase());
 const leagueSel=(id,label,withHave)=>{const sel=el('select',{id:id});sel.append(el('option',{value:''},'Choose…'));
  for(const g of CAT.leagues){const og=el('optgroup',{label:g.group});for(const l of g.leagues)og.append(el('option',{value:l.key},l.name+(withHave&&CAT.have.includes(l.key)?' (already on the board)':'')));sel.append(og)}
  K.append(el('label',{for:id},label),sel);return sel};
 if(t.ask.includes('league')){const s=leagueSel('a_lg','Competition',true);s.onchange=()=>PICK.league=s.value}
 if(t.ask.includes('leaderboard')){const s=el('select',{id:'a_lb'});s.append(el('option',{value:''},'Choose…'));for(const l of CAT.leaderboards)s.append(el('option',{value:l.key},l.name));
  s.onchange=()=>PICK.league=s.value;K.append(el('label',{for:'a_lb'},'Which one'),s)}
 if(t.ask.includes('team')){const s=leagueSel('a_tl',"The team's league",false);const dl=el('datalist',{id:'a_tdl'});for(const f of CAT.favourites)dl.append(el('option',{value:f}));
  const ti=el('input',{type:'text',id:'a_tm',list:'a_tdl',placeholder:'e.g. Northampton Saints',autocomplete:'off'});ti.oninput=()=>PICK.team=ti.value;
  s.onchange=async()=>{PICK.league=s.value;try{const L=await (await fetch('/api/setup/teams?league='+encodeURIComponent(s.value))).json();dl.innerHTML='';
   for(const f of CAT.favourites)dl.append(el('option',{value:f}));for(const x of L)dl.append(el('option',{value:x.name}))}catch(e){}};
  K.append(el('label',{for:'a_tm'},'Team'),ti,dl)}
 if(t.ask.includes('place')){const pi=el('input',{type:'search',id:'a_pl',placeholder:'Town or city'});const R=el('div',{class:'places'});const ch=el('p',{class:'note'});
  const find=async()=>{R.textContent='Looking…';try{const L=await (await fetch('/api/setup/places?q='+encodeURIComponent(pi.value))).json();R.innerHTML='';
   if(!L.length){R.textContent='Nothing found: check the spelling, or add it anyway and the board looks it up.';PICK.place={label:pi.value}}
   for(const x of L)R.append(el('button',{type:'button',onclick:()=>{PICK.place={label:x.name,lat:x.lat,lon:x.lon};R.innerHTML='';ch.textContent='Chosen: '+x.name+(x.area?', '+x.area:'')}},x.name+(x.area?', '+x.area:'')))}
   catch(e){R.textContent='';PICK.place={label:pi.value}}};
  pi.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();find()}};pi.oninput=()=>{PICK.place={label:pi.value}};
  K.append(el('label',{for:'a_pl'},'Place'),el('div',{class:'addbar',style:'margin:0'},pi,el('button',{type:'button',onclick:find},'Find')),R,ch)}
 if(t.ask.includes('text')){const i=el('input',{type:'text',id:'a_tx',maxlength:'80',placeholder:'Welcome to|the Clubhouse'});i.oninput=()=>PICK.text=i.value;K.append(el('label',{for:'a_tx'},'Message (| starts the second line)'),i)}
 if(t.ask.includes('symbols')){const i=el('input',{type:'text',id:'a_sy',value:'FTSE, S&P500'});PICK.symbols=i.value;i.oninput=()=>PICK.symbols=i.value;K.append(el('label',{for:'a_sy'},'Symbols, separated by commas'),i)}
 if(t.ask.includes('teamId')){const i=el('input',{type:'text',id:'a_id',inputmode:'numeric',placeholder:'e.g. 1234567'});i.oninput=()=>PICK.teamId=i.value;K.append(el('label',{for:'a_id'},'Your FPL team ID (the number in the address of your Points page)'),i)}
 K.append(el('div',{class:'addbar',style:'margin:4px 0 0'},go,el('button',{type:'button',onclick:()=>{A.hidden=true}},'Cancel')));
 const first=K.querySelector('select,input');if(first)first.focus();else go.focus()}
async function submit(){const t=CAT.types.find(x=>x.kind===PICK.kind);const j=await boards('add',PICK,'Added '+t.label);if(j){$('add').hidden=true;CAT=null}}
/* Modes: what each one does and when it switches on (was the Profiles page) */
const DAYS=['mon','tue','wed','thu','fri','sat','sun'];let MP=null,MS=null,MCH=[],MOPEN={},MT=0;
BUILD.modes=async(B)=>{B.append(el('p',{class:'note',style:'margin-top:8px'},'Switch modes on Home. Here you change what each one does, and when they switch on by themselves. “As usual” means whatever the rest of Setup says.'));
 const list=el('div',{class:'rows',id:'mlist'}),sch=el('div',{class:'rows',id:'msched'});
 const addIn=el('input',{type:'text',placeholder:'A new mode, e.g. Sunday','aria-label':'Name for a new mode',maxlength:'24'});
 const addB=el('button',{type:'button'},'Add');addB.onclick=()=>{const n=addIn.value.trim();if(!n)return;let k=n.toLowerCase().replace(/[^a-z0-9]+/g,'_').replace(/^_+|_+$/g,'').slice(0,20)||'mine';
  if(!/^[a-z]/.test(k))k='p_'+k;while(MP.some(p=>p.key===k))k=k.slice(0,18)+'_2';MP.push({key:k,name:n,builtin:false,boards:['all'],alerts:null,director:null,celebrations:null,brightness:null});addIn.value='';drawModes();saveModes()};
 addIn.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();addB.onclick()}};
 const addT=el('button',{type:'button'},'Add a time');addT.onclick=()=>{if(!MP.length)return;MS.push({profile:MP[0].key,from:'09:00',to:'17:00',days:DAYS.slice(0,5)});drawModes();saveModes()};
 B.append(el('div',{class:'gsec'},el('h2',{},'The modes'),list,el('div',{class:'addr'},addIn,addB)),
  el('div',{class:'gsec'},el('h2',{},'Schedule'),el('p',{class:'note'},'The first matching line wins. Times can run past midnight (23:00 to 07:00). Picking a mode on Home overrides the schedule until it next changes, your next game’s match-day show starts, or you pick Back to the schedule.'),sch,el('div',{class:'addbar'},addT)));
 try{const d=await (await fetch('/api/profiles',{cache:'no-store'})).json();MP=d.profiles;MS=d.schedule;MCH=d.choices}catch(e){list.append(el('p',{class:'note'},FAIL));return}
 drawModes()};
function msum(p){if(p.boards.includes('all'))return 'All boards';return p.boards.map(v=>{const c=MCH.find(x=>x.value===v);return c?c.label:v}).join(', ')}
function tri(v){return v===true?'on':v===false?'off':''}
function untri(v){return v==='on'?true:v==='off'?false:null}
function drawModes(){const L=$('mlist'),S=$('msched');if(!L||!MP)return;L.innerHTML='';S.innerHTML='';
 MP.forEach((p,i)=>{const nm=el('input',{type:'text',maxlength:'24',value:p.name,'aria-label':'Mode name'});nm.onchange=()=>{p.name=nm.value;saveModes()};
  const card=el('div',{class:'md'},el('div',{class:'ph'},nm,p.builtin?el('span',{class:'tag'},'Built in'):el('button',{class:'bad',type:'button',onclick:()=>{const k=p.key;MP.splice(i,1);MS=MS.filter(r=>r.profile!==k);drawModes();saveModes()}},'Remove')));
  const grid=el('div',{class:'mg'});
  for(const [f,t] of [['alerts','Goal and try banners'],['director','The Director'],['celebrations','Celebrations']]){
   const s=el('select',{id:'m'+f+i});for(const [v,l] of [['','As usual'],['on','On'],['off','Off']]){const o=el('option',{value:v},l);if(tri(p[f])===v)o.selected=true;s.append(o)}
   s.onchange=()=>{p[f]=untri(s.value);saveModes()};grid.append(el('label',{for:'m'+f+i},t),s)}
  const br=el('input',{id:'mbr'+i,type:'number',min:'1',max:'100',placeholder:'As usual',value:p.brightness==null?'':p.brightness});br.onchange=()=>{p.brightness=br.value===''?null:+br.value;saveModes()};
  grid.append(el('label',{for:'mbr'+i},'Brightness'),br);card.append(grid);
  const ch=el('button',{type:'button','aria-expanded':String(!!MOPEN[i])},MOPEN[i]?'Done':'Choose');ch.onclick=()=>{MOPEN[i]=!MOPEN[i];drawModes()};
  card.append(el('div',{class:'bsum'},el('span',{},el('b',{},'Boards: '),msum(p)),ch));
  if(MOPEN[i]){const all=p.boards.includes('all');const cs=el('div',{class:'chips',style:'margin-top:8px'});
   const ab=el('button',{class:'chip plain'+(all?' on':''),type:'button','aria-pressed':String(all)},'All boards');ab.onclick=()=>{p.boards=['all'];drawModes();saveModes()};cs.append(ab);
   for(const c of MCH){const on=!all&&p.boards.includes(c.value);const b=el('button',{class:'chip plain'+(on?' on':''),type:'button','aria-pressed':String(on)},c.label);
    b.onclick=()=>{let bs=p.boards.filter(x=>x!=='all');bs=bs.includes(c.value)?bs.filter(x=>x!==c.value):bs.concat([c.value]);p.boards=bs.length?bs:['all'];drawModes();saveModes()};cs.append(b)}
   card.append(cs)}
  L.append(card)});
 MS.forEach((r,i)=>{const s=el('select',{'aria-label':'Mode'});for(const p of MP){const o=el('option',{value:p.key},p.name);if(p.key===r.profile)o.selected=true;s.append(o)}s.onchange=()=>{r.profile=s.value;saveModes()};
  const a=el('input',{type:'time','aria-label':'From',value:r.from});a.onchange=()=>{r.from=a.value;saveModes()};
  const b=el('input',{type:'time','aria-label':'To',value:r.to});b.onchange=()=>{r.to=b.value;saveModes()};
  const ds=el('div',{class:'days',role:'group','aria-label':'Days'});for(const d of DAYS){const on=(r.days||DAYS).includes(d);
   const x=el('button',{type:'button',class:on?'on':'','aria-pressed':String(on)},d[0].toUpperCase()+d.slice(1));x.onclick=()=>{let v=r.days||DAYS.slice();v=v.includes(d)?v.filter(z=>z!==d):v.concat([d]);r.days=DAYS.filter(z=>v.includes(z));drawModes();saveModes()};ds.append(x)}
  S.append(el('div',{class:'sched'},s,a,el('span',{},'to'),b,ds,el('button',{class:'bad',type:'button',onclick:()=>{MS.splice(i,1);drawModes();saveModes()}},'Remove')))});
 if(!MS.length)S.append(el('p',{class:'note'},'No times yet: modes only change when you pick one.'))}
function saveModes(){clearTimeout(MT);mark('modes','sending');MT=setTimeout(async()=>{
 try{await post('/api/profiles',{profiles:MP,schedule:MS});mark('modes','ok');sumsSoon()}
 catch(e){mark('modes','failed',{msg:e.message});toast(e.message===FAIL?FAIL:'Not saved: '+e.message,true)}},500)}
/* TV Sync: what you watch on, the delays it has learned, and which games wait (was on Home) */
let TVG=null;
BUILD.tv=(B)=>{const src=el('select',{id:'tvs','aria-label':'Watching on'}),sec=el('input',{id:'tvsec',type:'number',min:'0',max:'300',step:'1','aria-label':'Delay in seconds'});
 src.onchange=()=>tvset(false);sec.onchange=()=>tvset(true);
 const gs=el('select',{id:'tvg','aria-label':'A game to delay too',style:'flex:1;min-width:0'},el('option',{value:''},'A game on now or soon…'));gs.onfocus=tvGames;
 const add=el('button',{type:'button',id:'ktvmark'},'Add');add.onclick=tvMark;
 B.append(el('div',{class:'gsec'},el('h2',{},'Your TV'),el('div',{class:'rows'},
   el('div',{class:'sr'},el('div',{class:'l'},el('b',{},'Watching on'),el('small',{},'Aerial is live; Sky about 5 s behind; streams 30 s or more')),src),
   el('div',{class:'sr'},el('div',{class:'l'},el('b',{},'Delay'),el('small',{},'Seconds behind ESPN. Tapping Just saw it on Home sets it for you')),sec),
   el('div',{class:'sr',id:'tvlamp'},el('div',{class:'l'},el('b',{},'Never early'),el('small',{},'Scores wait until your TV shows them, plus 3 s')),el('span',{class:'note'},'Always')))),
  el('div',{class:'gsec'},el('h2',{},'Learned delays'),el('div',{class:'rows',id:'tvcomps'})),
  el('div',{class:'gsec'},el('h2',{},'Games that wait for your TV'),el('div',{class:'rows',id:'tvwatch'}),el('div',{class:'addbar'},gs,add),
   el('p',{class:'note'},'Your teams, your Six Nations and World Cup teams and the watch-party game always wait. Add any other game on now or in the next three days; it stays for 12 hours.')),
  el('div',{class:'gsec'},el('h2',{},'Your last taps'),el('p',{class:'note',id:'tvtaps'},'No taps yet. During a game, tap Just saw it on Home the moment a try, penalty or goal appears on TV (not conversions).')));
 RP=drawTv;drawTv()};
function drawTv(){const t=ST&&ST.tvsync;if(!t||GID!=='tv')return;const s=$('tvs'),n=$('tvsec');if(!s)return;
 if(!s.options.length)for(const k in t.sources)s.append(el('option',{value:k},t.sources[k]));
 if(document.activeElement!==s)s.value=t.source;if(document.activeElement!==n)n.value=t.delay;n.disabled=t.source==='off';
 s.className=PEND.tvset==='sending'?'sending':'';n.className=PEND.tvset==='sending'?'sending':'';
 const C=t.comps||[],cc=$('tvcomps');const ck=JSON.stringify(C);if(cc.dataset.k!==ck){cc.dataset.k=ck;cc.innerHTML='';
  if(!C.length)cc.append(el('p',{class:'note'},'Each competition learns its own delay from your taps. None yet.'));
  for(const c of C)cc.append(el('div',{class:'sr'},el('div',{class:'l'},el('b',{},c.name),el('small',{},c.lead!=null&&c.lead<0&&c.delay===0?'ESPN is about '+(-c.lead)+' s behind your TV, so no delay':c.lead!=null?'ESPN about '+c.lead+' s ahead of your TV · '+c.taps+' tap'+(c.taps===1?'':'s'):c.taps+' tap'+(c.taps===1?'':'s'))),el('span',{class:'note'},c.delay+' s')))}
 const W=t.watching||[],M=t.marked||[],w=$('tvwatch');const wk=JSON.stringify([W,M,PEND]);if(w.dataset.k!==wk){w.dataset.k=wk;w.innerHTML='';
  for(const x of W)w.append(el('div',{class:'sr'},el('div',{class:'l'},el('b',{},x.charAt(0).toUpperCase()+x.slice(1))),el('span',{class:'note'},'Always')));
  for(const m of M){const k='un'+m.id;const b=el('button',{class:'chip',type:'button','aria-label':'Stop delaying '+(m.name||m.id)},'Stop',el('span',{class:lamp(k,false),'aria-hidden':'true'}));
   b.onclick=()=>act(k,'/api/tvsync/watch?off=1&game='+encodeURIComponent(m.id),s=>!(s.tvsync.marked||[]).some(x=>x.id===m.id),()=>toast('Not delaying '+(m.name||'it')+' any more'));
   w.append(el('div',{class:'sr'},el('div',{class:'l'},el('b',{},m.name||m.id),el('small',{},'For 12 hours')),b))}}
 const T=t.taps||[];if(T.length)$('tvtaps').textContent='The board against your TV (+ after, − before): '+T.map(x=>(x.offset>0?'+':'')+Math.round(x.offset)+(x.comp?' '+x.comp:'')).join(', ')+' s';
 $('ktvmark').className=PEND.tvmark==='sending'?'sending':''}
function tvset(withSec){const v=$('tvs').value;let u='/api/tvsync?source='+encodeURIComponent(v);if(withSec)u+='&seconds='+encodeURIComponent($('tvsec').value);
 mark('tv','sending');act('tvset',u,s=>s.tvsync&&s.tvsync.source===v&&(!withSec||String(s.tvsync.delay)===String(Math.round(+$('tvsec').value))),(s,t)=>{mark('tv','ok');toast(t||'Saved');sumsSoon()})
 .then(()=>{if(PEND.tvset==='failed')mark('tv','failed',{msg:FAIL})})}
async function tvGames(){if(TVG)return;try{TVG=await (await fetch('/api/party/games')).json()}catch(e){TVG=[]}
 const s=$('tvg');s.innerHTML='';if(!TVG.length)s.append(el('option',{value:''},'No games in the next three days'));
 TVG.forEach((g,i)=>s.append(el('option',{value:i},g.label+' · '+g.comp+' '+g.when)))}
function tvMark(){const i=$('tvg').value;if(i===''||!TVG||!TVG[i])return;const g=TVG[i];
 act('tvmark','/api/tvsync/watch?game='+encodeURIComponent(g.id)+'&name='+encodeURIComponent(g.label)+'&key='+encodeURIComponent(g.key),s=>(s.tvsync.marked||[]).some(m=>m.id===g.id),()=>toast('Delaying '+g.label+' too'))}
/* Panel look: the preview, the style, calibration, test cards, crests and the gallery */
const CARDS=[['grey','Grey steps','/api/colours/test',{}],['panel','Panel test','/api/testcard',{card:'panel'}],['t1','T1 Sofa legibility','/api/testcard',{card:'t1'}],
 ['t2','T2 Night colours','/api/testcard',{card:'t2',night:true}],['t4','T4 Old v new','/api/testcard',{card:'t4'}],['p','PH Photo card','/api/testcard',{card:'p'}]];
let CARDON=null;
BUILD.look=(B)=>{const pv=el('div',{class:'lookpv gsec'},el('canvas',{class:'led',id:'ledL',role:'img','aria-label':'Preview of the panel with your calibration'}),
  el('div',{class:'pvc'},el('span',{class:'nm'},el('b',{id:'lname'},'…'),' · with your calibration')));B.append(pv);
 const [look,cal]=secs('look');
 const st=look.fields.find(f=>f.path.join('.')==='display.boardStyle');
 if(st){const seg=el('div',{class:'seg2',role:'group','aria-label':'Board style'});
  const draw=()=>{seg.innerHTML='';for(const [v,t] of st.options){const on=st.value===v;const b=el('button',{type:'button',class:on?'on':'','aria-pressed':String(on)},t.split(' (')[0]);
   b.onclick=async()=>{if(on||seg.dataset.busy)return;seg.dataset.busy=1;b.classList.add('sending');await saveField('look',st,v);delete seg.dataset.busy;draw()};seg.append(b)}};draw();
  B.append(el('div',{class:'gsec'},el('h2',{},'Board style'),seg,el('p',{class:'note',style:'margin-top:8px'},st.help||'')))}
 B.append(section('look',look,f=>f===st,true));
 // calibration: the preview changes while you drag; the panel takes it when you let go
 const get=k=>cal.fields.find(f=>f.path[1]===k);const gm=get('gamma'),rd=get('redLevel'),gn=get('greenLevel'),bl=get('blueLevel');
 CAL={gamma:+(gm.value||1),red:+(rd.value||100),green:+(gn.value||100),blue:+(bl.value||100)};
 const box=el('div',{class:'gsec',id:gm.guide},el('h2',{},'Calibration'));const rows=el('div',{class:'rows',style:'gap:4px'});box.append(rows);
 const sl=(k,label,min,max,step,fmt)=>{const id='cal_'+k,o=el('output',{for:id});const i=el('input',{type:'range',id:id,min:min,max:max,step:step});i.value=CAL[k];o.textContent=fmt(CAL[k]);
  i.oninput=()=>{CAL[k]=+i.value;o.textContent=fmt(CAL[k]);drawLed(true)};i.onchange=sendCal;return el('div',{class:'calsl'},el('label',{for:id},label),i,o)};
 rows.append(sl('gamma','Gamma',.8,2.8,.1,v=>(+v).toFixed(1)),sl('red','Red',30,100,1,v=>v+'%'),sl('green','Green',30,100,1,v=>v+'%'),sl('blue','Blue',30,100,1,v=>v+'%'));
 const reset=el('button',{class:'link',type:'button'},'Back to 1.0 and 100%');reset.onclick=()=>{CAL={gamma:1,red:100,green:100,blue:100};
  for(const k in CAL){const i=$('cal_'+k);i.value=CAL[k];i.nextSibling.textContent=k==='gamma'?'1.0':'100%'}drawLed(true);sendCal()};
 box.append(reset,el('p',{class:'note'},'Show the grey steps, then move Gamma until they look evenly spaced and the darkest is just visible. Then lower a colour until white looks white.'));B.append(box);
 // test cards
 const tc=el('div',{class:'chips',id:'cards'});B.append(el('div',{class:'gsec'},el('h2',{},'Test cards'),tc,el('p',{class:'note',style:'margin-top:8px'},'Each shows on the panel for about a minute, then the rotation carries on.')));
 RP=drawCards;drawCards();
 B.append(el('div',{class:'gsec'},el('h2',{},'Crests, colours and the gallery'),el('div',{class:'rows'},
  lk('/crests','Club crests','How each crest is drawn; touch one up, or use your own picture'),
  lk('/colours','Colours and tests','Every test card, the celebration tests, and team colours for clubs without a crest'),
  lk('/gallery','Gallery','Every board as it last looked on the panel'))),
  el('p',{class:'note',style:'margin-top:16px'},'Brightness and Screen off live on Home.'));
 nowName()};
function lk(h,t,s){return el('a',{class:'lk',href:h},el('span',{class:'l'},el('b',{},t),el('small',{},s)),svg(CHEV,18))}
function drawCards(){const tc=$('cards');if(!tc)return;tc.innerHTML='';for(const [k,t,u,b] of CARDS){const key='card'+k;
 const c=el('button',{class:'chip'+(PEND[key]==='sending'?' sending':PEND[key]==='failed'?' failed':'')+(CARDON===k?' on':''),type:'button','aria-pressed':String(CARDON===k)},t,el('span',{class:lamp(key,CARDON===k),'aria-hidden':'true'}));
 c.onclick=async()=>{if(PEND[key]==='sending')return;PEND[key]='sending';drawCards();
  try{await post(u,b);delete PEND[key];CARDON=k;drawCards();toast(t+' on the panel');setTimeout(()=>{if(CARDON===k){CARDON=null;drawCards()}},60000)}
  catch(e){PEND[key]='failed';drawCards();toast(e.message,true);setTimeout(()=>{delete PEND[key];drawCards()},3000)}};tc.append(c)}}
async function sendCal(){mark('look','sending');
 try{await post('/api/calibration',Object.assign({},CAL,{save:true}));mark('look','ok');
  const c=D.sections.find(s=>s.title==='Calibration');if(c)for(const f of c.fields)f.value={gamma:CAL.gamma,redLevel:CAL.red,greenLevel:CAL.green,blueLevel:CAL.blue}[f.path[1]]}
 catch(e){mark('look','failed',{msg:e.message});toast(e.message,true)}}
/* Match day and alerts: one choice for the extras, then the long list in groups, each on its own page */
let SUB=null,FROM_MATCH=false;
function fieldsByKey(){const m={};for(const s of D.sections)for(const f of s.fields)m[f.path.join('.')]=f;return m}
function subFields(sb){const M=fieldsByKey();if(sb.paths)return sb.paths.map(p=>M[p]).filter(Boolean);
 const own=new Set(D.show.groups.flatMap(x=>x.paths||[]));
 return sb.sections.flatMap(t=>(D.sections.find(s=>s.title===t)||{fields:[]}).fields).filter(f=>!own.has(f.path.join('.')))}
/* a link to one setting (from search, the Guide or an old bookmark) opens the group it's in */
function subFor(a){if(!a||!D.show)return null;const G=D.show.groups;if(G.some(x=>x.id===a))return a;
 const sb=G.find(x=>subFields(x).some(f=>f.guide===a));return sb?sb.id:null}
function counted(sb){const fs=subFields(sb).filter(f=>f.kind==='bool'&&!noPack(f.premium));return [fs.filter(f=>f.value).length,fs.length]}
function levelNow(){const M=fieldsByKey(),S=D.show,on=S.extras.filter(k=>M[k]&&M[k].value===true);
 return {on:on.length,of:S.extras.length,level:on.length===0?'essential':on.length===S.extras.length?'full':
  S.extras.every(k=>(M[k]&&M[k].value===true)===!S.fullOnly.includes(k))?'recommended':'own'}}
function drawSub(B,sb){const fs=subFields(sb),line=el('p',{class:'note'}),shows=fs.some(f=>D.show.samples.includes(f.path.join('.'))&&!noPack(f.premium));
 const paint=()=>{const [a,b]=counted(sb);line.textContent=(b&&!sb.timing&&!sb.also?a+' of '+b+' on. ':'')+(shows?'Show me plays it on your panel.':'')};
 const note=sb.also&&D.sections.find(s=>s.title===sb.sections[0]);if(note&&note.note&&!shows)line.textContent=note.note;else paint();
 const rows=el('div',{class:'rows'});for(const f of fs){if(f.kind==='bool'&&!sb.also)f.onSaved=paint;rows.append(field('match',f))}
 B.append(line,rows)}
async function pickLevel(id,undo){mark('match','sending');
 try{await post('/api/showlevel',undo?{undo:true}:{level:id},8000);mark('match','ok');await reloadD();if(GID==='match')drawGroup();
  if(undo)toast('Put back as it was');else toast(D.show.levels.find(l=>l.id===id).name+' is on',false,[['Undo',()=>pickLevel(id,true)]])}
 catch(e){mark('match','failed',{msg:e.message});toast(e.message,true);if(GID==='match')drawGroup()}}
BUILD.match=(B,g)=>{const S=D.show,sb=SUB&&S.groups.find(x=>x.id===SUB);if(sb){drawSub(B,sb);return}
 if(D.premium.installed){const L=levelNow(),lv=S.levels.find(l=>l.id===L.level);const seg=el('div',{class:'seg2 three',role:'group','aria-labelledby':'howm'});
  for(const l of S.levels){const on=l.id===L.level,b=el('button',{type:'button',class:on?'on':'','aria-pressed':String(on)},l.name);
   b.onclick=()=>{if(on||seg.dataset.busy)return;seg.dataset.busy=1;b.classList.add('sending');pickLevel(l.id)};seg.append(b)}
  const tour=el('button',{type:'button',class:'wide',id:'tourb'},'Play the 60-second tour');tour.onclick=()=>showMe('tour');
  B.append(el('div',{class:'gsec',id:'howmuch'},el('h2',{id:'howm'},'How much of a show?'),seg,
   el('p',{class:'count'},el('b',{},(L.on===L.of?'All '+L.of:L.on+' of '+L.of)+' extras on.'),' ',lv?lv.line:'Your own mix: it stays until you pick one of these.'),tour))}
 const M=fieldsByKey(),val=k=>{const f=M['matchDay.'+k];return f&&f.value?String(f.value).replace(/ /g,''):''};
 const row=x=>{const [a,b]=counted(x),free=b===0&&!x.timing&&!x.also;
  const r=el('a',{class:'lk'+(x.also?' one':''),href:'#match/'+x.id},el('span',{class:'l'},el('b',{},x.name,free?ptag():null),
    x.also?null:el('small',{},x.timing&&val('startBefore')&&!noPack('matchday')?'Starts '+val('startBefore')+' before, report stays '+val('keepAfter'):x.what)),
   x.timing||x.also||free?null:el('span',{class:'ct'+(a?'':' no')},a+' of '+b+' on'),svg(CHEV,18));
  r.lastChild.classList.add('chev');r.onclick=()=>{FROM_MATCH=true};return r};
 B.append(el('div',{class:'gsec'},el('h2',{},'The match-day show'),el('div',{class:'rows'},...S.groups.filter(x=>!x.also).map(row))),
  el('div',{class:'gsec'},el('h2',{},'Also here'),el('div',{class:'rows'},...S.groups.filter(x=>x.also).map(row))))};
/* Night and power */
BUILD.night=(B,g)=>{generic(B,g);B.append(el('p',{class:'note',style:'margin-top:16px'},'Brightness right now and Screen off are on Home.'))};
/* Phones: While You Were Out (audit P2.3): the address each phone sends, how to set it up, a test */
BUILD.phones=(B,g)=>{generic(B,g);
 let saved='';try{saved=localStorage.getItem('sb_phone')||''}catch(e){}
 const nm=el('input',{id:'wname',type:'text',maxlength:'20',autocomplete:'off',autocapitalize:'none',value:saved,placeholder:'e.g. sam'});
 const arrive=el('code',{class:'wurl',id:'warr'},'…'),leave=el('code',{class:'wurl',id:'wlv'},'…'),pinn=el('p',{class:'note',hidden:true});
 const andr=el('ol',{class:'steps'}),ios=el('ol',{class:'steps'}),seen=el('div',{class:'rows',id:'wseen'}),last=el('p',{class:'note',id:'wlast'});
 const cp=(c)=>el('button',{type:'button',onclick:()=>{const t=c.textContent;(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>toast('Copied'),()=>toast('Select the address and copy it',true))}},'Copy');
 const test=el('button',{class:'go',type:'button'},'Test arrival');
 let I={address:location.origin};
 function who(){const v=(nm.value||'').trim().toLowerCase().replace(/[^a-z0-9 _.-]/g,'').slice(0,20)||'phone';return v}
 function paint(){const w=encodeURIComponent(who());arrive.textContent=I.address+'/api/hello?who='+w;leave.textContent=I.address+'/api/bye?who='+w;
  pinn.hidden=!I.pin;pinn.textContent='Your board has a PIN: add a header named X-PIN with your PIN to both requests.';
  andr.innerHTML='';ios.innerHTML='';
  const sa=['Install <b>MacroDroid</b> from the Play Store and allow it Location (Android needs it to see which Wi-Fi you joined). Turn battery optimisation off for MacroDroid.',
   'Add a macro. Trigger: <b>Connectivity › Wifi State Change › Connected to Network</b>, then pick your home Wi-Fi.',
   'Action: <b>Web Interactions › HTTP Request</b>. Method <b>POST</b>, address: the <b>arrive</b> one above.'+(I.pin?' Under Header Params add X-PIN with your PIN.':''),
   'Save it as <i>Home: hello</i>. Then the same again with <b>Disconnected from Network</b> and the <b>leave</b> address (<i>Home: bye</i>).'];
  for(const t of sa){const li=document.createElement('li');li.innerHTML=t;andr.append(li)}
  const st=['In <b>Shortcuts</b>, open <b>Automation</b>, tap <b>+</b>, choose <b>Wi-Fi</b>, pick your home network and tick <b>Joins</b>. Choose <b>Run Immediately</b> (iOS 17 or later).',
   'Add the action <b>Get Contents of URL</b> with the <b>arrive</b> address. Tap the arrow: Method <b>POST</b>.'+(I.pin?' Add a header X-PIN with your PIN.':''),
   'Make a second automation the same way with <b>Leaves</b> and the <b>leave</b> address.'];
  for(const t of st){const li=document.createElement('li');li.innerHTML=t;ios.append(li)}
  seen.innerHTML='';const P=I.phones||[];if(!P.length)seen.append(el('p',{class:'note'},'No phone has said hello yet. Once one does, it’s listed here with when it last left and arrived.'));
  for(const p of P)seen.append(el('div',{class:'sr'},el('div',{class:'l'},el('b',{},p.name),el('small',{},'Left '+(p.left||'–')+' · arrived '+(p.arrived||'–')))));
  last.textContent=I.last&&I.last.what?'Last: '+I.last.who+' '+I.last.what+' ('+I.last.at+')':''}
 nm.oninput=()=>{try{localStorage.setItem('sb_phone',nm.value)}catch(e){}paint()};
 test.onclick=async()=>{test.disabled=true;try{const j=await post('/api/whileout/test?who='+encodeURIComponent(who()),{},6000);
  toast(j.shown?'On the panel now: '+j.frames+(j.frames===1?' frame':' frames'):'Not shown: '+(j.why||'nothing to show'));load()}catch(e){toast(e.message===FAIL?FAIL:'Not shown: '+e.message,true)}finally{test.disabled=false}};
 async function load(){try{I=await (await fetch('/api/whileout',{cache:'no-store'})).json()}catch(e){}paint()}
 B.append(el('div',{class:'gsec'},el('h2',{},'Your phone'),
   el('div',{class:'sr'},el('div',{class:'l'},el('label',{for:'wname'},el('b',{},'This phone’s name')),el('small',{},'One per phone, so each person gets their own recap')),nm),
   el('p',{class:'note'},'When it arrives (joins your Wi-Fi):'),arrive,el('div',{class:'wrow'},cp(arrive)),
   el('p',{class:'note'},'When it leaves (optional; makes “since you left” exact):'),leave,el('div',{class:'wrow'},cp(leave)),pinn),
  el('div',{class:'gsec'},el('h2',{},'Android'),andr),
  el('div',{class:'gsec'},el('h2',{},'iPhone'),ios),
  el('div',{class:'gsec'},el('h2',{},'Try it'),el('p',{class:'note'},'Plays the recap on the panel now, as if you’d been out since 08:00.'),el('div',{class:'wrow'},test),last),
  el('div',{class:'gsec'},el('h2',{},'Phones seen'),seen),
  el('p',{class:'note',style:'margin-top:12px'},'Other phone shortcuts (Next, Hold, Just saw it) are under Health › Phone app and shortcuts.'));
 paint();load()};
/* Advanced: the PIN, then the panel's size, wiring and refresh */
BUILD.adv=(B,g)=>{const s=el('p',{class:'note',id:'pins'},'…');
 const cur=el('input',{id:'pcur',type:'password',inputmode:'numeric',maxlength:'8',autocomplete:'current-password',hidden:true});
 const neu=el('input',{id:'pnew',type:'password',inputmode:'numeric',maxlength:'8',autocomplete:'new-password'});
 const msg=el('span',{class:'note',id:'pmsg',role:'status'});
 const set=el('button',{class:'go',type:'button',id:'pset'},'Set PIN'),offb=el('button',{class:'bad',type:'button',hidden:true},'Remove PIN'),lock=el('button',{type:'button',hidden:true},'Lock this device');
 B.append(el('div',{class:'gsec',id:'pin'},el('h2',{},'Control page PIN'),s,el('p',{class:'note'},'4 to 8 digits. Each phone or computer asks for it once and is then remembered; Shortcuts send it as an X-PIN header. It keeps visitors on your Wi-Fi out. It doesn’t make it safe to open the page to the internet: use Tailscale for that, never port-forwarding.'),
  el('div',{class:'pin'},el('label',{for:'pcur',id:'pcurl',hidden:true},'Current PIN'),cur,el('label',{for:'pnew'},'New PIN'),neu,el('div',{class:'addbar'},set,offb,lock),msg)));
 async function load(){try{const j=await (await fetch('/api/pin')).json();s.textContent=j.set?'On · '+j.devices+' device'+(j.devices===1?'':'s')+' remembered':'Off · anyone on your Wi-Fi can use this page';
  for(const e of [cur,$('pcurl'),offb,lock])e.hidden=!j.set;set.textContent=j.set?'Change PIN':'Set PIN'}catch(e){}}
 async function pin(what,body){msg.textContent='';mark('adv','sending');try{await post('/api/pin/'+what,body);mark('adv','ok');cur.value=neu.value='';await load();sumsSoon();return true}
  catch(e){mark('adv','failed',{msg:e.message});msg.textContent=e.message;return false}}
 set.onclick=async()=>{if(!/^\d{4,8}$/.test(neu.value)){msg.textContent='Use 4 to 8 digits';return}if(await atBoard()&&await pin('set',{pin:neu.value,current:cur.value}))toast('PIN set. Other devices will ask for it')};
 offb.onclick=async()=>{if(await pin('remove',{current:cur.value}))toast('PIN removed')};
 lock.onclick=async()=>{await fetch('/api/pin/lock',{method:'POST'});location.href='/login?next=/settings'};load();
 B.append(el('div',{class:'gsec',id:'wifi'},el('h2',{},'Wi-Fi'),el('div',{class:'rows'},lk('/wifi','Taking the board somewhere else','What it’s on now, the networks it knows, adding one before you go, and its own hotspot'))));
 generic(B,g);
 B.append(el('div',{class:'gsec'},el('h2',{},'Remote access'),el('div',{class:'rows'},el('div',{class:'sr'},el('div',{class:'l'},el('b',{},'From outside your home'),el('small',{},'Through Tailscale only, never port-forwarding. The Guide explains how')),el('span',{class:'note'},'Tailscale')))))};
/* ---------------- start ---------------- */
async function start(){try{D=await (await fetch('/api/settings',{cache:'no-store'})).json()}catch(e){$('groups').append(el('p',{class:'note'},FAIL));return}
 drawIndex();route();frameLoop()}
setInterval(()=>{if(document.hidden)return;getStatus().then(()=>{nowName();repaint();heardShow()}).catch(()=>{})},2000);
getStatus().then(nowName).catch(()=>{});
DESK.addEventListener?DESK.addEventListener('change',route):DESK.addListener(route);
start();
</script></body></html>"""

import json as _json  # noqa: E402

SETTINGS_PAGE = SETTINGS_PAGE.replace("__ICON_JSON__", _json.dumps(ICON))
