# Pi Floodlight Scoreboard

A sports scoreboard for an LED panel, run by a Raspberry Pi and set up from your phone.

[![The scoreboard running a made-up league: game day, then a late touchdown](docs/images/demo.gif)](https://floodlightscoreboard.github.io/pi-scoreboard/)

**[Try it in your browser](https://floodlightscoreboard.github.io/pi-scoreboard/)**: the real software, running on a made-up league.

It shows live scores, results and fixtures for the NFL, the NBA, the NHL and college games, soccer,
rugby, cricket, golf and F1. It also has league tables (rugby with bonus points) and a countdown to your
team's next game. When your team scores you get celebrations, and touchdowns, goals and tries in
other games appear as alerts. It can also show the Six Nations title race, golf majors and the Ryder Cup, the weather,
Fantasy Premier League, Spotify, stocks, a clock, messages and your own GIFs.

![Your live card, a goal alert, full time, the table, then an NFL live card and a touchdown, on two 64x32 panels (made-up clubs)](docs/images/sheet.png)

The board is free software. Everything on the free board stays free. **[Premium](#premium)** only
adds extras: the features that understand the match, for £4 a month on
[Patreon](https://www.patreon.com/FloodlightScoreboard).
Setup marks the premium options.

Everything is controlled from a web page on the Pi, the **control page**, which you can add to
your phone's home screen. It has a **Guide** tab that explains every setting.

Questions, ideas or a board to show off? Join the **[Floodlight Scoreboard Discord](https://discord.gg/sXbhstNmtv)**.

---

## What you need

New to LED panels? The **[build and install guide](docs/build-guide.md)** takes you from a box of
parts to live scores, step by step, with a wiring diagram.

Already have the panels? [Try it on a spare microSD card](docs/build-guide.md#already-have-the-panels): your
current setup stays as it is.

| Part | Notes |
|---|---|
| Raspberry Pi 4 | 2 GB is plenty. Tested on Raspberry Pi OS Lite 64-bit (Trixie, the October 2026 release), and on Bullseye. The Pi 5 isn't supported yet. |
| Adafruit RGB Matrix HAT or Bonnet | Drives the panels from the Pi. |
| Two 64x32 RGB LED panels | HUB75, side by side to make 128x32. P3 or P4 pitch both work. |
| 5V power supply, 4A or more | For the panels; the HAT can feed the Pi too. |
| microSD card, 16 GB or more | With Raspberry Pi OS. |

Before you start, turn off the Pi's sound, because it clashes with the panels. Add
`dtparam=audio=off` to `/boot/config.txt` (or `/boot/firmware/config.txt`) and reboot.

## Install

On the Pi, in a terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/FloodlightScoreboard/pi-scoreboard/main/get.sh | sudo bash
```

It downloads the latest release, checks it against its published SHA-256 checksum, unpacks it to
`~/pi-scoreboard` and runs the installer. The first install takes 5-10 minutes: it installs the LED
panel library, a `scoreboard` service that starts at boot, and the `scoreboard` command.

When it's done, the panel says **SET ME UP** with a QR code: scan it with your phone (or open the
address it shows) to pick your teams, your town and your boards. The boards start as soon as you finish.

<details><summary>Installing from a downloaded zip instead</summary>

Download `pi-scoreboard-<version>.zip` from the
[releases](https://github.com/FloodlightScoreboard/pi-scoreboard/releases), then:

```bash
cd ~
unzip ~/Downloads/pi-scoreboard-*.zip
cd pi-scoreboard
sudo bash install.sh
```
</details>

## Set it up

1. On your phone (same Wi-Fi), scan the QR code on the panel, or open the address it shows. Later,
   **http://<hostname>.local/** works too, with the hostname you chose in Imager.
2. Tap **Set up the board**. Then:
   - pick your teams;
   - search for your town (this sets the weather and the time zone);
   - tick the boards you want.

   That's it. Countdowns, the match-day show, celebrations and the Coming up board all follow your
   teams.
3. Optional:
   - **Settings:** speeds, night dimming, alerts, match day, TV channels and the board order.
   - **Colours:** calibrate the panel with the test card.
   - **Add to Home Screen:** iPhone: Share → *Add to Home Screen*; Android: ⋮ → *Add to Home
     screen*.

**Taking it to a friend's?** Plug it in there and scan the code on the panel: you pick their Wi-Fi and type
its password on your phone. The same goes for a new router at home.

The **Guide** tab explains every setting and feature. It has a search box, and **Download** saves a
copy.

## Premium

Premium adds the parts that understand the match:

- **The match-day show:** the build-up, line-ups and the weather at the ground before kick-off, and
  the story of the game after full time.
- **41 match-day extras:** goal replays, player cards, a stadium that fills up, a tifo with your message,
  a sticker album, the title race and more. Pick Essential, Recommended or Full, and try any of them
  with **Show me**.
- **The games room:** pool, table tennis, an arcade and penalties at home with your phone as the controller,
  draft night, a sweepstake, and a visitor's team on the board for the evening. (The darts scorer and quiz
  night are free.)
- **The Pulse** and the match stats cards: who was on top, minute by minute.
- **The Director:** a split screen when two of your games overlap, and corner scores.
- **TV Sync:** your games' scores when your TV shows them, never before.
- **As It Stands and What it means:** the table as it stands during a round, and what the result did.
- **Full celebrations**, scaled to the moment, and **Occasions:** finals, title deciders and derbies,
  with Rival watch and scorer banners.
- **The walk-out** at kick-off.
- **Cricket celebrations and Test match pages:** wickets, hundreds and sixes over whatever's on, the day over by over, lunch, tea and
  stumps, and the Ashes. Before a Test, a picture of the ground and what happened there last time.
- **Last night's darts:** the PDC's results the morning after, with flags, set by set, and the world rankings. It uses your own free key from
  [Darts API](https://dartsapi.com).
- **The rain radar** (UK): the last hour of rain crossing a map of where you live, when it reaches you, and the rain at the ground.
- **More quiet scenes** for evenings with nothing on: a window with your own sky and weather, an aquarium in your team's colours, and
  the northern lights. (The empty ground and the log fire are free, and so is On a call, the light for your study door.)
- **Six Nations, Rugby World Cup, Women's World Cup and Euro 2028 modes**, and **golf extras:** majors, your players picked out and
  the Ryder Cup: the pairs, the board as it stands and the flag at the end.
- **The Almanac**, your club's history on the board, and the season reel.
- **The watch party** and the household prediction league.
- **Modes** (Match day, Work, Watch party, Night), **Recording mode**, **the Programme** and
  **While You Were Out**.
- **Bigger panels:** companions beside and below the main board, full-height 128x64 designs.
- **Updates and support:** new Premium features and fixes as they're made, and members-only help on
  [Discord](https://discord.gg/sXbhstNmtv).

**How to get it:** join Premium on [Patreon](https://www.patreon.com/FloodlightScoreboard) (£4 a month,
or £40 a year when Patreon offers yearly plans). Then on the control page go to **Health › Premium ›
Unlock Premium**, enter the code it shows on your phone, sign in with Patreon and confirm. The board
installs Premium by itself, and **Check for updates** keeps it up to date. Over SSH:
`sudo scoreboard premium link`.

- One membership covers up to 3 boards.
- If you cancel, your board keeps everything it has; new Premium updates stop until you rejoin.
- Patreon handles the payment. The board only gets a key, and sends only its name and version.
- By joining you agree to the [Premium terms](https://floodlight-licence.floodlightscoreboard.workers.dev/terms). See the [privacy notice](https://floodlight-licence.floodlightscoreboard.workers.dev/privacy) for what's kept.

## Updating

Either of these installs the newest release:

- On the control page: **Health › Updates › Check for updates**, then **Install**.
- On the Pi: `sudo scoreboard update`

Every download is checked against its SHA-256 checksum and for our signature, test-started with your settings and backed
up first. Your settings, logos and GIFs are kept. If the new version can't start, the previous one
is put back by itself; `sudo scoreboard rollback` (or **Go back** on the Updates card) does it by
hand. A zip can still be installed from the Updates card (with your PIN, or a code off the board), or on
the Pi with `sudo scoreboard install <zip>`.

With Premium unlocked, the same command keeps the premium pack up to date too.

To try pre-releases, add this to `config.yaml` (or use `sudo scoreboard update --beta` once):

```yaml
updates:
  channel: beta
```

## The scoreboard command

```bash
sudo scoreboard update          # install the newest release (--check: only look; -y: don't ask)
sudo scoreboard rollback        # the version before the last update
sudo scoreboard restart
scoreboard status               # version, running or not, the control page's address
scoreboard logs                 # the live log (Ctrl+C to stop)
sudo scoreboard run-as scoreboard   # run as its own user once the panel is set up (run-as root: back)
python3 main.py --preview --port 8080   # try it without panels: a live picture in your browser
```

## Troubleshooting

The **Health** page shows the temperature, power, data sources, recent problems and flicker checks.
**Get support info** under Recent problems makes one paste for whoever is helping (version, the Pi,
the panel, the data sources and the recent log), with personal details taken out.
The Guide's *Troubleshooting* section covers:

- a blank panel;
- flicker;
- halves of the panel swapped;
- colours;
- crests;
- leagues that never show.

Still stuck? Ask in **#help** on the [Discord](https://discord.gg/sXbhstNmtv) and paste the support info.

## Data, logos and credits

- Scores, fixtures, tables and news come from ESPN's public website feed. Weather data comes from
  MET Norway (CC BY 4.0), and place search from OpenStreetMap (© OpenStreetMap contributors, ODbL). Stock prices come from Yahoo Finance, and Fantasy Premier
  League data from the FPL website. F1 session times, grids, results and standings: Data
  provided by [jolpica-f1 API](https://github.com/jolpica/jolpica-f1). F1 tyre data from [OpenF1](https://openf1.org).
  Both are for non-commercial use. The outlines of the F1 circuits, and the history in Premium's race week, are from
  [F1DB](https://github.com/f1db/f1db) (CC BY 4.0), shortened and resampled. Premium's cricket history contains information from
  [Cricsheet](https://cricsheet.org), made available under the
  [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/).
  The Premium rain radar uses the Met Office's radar pictures (British Crown copyright, the Met Office, CC BY-SA 4.0) on a map
  made from Natural Earth and GeoNames (CC BY 4.0). Premium's darts results come from [Darts API](https://dartsapi.com) with each owner's own
  key, under its terms. None of these are official services for this product. If one
  changes, that board shows less or skips until it's fixed.
- Team and competition logos are downloaded from ESPN onto your own Pi when they're first shown.
  They belong to their clubs and competitions and are not part of this package.
- Third-party software and fonts are listed, with their licences, in
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Licence

The Pi Floodlight Scoreboard is free software: you can redistribute it and/or modify it under the
terms of the GNU General Public License as published by the Free Software Foundation, either
version 2 of the License, or (at your option) any later version. It is distributed in the hope that
it will be useful, but WITHOUT ANY WARRANTY; see [LICENSE](LICENSE) for details.

Copyright (C) 2026 The Pi Floodlight Scoreboard authors. Fonts and bundled libraries keep their
own licences, listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The LED panel library
([hzeller/rpi-rgb-led-matrix](https://github.com/hzeller/rpi-rgb-led-matrix), GPL-2.0) is downloaded
by the installer, not included.

## Folder layout

```
main.py              start here (also --preview, --check)
config.yaml          your settings (made by the Setup and Settings pages)
config.starter.yaml  the settings a new board starts with
get.sh               one-line installer for a new board (latest release)
install.sh           installer, service and the scoreboard command
scoreboard/          the app (boards/, the control page, the guide, cli.py, release.py)
fonts/               bitmap fonts and their licences
gifs/                your own GIFs, played between boards
logos/override/      your replacement logos
extras/retro/        original retro animations to copy into gifs/
tools/               add_logo.py, spotify_auth.py, find_leagues.py, update_config.py, make_package.py,
                     release_notes.py
tests/               offline demos and checks: python3 tests/run_all.py
premium/             the premium pack, when installed (its own repository; not part of this one)
RELEASING.md         how a version becomes a release (for maintainers)
docs/images/         the pictures on this page (made-up clubs; tools/make_readme_pictures.py; not in the package)
```

## Not affiliated

Floodlight Scoreboard is an independent project. It is not affiliated with, or endorsed by, any
league, club or data provider. Team names and scores belong to their owners.
