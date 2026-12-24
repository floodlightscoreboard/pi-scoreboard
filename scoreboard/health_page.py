# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Health (control-site redesign step 4): is it working, and why not? The page's title is its status headline
(health.py's own rules: only what's wrong now, worst first), with a line saying why and what the board does
meanwhile. Then the readings, the data sources, results and tables, what the board showed, recent problems,
updates (Check for updates installs a GitHub release; or a zip; the updater's own steps shown as they happen; Go back after a confirm),
smoothness and its two panel tests, match recordings, restarts and the phone shortcuts.

Data: /api/health (every 10 s while open), /api/flight, /api/recorder, /api/whatsnew, /api/update/progress."""

from .code_sheet import CODE_SHEET
from .web_pages import APP_HEAD, _BASE_CSS, nav

HEALTH_CSS = r"""
.sup{margin-top:12px}.sup textarea{width:100%;box-sizing:border-box;font:12px/1.4 ui-monospace,Menlo,monospace;
background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px;margin-top:8px}
.sup .addbar{display:flex;gap:12px;align-items:center;margin:8px 0}
body{max-width:760px}
[hidden]{display:none!important}
@media (min-width:1024px){body{max-width:1392px}}
.sp{flex:1}
.n{font-variant-numeric:tabular-nums}
/* the headline: the page's title */
.hh{display:flex;align-items:flex-start;gap:14px;margin:8px 0 0}
.bl{width:14px;height:14px;border-radius:50%;background:var(--live);flex:none;margin-top:12px;box-shadow:0 0 0 5px rgba(40,220,90,.16)}
.bl.lv-warn{background:var(--warn);box-shadow:0 0 0 5px rgba(240,166,58,.16)}
.bl.lv-fail{background:var(--against);box-shadow:0 0 0 5px rgba(255,90,77,.16)}
.bl.lv-down{background:transparent;box-shadow:inset 0 0 0 2px var(--against)}
.bl.lv-wait{background:transparent;box-shadow:inset 0 0 0 2px var(--edge)}
.hh h1{margin:0;font-size:30px;font-weight:700;letter-spacing:-.03em;line-height:1.12;text-wrap:balance}
@media (min-width:1024px){.hh h1{font-size:40px}.bl{margin-top:17px}}
.why{margin:10px 0 0 28px;color:#D4D4D0;font-size:15px;line-height:1.55;max-width:62ch}
.more{margin:6px 0 0 28px;padding:0;list-style:none}
.more li{font-size:14px;color:var(--t2);margin-top:4px;display:flex;gap:8px;align-items:baseline}
.more li i{width:7px;height:7px;border-radius:50%;flex:none;background:var(--warn);transform:translateY(-1px)}
.more li i.lv-fail{background:var(--against)}
.chk{margin:8px 0 0 28px;font-size:13px;color:var(--t3)}
.readout{display:none}
@media (min-width:1024px){.readout{display:flex;gap:22px;flex-wrap:wrap;margin:14px 0 0 28px;font-size:13px;color:var(--t2)}
 .readout b{color:var(--ink);font-weight:600}}
/* readings */
.tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:22px}
@media (min-width:600px){.tiles{grid-template-columns:repeat(4,minmax(0,1fr))}}
.tile{background:var(--s1);border:1px solid var(--rule);border-radius:12px;padding:12px 14px}
.tile small{display:block;font-size:12px;color:var(--t3)}
.tile b{display:block;font-size:20px;font-weight:700;letter-spacing:-.02em;margin-top:2px}
.tile b.lv-warn{color:var(--warn)}.tile b.lv-fail{color:var(--against)}
/* banners for things that need reading */
.ban{margin-top:16px;padding:12px 14px;border:1px solid var(--rule2);border-radius:12px;background:var(--s1);font-size:14px;color:var(--t2)}
.ban b{color:var(--ink)}.ban.lv-warn{border-color:#6b5320}.ban.lv-fail{border-color:#7a2f2b}
/* sections */
/* three tabs: Status, Updates and Checks */
.htabs a{position:relative}
.htabs .tdot{position:absolute;top:10px;right:-9px;width:7px;height:7px;border-radius:50%;background:var(--warn)}
.htabs .tdot.lv-fail{background:var(--against)}
.pane[hidden]{display:none}
.ph{margin:8px 0 0;font-size:30px;font-weight:700;letter-spacing:-.03em;line-height:1.12}
.cols{display:flex;flex-direction:column;gap:30px;margin-top:26px}
.col{display:flex;flex-direction:column;gap:30px}
@media (min-width:1024px){.cols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:48px;align-items:start}.ph{font-size:40px}}
section h2{margin:0 0 6px;font-size:15px;display:flex;align-items:center;gap:8px}
section h2 a,section h2 button.lnk{font-size:13px;font-weight:600;color:var(--t2);text-decoration:none;min-height:44px;display:inline-flex;align-items:center;margin-left:auto;border:0;background:none;padding:0}
.rows{display:flex;flex-direction:column}
.r{display:flex;align-items:center;gap:12px;min-height:52px;padding:8px 0;border-top:1px solid var(--rule)}
.rows>.r:first-child{border-top:0}
.r .d{width:8px;height:8px;border-radius:50%;flex:none;background:var(--live)}
.r .d.lv-warn{background:var(--warn)}.r .d.lv-fail{background:var(--against)}.r .d.lv-none{background:transparent;box-shadow:inset 0 0 0 1.5px var(--edge)}
.r .l{flex:1;min-width:0}
.r .l b{display:block;font-weight:600;font-size:15px}
.r .l small{display:block;font-size:13px;color:var(--t3);overflow-wrap:anywhere}
.r .l small.lv-warn{color:var(--warn)}.r .l small.lv-fail{color:var(--against)}
.r .v{font-size:14px;color:var(--t2);text-align:right;white-space:nowrap}
.r .v.ink{color:var(--ink)}
.r .t{font-size:13px;color:var(--t3);width:62px;flex:none}
.note{margin:6px 0 0;font-size:13px;color:var(--t3)}
details.fold{border-top:1px solid var(--rule)}
section>details.fold:last-child{border-bottom:1px solid var(--rule)}
details.fold>summary{display:flex;align-items:center;gap:12px;font-weight:600;list-style:none;min-height:56px;cursor:pointer}
details.fold>summary .d{width:8px;height:8px;border-radius:50%;flex:none;background:var(--live)}
details.fold>summary .d.lv-warn{background:var(--warn)}details.fold>summary .d.lv-fail{background:var(--against)}
details.fold>summary .d.lv-none{background:transparent;box-shadow:inset 0 0 0 1.5px var(--edge)}
details.fold>summary .l{flex:1;min-width:0}
details.fold>summary .l b{display:block;font-weight:600;font-size:15px}
details.fold>summary .l small{display:block;font-size:13px;color:var(--t3);font-weight:400}
details.fold>summary .l small.lv-warn{color:var(--warn)}details.fold>summary .l small.lv-fail{color:var(--against)}
details.fold.ck{border-top:1px solid var(--rule)}
.rsec .acts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
.rsec .acts button{width:100%}
details.fold>summary::-webkit-details-marker{display:none}
details.fold>summary::after{content:"+";margin-left:auto;color:var(--t3);font-size:18px}
details.fold[open]>summary::after{content:"\2212"}
details.fold>div{padding:0 0 12px}
.acts{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:10px}
button.k{position:relative;padding-right:28px}
button.k .lamp{position:absolute;top:50%;right:11px;margin-top:-4px;width:8px;height:8px;border-radius:50%;box-shadow:inset 0 0 0 1.5px var(--edge)}
button.k.sending{border-style:dashed}button.k.failed{border-color:var(--against)}
.lamp.sending{box-shadow:inset 0 0 0 1.5px var(--warn)!important}.lamp.on{background:var(--live);box-shadow:0 0 0 3px rgba(40,220,90,.18)!important}
.lamp.failed{background:var(--against);box-shadow:none!important}
.confirm{display:none;margin-top:10px;padding:12px 14px;border:1px solid var(--rule2);border-radius:12px;background:var(--s1)}
.confirm.show{display:block}.confirm p{margin:0 0 10px;font-weight:600}
.bar{height:4px;background:var(--rule2);border-radius:2px;margin-top:5px;overflow:hidden}.bar i{display:block;height:100%;background:var(--ink)}
pre{white-space:pre-wrap;overflow-wrap:anywhere}
/* updates */
.zip{display:flex;align-items:center;gap:12px;margin-top:10px;padding:12px 14px;border:1px dashed var(--rule2);border-radius:12px;cursor:pointer;min-height:56px}
.zip.over{border-color:var(--ink)}.zip b{font-weight:600}.zip small{display:block;color:var(--t3);font-size:13px}
.steps{list-style:none;margin:10px 0 0;padding:0}
.steps li{display:flex;gap:10px;align-items:baseline;font-size:14px;padding:4px 0;color:var(--t2)}
.steps li i{width:8px;height:8px;border-radius:50%;flex:none;background:var(--live);transform:translateY(-1px)}
.steps li.now i{background:transparent;box-shadow:inset 0 0 0 1.5px var(--warn)}
.steps li.bad{color:var(--against)}.steps li.bad i{background:var(--against)}
.wn{padding:10px 0;border-top:1px solid var(--rule)}.wn:first-child{border-top:0}
.wn h3{font-size:15px;margin:0 0 4px;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}
.wn h3 small{color:var(--t3);font-weight:400;font-size:12px}
.wn .tag{font-size:12px;color:var(--ink);border:1px solid var(--rule2);border-radius:10px;padding:0 7px}
.wn ul{margin:4px 0 0;padding-left:18px}.wn li{margin:3px 0;font-size:14px;color:var(--t2)}
code{font-size:12px}
#toast{position:fixed;z-index:70;left:16px;right:16px;bottom:calc(84px + env(safe-area-inset-bottom));display:none;align-items:center;min-height:48px;
 padding:8px 16px;border-radius:12px;background:var(--s2);border:1px solid var(--rule2);font-weight:600;font-size:14px;box-shadow:0 12px 32px rgba(0,0,0,.6)}
#toast.show{display:flex}#toast.bad{border-color:var(--against)}
@media (min-width:600px){#toast{left:auto;right:32px;bottom:28px;max-width:440px}}
"""

HEALTH_PAGE = r"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Health</title>""" + APP_HEAD + r"""
<style>""" + _BASE_CSS + HEALTH_CSS + r"""</style></head><body>
""" + nav("/health") + r"""
<nav class="subnav htabs" aria-label="Health">
<a href="#status" id="tb-status">Status</a><a href="#updates" id="tb-updates">Updates</a><a href="#checks" id="tb-checks">Checks<i class="tdot" id="tdc" hidden></i></a></nav>
<div class="pane" id="p-status">
<div class="top">
<div class="hh" role="status" aria-live="polite"><span class="bl lv-wait" id="bl" aria-hidden="true"></span><h1 id="hl">Checking…</h1></div>
<p class="why" id="why"></p>
<ul class="more" id="more"></ul>
<p class="chk" id="checked"></p>
<div class="readout" id="readout"></div>
<div class="tiles">
 <div class="tile"><small>Pi temperature</small><b id="temp">…</b></div>
 <div class="tile"><small>Power</small><b id="power">…</b></div>
 <div class="tile"><small>Running for</small><b id="up">…</b></div>
 <div class="tile"><small>Version</small><b id="ver">…</b></div>
</div>
<div id="banner"></div>
</div>
<div class="cols"><div class="col">
<section aria-labelledby="h-src"><h2 id="h-src">Data sources</h2><div class="rows" id="sbad"></div>
<details class="fold" id="sokd"><summary><span class="d lv-none" id="sokdot"></span><span class="l"><b id="soks">Loading…</b><small id="soks2"></small></span></summary><div><div class="rows" id="sources"></div></div></details></section>
<section aria-labelledby="h-pr"><h2 id="h-pr">Recent problems</h2>
<details class="fold" id="prd"><summary><span class="d lv-none" id="prdot"></span><span class="l"><b id="prs">Loading…</b><small id="prs2"></small></span></summary><div>
<div class="rows" id="problems"></div><p class="note"><a href="/log.txt">Download the log</a></p>
<div class="sup"><button type="button" id="supb">Get support info</button>
<p class="note">Version, the Pi, the panel, the data sources and the recent log in one paste for whoever is helping, with
email and IP addresses, tokens, your location, FPL ID and welcome message taken out. Read it before you send it.</p>
<div id="supw" hidden><textarea id="supt" readonly rows="12" aria-label="Support info"></textarea>
<div class="addbar"><button type="button" class="go" id="supc">Copy</button><a id="supd" download="scoreboard-support.txt">Download</a></div></div></div></div></details></section>
</div><div class="col">
<section aria-label="More about the board">
<details class="fold ck" id="fl-f"><summary><span class="l"><b id="h-fl">What the board showed</b><small id="fl-s">The scenes it showed today, and where the time went</small></span></summary><div><div id="flight"><p class="note">Loading…</p></div><p class="note"><a href="/flight.csv?days=7">Download the last 7 days</a></p></div></details>
<details class="fold ck" id="pi-f"><summary><span class="l"><b>The Pi</b><small id="pi-s">Memory, SD card, load and restarts</small></span></summary><div><div class="rows" id="pi"></div></div></details>
<details class="fold ck" id="bk-f"><summary><span class="l"><b id="h-bk">Backup</b><small id="bk-s">Your settings, Almanac, crests and logos in one file</small></span></summary><div><p class="note" style="margin-top:0"><a href="/backup.zip" id="bkdl">Download a backup</a></p><p class="note">One file with your settings, the Almanac, your crests and logos and TV Sync's calibration. Keep it off the Pi
(on your phone or computer): if the SD card ever fails, put it on a new board here. Not in it: the PIN's remembered devices
and Spotify (sign in again), and the flight log and match recordings (download those above).</p>
<label class="zip" id="bdrop"><input type="file" id="bfile" accept=".zip,application/zip" hidden>
<span class="l"><b id="bpick">Choose a backup to restore</b><small>scoreboard-backup-….zip</small></span></label>
<div class="acts"><button class="bad" id="bgo" disabled>Restore it</button><span class="note" id="bbusy" style="margin:0"></span></div>
<div class="confirm" id="bgc" role="group" aria-label="Confirm restoring"><p>Replace this board's settings, Almanac and crests with the backup's, and restart?</p>
<div class="acts" style="margin:0"><button class="bad" id="bgy">Yes, restore</button><button id="bgn">Cancel</button></div></div>
<p class="note">Restoring replaces this board's settings, Almanac and crests with the backup's (what's here now is kept in
data/backups first), then restarts.</p>
<ul class="steps" id="bsteps" aria-live="polite"></ul></div></details>
</section>
<section aria-labelledby="h-rs" class="rsec"><h2 id="h-rs">Restart</h2><p class="note" style="margin:0 0 4px">Only needed when something looks stuck.</p>
<div class="acts" style="margin-top:4px"><button id="krs">Restart the scoreboard</button><button class="bad" id="krp">Restart the Pi</button></div>
<div class="confirm" id="rsc" role="group" aria-label="Confirm restart"><p id="rsq"></p>
<div class="acts" style="margin:0"><button class="bad" id="rsy">Yes, restart</button><button id="rsn">Cancel</button></div></div>
<p class="note" id="rmsg"></p></section>
</div></div></div>
<div class="pane" id="p-updates" hidden>
<div class="cols"><div class="col">
<section id="update" aria-labelledby="h-up"><h2 id="h-up">Updates</h2>
<div class="rows"><div class="r"><span class="l"><b id="uver">…</b><small id="usub"></small></span></div></div>
<div class="acts"><button id="chk">Check for updates</button><span class="note" id="chks" style="margin:0"></span></div>
<div id="avail" style="display:none"><pre class="note" id="anotes"></pre><div class="acts"><button class="go" id="gh">Install</button></div></div>
<label class="zip" id="drop"><input type="file" id="file" accept=".zip,application/zip" hidden>
<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"></path></svg>
<span class="l"><b id="pick">Choose the update zip</b><small id="picks">pi-scoreboard.zip, downloaded to this phone or computer</small></span></label>
<div class="acts"><button class="go" id="go" disabled>Install</button><span class="note" id="busy" style="margin:0"></span></div>
<ul class="steps" id="steps" aria-live="polite"></ul>
<p class="note">Your settings, GIFs and logos are kept. If the new version can't start, the previous one comes back by itself.</p>
<div class="acts"><button class="bad" id="rb">Go back to the previous version</button></div>
<div class="confirm" id="rbc" role="group" aria-label="Confirm going back"><p id="rbq">Put the previous version back and restart?</p>
<div class="acts" style="margin:0"><button class="bad" id="rby">Yes, go back</button><button id="rbn">Cancel</button></div></div>
<ul class="steps" id="rsteps" aria-live="polite"></ul>
<details class="fold" id="new" style="margin-top:12px"><summary>What's new</summary><div id="wn"><p class="note">Loading…</p></div></details>
</section>
</div><div class="col">
<section id="prem" aria-labelledby="h-pm" style="display:none"><h2 id="h-pm">Premium</h2>
<div class="rows"><div class="r"><span class="l"><b id="pmt">…</b><small id="pms"></small></span></div></div>
<p class="note" id="pmon" style="display:none;color:var(--warn,#ffb020)"></p>
<div id="pmpz" style="display:none"><p class="note">Your Patreon membership has ended, so new versions of the pack aren't
offered. The pack you have keeps working. Renew on <a id="pmj2" href="https://www.patreon.com/FloodlightScoreboard" target="_blank" rel="noopener">Patreon</a>
and updates start again at the board's next check (or press Check for updates). The board shows a short reminder
between boards, at most once an hour from 8am to 10pm.</p>
<label class="note" style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="pmless"> Remind me less (once a day)</label></div>
<div id="pmcode" style="display:none;text-align:center"><p class="note">On your phone, scan this or go to <b id="pmurl"></b> and enter</p>
<p style="font:700 30px/1.2 ui-monospace,monospace;letter-spacing:3px;margin:6px 0" id="pmc"></p>
<img id="pmqr" alt="QR code for the Premium sign-in page" width="180" height="180" style="border-radius:8px">
<p class="note" id="pmw">The code is on the board too. Waiting for you to sign in with Patreon…</p></div>
<div class="acts"><button class="go" id="pmgo">Unlock Premium</button><button id="pmx" style="display:none">Cancel</button>
<button class="go" id="pmin" style="display:none">Install the premium pack</button><button class="bad" id="pmun" style="display:none">Unlink this board</button></div>
<div class="confirm" id="pmuc" role="group" aria-label="Confirm unlinking"><p>Stop this board getting Premium updates? The pack you have stays.</p>
<div class="acts" style="margin:0"><button class="bad" id="pmuy">Yes, unlink</button><button id="pmun2">Cancel</button></div></div>
<p class="note">Premium comes with a <a id="pmj" href="https://www.patreon.com/FloodlightScoreboard" target="_blank" rel="noopener">Patreon membership</a>. Patreon handles the payment; the board only gets a key.</p>
</section>
</div></div></div>
<div class="pane" id="p-checks" hidden>
<h1 class="ph">Checks</h1>
<p class="why" style="margin-left:0">Each check with its latest result. Tap one for the detail. <a href="/guide#t-tabs">How this works</a></p>
<div class="cols"><div class="col">
<section aria-label="Checks">
<details class="fold ck" id="res-f"><summary><span class="d lv-none" id="res-f-d"></span><span class="l"><b id="h-res">Results and tables</b><small id="res-s">Loading…</small></span></summary><div><div class="rows" id="results"><p class="note">Loading…</p></div><details class="fold"><summary>Live checks: live tables and live events</summary><div>
<div class="rows" id="livetables"></div><div class="rows" id="events" style="margin-top:8px"></div></div></details></div></details>
<details class="fold ck" id="sm-f"><summary><span class="d lv-none" id="sm-f-d"></span><span class="l"><b id="h-sm">Smooth and flicker-free</b><small id="sm-s">Loading…</small></span></summary><div><div class="rows" id="smooth"></div>
<div class="acts"><button class="k" id="ksmooth">Smoothness test on the panel<span class="lamp" aria-hidden="true"></span></button>
<button class="k" id="ksweep">Transition test (20 sweeps)<span class="lamp" aria-hidden="true"></span></button></div>
<p class="note">The test glides text one dot at a time and sweeps a bar across: it should move evenly with no jumps. Bands or
shimmer in a phone photo? Set <i>Panel refresh</i> in <a href="/settings#adv">Setup › Advanced</a> to Steady or Phone photos.</p></div></details>
<details class="fold ck" id="lr-f"><summary><span class="d lv-none" id="lr-f-d"></span><span class="l"><b id="h-lr">72-hour run</b><small id="lr-s">Loading…</small></span></summary><div><div class="rows" id="longrun"><p class="note">Loading…</p></div>
<p class="note">Every 10 minutes the board notes its memory, temperature, frame pacing and restarts. Leave it running
for three days and this checks them: each day's busiest memory within 5% of the day before's (judged from two days in),
97% of frames on time, no watchdog restarts, under 80°C.
It always looks at the latest 72 hours, and a new version starts it again.</p><p class="note"><a href="/longrun.csv">Download the readings</a></p></div></details>
<details class="fold ck" id="dir-f"><summary><span class="d lv-none" id="dir-f-d"></span><span class="l"><b id="h-dir">The Director</b><small id="dir-s">Loading…</small></span></summary><div><div class="rows" id="director"></div></div></details>
<details class="fold ck" id="rec-f"><summary><span class="d lv-none" id="rec-f-d"></span><span class="l"><b id="h-rec">Match recordings</b><small id="rec-s">Loading…</small></span></summary><div><div class="rows" id="recs"><p class="note">Loading…</p></div>
<div class="acts" id="recbtn"></div>
<p class="note">While one of your teams is playing, the board keeps ESPN's live data (only ESPN's) so the match can be
replayed later to check what the board did. Download one to send it. Kept 30 days, 500 MB at most.
<b>Record US sports</b> reads every live game on your US boards closely (their match pages too), for building their match day.
It carries on past 4 hours while games are still on, to the last final whistle.</p></div></details>
<details class="fold ck" id="ph-f"><summary><span class="l"><b id="h-ph">Phone app and shortcuts</b><small id="ph-s">Home screen, Siri Shortcuts and Home Assistant</small></span></summary><div><p style="margin:4px 0 8px"><b>Add to your home screen:</b> Android: menu ⋮ › <i>Add to Home screen</i>. iPhone: Share › <i>Add to
Home Screen</i>. It opens full screen like an app, with its own scoreboard icon.</p>
<p style="margin:12px 0 6px"><b>Siri Shortcuts and Home Assistant:</b> the board takes simple web requests. In Shortcuts use
<i>Get Contents of URL</i>, Method <b>POST</b>:</p>
<div class="rows">
<div class="r"><span class="l"><b>Send a message</b><small>Request Body: JSON, with <code>text</code> (and optional <code>seconds</code>)</small><code id="u1"></code></span></div>
<div class="r"><span class="l"><b>Next board</b><code id="u2"></code></span></div>
<div class="r"><span class="l"><b>Screen off and on</b><code id="u3"></code><br><code id="u4"></code></span></div>
<div class="r"><span class="l"><b>Brightness (1-100)</b><code id="u5"></code></span></div></div>
<p class="note">These only work on your home Wi-Fi (or through Tailscale, never port-forwarding). Home Assistant
(configuration.yaml): <code>rest_command: {scoreboard_message: {url: "&lt;first address above&gt;", method: post,
content_type: "application/json", payload: '{"text": "{{ text }}"}'}}</code>. With a
<a href="/settings#adv/pin">control page PIN</a> set, add <code>headers: {X-PIN: "your PIN"}</code> (in Shortcuts: a header
named X-PIN).</p></div></details>
</section>
</div></div></div>
<div id="toast" role="status" aria-live="polite"></div>
""" + CODE_SHEET + r"""<script>
window.STAT_OWNED=true;
const $=id=>document.getElementById(id);
const FAIL="The Pi didn't answer. Nothing changed.";
function esc(t){return String(t==null?'':t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function dur(s){if(s==null)return '–';const d=Math.floor(s/86400),h=Math.floor(s%86400/3600),m=Math.floor(s%3600/60);return d?d+'d '+h+'h':h?h+'h '+m+'m':m+'m'}
function ago(s){return s==null?'never':s<90?'just now':dur(s)+' ago'}
let TT=0;function toast(t,bad){const e=$('toast');e.textContent=t;e.className='show'+(bad?' bad':'');clearTimeout(TT);TT=setTimeout(()=>e.className='',2800)}
function row(dot,title,sub,val,subCls){return '<div class="r">'+(dot!=null?'<span class="d'+(dot?' lv-'+dot:'')+'"></span>':'')+'<span class="l"><b>'+title+'</b>'+(sub?'<small class="'+(subCls?'lv-'+subCls:'')+'">'+sub+'</small>':'')+'</span>'+(val!=null?'<span class="v">'+val+'</span>':'')+'</div>'}
/* ---------------- Checks: each folded row says its result; the tab gets a dot when one needs a look ---------------- */
const SUM={};
function sumy(k,lv,text){const d=$(k+'-f-d'),t=$(k+'-s');if(d)d.className='d'+(lv?' lv-'+lv:'');if(t){t.textContent=text;t.className=lv==='warn'||lv==='fail'?'lv-'+lv:''}
 SUM[k]=lv;const w=Object.values(SUM).includes('fail')?'fail':Object.values(SUM).includes('warn')?'warn':'';const td=$('tdc');td.hidden=!w;td.className='tdot'+(w?' lv-'+w:'')}
/* ---------------- the tabs ---------------- */
const TABS=['status','updates','checks'];let TAB='status';
function tab(t){TAB=TABS.includes(t)?t:'status';for(const x of TABS){$('p-'+x).hidden=x!==TAB;const a=$('tb-'+x);a.classList.toggle('on',x===TAB);
 if(x===TAB)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')}}
/* ---------------- the headline and the readings ---------------- */
let LAST=0,MISS=0,H=null;
function headline(h){const HL=h.headline||{level:'ok',text:'All good',items:[]};
 $('bl').className='bl'+(HL.level==='ok'?'':' lv-'+HL.level);$('hl').textContent=HL.text.split(' · ')[0];
 $('why').textContent=HL.why||'';
 const rest=(HL.items||[]).slice(1);$('more').innerHTML=rest.map(i=>'<li><i class="lv-'+i.level+'"></i><span><b>'+esc(i.text)+'.</b> '+esc(i.why||'')+'</span></li>').join('');
 document.title=(HL.level==='ok'?'All good':HL.text.split(' · ')[0])+' · Health';
 if(window.statLamp)statLamp(HL.level,HL.level==='ok'?'Pi':'Check',HL.text)}
function down(){$('bl').className='bl lv-down';$('hl').textContent="The board isn't answering";
 $('why').textContent="This page can't reach the Pi. If it's restarting it's back in under a minute, and this page reconnects by itself. If not, check it's switched on and on the Wi-Fi.";
 $('more').innerHTML='';if(window.statLamp)statLamp('down','No answer','the board is not answering')}
setInterval(()=>{if(LAST)$('checked').textContent='Checked '+Math.max(1,Math.round((Date.now()-LAST)/1000))+' s ago · every 10 s while this page is open'},1000);
function load(){fetch('/api/health',{cache:'no-store'}).then(r=>r.json()).then(h=>{H=h;LAST=Date.now();MISS=0;headline(h);
 const t=h.temp_c,TE=$('temp');TE.textContent=t==null?'–':t+'°C';TE.className=t==null?'':t>=80?'lv-fail':t>=70?'lv-warn':'';
 const th=h.throttled;let p='–',pc='';if(th){if(th.now.length){p='Problem';pc='lv-fail'}else if(th.since_boot.length){p='Dipped';pc='lv-warn'}else{p='Good';pc=''}}
 $('power').textContent=p;$('power').className=pc;$('up').textContent=dur(h.app_uptime);$('ver').textContent=h.version;
 $('readout').innerHTML='<span><b><span style="color:var(--live)">●</span> Connected</b></span><span>Pi <b>'+(t==null?'–':t+'°C')+'</b></span><span>Showing <b>'+esc(h.current||'–')+'</b></span><span>Version <b>'+esc(h.version)+'</b></span>'+(h.panel_size?'<span>Panel <b>'+esc(h.panel_size)+'</b></span>':'');
 let b='';
 if(h.config_error)b+='<div class="ban lv-fail"><b>config.yaml has a problem.</b> The board is using the last good settings.<pre>'+esc(h.config_error)+'</pre></div>';
 if(th&&(th.now.length||th.since_boot.length))b+='<div class="ban lv-warn"><b>Power or heat:</b> '+esc((th.now.length?th.now:th.since_boot).join(', '))+(th.now.length?' (right now)':' (since the Pi started)')+
   '. LED panels draw a lot of current: if this says under-voltage, the panels\' power supply or the Pi\'s needs to be stronger.</div>';
 const BT=h.boot||{};
 if(BT.restored)b+='<div class="ban '+(BT.restored.ok?'lv-warn':'lv-fail')+'"><b>An update was undone</b> ('+ago(BT.restored.ago)+'). '+esc(BT.restored.text)+
   (BT.restored.crash?'<details><summary>What went wrong (send me this)</summary><pre>'+esc(BT.restored.crash)+'</pre></details>':'')+'</div>';
 if(BT.watching)b+='<div class="ban">Checking the new version '+esc(BT.version||'')+': start '+BT.starts+' of '+BT.fails+' allowed before the previous version is put back. This clears itself after a minute and a half of running.</div>';
 if(!h.screen)b+='<div class="ban">The screen is off (its schedule, or Screen off on Home).</div>';
 $('banner').innerHTML=b;
 const SR=h.sources.map(s=>{const sl=s.slow||{};let sub,cls='';
   if(sl.easing){sub='Easing off after being asked to slow down'+(sl.in_secs>0?': not asking for another '+(sl.in_secs<90?sl.in_secs+' s':Math.round(sl.in_secs/60)+' min'):'');cls='warn'}
   else if(s.state==='idle'){sub='Last asked '+ago(s.fail_ago)+', no answer · not needed since'+(s.ok_ago==null?'':' · last answer '+ago(s.ok_ago))}
   else if(s.state!=='ok'){sub=(s.ok_ago==null?'No answer yet':'Not answering · last answer '+ago(s.ok_ago))+(s.error?' · '+esc(s.error):'');cls=s.state==='fail'?'fail':'warn'}
   else sub='Last answer '+ago(s.ok_ago);
   if(sl.hits24)sub+=' · asked to slow down '+sl.hits24+(sl.hits24==1?' time':' times')+' in 24 h';
   if(s.per_hour)sub+=' · '+s.per_hour+(s.per_hour==1?' request':' requests')+' in the last hour';
   return {bad:(s.state!=='ok'&&s.state!=='idle')||!!sl.easing,lv:s.state==='fail'?'fail':'warn',h:row(s.state==='ok'?'':s.state==='idle'?'none':s.state,esc(s.name),sub,null,cls)}});
 const SB=SR.filter(x=>x.bad),SO=SR.filter(x=>!x.bad);
 $('sbad').innerHTML=SB.map(x=>x.h).join('');$('sources').innerHTML=SO.map(x=>x.h).join('')||'<p class="note">None.</p>';
 $('sokd').hidden=!SO.length&&!!SB.length;
 const okAgo=h.sources.filter(x=>x.state==='ok'&&x.ok_ago!=null).map(x=>x.ok_ago);
 $('soks').textContent=!h.sources.length?'No data fetched yet':SB.length?SO.length+' more answering':'All '+SO.length+' answering';
 $('soks2').textContent=okAgo.length?'Latest answer '+ago(Math.min(...okAgo)):'';
 $('sokdot').className='d'+(SO.length?'':' lv-none');
 const RS=h.results||{},RT=RS.tables||[],RM=RS.mended||[];
 $('results').innerHTML=(RT.length?RT.map(x=>row(x.state==='espn'?'':x.state==='results'?'warn':'fail',esc(x.league),esc(x.text),null,x.state==='espn'?'':'warn')).join(''):
   '<p class="note">No table checked yet. Each table is checked against the results before it is shown.</p>')+
  (RS.reading&&RS.reading.length?'<p class="note">Reading the season for: '+esc(RS.reading.join(', '))+'</p>':'')+
  (RM.length?'<p class="note">Read from match pages (the fixture list was stuck):</p>'+RM.map(m=>row(null,esc(m.league)+' · '+esc(m.game),esc(m.at)+' ('+esc(m.state)+')')).join(''):'');
 const LT=(h.livetables||{}).checks||[];
 $('livetables').innerHTML=LT.length?LT.map(c=>row(c.ok?'':'fail',esc(c.league),c.games+' games, '+esc(c.at)+' · '+esc(c.text)+(c.rows&&c.rows.length?' · '+esc(c.rows.join('; ')):''))).join(''):
  '<p class="note">No round checked yet. After each round the As It Stands table is compared with ESPN\'s once it updates.</p>';
 const EV=h.events||{},EC=EV.competitions||[],EE=EV.events||[];
 $('events').innerHTML=(EC.length?EC.map(c=>row(c.state=='fail'?'fail':c.state=='ok'?'':'none',esc(c.league),c.state=='off'?'ESPN isn\'t carrying it at the moment':esc(c.pace)+' · '+(c.state=='fail'?(c.ago==null?'no answer from ESPN yet':'no answer for '+dur(c.ago)):c.ago!=null?'last answer '+ago(c.ago):'waiting for the first look'),null,c.state=='fail'?'fail':'')).join(''):
  '<p class="note">No competitions to watch (add your teams in Setup).</p>')+(EE.length?'<p class="note">Recent</p>'+EE.map(e=>row(null,esc(e.league)+': '+esc(e.what),esc(e.at))).join(''):'');
 const RBAD=RT.filter(x=>x.state!=='espn').length;
 sumy('res',RT.length?(RBAD?(RT.some(x=>x.state!=='espn'&&x.state!=='results')?'fail':'warn'):''):'none',
  RT.length?(RBAD?RBAD+' of '+RT.length+(RT.length===1?' table needs':' tables need')+' a look':(RT.length===1?'The table matches':'All '+RT.length+' tables match')+' the results'):'No table checked yet');
 const DR=h.director||{},DG=DR.games||[],DL=DR.log||[],DS=DR.skipped||{};
 sumy('dir',DR.enabled===false?'none':'',DR.enabled===false?'Switched off':(DG.length?DG.length+(DG.length===1?' live game':' live games')+' now':'No live games right now')+(DS.today?' · '+DS.today+' quiet boards skipped today':''));
 $('director').innerHTML=DR.enabled===false?'<p class="note">Switched off (Setup › Boards and rotation).</p>':
  (DG.length?DG.map(x=>row(null,esc(x))).join(''):'<p class="note">No live games right now.</p>')+(DL.length?'<p class="note">Decisions</p>'+DL.map(e=>row(null,esc(e.what),esc(e.at))).join(''):'')+
  (DS.today?'<p class="note">Quiet boards skipped today: '+DS.today+((DS.recent||[]).length?' (latest: '+DS.recent.map(esc).join(', ')+')':'')+'</p>':'');
 const st=h.state||{},lr=st.last_restart;
 $('pi').innerHTML=[['Showing now',esc(h.current||'–')],['Boards in use',h.boards],['Rotations since start',h.rotations],
  ['LED panel',(h.panel?'Connected':'Preview only (no panel)')+(h.panel_size?', '+esc(h.panel_size):'')],['Brightness',h.brightness],
  ['Load (1/5/15 min)',h.load?h.load.join(' / '):'–'],['Memory free',h.mem_free_mb!=null?h.mem_free_mb+' of '+h.mem_total_mb+' MB':'–'],
  ['SD card free',h.disk_free_gb!=null?h.disk_free_gb+' GB':'–',h.disk_free_gb!=null&&h.disk_free_gb<.5?'Nearly full':null],['ESPN edition',h.espn_region?esc(h.espn_region.toUpperCase()):'ESPN default'],
  ['Runs as',h.runs_as&&h.runs_as.user?esc(h.runs_as.user)+(h.runs_as.problem?' · '+esc(h.runs_as.problem):''):'–'],
  ['Pi switched on for',dur(h.pi_uptime)],['Restarts',st.restarts||0,lr?'Last '+esc(lr.at)+': '+esc(lr.reason):null]].map(([k,v,sm])=>row(null,k,sm||null,'<span class="ink">'+v+'</span>')).join('');
 smooth(h.smooth||{});longrun(h.longrun||{});
 const PR=h.problems||[],pf=PR.filter(p=>p.level!=='WARNING').length;
 $('prs').textContent=PR.length?PR.length+(PR.length===1?' problem':' problems')+' in the log':'Nothing in the log: all quiet';
 $('prs2').textContent=PR.length?'Latest: '+PR[0].at+' · '+PR[0].text.slice(0,70):'';
 $('prdot').className='d'+(PR.length?(pf?' lv-fail':' lv-warn'):'');
 $('problems').innerHTML=h.problems.length?h.problems.slice(0,12).map(p=>{const m=/^(\d+ \w+) (\d+:\d+)/.exec(p.at)||['','',p.at];return '<div class="r"><span class="t n">'+esc(m[2])+'</span><span class="l"><b style="font-weight:500;font-size:14px">'+esc(p.text)+'</b><small class="'+(p.level=='WARNING'?'lv-warn':'lv-fail')+'">'+(p.level=='WARNING'?'Warning':'Error')+' · '+esc(m[1])+'</small></span></div>'}).join(''):
  '<p class="note">Nothing in the log: all quiet.</p>';
 updates(h)}).catch(()=>{if(++MISS>=2||!H)down()})}
function longrun(lr){const ch=lr.checks||[];
 sumy('lr',!lr.readings||lr.readings<2||!lr.done?'none':lr.ok?'':'fail',!lr.readings||lr.readings<2?'Measuring: the first readings come 10 minutes after the board starts':
  lr.done?(lr.ok?'Passed, over the last 72 hours':"Didn't pass: "+ch.filter(c=>!c.ok).map(c=>c.what.toLowerCase()).join(' and ')):'Running · '+lr.hours+' of 72 hours');
 if(!lr.readings||lr.readings<2){$('longrun').innerHTML=row('none','Measuring','The first readings arrive 10 minutes after the board starts',null);return}
 const bad=ch.filter(c=>!c.ok).map(c=>c.what.toLowerCase());
 const head=lr.done?row(lr.ok?'':'fail',lr.ok?'Passed':"Didn't pass: "+esc(bad.join(' and ')),'Over the last 72 hours ('+lr.readings+' readings). It keeps checking the latest 72 hours, so it passes once 72 hours in a row do',null)
  :row('none','Running · '+lr.hours+' of 72 hours',lr.readings+' readings so far: keep the board on',Math.min(99,Math.round(lr.hours/72*100))+'%');
 $('longrun').innerHTML=head+ch.map(c=>row(c.ok?'':(lr.done?'fail':'warn'),esc(c.what),esc(c.text),c.ok?'✓':'✗')).join('')}
function why(pa,gc){const k=pa.causes;if(!pa.late||!k)return '';const bits=[];
 if(k.gc)bits.push(k.gc+' while Python tidied its memory'+(gc.longest_ms?' (longest '+gc.longest_ms+' ms)':''));
 if(k.drawing)bits.push(k.drawing+' drawing the frame');if(k.other)bits.push(k.other+' with the board busy elsewhere');
 return row(null,'Why frames were late',pa.late+' late: '+bits.join(', '),null)}
function smooth(sm){const pa=sm.pacing||{},sw=sm.sweeps||{},swt=sm.sweep_test,MODES={standard:'Standard',steady:'Steady',photo:'Phone photos',custom:'Custom'};
 const q=p=>p>=97?'Smooth':p>=90?'A little uneven':'Jerky';const c=p=>p>=97?'':p>=90?'warn':'fail';
 sumy('sm',pa.on_time_pct==null?'none':c(pa.on_time_pct),pa.on_time_pct==null?'Measuring…':q(pa.on_time_pct)+' · '+pa.on_time_pct+'% of frames on time');
 const fix=cmds=>'<details><summary class="note" style="min-height:44px">How to fix (two commands on the Pi)</summary>'+cmds.map(x=>'<pre>'+esc(x)+'</pre>').join('')+'</details>';
 $('smooth').innerHTML=[
  row(pa.on_time_pct==null?'none':c(pa.on_time_pct),'Scrolling',pa.on_time_pct==null?'Measuring…':q(pa.on_time_pct)+' · '+pa.on_time_pct+'% of frames on time',pa.on_time_pct==null?'':pa.on_time_pct+'%'),
  why(pa,sm.gc||{}),
  row(sw.on_time_pct==null?'none':c(sw.on_time_pct),'Transitions between boards',sw.on_time_pct==null?'Measuring…':q(sw.on_time_pct)+' since the board started'+(sw.runs?', '+sw.runs+' sweeps':'')+', slowest '+sw.worst_ms+' ms',sw.on_time_pct==null?'':sw.on_time_pct+'%'),
  row(swt?c(swt.on_time_pct):'none','Last transition test',swt?esc(swt.at)+', '+swt.runs+' sweeps · '+q(swt.on_time_pct)+', slowest '+swt.worst_ms+' ms':'Not run yet',swt?swt.on_time_pct+'%':''),
  row(null,'Panel refresh','Steady and Phone photos are in <a href="/settings#adv">Setup › Advanced</a>',esc(MODES[sm.mode]||sm.mode||'Standard')),
  row(sm.core===false?'warn':sm.core==null?'none':'','A CPU core just for the panel',sm.core===false?'No: it fixes most flicker'+fix(["sudo sed -i '1 s/$/ isolcpus=3/' "+sm.boot+"/cmdline.txt","sudo reboot"]):'Fixes most flicker',sm.core==null?'–':sm.core?'Yes':'No'),
  row(sm.sound_off===false?'warn':sm.sound_off==null?'none':'','Pi sound turned off',sm.sound_off===false?'No: it fights the panel for timing'+fix(['echo "blacklist snd_bcm2835" | sudo tee /etc/modprobe.d/blacklist-rgb-matrix.conf','sudo reboot']):'It would fight the panel for timing',sm.sound_off==null?'–':sm.sound_off?'Yes':'No')].join('')}
/* ---------------- a test card: lit once the Pi says it's on the panel ---------------- */
async function test(b,url,msg){if(b.classList.contains('sending'))return;b.className='k sending';b.lastChild.className='lamp sending';
 const c=new AbortController(),t=setTimeout(()=>c.abort(),4000);let ok=false;try{const r=await fetch(url,{method:'POST',signal:c.signal});ok=r.ok}catch(e){}clearTimeout(t);
 if(ok){b.className='k';b.lastChild.className='lamp on';toast(msg);setTimeout(()=>b.lastChild.className='lamp',20000)}
 else{b.className='k failed';b.lastChild.className='lamp failed';toast(FAIL,true);setTimeout(()=>{b.className='k';b.lastChild.className='lamp'},3000)}}
$('ksmooth').onclick=()=>test($('ksmooth'),'/api/smoothness/test','Smoothness test on the panel: text should glide with no jumps');
$('ksweep').onclick=()=>test($('ksweep'),'/api/transitions/test','Transition test: 20 sweeps, then the result appears here');
/* ---------------- updates ---------------- */
let chosen=null,BUSY=false;
function updates(h){if(BUSY)return;$('uver').textContent='Version '+h.version;const n=(h.backups||[]).length;
 const prev=n?h.backups[0].replace('code-','').replace('.zip',''):'';const pm=h.premium||{};
 if(HADPACK===false&&pm.installed){location.href='/show';return}HADPACK=!!pm.installed;     /* Premium's just arrived: how much of a show? */
 $('usub').textContent='Installed and running'+(h.app_uptime!=null?' for '+dur(h.app_uptime):'')+
 (pm.installed?' · Premium pack '+pm.version:pm.problem?' · '+pm.problem:' · Free (no premium pack)');
 $('rb').disabled=!n;$('rb').textContent=n?'Go back to '+prev:'No earlier version saved yet';$('rbq').textContent='Put '+prev+' back and restart?'}
function pick(f){chosen=f;$('pick').textContent=f.name;$('picks').textContent=(f.size/1048576).toFixed(1)+' MB · chosen from this '+(matchMedia('(pointer:coarse)').matches?'phone':'computer');$('go').disabled=false}
$('file').onchange=()=>{if($('file').files[0])pick($('file').files[0])};
const drop=$('drop');drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};drop.ondragleave=()=>drop.classList.remove('over');
drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');if(e.dataTransfer.files[0])pick(e.dataTransfer.files[0])};
function steps(id,list,ok,running){$(id).innerHTML=list.map((s,i)=>'<li class="'+(i===list.length-1?(running?'now':ok===false?'bad':''):'')+'"><i></i><span>'+esc(s)+'</span></li>').join('')}
let HADPACK=null;
function waitBack(){let n=0;$('busy').textContent='Restarting…';const t=setInterval(()=>{n++;fetch('/api/health',{cache:'no-store'}).then(r=>r.json()).then(h=>{
 clearInterval(t);BUSY=false;$('busy').textContent='Back up and running: version '+h.version+'.';toast('Updated to '+h.version+'. The board carried on.');load();wnLoad(true);$('new').open=true}).catch(()=>{
 $('busy').textContent='Restarting… '+n+' s';if(n>90){clearInterval(t);$('busy').textContent='Taking a while: refresh this page in a minute.'}})},1000)}
$('go').onclick=async()=>{if(!chosen||BUSY||!await atBoard()||BUSY)return;BUSY=true;$('go').disabled=true;$('go').classList.add('sending');$('busy').textContent='Sending the zip…';steps('steps',[],null);
 let poll=setInterval(async()=>{try{const p=await (await fetch('/api/update/progress',{cache:'no-store'})).json();if(p.steps.length){$('busy').textContent='Installing…';steps('steps',p.steps,null,p.busy)}}catch(e){}},500);
 const x=new XMLHttpRequest();x.open('POST','/api/update');x.setRequestHeader('Content-Type','application/zip');
 x.upload.onprogress=e=>{if(e.lengthComputable&&e.loaded<e.total)$('busy').textContent='Sending the zip… '+Math.round(100*e.loaded/e.total)+'%';else $('busy').textContent='Checking the zip…'};
 x.onload=()=>{clearInterval(poll);$('go').classList.remove('sending');let r={};try{r=JSON.parse(x.responseText)}catch(e){r={ok:false,steps:['The board sent back something unexpected.']}}
  steps('steps',r.steps||[],r.ok);if(r.ok)waitBack();else{BUSY=false;$('busy').textContent='Nothing was changed.';$('go').disabled=false}};
 x.onerror=()=>{clearInterval(poll);BUSY=false;$('go').classList.remove('sending');$('go').disabled=false;$('busy').textContent="The upload didn't reach the Pi. Nothing changed."};
 x.send(chosen)};
$('chk').onclick=async()=>{$('chks').textContent='Checking…';try{const r=await (await fetch('/api/update/check',{cache:'no-store'})).json();
 if(!r.ok){$('chks').textContent=r.error||"Couldn't check.";$('avail').style.display='none';return}
 $('chks').textContent=r.text;$('avail').style.display=r.newer?'block':'none';
 if(r.newer){const pk=r.pack&&r.pack.newer;const bn=r.latest!==r.installed&&r.newer&&(!pk||r.latest!==r.installed);
  $('anotes').textContent=((r.notes||'')+(pk&&r.pack.notes?'\n\nPremium pack:\n'+r.pack.notes:'')).slice(0,1600);
  $('gh').textContent='Install '+[bn&&r.latest!==r.installed?r.latest:'',pk?'premium pack '+r.pack.latest:''].filter(Boolean).join(' and ');$('gh').dataset.v=''}}
 catch(e){$('chks').textContent="Couldn't reach the board."}};
$('gh').onclick=()=>{if(BUSY)return;BUSY=true;$('gh').disabled=true;$('busy').textContent='Downloading…';steps('steps',[],null);
 const poll=setInterval(async()=>{try{const p=await (await fetch('/api/update/progress',{cache:'no-store'})).json();if(p.steps.length){$('busy').textContent='Installing…';steps('steps',p.steps,null,p.busy)}}catch(e){}},500);
 fetch('/api/update/github',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})}).then(r=>r.json())
 .then(r=>{clearInterval(poll);steps('steps',r.steps||[],r.ok);if(r.ok)waitBack();else{BUSY=false;$('gh').disabled=false;$('busy').textContent='Nothing was changed.'}})
 .catch(()=>{clearInterval(poll);BUSY=false;$('gh').disabled=false;$('busy').textContent="Lost touch with the board: refresh this page in a minute."})};
$('rb').onclick=()=>$('rbc').classList.add('show');$('rbn').onclick=()=>$('rbc').classList.remove('show');
$('rby').onclick=async()=>{$('rbc').classList.remove('show');if(BUSY||!await atBoard())return;BUSY=true;fetch('/api/update/restore',{method:'POST'}).then(r=>r.json()).then(r=>{steps('rsteps',r.steps,r.ok);if(r.ok)waitBack();else BUSY=false})
 .catch(()=>{BUSY=false;toast(FAIL,true)})};
$('bkdl').onclick=async e=>{e.preventDefault();if(await atBoard())location.href='/backup.zip'};
let bchosen=null;$('bfile').onchange=e=>{bchosen=e.target.files[0]||null;$('bpick').textContent=bchosen?bchosen.name:'Choose a backup to restore';$('bgo').disabled=!bchosen};
$('bgo').onclick=()=>{if(bchosen&&!BUSY)$('bgc').classList.add('show')};$('bgn').onclick=()=>$('bgc').classList.remove('show');
$('bgy').onclick=async()=>{$('bgc').classList.remove('show');if(!bchosen||BUSY||!await atBoard())return;
 BUSY=true;$('bgo').disabled=true;$('bbusy').textContent='Sending the backup…';
 const x=new XMLHttpRequest();x.open('POST','/api/backup/restore');x.setRequestHeader('Content-Type','application/zip');
 x.onload=()=>{let r={};try{r=JSON.parse(x.responseText)}catch(e){r={ok:false,steps:['The board sent back something unexpected.']}}
  steps('bsteps',r.steps||[],r.ok);if(r.ok){$('bbusy').textContent='Restarting…';setTimeout(()=>location.reload(),15000)}else{BUSY=false;$('bbusy').textContent='Nothing was changed.';$('bgo').disabled=false}};
 x.onerror=()=>{BUSY=false;$('bgo').disabled=false;$('bbusy').textContent="The upload didn't reach the Pi. Nothing changed."};x.send(bchosen)};
function md1(t){return esc(t).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>')}
function wnLoad(markSeen){fetch('/api/whatsnew').then(r=>r.json()).then(w=>{
 $('wn').innerHTML=(w.notes||[]).map(n=>'<div class="wn"><h3>'+md1(n.title)+' <small>'+md1(n.version)+'</small>'+(n.new?'<span class="tag">New</span>':'')+'</h3><ul>'+n.lines.map(l=>'<li>'+md1(l)+'</li>').join('')+'</ul></div>').join('')||'<p class="note">Nothing yet.</p>';
 if(markSeen&&(w.unseen||[]).length)fetch('/api/whatsnew/seen',{method:'POST'})}).catch(()=>{})}
$('new').addEventListener('toggle',()=>{if($('new').open)wnLoad(true)});
/* ---------------- restarts ---------------- */
let RSK='';function askRs(k){RSK=k;$('rsq').textContent=k==='rp'?"Restart the whole Pi? It's back in about a minute.":"Restart the scoreboard? It's back in about 10 seconds.";
 $('rsy').textContent=k==='rp'?'Yes, restart the Pi':'Yes, restart';$('rsc').classList.add('show');$('rsn').focus()}
$('krs').onclick=()=>askRs('rs');$('krp').onclick=()=>askRs('rp');$('rsn').onclick=()=>$('rsc').classList.remove('show');
$('rsy').onclick=async()=>{$('rsc').classList.remove('show');if(!await atBoard())return;fetch(RSK==='rp'?'/api/reboot':'/api/restart',{method:'POST'}).then(r=>{if(!r.ok)throw 0;
 $('rmsg').textContent=RSK==='rp'?'Restarting the Pi… this page reconnects by itself.':'Restarting… back in about 10 seconds.'}).catch(()=>toast(FAIL,true))};
/* ---------------- what the board showed ---------------- */
let fday='';function fsel(d){fday=d;flight()}
function fdur(s){return s==null?'–':s<90?Math.round(s)+' s':dur(s)}
function flight(){fetch('/api/flight'+(fday?'?day='+fday:'')).then(r=>r.json()).then(f=>{const F=$('flight'),s=f.summary||{};
 if(f.enabled===false){F.innerHTML='<p class="note">The flight recorder is switched off (flight: enabled in config.yaml).</p>';return}
 const days=f.days||[];if(!fday)fday=s.day;
 let h='<div class="rows"><div class="r"><span class="l"><b>Day</b></span><select aria-label="Day" onchange="fsel(this.value)">'+(days.length?days:[s.day]).map(d=>'<option'+(d==s.day?' selected':'')+'>'+esc(d)+'</option>').join('')+'</select></div>';
 if(!s.scenes){F.innerHTML=h+'</div><p class="note">Nothing logged for this day yet. The board logs everything it shows from now on.</p>';return}
 h+=row(null,'On screen',s.scenes+' scenes','<span class="ink">'+fdur(s.on_screen)+'</span>')+
  row(null,'Shown again within 10 minutes',s.repeat_examples.length?s.repeat_examples.map(x=>esc(x[0])+' '+x[1]+'×').join(', '):'Boards, live rounds and Director spots','<span class="ink">'+s.repeats+'</span>')+
  row(null,'Banners over a board',null,'<span class="ink">'+s.banners+'</span>')+row(null,'Corner badges in your game',null,'<span class="ink">'+s.corner_bugs+'</span>')+
  row(null,'Boards skipped by the Director',null,'<span class="ink">'+s.skips+'</span>')+row(null,'Shown with out-of-date data',null,'<span class="ink">'+fdur(s.stale_secs)+'</span>')+
  row(null,'Director decisions',null,'<span class="ink">'+s.decisions+'</span>')+'</div>';
 h+='<p class="note" style="margin-top:14px">Where the time went</p><div class="rows">'+s.sources.map(x=>'<div class="r"><span class="l"><b style="font-weight:500">'+esc(x.label)+'</b>'+(x.pct!=null?'<div class="bar"><i style="width:'+Math.max(1,x.pct)+'%"></i></div>':'')+'</span><span class="v">'+fdur(x.secs)+(x.pct!=null?' · '+x.pct+'%':'')+'</span></div>').join('')+'</div>';
 h+='<p class="note" style="margin-top:14px">Most time on screen</p><div class="rows">'+s.top.map(x=>row(null,esc(x.name),null,fdur(x.secs)+' · '+x.shows+'×')).join('')+'</div>';
 const PW={board:'its board',spot:'spots',break:'breaks',split:'split'},G=s.games||[];
 if(G.length)h+='<p class="note" style="margin-top:14px">Live games with the most time</p><div class="rows">'+G.map(x=>row(null,esc(x.name),Object.keys(x.paths).map(k=>(PW[k]||esc(k))+' '+x.paths[k]+'×').join(' · ')+' · best score '+x.best,fdur(x.secs))).join('')+'</div>';
 h+='<p class="note">The download is the last 7 days as a spreadsheet; kept '+f.keep+' days on the Pi.</p>';F.innerHTML=h}).catch(()=>{})}
/* ---------------- match recordings ---------------- */
function kb(k){return k>=1024?(k/1024).toFixed(1)+' MB':k+' KB'}
function recs(){fetch('/api/recorder').then(r=>r.json()).then(d=>{const R=$('recs'),B=$('recbtn'),fs=d.files||[];
 sumy('rec',d.recording?'':'none',d.enabled===false?'Switched off':d.recording?'Recording now'+(d.label?': '+d.label:''):fs.length?fs.length+' kept':'None yet');
 if(d.enabled===false){R.innerHTML='<p class="note">Switched off (recorder: enabled in config.yaml).</p>';B.innerHTML='';return}
 R.innerHTML=(d.recording?row('','Recording now',esc(d.label||'')):'')+(fs.length?fs.map(f=>'<div class="r"><span class="l"><a href="/recordings/'+encodeURIComponent(f.name)+'" style="display:inline-flex;align-items:center;min-height:44px">'+esc(f.name)+'</a></span><span class="v">'+kb(f.kb)+(f.recording?' · recording':'')+'</span></div>').join('')+
  row(null,fs.length+' kept',null,kb(fs.reduce((a,f)=>a+f.kb,0))):'<p class="note">No recordings yet. The next one starts about 15 minutes before one of your teams kicks off.</p>');
 B.innerHTML=d.manual_until?'<button onclick="recset(0)">Stop recording</button>'+((d.wide||[]).length?'<span class="note" style="margin:0 0 0 8px">Reading '+esc(d.wide.join(', '))+': '+(d.wide_live||0)+' live</span>':''):
  '<button onclick="recset(3)">Record the next 3 hours</button><button onclick="recset(4,1)">Record US sports, 4 hours</button>'}).catch(()=>{})}
function recset(h,us){fetch('/api/recorder?hours='+h+(us?'&us=1':''),{method:'POST'}).then(r=>{if(!r.ok)return r.text().then(t=>toast(t,true));recs()}).catch(()=>toast(FAIL,true))}
/* ---------------- start ---------------- */
const base=location.origin;[['u1','/api/message'],['u2','/api/next'],['u3','/api/screen?on=0'],['u4','/api/screen?on=1'],['u5','/api/brightness?value=40']].forEach(([i,p])=>$(i).textContent=base+p);
function onHash(){const h=location.hash.slice(1);
 if(h==='new'){tab('updates');$('new').open=true;setTimeout(()=>$('new').scrollIntoView({block:'start'}),300);return true}
 if(h==='update'){tab('updates');return true}
 if(h==='backup'){tab('status');$('bk-f').open=true;setTimeout(()=>$('bk-f').scrollIntoView({block:'start'}),300);return false}
 tab(h);if(TABS.includes(h))scrollTo(0,0);return false}
window.addEventListener('hashchange',onHash);
if(!onHash()||location.hash==='#update')wnLoad(false);
let PMT=0;function prem(p){if(!p||!p.available){$('prem').style.display='none';return}$('prem').style.display='';if(p.join)$('pmj').href=p.join;
 const w=p.state==='waiting';$('pmcode').style.display=w?'':'none';$('pmx').style.display=w?'':'none';
 $('pmgo').style.display=!w&&!p.linked?'':'none';$('pmun').style.display=p.linked&&!w?'':'none';$('pmin').style.display=p.linked&&!p.pack&&!w?'':'none';
 const pz=!!(p.linked&&p.membership&&p.membership.paused);$('pmpz').style.display=pz?'':'none';
 const on=p.linked&&p.membership&&p.membership.owner_note;$('pmon').style.display=on?'':'none';$('pmon').textContent=on||'';
 if(pz){$('pmless').checked=!!p.membership.less;if(p.join)$('pmj2').href=p.join}
 $('pmt').textContent=p.linked?(pz?'Premium updates paused':'Unlocked'):'Not unlocked';
 $('pms').textContent=pz?'Membership ended'+(p.pack?' · Premium pack '+p.pack+' still installed and working':''):p.linked?(p.pack?'Premium pack '+p.pack+' installed · updates come with Check for updates':'Linked to your membership · install the pack below'):(p.message||'Free version');
 if(w){if($('pmc').textContent!==p.code){$('pmc').textContent=p.code;$('pmqr').src='/api/premium/qr.png?c='+encodeURIComponent(p.code)}
  $('pmurl').textContent=(p.url||'').replace(/^https?:\/\//,'');clearTimeout(PMT);PMT=setTimeout(premLoad,3000)}}
function premLoad(){fetch('/api/premium',{cache:'no-store'}).then(r=>r.json()).then(prem).catch(()=>{})}
function premPost(u,again){return fetch(u,{method:'POST'}).then(r=>r.json()).then(async p=>{if(p.code===true){if(!again&&await atBoard())return premPost(u,true);return}if(p.ok===false)toast(p.error,true);prem(p)}).catch(()=>toast(FAIL,true))}
$('pmgo').onclick=()=>premPost('/api/premium/link');       /* (linked already: the board asks for the code, below) */
$('pmless').onchange=()=>premPost('/api/premium/remind?less='+($('pmless').checked?1:0));$('pmx').onclick=()=>premPost('/api/premium/cancel');
$('pmun').onclick=()=>$('pmuc').classList.add('show');$('pmun2').onclick=()=>$('pmuc').classList.remove('show');
$('pmuy').onclick=()=>{$('pmuc').classList.remove('show');premPost('/api/premium/unlink')};
$('pmin').onclick=()=>{if(BUSY)return;BUSY=true;$('pmin').disabled=true;tab('updates');$('update').scrollIntoView({block:'start'});$('busy').textContent='Downloading…';steps('steps',[],null);
 const poll=setInterval(async()=>{try{const p=await (await fetch('/api/update/progress',{cache:'no-store'})).json();if(p.steps.length){$('busy').textContent='Installing…';steps('steps',p.steps,null,p.busy)}}catch(e){}},500);
 fetch('/api/update/github',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({premium:true})}).then(r=>r.json())
 .then(r=>{clearInterval(poll);steps('steps',r.steps||[],r.ok);if(r.ok)waitBack();else{BUSY=false;$('pmin').disabled=false;$('busy').textContent='Nothing was changed.'}})
 .catch(()=>{clearInterval(poll);BUSY=false;$('pmin').disabled=false;$('busy').textContent="Lost touch with the board: refresh this page in a minute."})};
premLoad();
load();setInterval(()=>{if(!document.hidden)load()},10000);flight();setInterval(()=>{if(!document.hidden)flight()},60000);recs();setInterval(()=>{if(!document.hidden)recs()},30000);
$('supb').onclick=async()=>{const b=$('supb');b.disabled=true;b.textContent='Getting it…';
 try{const j=await (await fetch('/api/support',{cache:'no-store'})).json();$('supt').value=j.text||'';$('supw').hidden=false;
  $('supd').href=URL.createObjectURL(new Blob([j.text||''],{type:'text/plain'}));b.textContent='Get it again'}
 catch(e){b.textContent='Couldn\'t get it - try again'}finally{b.disabled=false}};
$('supc').onclick=async()=>{const t=$('supt');try{await navigator.clipboard.writeText(t.value);$('supc').textContent='Copied'}
 catch(e){t.focus();t.select();document.execCommand&&document.execCommand('copy');$('supc').textContent='Copied'}
 setTimeout(()=>{$('supc').textContent='Copy'},2000)};
</script></body></html>"""
