# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Update and Health pages for the control site, plus the phone home-screen bits and the look every page
shares (the 2026 control-site design, step 1: tokens, type, the mobile baseline and the three places)."""

# goes in every page's <head>: lets the control site be added to a phone's home
# screen as an app with its own icon, full screen, no browser bars
APP_HEAD = """<link rel="manifest" href="/manifest.webmanifest">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="icon" type="image/png" href="/icon-192.png">
<link rel="preload" href="/fonts/plus-jakarta-sans-latin.woff2?v=5.3.0" as="font" type="font/woff2" crossorigin>
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Scoreboard">
<meta name="color-scheme" content="dark">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#000000">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#000000">
<script>/* a board with a PIN: back to the PIN page if this device isn't remembered any more */
(()=>{const f=window.fetch;window.fetch=(...a)=>f(...a).then(r=>{if(r.status===401&&!location.pathname.startsWith('/login'))
 r.clone().json().then(j=>{if(j&&j.locked)location.href='/login?next='+encodeURIComponent(location.pathname)}).catch(()=>{});return r})})()</script>"""

# Three places, named after jobs (now, rules, trust); pages that belong together share a place and get
# a row of sub-tabs. The Guide sits behind the ? in the masthead (search takes over in step 3).
NAV_GROUPS = [
    ("Home", "/", [("/", "Home"), ("/oncall", "On a call"), ("/scenes", "Scenes"), ("/play", "Games"), ("/bins", "Bins"),
                    ("/almanac", "Almanac"), ("/collection", "Collection")]),
    # Setup is one page of eight groups (step 3); these open from its groups, one level down, and show "‹ Setup"
    ("Setup", "/settings", [("/settings", "Setup"), ("/show", "Your show"), ("/setup", "Run setup"), ("/wifi", "Wi-Fi"), ("/colours", "Colours and tests"),
                            ("/crests", "Crests"), ("/gallery", "Gallery")]),
    ("Health", "/health", [("/health", "Health")]),
]
GUIDE = "/guide"
SEARCH_ICON = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
               'stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.5-3.5">'
               '</path></svg>')


def nav(path: str = "") -> str:
    """The masthead: the mark, the three places (a bottom bar on a phone, tabs above 600 px) and search
    (which replaced the Guide's ?, brief 7.1); then this place's sub-tabs. Setup has none of its own: its
    pages one level down get a way back instead."""
    top, sub = [], ""
    path = {"/quiz": "/play"}.get(path, path)                # (Quiz night opens from Home › Games)
    for label, href, pages in NAV_GROUPS:
        here = path == href or any(path == h for h, _ in pages)
        top.append('<a href="%s"%s>%s</a>' % (href, ' class="on" aria-current="page"' if here else "", label))
        if here and label == "Setup":
            if path != href:
                sub = '<nav class="subnav" aria-label="Setup pages"><a href="/settings">‹ Setup</a>%s</nav>' % "".join(
                    '<a href="%s" class="on" aria-current="page">%s</a>' % (h, t) for h, t in pages if h == path)
        elif here and len(pages) > 1:
            sub = '<nav class="subnav" aria-label="%s pages">%s</nav>' % (label, "".join(
                '<a href="%s"%s>%s</a>' % (h, ' class="on" aria-current="page"' if h == path else "", t)
                for h, t in pages))
    return ('<header class="mast"><a class="mark" href="/">Scoreboard</a>'
            '<nav class="tabs" aria-label="Main">' + "".join(top) + '</nav><span class="msp"></span>'
            '<a class="stat" id="stat" href="/health" aria-label="Health: checking"><i aria-hidden="true"></i>'
            '<span id="statw">Pi</span></a>'
            '<button class="srch" type="button" onclick="sbOpen()" aria-label="Search boards, settings and help" '
            'aria-keyshortcuts="/">' + SEARCH_ICON + '<span class="sl">Search boards, settings, help</span><kbd>/</kbd>'
            '</button></header>' + sub + SEARCH_HTML)



# The fonts: Plus Jakarta Sans, self-hosted (never Google's CDN: the page has to work on the LAN and over
# Tailscale with no internet). OFL 1.1, licence in static/fonts/OFL-PlusJakartaSans.txt.
FONT_V = "5.3.0"            # the Fontsource release the files came from; changing it busts the year-long cache
FONT_CSS = """@font-face{font-family:'Plus Jakarta Sans';font-style:normal;font-weight:200 800;font-display:swap;
 src:url(/fonts/plus-jakarta-sans-latin.woff2?v=%(v)s) format('woff2');
 unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'Plus Jakarta Sans';font-style:normal;font-weight:200 800;font-display:swap;
 src:url(/fonts/plus-jakarta-sans-latin-ext.woff2?v=%(v)s) format('woff2');
 unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
""" % {"v": FONT_V}
FONT_FILES = ("plus-jakarta-sans-latin.woff2", "plus-jakarta-sans-latin-ext.woff2")

# Colour tokens (brief 6.3): the same names and meanings as design.py; contrast on #000 in brackets.
# The older pages' own variable names point at them, so every page shares one palette.
TOKENS_CSS = """:root{color-scheme:dark;
 --bg:#000000;--s1:#0C0C0E;--s2:#16161A;--s3:#202026;--rule:#232327;--rule2:#3A3A41;--edge:#6E6E76;
 --ink:#F4F4F2;--t2:#A3A3AB;--t3:#8B8B94;
 --you:#F5F01E;--live:#28DC5A;--against:#FF5A4D;--warn:#F0A63A;--honour:#FFA014;--draw:#8E8E96;
 --ui:'Plus Jakarta Sans',system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
 --out:cubic-bezier(.23,1,.32,1);--drawer:cubic-bezier(.32,.72,0,1);
 --card:var(--s1);--line:var(--rule);--text:var(--ink);--dim:var(--t3);--accent:var(--live);--bad:var(--against);--link:var(--ink)}
"""

# The mobile baseline and the element defaults (brief 6.5 to 6.8). Spacing scale 4 8 12 16 24 32 48 56.
BASELINE_CSS = """html{background:var(--bg);-webkit-text-size-adjust:100%;text-size-adjust:100%;overscroll-behavior-y:contain}
body{background:var(--bg);color:var(--ink);font-family:var(--ui);font-size:15px;line-height:1.45;
 margin:0 auto;max-width:760px;min-height:100dvh;
 padding:0 max(16px,env(safe-area-inset-right)) calc(96px + env(safe-area-inset-bottom)) max(16px,env(safe-area-inset-left))}
*{-webkit-tap-highlight-color:transparent}
::selection{background:var(--ink);color:#000}
h1{font-size:28px;font-weight:700;letter-spacing:-.03em;line-height:1.1;margin:8px 0 12px}
h2{font-size:15px;font-weight:700;letter-spacing:-.01em;line-height:1.3;text-transform:none;color:var(--ink);margin:24px 0 8px}
a{color:var(--ink);text-underline-offset:3px}
small,.dim{color:var(--t3);font-size:13px}
.n,.v,time{font-variant-numeric:tabular-nums}
:focus-visible{outline:2px solid var(--ink);outline-offset:3px}
input:focus-visible,select:focus-visible,textarea:focus-visible{outline-offset:1px}
button,a,label,select,summary,input[type=range],input[type=checkbox]{touch-action:manipulation}
button{font:inherit;font-size:15px;font-weight:600;line-height:1.2;color:var(--ink);background:var(--s1);
 border:1px solid var(--rule2);border-radius:10px;min-height:44px;padding:10px 14px;cursor:pointer;
 transition:transform .12s var(--out),background-color .15s ease,border-color .15s ease;-webkit-user-select:none;user-select:none}
button:active{transform:scale(.97)}
button.go{background:var(--ink);border-color:var(--ink);color:#000;font-weight:700}
button.bad{color:var(--against);border-color:#5A2A27;background:var(--s1)}
button:disabled{opacity:.45;cursor:default;transform:none}
input,select,textarea{font:inherit;font-size:16px;color:var(--ink);background:var(--s1);border:1px solid var(--rule2);border-radius:10px}
input[type=text],input[type=search],input[type=number],input[type=password],input[type=time],input:not([type]),select{min-height:44px;padding:9px 12px}
input::placeholder,textarea::placeholder{color:var(--t3)}
input[type=range]{accent-color:var(--ink);min-height:44px;background:none;border:0;padding:0}
input[type=date],input[type=file]{min-height:44px;padding:8px 12px}
summary{min-height:44px;padding:10px 0;cursor:pointer}
a.more,a.dl,a.go{display:inline-flex;align-items:center;min-height:44px}
input[type=checkbox],input[type=radio]{accent-color:var(--live);width:20px;height:20px}
@media (hover:hover) and (pointer:fine){button:not(:disabled):hover{background:var(--s2);border-color:#5A5A62}
 button.go:not(:disabled):hover{background:#FFFFFF}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;
 transition-property:color,background-color,border-color,opacity!important;scroll-behavior:auto!important}
 button:active{transform:none}}
"""

# The masthead and the three places: a bottom bar under 600 px (thumb reach), tabs in the masthead above.
MAST_CSS = """.mast{display:flex;align-items:center;gap:8px;min-height:56px;margin:0 0 8px;
 padding-top:env(safe-area-inset-top)}
.mast .mark{font-weight:700;font-size:19px;letter-spacing:-.02em;color:var(--ink);text-decoration:none;
 min-height:44px;display:flex;align-items:center}
.mast .msp{flex:1}
.mast .help{width:44px;height:44px;border-radius:50%;display:grid;place-items:center;text-decoration:none;color:var(--t2)}
.mast .help span{width:26px;height:26px;border-radius:50%;border:1.5px solid var(--edge);display:grid;place-items:center;
 font-size:14px;font-weight:700;line-height:1}
.mast .help.on{color:var(--ink)}.mast .help.on span{border-color:var(--ink)}
.tabs{display:flex}
.tabs a{position:relative;display:flex;align-items:center;justify-content:center;text-decoration:none;color:var(--t3);
 font-weight:700;font-size:15px;min-height:44px}
.tabs a.on{color:var(--ink)}
.subnav{display:flex;gap:20px;overflow-x:auto;scrollbar-width:none;margin:0 -16px 16px;padding:0 16px;
 border-bottom:1px solid var(--rule);overscroll-behavior-x:contain}
.subnav::-webkit-scrollbar{display:none}
.subnav a{flex:none;display:flex;align-items:center;min-height:44px;color:var(--t2);text-decoration:none;font-size:14px;
 font-weight:600;border-bottom:2px solid transparent;margin-bottom:-1px;white-space:nowrap}
.subnav a.on{color:var(--ink);border-bottom-color:var(--ink)}
@media (max-width:599px){
 .tabs{position:fixed;z-index:50;left:0;right:0;bottom:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));
  background:var(--bg);border-top:1px solid var(--rule);padding:6px 8px calc(6px + env(safe-area-inset-bottom))}
 .tabs a{min-height:52px;font-size:13px}
 .tabs a.on::before{content:"";position:absolute;left:30%;right:30%;top:-7px;height:2px;background:var(--ink)}}
@media (min-width:600px){
 body{padding-bottom:48px}
 .mast{gap:20px;border-bottom:1px solid var(--rule);margin:0 -16px 16px;padding-left:16px;padding-right:16px;min-height:64px}
 .tabs{gap:4px;align-self:stretch}
 .tabs a{padding:0 14px}
 .tabs a.on::after{content:"";position:absolute;left:14px;right:14px;bottom:-1px;height:2px;background:var(--ink)}
 .subnav{margin-top:-8px}}
@media (hover:hover) and (pointer:fine){.tabs a:hover,.subnav a:hover,.mast .help:hover{color:var(--ink)}}
/* the status lamp: every page, opens Health (step 4) */
.mast .stat{display:flex;align-items:center;gap:7px;min-height:44px;padding:0 6px;color:var(--t2);font-size:13px;text-decoration:none;white-space:nowrap}
.mast .stat i{width:8px;height:8px;border-radius:50%;background:var(--live)}
.mast .stat.lv-warn i{background:var(--warn)}.mast .stat.lv-fail i{background:var(--against)}
.mast .stat.lv-warn,.mast .stat.lv-fail{color:var(--ink)}
.mast .stat.lv-down i{background:transparent;box-shadow:inset 0 0 0 1.5px var(--against)}
@media (hover:hover) and (pointer:fine){.mast .stat:hover{color:var(--ink)}}
"""

SEARCH_CSS = r"""
/* search (step 3): the masthead's search key, and the sheet / palette it opens */
.mast .srch{display:flex;align-items:center;gap:10px;min-height:44px;min-width:44px;padding:0 10px;border-radius:10px;
 border:1px solid transparent;background:none;color:var(--t2);font-size:14px;font-weight:500}
.mast .srch svg{flex:none}
.mast .srch .sl,.mast .srch kbd{display:none}
.mast .srch kbd{font:inherit;font-size:12px;font-weight:700;color:var(--t3);border:1px solid var(--rule2);border-radius:5px;
 padding:0 6px;line-height:18px}
@media (min-width:1024px){.mast .srch{border-color:var(--rule2);width:300px;justify-content:flex-start}
 .mast .srch .sl{display:inline;flex:1;text-align:left}.mast .srch kbd{display:inline}}
html.sbopen,html.sbopen body{overflow:hidden}
.sb{position:fixed;inset:0;z-index:90;background:rgba(0,0,0,.72)}
.sb[hidden]{display:none!important}
.sbbox{position:absolute;inset:0;display:flex;flex-direction:column;background:var(--bg);
 padding:env(safe-area-inset-top) 0 env(safe-area-inset-bottom)}
.sbtop{display:flex;align-items:center;gap:10px;padding:8px 16px;border-bottom:1px solid var(--rule)}
.sbtop svg{color:var(--t2);flex:none}
.sbtop input{flex:1;min-width:0;border:0;background:none;color:var(--ink);font:inherit;font-size:18px;font-weight:500;
 min-height:48px;padding:0;outline:none;box-shadow:none}
.sbtop input::placeholder{color:var(--t3)}
.sbtop input::-webkit-search-cancel-button{display:none}
.sbx{border:0;background:none;color:var(--t2);font-weight:600;font-size:15px;min-height:44px;padding:0 4px}
.sbmain{flex:1;min-height:0;display:flex}
.sbres{flex:1;min-width:0;overflow:auto;overscroll-behavior:contain;padding:4px 16px 24px}
.sbdet{display:none}
.sbh{display:flex;align-items:center;gap:8px;margin:18px 0 4px;font-size:13px;font-weight:700;color:var(--t2)}
.sbh i{font-style:normal;font-weight:600;color:var(--t3)}
.sbit{display:flex;align-items:center;gap:12px;min-height:60px;padding:6px 8px;margin:0 -8px;border-radius:10px;
 border-top:1px solid var(--rule)}
.sbh+.sbit{border-top:0}
.sbit.sel{background:var(--s2);border-top-color:transparent}
.sbit.sel+.sbit{border-top-color:transparent}
.sbit .ic{width:36px;height:36px;border-radius:9px;background:var(--s2);display:grid;place-items:center;color:var(--ink);flex:none}
.sbit.sel .ic{background:var(--s3)}
.sbit .tx{flex:1;min-width:0;display:block;text-align:left;border:0;background:none;color:inherit;font:inherit;padding:0;min-height:44px;
 display:flex;flex-direction:column;justify-content:center;cursor:pointer}
.sbit .tx b{font-weight:600;font-size:15px;line-height:1.25}
.sbit .tx b mark{background:none;color:var(--ink);text-decoration:underline;text-decoration-color:var(--you);text-underline-offset:3px;text-decoration-thickness:2px}
.sbit .tx small{display:block;font-size:13px;color:var(--t3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sbit .v{font-size:14px;color:var(--t2);white-space:nowrap;max-width:40%;overflow:hidden;text-overflow:ellipsis}
.sbit .sgo{position:relative;min-height:44px;padding:0 26px 0 14px;border-radius:999px;font-size:13px;font-weight:600;white-space:nowrap;flex:none}
.sbit .sgo .lamp{position:absolute;top:50%;right:11px;margin-top:-4px;width:8px;height:8px;border-radius:50%;box-shadow:inset 0 0 0 1.5px var(--edge)}
.sbit .sgo.sending{border-style:dashed}.sbit .sgo.failed{border-color:var(--against)}
.lamp.sending{box-shadow:inset 0 0 0 1.5px var(--warn)!important}
.lamp.on{background:var(--live);box-shadow:0 0 0 3px rgba(40,220,90,.18)!important}
.lamp.failed{background:var(--against);box-shadow:none!important}
.sbsw{position:relative;width:52px;height:44px;min-height:44px;border:0;background:none;flex:none;padding:0;border-radius:999px}
.sbsw::before{content:"";position:absolute;left:2px;top:8px;width:48px;height:28px;border-radius:999px;background:var(--s3)}
.sbsw::after{content:"";position:absolute;top:11px;left:5px;width:22px;height:22px;border-radius:50%;background:#C9C9C4;transition:transform .2s var(--out)}
.sbsw.on::before{background:var(--live)}.sbsw.on::after{transform:translateX(20px);background:#fff}
.sbsw.sending::before{box-shadow:0 0 0 1.5px var(--warn)}
@media (hover:hover) and (pointer:fine){button.sbsw:not(:disabled):hover{background:none}}
.sbchev{color:var(--edge);flex:none}
.sbempty{padding:20px 0;color:var(--t2);font-size:15px}
.sbempty b{display:block;color:var(--ink);font-size:17px;margin-bottom:4px}
.sbchips{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
.sbchips button{min-height:40px;padding:0 14px;border-radius:999px;font-size:14px;font-weight:600}
.sbmore{display:inline-flex;align-items:center;min-height:44px;color:var(--t2);font-size:14px;font-weight:600}
.sbread .back{border:0;background:none;color:var(--t2);font-weight:600;min-height:44px;padding:0;display:flex;align-items:center;gap:4px}
.sbread .kick{margin:8px 0 0;font-size:12px;font-weight:700;color:var(--t2)}
.sbread h3{margin:2px 0 0;font-size:22px;font-weight:700;letter-spacing:-.02em;line-height:1.2}
.sbread p{margin:12px 0 0;color:#D4D4D0;font-size:15px;line-height:1.55}
.sbread a.btn{display:inline-flex;align-items:center;min-height:44px;margin-top:18px;padding:0 16px;border-radius:10px;
 border:1px solid var(--rule2);color:var(--ink);font-weight:600;text-decoration:none}
.sbfoot{display:none}
.sbpv canvas{display:block;width:100%;aspect-ratio:4/1;background:#000;border-radius:2px}
#sbt{position:fixed;z-index:95;left:16px;right:16px;bottom:calc(16px + env(safe-area-inset-bottom));display:none;align-items:center;
 min-height:48px;padding:8px 16px;border-radius:12px;background:var(--s2);border:1px solid var(--rule2);font-weight:600;font-size:14px;
 box-shadow:0 12px 32px rgba(0,0,0,.6)}
#sbt.show{display:flex}#sbt.bad{border-color:var(--against)}
@media (min-width:700px){
 .sbbox{position:relative;inset:auto;margin:9vh auto 0;width:min(680px,calc(100% - 48px));max-height:78vh;border:1px solid var(--rule2);
  border-radius:16px;background:var(--s1);box-shadow:0 30px 80px rgba(0,0,0,.7);padding:0;overflow:hidden}
 .sbtop{padding:8px 18px}.sbres{padding:4px 18px 18px}
 .sbx{font-size:13px}
 .sbfoot{display:flex;gap:16px;align-items:center;padding:10px 18px;border-top:1px solid var(--rule);font-size:12px;color:var(--t3)}
 .sbfoot kbd{font:inherit;font-weight:700;color:var(--t2);border:1px solid var(--rule2);border-radius:5px;padding:0 5px;margin-right:4px}
 #sbt{left:auto;right:32px;bottom:28px;max-width:440px}}
@media (min-width:1024px){
 .sbbox{width:min(960px,calc(100% - 64px))}
 .sbdet{display:block;width:44%;flex:none;border-left:1px solid var(--rule);overflow:auto;padding:18px 20px}
 .sbdet .kick{margin:0;font-size:12px;font-weight:700;color:var(--t2)}
 .sbdet h3{margin:4px 0 10px;font-size:20px;font-weight:700;letter-spacing:-.02em;line-height:1.2}
 .sbdet p{margin:10px 0 0;color:#D4D4D0;font-size:14px;line-height:1.55}
 .sbdet .sbpv{margin-top:6px}}
@media (hover:hover) and (pointer:fine){.mast .srch:hover{color:var(--ink);border-color:var(--edge)}.sbit:hover{background:var(--s2)}}
"""

LEDDOTS_JS = r"""/* LedDots: a board's own frame drawn as the panel shows it - dots, unlit ones faint, a little glow (Home,
   Setup, the Gallery and search all draw frames this way). */
window.LedDots=(function(){const REDUCE=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
 async function load(url){const r=await fetch(url,{cache:'no-store'});if(!r.ok)throw new Error(r.status);const b=await createImageBitmap(await r.blob());
  const c=document.createElement('canvas');c.width=b.width;c.height=b.height;const x=c.getContext('2d');x.drawImage(b,0,0);return {w:b.width,h:b.height,d:x.getImageData(0,0,b.width,b.height).data}}
 function draw(cv,f,k){if(!f)return;const r=cv.getBoundingClientRect();if(!r.width)return;cv.style.aspectRatio=f.w+'/'+f.h;
  const dpr=Math.min(window.devicePixelRatio||1,2),W=Math.round(r.width*dpr),H=Math.round(W*f.h/f.w);if(cv.width!==W||cv.height!==H){cv.width=W;cv.height=H}
  const o=document.createElement('canvas');o.width=W;o.height=H;const x=o.getContext('2d'),p=W/f.w,rad=p*.4;k=k==null?1:k;
  x.fillStyle='rgba(255,255,255,0.05)';x.beginPath();for(let yy=0;yy<f.h;yy++)for(let xx=0;xx<f.w;xx++){const cx=(xx+.5)*p,cy=(yy+.5)*p;x.moveTo(cx+rad*.8,cy);x.arc(cx,cy,rad*.8,0,6.2832)}x.fill();
  for(let yy=0;yy<f.h;yy++)for(let xx=0;xx<f.w;xx++){const j=(yy*f.w+xx)*4,R=f.d[j],G=f.d[j+1],B=f.d[j+2];if(R+G+B<24)continue;
   x.fillStyle='rgb('+(R*k|0)+','+(G*k|0)+','+(B*k|0)+')';x.beginPath();x.arc((xx+.5)*p,(yy+.5)*p,rad,0,6.2832);x.fill()}
  const g=cv.getContext('2d');g.fillStyle='#000';g.fillRect(0,0,W,H);g.drawImage(o,0,0);
  if(!REDUCE){g.globalCompositeOperation='lighter';g.globalAlpha=.24;g.filter='blur('+(p*1.1).toFixed(2)+'px)';g.drawImage(o,0,0);g.filter='none';g.globalAlpha=1;g.globalCompositeOperation='source-over'}}
 return {load,draw}})();"""

SEARCH_HTML = r"""<div class="sb" id="sb" hidden><div class="sbbox" role="dialog" aria-modal="true" aria-label="Search">
<div class="sbtop"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.5-3.5"></path></svg>
<input id="sbq" type="search" placeholder="Search boards, settings, help" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="go" role="combobox" aria-expanded="true" aria-controls="sbres" aria-label="Search boards, settings and help">
<button class="sbx" id="sbx" type="button">Cancel</button></div>
<div class="sbmain"><div class="sbres" id="sbres" role="listbox" aria-label="Results"></div><div class="sbdet" id="sbdet" aria-live="polite"></div></div>
<div class="sbfoot"><span><kbd>↑</kbd><kbd>↓</kbd>to move</span><span><kbd>Enter</kbd>to do it</span><span><kbd>Esc</kbd>to close</span><span class="sp" style="flex:1"></span><span>Help comes from the board’s Guide</span></div>
</div></div><div id="sbt" role="status" aria-live="polite"></div>
<script>
/* the status lamp: Home paints it from its own status polling (STAT_OWNED); every other page asks every 15 s */
(function(){const L=document.getElementById('stat'),W=document.getElementById('statw');let miss=0;
 window.statLamp=function(level,word,label){if(!L)return;L.className='stat'+(level==='ok'?'':' lv-'+level);W.textContent=word;L.setAttribute('aria-label','Health: '+label)};
 async function tick(){if(window.STAT_OWNED||document.hidden)return;
  try{const s=await (await fetch('/api/status',{cache:'no-store'})).json();miss=0;const h=s.health||{level:'ok',text:'All good'};
   statLamp(h.level,h.level==='ok'?'Pi':'Check',h.text)}
  catch(e){if(++miss>=2)statLamp('down','No answer','the board is not answering')}}
 setTimeout(tick,700);setInterval(tick,15000)})();
__LEDDOTS__
</script>
<script>
(function(){
const $=id=>document.getElementById(id),SB=$('sb'),Q=$('sbq'),R=$('sbres'),D=$('sbdet');
const FAIL="The Pi didn't answer. Nothing changed.";
const IC={board:'M3 6h18v12H3zM7 10h2M11 10h2M15 10h2M7 14h10',mode:'M4 7h10M18 7h2M4 17h4M12 17h8M14 4v6M8 14v6',
 action:'M13 3 4 14h7l-1 7 9-11h-7z',setting:'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1',
 help:'M4 5a2 2 0 0 1 2-2h12v18H6a2 2 0 0 1-2-2zM8 7h6M8 11h6'};
IC.group=IC.setting;
let IDX=null,AT=0,ST=null,SEL=0,FLAT=[],PEND={},READ=null,OPENER=null;
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function svg(d){return '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+d+'"></path></svg>'}
const CHEV='<svg class="sbchev" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="m9 6 6 6-6 6"></path></svg>';
let TT=0;function toast(t,bad){const e=$('sbt');e.textContent=t;e.className='show'+(bad?' bad':'');clearTimeout(TT);TT=setTimeout(()=>e.className='',2800)}
function recent(){try{return JSON.parse(localStorage.getItem('sbRecent')||'[]')}catch(e){return []}}
function remember(q){q=q.trim();if(q.length<2)return;try{const r=recent().filter(x=>x!==q);r.unshift(q);localStorage.setItem('sbRecent',JSON.stringify(r.slice(0,5)))}catch(e){}}
async function load(){if(IDX&&Date.now()-AT<30000)return;
 try{const [a,b]=await Promise.all([fetch('/api/search',{cache:'no-store'}),fetch('/api/status',{cache:'no-store'})]);
  IDX=await a.json();ST=await b.json();AT=Date.now()}catch(e){if(!IDX)IDX={items:[],help:[]}}}
/* every word typed must start a word in the entry; title hits rank first */
function words(s){return String(s||'').toLowerCase().split(/[^a-z0-9]+/).filter(Boolean)}
const STOP=new Set(['why','is','it','the','a','an','how','do','does','did','i','my','what','to','can','on','of','in','for','and','when','where','there','its','not','doesnt','dont','isnt','wont','me']);
function qwords(q){const w=words(q),k=w.filter(x=>!STOP.has(x));return k.length?k:w}
function match(q){const W=qwords(q);if(!W.length||!IDX)return [];const out=[];
 const all=(IDX.items||[]).concat(IDX.help||[]);
 all.forEach((e,n)=>{const T=words(e.t),hay=T.concat(words(e.kw),words(e.g),words(e.s));
  if(!W.every(w=>hay.some(h=>h.startsWith(w))))return;
  let sc=0;W.forEach(w=>{if(T.some(h=>h.startsWith(w)))sc+=3});if(T[0]&&T[0].startsWith(W[0]))sc+=1;
  out.push({e,n,sc})});
 return out.sort((a,b)=>b.sc-a.sc||a.n-b.n)}
function hl(t,q){const w=qwords(q)[0];if(!w)return esc(t);const re=new RegExp('(^|[^a-z0-9])('+w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+')','i');
 const m=re.exec(t);if(!m)return esc(t);const i=m.index+m[1].length;return esc(t.slice(0,i))+'<mark>'+esc(t.slice(i,i+w.length))+'</mark>'+esc(t.slice(i+w.length))}
function lamp(k,on){return 'lamp'+(PEND[k]==='sending'?' sending':PEND[k]==='failed'?' failed':on?' on':'')}
function goCls(k){return 'sgo'+(PEND[k]==='sending'?' sending':PEND[k]==='failed'?' failed':'')}
function actLabel(e){if(e.k==='board')return 'Show now';if(e.k==='mode')return 'Switch';
 if(e.a==='spoiler')return ST&&ST.spoiler?'Show scores':'Hide now';if(e.a==='screen')return ST&&ST.screen===false?'Turn on':'Turn off';
 if(e.a==='next')return 'Next';if(e.a==='hold')return ST&&ST.hold?'Release':'Hold';return ''}
function row(h,q,i){const e=h.e,k=e.k;let right='',sub=e.s||'';
 if(k==='board'||k==='mode'||(k==='action'&&actLabel(e))){const key=k+(e.i!=null?e.i:e.key||e.a);right='<button class="'+goCls(key)+'" data-do="'+i+'">'+esc(actLabel(e))+'<span class="'+lamp(key,false)+'" aria-hidden="true"></span></button>'}
 else if(k==='setting'&&e.kind==='bool'){const key='s'+e.path.join('.');right='<button class="sbsw'+(e.on?' on':'')+(PEND[key]==='sending'?' sending':'')+'" role="switch" aria-checked="'+(e.on?'true':'false')+'" aria-label="'+esc(e.t)+'" data-do="'+i+'"></button>'}
 else if(k==='setting'){right=(e.v?'<span class="v">'+esc(e.v)+'</span>':'')+CHEV}
 else right=CHEV;
 if(k==='setting')sub=e.g+(e.s?' · '+e.s:'');else if(k==='help')sub='Guide · '+(e.p&&e.p[0]?e.p[0].replace(/<[^>]+>/g,''):'');else if(k==='group')sub='Setup';
 return '<div class="sbit'+(i===SEL?' sel':'')+'" role="option" aria-selected="'+(i===SEL)+'" data-i="'+i+'"><span class="ic">'+svg(IC[k])+'</span>'+
  '<button class="tx" data-open="'+i+'"><b>'+hl(e.t,q)+'</b><small>'+esc(sub)+'</small></button>'+right+'</div>'}
function draw(){const q=Q.value;FLAT=[];
 if(READ){drawRead();return}
 if(!IDX&&words(q).length){R.innerHTML='<div class="sbempty">Looking…</div>';return}
 if(!words(q).length){const r=recent();
  R.innerHTML='<div class="sbempty"><b>Ask it anything the board does</b>Boards to show now, things to do, settings to change and the Guide’s answers.'+
  '<div class="sbchips">'+(r.length?r:['table','night','spoiler','PIN','why is it dim']).map(x=>'<button data-q="'+esc(x)+'">'+esc(x)+'</button>').join('')+'</div></div>'+
  '<a class="sbmore" href="/guide">Browse the whole Guide</a>';
  R.querySelectorAll('[data-q]').forEach(b=>b.onclick=()=>{Q.value=b.dataset.q;SEL=0;draw();Q.focus()});D.innerHTML='';return}
 const hits=match(q);
 const G=[['Show on the panel',x=>x.e.k==='board',3],['Do it now',x=>x.e.k==='mode'||x.e.k==='action',3],['Settings',x=>x.e.k==='setting'||x.e.k==='group',5],['Help',x=>x.e.k==='help',3]];
 let h='';for(const [name,f,n] of G){const all=hits.filter(f),items=all.slice(0,n);if(!items.length)continue;
  h+='<div class="sbh">'+name+' <i>'+all.length+'</i></div>';for(const x of items){h+=row(x,q,FLAT.length);FLAT.push(x.e)}
  if(name==='Help'&&all.length>n)h+='<a class="sbmore" href="/guide?q='+encodeURIComponent(q)+'">All '+all.length+' in the Guide</a>'}
 if(!FLAT.length)h='<div class="sbempty"><b>Nothing for “'+esc(q)+'”</b>Try a board (table, clock), a setting (night, PIN) or a question (why is it dim).</div><a class="sbmore" href="/guide?q='+encodeURIComponent(q)+'">Search the whole Guide</a>';
 SEL=Math.min(SEL,Math.max(0,FLAT.length-1));R.innerHTML=h;
 R.querySelectorAll('[data-open]').forEach(b=>b.onclick=()=>open(+b.dataset.open));
 R.querySelectorAll('[data-do]').forEach(b=>b.onclick=()=>doIt(+b.dataset.do));
 detail()}
function detail(){const e=FLAT[SEL];if(!e||getComputedStyle(D).display==='none'){D.innerHTML='';return}
 if(e.k==='board')D.innerHTML='<p class="kick">How it last looked</p><h3>'+esc(e.t)+'</h3>'+(e.g?'<div class="sbpv"><canvas class="led" id="sbled" role="img" aria-label="'+esc(e.t)+' as it last looked on the panel"></canvas></div>':'<p>Not on the panel yet since the board started.</p>');
 if(e.k==='board'&&e.g){const want=e.g;LedDots.load('/api/gallery.png?s=1&k=0&key='+encodeURIComponent(e.g)).then(f=>{const c=$('sbled');if(c&&FLAT[SEL]&&FLAT[SEL].g===want)LedDots.draw(c,f)}).catch(()=>{})}
 else if(e.k==='help')D.innerHTML='<p class="kick">Guide</p><h3>'+esc(e.t)+'</h3>'+(e.p||[]).map(p=>'<p>'+p+'</p>').join('');
 else if(e.k==='setting')D.innerHTML='<p class="kick">Setup · '+esc(e.g)+'</p><h3>'+esc(e.t)+'</h3><p>'+esc(e.s||'')+'</p>'+(e.v?'<p>Now: <b>'+esc(e.v)+'</b></p>':'');
 else D.innerHTML='<p class="kick">'+(e.k==='group'?'Setup':'Do it now')+'</p><h3>'+esc(e.t)+'</h3><p>'+esc(e.s||'')+'</p>'}
function drawRead(){const e=READ;FLAT=[];D.innerHTML='';
 R.innerHTML='<div class="sbread"><button class="back" id="sbback">‹ Results</button><p class="kick">Guide</p><h3>'+esc(e.t)+'</h3>'+
  (e.p||[]).map(p=>'<p>'+p+'</p>').join('')+'<a class="btn" href="/guide#'+esc(e.a)+'">Open in the Guide</a></div>';
 $('sbback').onclick=()=>{READ=null;draw();Q.focus()};$('sbback').focus()}
/* the request model: nothing claims success before /api/status shows it; 4 s and it says so */
async function req(key,url,check,ok){if(PEND[key]==='sending')return;PEND[key]='sending';draw();let r=null;
 try{r=await fetch(url,{method:'POST'})}catch(e){}
 if(r&&r.ok){const t0=Date.now();while(Date.now()-t0<4000){await new Promise(z=>setTimeout(z,500));
  try{const s=await (await fetch('/api/status',{cache:'no-store'})).json();if(check(s)){ST=s;delete PEND[key];draw();ok(s);return}}catch(e){}}}
 PEND[key]='failed';draw();toast(FAIL,true);setTimeout(()=>{delete PEND[key];draw()},3000)}
function where(e){return '/settings#'+e.gid+(e.a?'/'+e.a:'')}
function open(i){const e=FLAT[i];if(!e)return;remember(Q.value);
 if(e.k==='help'){READ=e;draw();return}
 if(e.k==='group'){go('/settings#'+e.gid);return}
 if(e.k==='setting'){go(where(e));return}
 if(e.k==='action'&&!actLabel(e)){go({message:'/#msg',setup:'/setup',update:'/health#update',health:'/health'}[e.a]||'/');return}
 doIt(i)}
function go(u){const same=u.split('#')[0]===location.pathname;location.href=u;if(same){close();if(window.onSetupHash)window.onSetupHash()}}
function doIt(i){const e=FLAT[i];if(!e)return;remember(Q.value);const s0=ST||{};
 if(e.k==='board')return req('board'+e.i,'/api/show?index='+e.i,s=>s.now_seq!==s0.now_seq&&s.now_title===e.t,()=>toast('Showing '+e.t+' now'));
 if(e.k==='mode')return req('mode'+e.key,'/api/profile?name='+encodeURIComponent(e.key),s=>s.profiles&&(e.key==='auto'?!s.profiles.manual:s.profiles.current===e.key),
  ()=>toast(e.key==='auto'?'Back to the schedule':e.t+' until the schedule changes or your next game'));
 if(e.k==='action'){const k='action'+e.a;
  if(e.a==='next')return req(k,'/api/next',s=>s.now_seq!==s0.now_seq,s=>toast('Next: '+(s.now_title||'the next board')));
  if(e.a==='hold')return s0.hold?req(k,'/api/hold?off=1',s=>!s.hold,()=>toast('Released: back to the rotation')):req(k,'/api/hold',s=>!!s.hold,s=>toast('Holding “'+s.hold.label+'”'+(s.hold.until?' until '+s.hold.until:'')));
  if(e.a==='spoiler')return s0.spoiler?req(k,'/api/spoiler?off=1',s=>!s.spoiler,()=>toast('Spoilers shown again')):req(k,'/api/spoiler',s=>!!s.spoiler,s=>toast('Your teams’ scores hidden until '+s.spoiler.until));
  if(e.a==='screen'){const on=s0.screen!==false;return req(k,'/api/screen?on='+(on?0:1),s=>!!s.screen===!on,()=>toast(on?'Screen off until you turn it on':'Screen on'))}
  return open(i)}
 if(e.k==='setting'&&e.kind==='bool'){const key='s'+e.path.join('.');if(PEND[key]==='sending')return;PEND[key]='sending';draw();
  fetch('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({path:e.path,value:!e.on})})
  .then(r=>r.json().then(j=>({r,j}))).then(({r,j})=>{delete PEND[key];if(!r.ok||!j.ok)throw new Error(j.error||FAIL);e.on=!e.on;e.v=e.on?'On':'Off';draw();
   toast(j.restart?'Saved · the board restarts to apply it':'Saved · on the panel after this board')})
  .catch(x=>{PEND[key]='failed';draw();toast(x.message&&x.message!=='Failed to fetch'?x.message:FAIL,true);setTimeout(()=>{delete PEND[key];draw()},3000)});return}
 open(i)}
async function show(){if(!SB.hidden)return;OPENER=document.activeElement;SB.hidden=false;document.documentElement.classList.add('sbopen');READ=null;SEL=0;
 Q.value='';draw();Q.focus();await load();draw()}
function close(){if(SB.hidden)return;SB.hidden=true;document.documentElement.classList.remove('sbopen');if(OPENER&&OPENER.focus)OPENER.focus()}
window.sbOpen=show;
Q.addEventListener('input',()=>{SEL=0;READ=null;draw()});
Q.addEventListener('keydown',e=>{if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!FLAT.length)return;
  SEL=(SEL+(e.key==='ArrowDown'?1:FLAT.length-1))%FLAT.length;draw();const s=R.querySelector('.sbit.sel');if(s)s.scrollIntoView({block:'nearest'})}
 else if(e.key==='Enter'){e.preventDefault();if(FLAT[SEL])open(SEL)}});
$('sbx').onclick=close;
SB.addEventListener('click',e=>{if(e.target===SB)close()});
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&!SB.hidden){e.preventDefault();if(READ){READ=null;draw();Q.focus()}else close();return}
 if(e.key==='/'&&SB.hidden&&!e.metaKey&&!e.ctrlKey&&!e.altKey){const t=e.target,n=t&&t.tagName;
  if(n==='INPUT'||n==='TEXTAREA'||n==='SELECT'||(t&&t.isContentEditable))return;e.preventDefault();show()}
 if(e.key==='Tab'&&!SB.hidden){const f=[...SB.querySelectorAll('button,input,a[href]')].filter(x=>x.offsetParent);if(!f.length)return;
  const a=f[0],z=f[f.length-1];if(e.shiftKey&&document.activeElement===a){e.preventDefault();z.focus()}else if(!e.shiftKey&&document.activeElement===z){e.preventDefault();a.focus()}}});
})();
</script>"""

SEARCH_HTML = SEARCH_HTML.replace("__LEDDOTS__", LEDDOTS_JS)

# Everything a page needs to share the look: put it LAST in a page's <style>, after the page's own rules.
FOUNDATION_CSS = FONT_CSS + TOKENS_CSS + BASELINE_CSS + MAST_CSS + SEARCH_CSS
NAV = nav("")
# Pages with their own style sheet (Settings, Setup, the Guide) add NAV_CSS at the end of it: it carries the
# whole foundation, so their older colours and fonts give way to the shared ones.
NAV_CSS = FOUNDATION_CSS

MANIFEST = """{"name":"Scoreboard","short_name":"Scoreboard","start_url":"/","display":"standalone",
"background_color":"#000000","theme_color":"#000000",
"icons":[{"src":"/icon-192.png","sizes":"192x192","type":"image/png"},
{"src":"/icon-512.png","sizes":"512x512","type":"image/png"}]}"""

_BASE_CSS = """*{box-sizing:border-box}
.card{background:var(--s1);border:1px solid var(--rule);border-radius:12px;padding:12px 14px;margin-bottom:8px}
.row{display:flex;align-items:center;gap:10px;padding:8px 0;border-top:1px solid var(--rule)}
.row:first-child{border-top:0}
.row .k{flex:1 1 45%;min-width:96px;overflow-wrap:break-word} .row .v{color:var(--ink);font-variant-numeric:tabular-nums;text-align:right;flex:0 1 auto;min-width:0;overflow-wrap:break-word}
.prob{overflow-wrap:anywhere}
.dot{width:10px;height:10px;border-radius:50%;flex:none;background:var(--edge)}
.ok{background:var(--live)}.warn{background:var(--warn)}.fail{background:var(--against)}
code{background:var(--s1);border:1px solid var(--rule);border-radius:4px;padding:1px 5px;font-size:13px;word-break:break-all}
pre{background:var(--s1);border:1px solid var(--rule);border-radius:10px;padding:10px;white-space:pre-wrap;font-size:13px;margin:8px 0 0}
.confirm{display:none;margin-top:8px}.confirm.show{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
""" + FOUNDATION_CSS


CRESTS_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Crests</title>""" + APP_HEAD + """
<style>""" + _BASE_CSS + """
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:8px}
/* one row per club: the crest in use, its name and Change; the versions open under it */
.clubs{display:flex;flex-direction:column}
.cl{border-top:1px solid var(--rule)}
.cl:first-child{border-top:0}
.ch{display:flex;align-items:center;gap:12px;width:100%;min-height:60px;padding:8px 0;border:0;border-radius:0;background:none;color:var(--ink);font:inherit;text-align:left}
.ch:active{transform:none}
.ch .im{width:40px;height:40px;flex:none;border-radius:8px;background:var(--s2);display:grid;place-items:center;overflow:hidden}
.ch .im img{width:36px;height:36px;image-rendering:pixelated}
.ch .nm{flex:1;min-width:0}
.ch .nm b{display:block;font-weight:600;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ch .nm small{display:block;font-size:13px;color:var(--t3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ch .nm small.y{color:var(--you)}
.ch .go2{font-size:14px;font-weight:600;color:var(--t2);flex:none}
.cl.open .ch .go2{color:var(--ink)}
.cb{display:none;padding:0 0 14px}
.cl.open .cb{display:block}
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(0,1fr));gap:8px}
.pair button{display:flex;flex-direction:column;align-items:center;gap:6px;padding:10px 4px;min-height:44px;border:2px solid var(--rule);border-radius:10px;background:var(--s1);color:var(--ink);font-size:13px;font-weight:600}
.pair button.on{border-color:var(--live)}
.pair img{width:100%;max-width:56px;height:auto;aspect-ratio:1;image-rendering:pixelated;border-radius:4px}
.pair .y{color:var(--you)}
.cacts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:8px}
.cnote{font-size:13px;color:var(--you);margin:8px 0 0}
.filt{display:flex;gap:8px;margin-bottom:6px}
.filt input{flex:1;min-width:0}.filt select{flex:none;max-width:48%}
.mainst{display:flex;align-items:center;gap:10px;min-height:52px;color:var(--t2);font-size:14px}
.mainst span{flex:1}
.cr{background:var(--s1);border:1px solid var(--rule);border-radius:10px;padding:8px;text-align:center}
.cr .t{font-weight:600;margin-top:4px}
.cr .rp{margin-top:6px;padding:6px 10px;font-size:13px}
.cr .yl{font-size:12px;color:var(--you)}
details.lgs{border-top:1px solid var(--rule);margin-top:4px}
details.lgs>summary{display:flex;align-items:center;gap:8px;min-height:60px;list-style:none;cursor:pointer}
details.lgs>summary::-webkit-details-marker{display:none}
details.lgs>summary span{flex:1}details.lgs>summary b{display:block;font-weight:600}
details.lgs>summary small{display:block;font-size:13px;color:var(--t3);font-weight:400}
details.lgs>summary::after{content:"+";color:var(--t3);font-size:18px}
details.lgs[open]>summary::after{content:"\2212"}
details.lgs>div{padding:0 0 14px}
.lg img{max-width:150px}
#rep{display:none;position:fixed;z-index:60;left:0;right:0;bottom:0;background:#1b1b1b;border-top:1px solid #444;padding:14px 16px 22px;
 box-shadow:0 -6px 20px #000a;max-width:760px}
#rep.show{display:block}#rep h3{margin:0 0 8px;font-size:16px}
#rep input[type=text]{width:100%}
#rep .row2{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px;align-items:center}
#rmsg{min-height:18px;margin-top:8px;color:#8fe0b0}#rmsg.bad{color:#f1a29d}
.tag{font-size:12px;color:var(--t3)}.tag.y{color:#e8c25a}
#q{width:100%;margin-bottom:10px}
select{max-width:100%}
#ed{display:none}#ed.show{display:block}
#cv{display:block;margin:10px auto;touch-action:none;background:#060608;border-radius:6px;max-width:100%}
.tools{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:8px}
.tools button{padding:8px 11px;font-size:14px}.tools button.on{background:#3d7bd9;border-color:#3d7bd9;color:#fff}
.sw{width:30px;height:30px;border-radius:50%;border:2px solid #333;cursor:pointer;flex:none}
.sw.on{border-color:#fff;box-shadow:0 0 0 2px #3d7bd9}
.sw.off{background:repeating-linear-gradient(45deg,#222,#222 4px,#111 4px,#111 8px)}
input[type=color]{width:34px;height:34px;border:0;background:none;padding:0}
#msg{min-height:20px;margin-top:8px;color:#8fe0b0}#msg.bad{color:#f1a29d}
</style></head><body>
""" + nav("/crests") + """
<div id="list">
<h1>Crests &amp; logos</h1>
<p class="dim">Pick how each club's crest is drawn. Tap a club to see its versions. <a href="/guide#t-logos">How this works</a></p>
<div class="filt"><input id="q" type="search" placeholder="Find a team" aria-label="Find a team" oninput="filter()">
<select id="lgf" aria-label="Competition" onchange="filter()"><option value="">All competitions</option></select></div>
<div class="mainst"><span>Clubs you haven't picked</span>
<select id="style" aria-label="How to draw clubs you haven't picked" onchange="setStyle(this.value)"><option value="smooth">Smooth</option><option value="sharp">Sharp</option><option value="crisp">Pixel art</option></select></div>
<div id="lmsg" class="cnote" role="status"></div>
<div class="clubs" id="grid"></div>
<p class="dim" id="none" style="display:none">No crests yet - they appear here once the board has shown them.</p>
<p><button id="older" style="display:none" onclick="older()"></button></p>
<details class="lgs" id="lgd"><summary><span><b>Competition logos</b><small>For the league cards, golf and F1. Replace any with your own picture.</small></span></summary>
<div><div class="grid" id="lgrid"></div></div></details>
</div>
<div id="rep"><h3 id="rt">Replace</h3>
<p class="dim" style="margin:0 0 8px">Choose a picture from your phone, or paste a picture's web address (press and hold the
logo on a web page and choose <i>Copy image address</i>). PNG or JPG. It's kept through updates.</p>
<input type="file" id="rf" accept="image/*">
<div class="row2"><input type="text" id="ru" placeholder="or paste a picture address: https://..."><button onclick="useUrl()">Use</button></div>
<div class="row2"><label><input type="checkbox" id="rb" checked> Clear a plain white or black background</label></div>
<div class="row2"><button id="rx" class="bad" onclick="unRep()">Back to ESPN's</button><button onclick="closeRep()">Close</button></div>
<div id="rmsg"></div></div>

<div id="ed">
<h1 id="edt">Touch up</h1>
<div class="tools"><label class="dim">Size</label>
<select id="size" onchange="load(cur.key,this.value,'yours')"><option value="30x30">30×30 (most boards)</option><option value="24x30">24×30 (score cards)</option></select>
<span class="dim">Start from</span><button onclick="load(cur.key,cur.size,'smooth')">Smooth</button><button onclick="load(cur.key,cur.size,'sharp')">Sharp</button><button onclick="load(cur.key,cur.size,'crisp')">Pixel</button></div>
<canvas id="cv"></canvas>
<div class="tools" id="pal"></div>
<div class="tools">
<button id="t-paint" class="on" onclick="tool('paint')">Paint</button>
<button id="t-fill" onclick="tool('fill')">Fill</button>
<button id="t-pick" onclick="tool('pick')">Pick colour</button>
<button onclick="undo()">Undo</button>
</div>
<div class="tools">
<button onclick="preview()">Show on the panel</button>
<button class="go" onclick="save()">Save</button>
<button class="bad" onclick="reset()">Back to automatic</button>
<button onclick="closeEd()">Done</button>
</div>
<div id="msg"></div>
<p class="dim">Saved touch-ups are used everywhere that size appears (the 30×30 one also covers the full-height
crests) and are kept through updates. Off = no light.</p>
</div>
<script>
let all=[],cur={},cells=[],hist=[],colour='#ffffff',mode='paint';
const cv=document.getElementById('cv'),cx=cv.getContext('2d');
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function img(c,m){return '/api/crest.png?k='+encodeURIComponent(c.key)+'&s=30x30&m='+m+'&v='+c.v}
let OLD=false;
const NAMES={smooth:'Smooth',sharp:'Sharp',crisp:'Pixel art',yours:'Your touch-up'};
let OPEN='';
async function list(){
 const d=await (await fetch('/api/crests')).json();all=d.crests;DEF=d.style;document.getElementById('style').value=d.style;
 const g=document.getElementById('grid');g.innerHTML='';document.getElementById('none').style.display=all.length?'none':'block';
 const nOld=all.filter(c=>c.old).length,ob=document.getElementById('older');
 ob.style.display=nOld?'':'none';ob.textContent=(OLD?'Hide ':'Show ')+nOld+' club'+(nOld==1?'':'s')+' not on the board in the last 30 days';
 const lf=document.getElementById('lgf'),lv=lf.value,LG=[...new Set(all.map(c=>c.league).filter(Boolean))].sort();
 lf.innerHTML='<option value="">All competitions</option>'+LG.map(l=>'<option'+(l===lv?' selected':'')+'>'+esc(l)+'</option>').join('');
 for(const c of all){const el=document.createElement('div');el.className='cl'+(c.key===OPEN?' open':'');
  el.dataset.q=(c.abbr+' '+(c.name||'')+' '+c.league).toLowerCase();el.dataset.lg=c.league||'';if(c.old)el.dataset.old='1';
  const on=c.edited.length?'yours':(c.style||DEF);
  const what=c.logo?'your picture':c.missing?'no crest from ESPN: Replace to add one':NAMES[on];
  el.innerHTML='<button class="ch" type="button" aria-expanded="'+(c.key===OPEN)+'"><span class="im"><img src="'+img(c,on)+'" alt="" width="36" height="36" loading="lazy" decoding="async"></span>'+
   '<span class="nm"><b>'+esc(c.name||c.abbr)+'</b><small class="'+(c.missing?'y':'')+'">'+esc(c.league)+' · '+esc(what)+'</small></span><span class="go2">Change</span></button>'+
   '<div class="cb"></div>';
  el.querySelector('.ch').onclick=()=>toggle(c,el);g.append(el);if(c.key===OPEN)versions(c,el)}
 filter()}
function toggle(c,el){const open=!el.classList.contains('open');
 for(const o of document.querySelectorAll('.cl.open')){o.classList.remove('open');o.querySelector('.ch').setAttribute('aria-expanded','false')}
 OPEN=open?c.key:'';if(open){el.classList.add('open');el.querySelector('.ch').setAttribute('aria-expanded','true');versions(c,el)}}
function versions(c,el){const modes=['smooth','sharp','crisp'].concat(c.edited.length?['yours']:[]);
 const on=c.edited.length?'yours':(c.style||DEF);const b=el.querySelector('.cb');
 b.innerHTML='<div class="pair" role="group" aria-label="Versions of '+esc(c.abbr)+'">'+modes.map(m=>'<button type="button" data-m="'+m+'" class="'+(m===on?'on':'')+'" aria-pressed="'+(m===on)+'"><img src="'+img(c,m)+
   '" alt="" width="56" height="56" loading="lazy" decoding="async"><span class="'+(m==='yours'?'y':'')+'">'+NAMES[m]+'</span></button>').join('')+'</div>'+
  '<div class="cacts"><button type="button" class="tu">Touch up</button><button type="button" class="rp">Replace</button></div>'+
  (c.logo?'<p class="cnote">Showing your own picture.</p>':'');
 b.querySelector('.rp').onclick=()=>openRep('team',c.key,c.abbr,c.logo);
 for(const d of b.querySelectorAll('.pair button'))d.onclick=()=>pick(c,d.dataset.m,el);
 b.querySelector('.tu').onclick=()=>openEd(c)}
let DEF='smooth',RK=null;
 lists();
async function lists(){const d=await (await fetch('/api/logos')).json();const g=document.getElementById('lgrid');g.innerHTML='';
 for(const l of d.leagues){const el=document.createElement('div');el.className='cr lg';el.dataset.q=(l.key+' '+l.name).toLowerCase();
  el.innerHTML='<img src="/api/logo.png?k='+encodeURIComponent(l.key)+'&t='+Date.now()+'" alt=""><div class="t">'+esc(l.name)+'</div>'+
   (l.yours?'<div class="yl">your picture</div>':'')+'<button class="rp">Replace</button>';
  el.querySelector('.rp').onclick=()=>openRep('league',l.key,l.name,l.yours);g.append(el)}}
function openRep(kind,k,label,yours){RK={kind:kind,k:k};document.getElementById('rt').textContent='Replace '+label;
 document.getElementById('rx').style.display=yours?'':'none';document.getElementById('rf').value='';
 document.getElementById('ru').value='';rnote('');document.getElementById('rep').classList.add('show')}
function closeRep(){document.getElementById('rep').classList.remove('show');RK=null}
function rnote(t,bad){const m=document.getElementById('rmsg');m.textContent=t;m.className=bad?'bad':''}
function bg(){return document.getElementById('rb').checked?1:0}
async function done(r){const j=await r.json().catch(()=>({}));if(!r.ok||j.ok===false)throw new Error(j.error||'Not saved');
 rnote(j.note||'Saved - on the board from the next time it shows');list();lists();document.getElementById('rx').style.display=''}
document.getElementById('rf').onchange=async e=>{const f=e.target.files[0];if(!f||!RK)return;rnote('Uploading…');
 try{await done(await fetch('/api/logo/upload?kind='+RK.kind+'&k='+encodeURIComponent(RK.k)+'&bg='+bg(),{method:'POST',body:f}))}
 catch(x){rnote(x.message,true)}};
async function useUrl(){const u=document.getElementById('ru').value.trim();if(!u||!RK)return;rnote('Downloading…');
 try{await done(await fetch('/api/logo/url',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({kind:RK.kind,k:RK.k,url:u,bg:bg()})}))}catch(x){rnote(x.message,true)}}
async function unRep(){if(!RK)return;try{await done(await fetch('/api/logo/remove',{method:'POST',headers:{'Content-Type':'application/json'},
 body:JSON.stringify({kind:RK.kind,k:RK.k})}));rnote("Back to ESPN's logo");document.getElementById('rx').style.display='none'}
 catch(x){rnote(x.message,true)}}
async function pick(c,m,el){if(m==='yours')return;if(c.edited.length){note2('This club has a touch-up - use Back to automatic in Touch up first');return}
 await fetch('/api/crest/style',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({k:c.key,s:'30x30',style:m===DEF?'':m})});
 c.style=m===DEF?'':m;for(const d of el.querySelectorAll('.pair button')){d.classList.toggle('on',d.dataset.m===m);d.setAttribute('aria-pressed',String(d.dataset.m===m))}
 el.querySelector('.im img').src=img(c,m);el.querySelector('.nm small').textContent=c.league+' · '+NAMES[m]}
function note2(t){const m=document.getElementById('lmsg');m.textContent=t;setTimeout(()=>m.textContent='',5000)}
function filter(){const q=document.getElementById('q').value.toLowerCase(),lg=document.getElementById('lgf').value;
 for(const e of document.querySelectorAll('.cl'))e.style.display=e.dataset.q.includes(q)&&(!lg||e.dataset.lg===lg)&&(OLD||!e.dataset.old)?'':'none';
 for(const e of document.querySelectorAll('.lg'))e.style.display=e.dataset.q.includes(q)?'':'none'}
function older(){OLD=!OLD;list()}
async function setStyle(v){await fetch('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},
 body:JSON.stringify({path:['crestStyle'],value:v})});setTimeout(list,600)}
function openEd(c){cur={key:c.key,abbr:c.abbr};document.getElementById('edt').textContent='Touch up '+c.abbr;
 document.getElementById('list').style.display='none';document.getElementById('ed').classList.add('show');
 load(c.key,document.getElementById('size').value,'yours');scrollTo(0,0)}
function closeEd(){document.getElementById('ed').classList.remove('show');document.getElementById('list').style.display='';list()}
async function load(k,s,from){const r=await fetch('/api/crest?k='+encodeURIComponent(k)+'&s='+s+'&from='+from);
 const d=await r.json();cur.size=s;cur.w=d.w;cur.h=d.h;cells=d.pixels;hist=[];palette(d.palette);fit();draw();
 note(d.edited&&from==='yours'?'Your touch-up':'Started from the '+({smooth:'smooth',sharp:'sharp',crisp:'pixel art'}[from]||'current')+' version')}
function palette(p){const el=document.getElementById('pal');el.innerHTML='';
 const add=(c,off)=>{const s=document.createElement('div');s.className='sw'+(off?' off':'');if(!off)s.style.background=c;
  s.title=off?'Off':c;s.onclick=()=>{colour=off?'':c;mark(s);if(mode==='pick')tool('paint')};el.append(s);return s};
 const first=add('',true);for(const c of p)add(c);
 const ip=document.createElement('input');ip.type='color';ip.value='#ffffff';ip.title='Any colour';
 ip.oninput=()=>{colour=ip.value;mark(null)};el.append(ip);mark(el.children[1]||first);colour=p[0]||'#ffffff'}
function mark(s){for(const e of document.querySelectorAll('.sw'))e.classList.toggle('on',e===s)}
let cell=12;
function fit(){cell=Math.max(6,Math.floor(Math.min(innerWidth-40,520)/cur.w));cv.width=cur.w*cell;cv.height=cur.h*cell}
function draw(){cx.fillStyle='#060608';cx.fillRect(0,0,cv.width,cv.height);
 for(let y=0;y<cur.h;y++)for(let x=0;x<cur.w;x++){const c=cells[y*cur.w+x];
  cx.beginPath();cx.arc(x*cell+cell/2,y*cell+cell/2,cell*0.42,0,7);
  if(c){cx.fillStyle=c;cx.fill()}else{cx.strokeStyle='#26262c';cx.stroke()}}}
function at(e){const r=cv.getBoundingClientRect();const x=Math.floor((e.clientX-r.left)/r.width*cur.w),
 y=Math.floor((e.clientY-r.top)/r.height*cur.h);return x>=0&&y>=0&&x<cur.w&&y<cur.h?y*cur.w+x:-1}
function snap(){hist.push(cells.slice());if(hist.length>60)hist.shift()}
function undo(){if(hist.length){cells=hist.pop();draw()}}
function tool(t){mode=t;for(const n of ['paint','fill','pick'])document.getElementById('t-'+n).classList.toggle('on',n===t)}
function flood(i){const from=cells[i];if(from===colour)return;const st=[i];
 while(st.length){const j=st.pop();if(cells[j]!==from)continue;cells[j]=colour;const x=j%cur.w,y=(j/cur.w)|0;
  if(x>0)st.push(j-1);if(x<cur.w-1)st.push(j+1);if(y>0)st.push(j-cur.w);if(y<cur.h-1)st.push(j+cur.w)}}
let down=false;
cv.addEventListener('pointerdown',e=>{const i=at(e);if(i<0)return;e.preventDefault();
 if(mode==='pick'){colour=cells[i];mark(null);tool('paint');note(colour?'Picked '+colour:'Picked: off');return}
 snap();if(mode==='fill'){flood(i);draw();return}down=true;cv.setPointerCapture(e.pointerId);cells[i]=colour;draw()});
cv.addEventListener('pointermove',e=>{if(!down)return;const i=at(e);if(i>=0&&cells[i]!==colour){cells[i]=colour;draw()}});
addEventListener('pointerup',()=>down=false);
function note(t,bad){const m=document.getElementById('msg');m.textContent=t;m.className=bad?'bad':''}
async function post(u,body){const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const j=await r.json().catch(()=>({}));if(!r.ok||j.ok===false)throw new Error(j.error||'Not saved');return j}
async function preview(){try{await post('/api/crest/preview',{k:cur.key,s:cur.size,pixels:cells});note('On the panel now for 12 seconds')}catch(e){note(e.message,true)}}
async function save(){try{await post('/api/crest',{k:cur.key,s:cur.size,pixels:cells});note('Saved - the board uses it from now on')}catch(e){note(e.message,true)}}
async function reset(){try{await post('/api/crest/reset',{k:cur.key,s:cur.size});await load(cur.key,cur.size,'yours');note('Back to automatic')}catch(e){note(e.message,true)}}
addEventListener('resize',()=>{if(cur.w){fit();draw()}});
list();
</script></body></html>"""


COLOURS_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Colours</title>""" + APP_HEAD + """
<style>""" + _BASE_CSS + """
.sl{display:flex;align-items:center;gap:10px;padding:6px 0}.sl label{width:96px;flex:none}
.sl input[type=range]{flex:1}.sl output{width:44px;text-align:right;color:#fff;font-variant-numeric:tabular-nums}
.btns{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
#q{width:100%;margin:4px 0 8px}
.kit{display:flex;align-items:center;gap:8px;padding:8px 0;border-top:1px solid #262626;flex-wrap:wrap}
.kit:first-child{border-top:0}.kit .n{flex:1 1 100%}.kit .n small{display:inline;margin-left:6px}
.kit .sws{flex:1}
.src{font-size:12px;border:1px solid #3a3a3a;border-radius:9px;padding:0 6px;color:#9a9a9a;margin-left:4px}
.src.yours{border-color:#7a6420;color:#e8c25a}
.sws{display:flex;gap:4px;align-items:center}
.sws input[type=color]{width:30px;height:30px;border:2px solid #333;border-radius:50%;padding:0;background:none;cursor:pointer}
.sws input[type=color]::-webkit-color-swatch-wrapper{padding:0}.sws input[type=color]::-webkit-color-swatch{border:0;border-radius:50%}
.kit button{padding:6px 9px;font-size:13px}
#msg{min-height:20px;color:#8fe0b0;margin-top:6px}#msg.bad{color:#f1a29d}
.tc{display:flex;gap:10px;align-items:center;padding:7px 0;border-top:1px solid #262626;font-size:14px}
.tc:first-of-type{border-top:0}.tc button{flex:none;width:52px;padding:8px 0}
.acts{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.acts select{max-width:100%}
</style></head><body>
""" + nav("/colours") + """
<h1>Colours and tests</h1>
<h2>Panel calibration</h2>
<div class="card">
<p class="dim" style="margin-top:0">Put the test card on the panel, then adjust until the grey steps look evenly spaced
(the darkest just visible) and the white bars look white rather than blue or pink. Changes show straight away.</p>
<div class="btns" style="margin:0 0 8px"><button onclick="post('/api/colours/test',{})">Show test card on the panel</button></div>
<div class="sl"><label for="g">Gamma</label><input id="g" type="range" min="0.8" max="2.8" step="0.1"><output id="go"></output></div>
<div class="sl"><label for="r">Red</label><input id="r" type="range" min="30" max="100" step="1"><output id="ro"></output></div>
<div class="sl"><label for="gr">Green</label><input id="gr" type="range" min="30" max="100" step="1"><output id="gro"></output></div>
<div class="sl"><label for="b">Blue</label><input id="b" type="range" min="30" max="100" step="1"><output id="bo"></output></div>
<p class="dim">Gamma 1.0 = as it was. Around 1.6-2.2 makes dark kit colours (claret, navy, brown) deeper and truer;
the whole panel looks a little darker, so you may want the brightness up a touch.</p>
<div class="btns"><button onclick="resetCal()">Back to 1.0 / 100%</button></div>
</div>
<h2>Test cards</h2>
<div class="card">
<p class="dim" style="margin-top:0">Each plays on the panel for about a minute, with made-up data where it needs it.</p>
<div class="tc"><button onclick="post('/api/testcard',{card:'panel'})">P</button><span><b>Panel test</b> - each panel numbered with an arrow pointing up: the numbers should run left to right, top to bottom, arrows up (if not, see Setup, Run setup again, Your panel)</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t1'})">T1</button><span><b>Sofa legibility</b> - the type sizes in white and grey: note the smallest line you can read from the sofa</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t2',night:true})">T2</button><span><b>Night colours</b> - every colour at night brightness, best in a dark room: note any that vanish or look alike</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'n'})">N</button><span><b>Night pairs</b> - in a dark room: the colours that sit side by side on real boards, 30 s at night brightness, then 30 s at the Ember clock's. A your score v a sin-bin timer, B yours v gold, C a live minute v a score, D rival blue, E the grey labels along the top, F the grey line along the bottom: note any pair that looks alike or anything you can't read</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'na'})">NA</button><span><b>Sin-bin timer options</b> - your score above four possible colours for the sin-bin countdown (1 the full amber, 2 and 3 darker, 4 deeper: darker and more orange; 3 is the one in use), with gold at the end to compare 4 against; 30 s at night brightness, then 30 s at the Ember clock's. Pick the one that is clearly different from your score at both</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'g'})">G</button><span><b>Glance colours</b> - the edges your live game lights up: winning, losing, level, a derby and two games at once, 4 s each; 20 s at day brightness, then night, then the Ember clock's. From the sofa, at a two-second glance: can you tell winning from losing from level? Ask a visitor too</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t3'})">T3</button><span><b>Bloom</b> - a lit band, an unlit label and a thin rule side by side: which reads most crisply</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t5'})">T5</button><span><b>Match day</b> - the pre-match show from kick-off clock to line-ups</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t6'})">T6</button><span><b>As It Stands</b> - a live round: the Ladder sliding, a table with arrows, What You Need and the Pulse</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t7'})">T7</button><span><b>Big day</b> - Grand Slam day: the day's card, the title race, the gold Rail and the finale</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t8'})">T8</button><span><b>Almanac</b> - a milestone, a winning run, the last meeting, On this day and the board's birthday</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'qr'})">Q</button><span><b>QR code</b> - for the watch-party predictor: try two phones' cameras from a metre or two; it should offer to open the board's guest page</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t9'})">T9</button><span><b>World Cup</b> - the Rugby World Cup 2027 cards with a made-up tournament</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t10'})">T10</button><span><b>Playoffs</b> - the NBA and NHL playoffs with made-up teams: the series, a sweep, the bracket, win it tonight, sudden death and the handshake line</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t11'})">T11</button><span><b>The run-in</b> - made-up clubs: a two-legged tie, then (Premium) the promotion, play-off and relegation lines, one flipping, and a play-off final</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t12'})">T12</button><span><b>The Prem final</b> - made-up clubs: the semi-finals as they stand, the team bus to Twickenham, what settles a level final, two kicks and the champions' reel. About a minute and a half</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t13'})">T13</button><span><b>The collection</b> - made-up clubs: the four mascots, a scorer's fact, a new sticker and a shiny one, the table shuffle, the tifo, breaking news and a year in sport. About two minutes</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t14'})">T14</button><span><b>World Cup and Euros</b> - made-up results: your team on the map, a goal that changes the group, everybody left on one screen, the best third places, qualifying, and your team going through. About a minute and a half</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t15'})">T15</button><span><b>Cricket</b> - made-up teams and players: the live board, a chase and the old scoreboard, then (Premium) a four, a six, a hundred and a wicket, a day of a Test, lunch, tea, rain and stumps, the Ashes, and what happened last time. About two minutes</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t16'})">T16</button><span><b>F1</b> - (Premium) race week at Silverstone, then how a made-up race was won: the top eight lap by lap, who led, the winning pass, the biggest climb and the fastest lap. About a minute and a half</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t17'})">T17</button><span><b>Cricket grounds</b> - (Premium) the eleven with their own pictures: Mirpur, Sylhet, the MCG, the Ashes grounds, Headingley, Old Trafford and Cape Town. Then a first Test at a new ground, and 150 years of Tests. About a minute</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t18'})">T18</button><span><b>Darts</b> - (Premium) last night's darts with made-up players: the World Championship, a final over thirteen sets, a Premier League night and the world rankings. About a minute and a quarter</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'v'})">V</button><span><b>Visitor glance test</b> - 10 live cards, each shown for 2 seconds: who's winning and the clock? About 2.5 minutes. The answer sheet is in the project</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'t4'})">T4</button><span><b>Old v new</b> - each card in the old style, then in Floodlight</span></div>
<div class="tc"><button onclick="post('/api/testcard',{card:'p'})">PH</button><span><b>Photo card</b> - the board's main screens with made-up clubs, 8 s each so you can photograph them: football (score cards, live card, a goal, full time, the table), the NFL (score cards, live card, a touchdown) and a rugby live card and try. About 80 seconds. Handy for checking a new board too</span></div>
</div>
<h2>Celebrations and alerts</h2>
<div class="card">
<div class="acts"><label for="ct">Team</label><select id="ct" aria-label="Team for the test"></select></div>
<div class="btns" aria-label="Rugby">
<button onclick="cel('rugby_try')">Try</button><button onclick="cel('rugby_try_conversion')">Try + conversion</button>
<button onclick="cel('rugby_penalty')">Penalty</button><button onclick="cel('rugby_conversion')">Conversion</button>
<button onclick="cel('rugby_drop_goal')">Drop goal</button><button onclick="cel('rugby_missed_conversion')">Missed conversion</button>
<button onclick="cel('rugby_win')">Rugby win</button><button onclick="cel('rugby_conceded')">Try against</button></div>
<div class="btns" aria-label="Football">
<button onclick="cel('soccer_goal')">Goal</button><button onclick="cel('soccer_win')">Football win</button>
<button onclick="cel('soccer_conceded')">Goal against</button></div>
<div class="btns" aria-label="NFL">
<button onclick="cel('football_touchdown')">Touchdown</button><button onclick="cel('football_field_goal')">Field goal</button>
<button onclick="cel('football_safety')">Safety</button><button onclick="cel('football_two_point')">Two-point try</button>
<button onclick="cel('football_missed_pat')">Missed extra point</button><button onclick="cel('football_win')">NFL win</button>
<button onclick="cel('football_conceded')">Touchdown against</button></div>
<div class="btns" aria-label="NBA">
<button onclick="cel('basketball_run')">10-0 run</button><button onclick="cel('basketball_buzzer')">Buzzer-beater</button>
<button onclick="cel('basketball_win')">NBA win</button><button onclick="cel('basketball_conceded')">Run against</button></div>
<div class="btns" aria-label="NHL">
<button onclick="cel('hockey_goal')">Goal (NHL)</button><button onclick="cel('hockey_power_play_goal')">Power-play goal</button>
<button onclick="cel('hockey_win')">NHL win</button><button onclick="cel('hockey_conceded')">Goal against (NHL)</button></div>
<div class="btns"><button onclick="fetch('/api/alert/test',{method:'POST'})">Goal alert banner</button></div>
</div>
<h2>Team colours</h2>
<div class="card">
<p class="dim" style="margin-top:0">The colour bar beside each club in the league tables. Tap a colour to change it,
<b>+</b> adds a stripe (up to three, top to bottom). <b>Show</b> puts it on the panel, <b>Save</b> keeps it.
Very dark colours are lifted a little so they still light up.</p>
<input id="q" placeholder="Find a club..." oninput="draw()">
<div id="kits"></div>
<p class="dim" id="none" style="display:none">Clubs appear here once a league table has been on the board.</p>
<div id="msg"></div>
</div>
<script>
const SRC={'built-in':'built-in','yours':'yours','espn':'from ESPN','logo':'from crest','none':'none'};
let K=[],tmr=null,SHIRTS=false;
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function note(t,bad){const m=document.getElementById('msg');m.textContent=t;m.className=bad?'bad':''}
async function post(u,body){const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const j=await r.json().catch(()=>({}));if(!r.ok||j.ok===false)throw new Error(j.error||'Not saved');return j}
const ids=[['g','go','gamma'],['r','ro','red'],['gr','gro','green'],['b','bo','blue']];
function cal(){const o={};for(const [i,,k] of ids)o[k]=+document.getElementById(i).value;return o}
function outs(){for(const [i,o,k] of ids){const v=document.getElementById(i).value;document.getElementById(o).textContent=k==='gamma'?(+v).toFixed(1):v+'%'}}
for(const [i] of ids){const e=document.getElementById(i);
 e.oninput=()=>{outs();clearTimeout(tmr);tmr=setTimeout(()=>post('/api/calibration',Object.assign(cal(),{save:false})),120)};
 e.onchange=()=>post('/api/calibration',Object.assign(cal(),{save:true})).then(()=>note('Saved')).catch(x=>note(x.message,true))}
function resetCal(){document.getElementById('g').value=1;for(const i of ['r','gr','b'])document.getElementById(i).value=100;outs();
 post('/api/calibration',Object.assign(cal(),{save:true})).then(()=>note('Back to normal'))}
async function load(){const d=await (await fetch('/api/kits')).json();
 document.getElementById('g').value=d.calibration.gamma;document.getElementById('r').value=d.calibration.red;
 document.getElementById('gr').value=d.calibration.green;document.getElementById('b').value=d.calibration.blue;outs();
 K=d.kits;SHIRTS=!!d.shirts;document.getElementById('none').style.display=K.length?'none':'block';draw()}
function draw(){const q=document.getElementById('q').value.toLowerCase();const el=document.getElementById('kits');el.innerHTML='';
 for(const k of K){if(!(k.full+' '+k.league+' '+k.abbr).toLowerCase().includes(q))continue;
  const row=document.createElement('div');row.className='kit';
  row.innerHTML='<div class="n">'+esc(k.full)+'<span class="src '+(k.source==='yours'?'yours':'')+'">'+(SRC[k.source]||k.source)+
   '</span><small class="dim">'+esc(k.league)+'</small></div><div class="sws"></div>'+
   '<button data-a="show">Show</button><button class="go" data-a="save">Save</button>'+(k.source==='yours'?'<button data-a="auto">Automatic</button>':'')+
   (SHIRTS?'<select data-a="shirt" title="The shirt on the scorer banners (Premium)"><option value="">Shirt: usual</option>'+
    ['plain','stripes','hoops','halves'].map(p=>'<option value="'+p+'"'+(k.shirt===p?' selected':'')+'>'+p[0].toUpperCase()+p.slice(1)+'</option>').join('')+'</select>':'');
  const sw=row.querySelector('.sws');
  const paint=()=>{sw.innerHTML='';k.colours.forEach((c,i)=>{const ip=document.createElement('input');ip.type='color';ip.value=c;
    ip.title='Stripe '+(i+1);ip.oninput=()=>{k.colours[i]=ip.value};sw.append(ip)});
   if(k.colours.length<3){const a=document.createElement('button');a.textContent='+';a.title='Add a stripe';
    a.onclick=()=>{k.colours.push(k.colours[k.colours.length-1]||'#ffffff');paint()};sw.append(a)}
   if(k.colours.length>1){const m=document.createElement('button');m.textContent='−';m.title='Remove the last stripe';
    m.onclick=()=>{k.colours.pop();paint()};sw.append(m)}};
  paint();
  row.querySelector('[data-a=show]').onclick=()=>post('/api/kits/preview',{full:k.full,league:k.league,colours:k.colours})
   .then(()=>note('On the panel for 12 seconds')).catch(x=>note(x.message,true));
  row.querySelector('[data-a=save]').onclick=()=>post('/api/kits',{full:k.full,colours:k.colours})
   .then(()=>{k.source='yours';draw();note('Saved - the tables use it after the current board')}).catch(x=>note(x.message,true));
  const sh=row.querySelector('[data-a=shirt]');
  if(sh)sh.onchange=()=>post('/api/kits',{full:k.full,shirt:sh.value||null}).then(()=>{k.shirt=sh.value;
   note(sh.value?'Saved - the scorer banners use it':'Back to the usual shirt')}).catch(x=>note(x.message,true));
  const au=row.querySelector('[data-a=auto]');
  if(au)au.onclick=()=>post('/api/kits',{full:k.full,colours:null}).then(()=>{note('Back to automatic - shows next time the table is on');
   k.source='built-in';draw()}).catch(x=>note(x.message,true));
  el.append(row)}}
function cel(n){fetch('/api/celebrate?name='+n+'&team='+encodeURIComponent(document.getElementById('ct').value),{method:'POST'})}
fetch('/api/status').then(r=>r.json()).then(s=>{const el=document.getElementById('ct');const f=s.favs||[];
 for(const t of (f.length?f:[''])){const o=document.createElement('option');o.value=t;o.textContent=t||'Any team';el.append(o)}}).catch(()=>{});
load();
</script></body></html>"""


GALLERY_PAGE = r"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Board gallery</title>""" + APP_HEAD + r"""
<style>""" + _BASE_CSS + r"""
@media (min-width:1024px){body{max-width:1392px}}
.lede{margin:0 0 16px;color:var(--t2);font-size:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:28px 24px}
.g .t{display:flex;align-items:baseline;gap:8px;margin-bottom:8px}
.g .t b{flex:1;font-size:15px;font-weight:600;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.g .k{color:var(--t3);font-size:12px}
.g button.pv{display:block;width:100%;padding:0;border:0;background:#000;border-radius:2px;min-height:0}
.g button.pv:active{transform:none}
.g canvas{display:block;width:100%;aspect-ratio:4/1;background:#000;border-radius:2px}
.g .f{display:flex;align-items:center;gap:8px;margin-top:8px;font-size:13px;color:var(--t3);min-height:44px}
.g .f span{flex:1}
.sh{position:relative;min-height:44px;padding:0 26px 0 14px;border-radius:999px;font-size:13px;white-space:nowrap}
.sh .lamp{position:absolute;top:50%;right:11px;margin-top:-4px;width:8px;height:8px;border-radius:50%;box-shadow:inset 0 0 0 1.5px var(--edge)}
.sh.sending{border-style:dashed}.sh.failed{border-color:var(--against)}
.sh .lamp.sending{box-shadow:inset 0 0 0 1.5px var(--warn)}.sh .lamp.on{background:var(--live);box-shadow:0 0 0 3px rgba(40,220,90,.18)}
.sh .lamp.failed{background:var(--against);box-shadow:none}
.empty{color:var(--t3)}
#toast{position:fixed;z-index:70;left:16px;right:16px;bottom:calc(84px + env(safe-area-inset-bottom));display:none;align-items:center;min-height:48px;
 padding:8px 16px;border-radius:12px;background:var(--s2);border:1px solid var(--rule2);font-weight:600;font-size:14px}
#toast.show{display:flex}#toast.bad{border-color:var(--against)}
@media (min-width:600px){#toast{left:auto;right:32px;bottom:28px;max-width:440px}}
</style></head><body>
""" + nav("/gallery") + r"""
<h1>Board gallery</h1>
<p class="lede">Every board as it last looked on the panel. Tap a picture to step through its pages. Boards that
haven't come round since the scoreboard started aren't here yet.</p>
<div class="grid" id="grid"><p class="empty">Loading…</p></div>
<div id="toast" role="status" aria-live="polite"></div>
<script>
const FAIL="The Pi didn't answer. Nothing changed.";const st={},F={},PEND={},CV=[];
function el(tag,attrs,...kids){const e=document.createElement(tag);for(const k in attrs||{}){
 if(k==='class')e.className=attrs[k];else if(k.startsWith('on'))e[k]=attrs[k];else e.setAttribute(k,attrs[k])}
 for(const c of kids)if(c!=null)e.append(c);return e}
let TT=0;function toast(t,bad){const e=document.getElementById('toast');e.textContent=t;e.className='show'+(bad?' bad':'');clearTimeout(TT);TT=setTimeout(()=>e.className='',2800)}
function ago(s){return s<90?'just now':s<5400?Math.round(s/60)+' min ago':Math.round(s/3600)+' h ago'}
function src(it){return '/api/gallery.png?s=1&key='+encodeURIComponent(it.key)+'&k='+st[it.key]}
async function paint(it,cv){try{const f=await LedDots.load(src(it));F[it.key]=f;LedDots.draw(cv,f)}catch(e){}}
async function show(it,b){if(PEND[it.key]==='sending')return;PEND[it.key]='sending';b.className='sh sending';b.lastChild.className='lamp sending';
 let s0=null;try{s0=await (await fetch('/api/status',{cache:'no-store'})).json()}catch(e){}
 let r=null;try{r=await fetch('/api/show?index='+it.index,{method:'POST'})}catch(e){}
 const t0=Date.now();
 while(r&&r.ok&&Date.now()-t0<4000){await new Promise(z=>setTimeout(z,500));
  try{const s=await (await fetch('/api/status',{cache:'no-store'})).json();if((!s0||s.now_seq!==s0.now_seq)&&s.now_title===it.title){
   delete PEND[it.key];b.className='sh';b.lastChild.className='lamp on';toast('Showing '+it.title+' now');setTimeout(()=>b.lastChild.className='lamp',6000);return}}catch(e){}}
 PEND[it.key]='failed';b.className='sh failed';b.lastChild.className='lamp failed';toast(FAIL,true);
 setTimeout(()=>{delete PEND[it.key];b.className='sh';b.lastChild.className='lamp'},3000)}
async function load(){let L=[];try{L=await (await fetch('/api/gallery')).json()}catch(e){}
 const G=document.getElementById('grid');G.innerHTML='';
 if(!L.length){G.append(el('p',{class:'empty'},'Nothing yet: give the board a minute.'));return}
 for(const it of L){st[it.key]=st[it.key]||0;if(st[it.key]>=it.frames)st[it.key]=0;
  const cv=el('canvas',{role:'img','aria-label':it.title+' as it last looked on the panel'});CV.push([cv,it.key]);
  const line=()=>(it.frames>1?'page '+(st[it.key]+1)+' of '+it.frames+' \u00b7 ':'')+'shown '+ago(it.ago);
  const pg=el('span',{},line());
  const pv=el('button',{class:'pv','aria-label':it.frames>1?'Next page of '+it.title:it.title},cv);
  pv.onclick=()=>{if(it.frames<2)return;st[it.key]=(st[it.key]+1)%it.frames;pg.textContent=line();paint(it,cv)};
  let btn=null;if(it.index>=0){btn=el('button',{class:'sh'},'Show now',el('span',{class:'lamp','aria-hidden':'true'}));btn.onclick=()=>show(it,btn)}
  G.append(el('div',{class:'g'},el('div',{class:'t'},el('b',{},it.title),el('span',{class:'k'},it.kind)),pv,el('div',{class:'f'},pg,btn)));
  paint(it,cv)}}
let RZ=0;window.addEventListener('resize',()=>{clearTimeout(RZ);RZ=setTimeout(()=>{for(const [cv,k] of CV)if(F[k])LedDots.draw(cv,F[k])},150)});
load();
</script></body></html>"""


LOGIN_PAGE = r"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Scoreboard PIN</title>""" + APP_HEAD + r"""
<style>""" + _BASE_CSS + r"""
main{max-width:340px;margin:12vh auto 0;text-align:center}
#pin{font-size:28px;letter-spacing:.3em;text-align:center;width:100%;background:#0d0d0d;color:#eee;border:1px solid #3a3a3a;
 border-radius:8px;padding:12px}
#pin:focus{outline:2px solid #3d7bd9;border-color:transparent}
button.go{width:100%;margin-top:12px;padding:12px;font-size:17px}
#m{min-height:20px;margin-top:10px;font-size:14px;color:#f1a29d}
</style></head><body><main>
<h1>Scoreboard</h1>
<p class="dim">Type the control page's PIN. This phone or computer is then remembered.</p>
<form id="f"><input id="pin" type="password" inputmode="numeric" autocomplete="current-password" pattern="[0-9]*"
 maxlength="8" aria-label="PIN" autofocus>
<button class="go" type="submit">Unlock</button></form>
<div id="m" role="alert"></div>
<p class="dim" style="font-size:13px;margin-top:24px">Forgotten it? The Guide's <i>Control page PIN</i> entry says how to
remove it on the Pi.</p>
</main><script>
document.getElementById('f').onsubmit=async e=>{e.preventDefault();const m=document.getElementById('m');m.textContent='';
 const p=document.getElementById('pin');
 try{const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pin:p.value})});
  const j=await r.json();if(j.ok){const n=new URLSearchParams(location.search).get('next')||'/';
   location.href=n.startsWith('/')&&!n.startsWith('//')?n:'/';return}
  m.textContent=j.error||'Not right';p.value='';p.focus()}catch(err){m.textContent='The board did not answer'}};
</script></body></html>"""
