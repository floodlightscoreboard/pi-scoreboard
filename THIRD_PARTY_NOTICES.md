# Third-party software, fonts and data

## Included in this package

| What | Where | Licence |
|---|---|---|
| X11 "misc-fixed" bitmap fonts (4x6, 5x7, 5x8, 6x10, 6x12, 6x13B, 7x13B, 7x14B, 8x13B, 9x15B, 9x18B, 10x20) by Markus Kuhn and the X.Org contributors | `fonts/*.bdf` | Public domain ("Public domain font. Share and enjoy.") |
| Tom Thumb bitmap font | `fonts/tom-thumb.bdf` | MIT licence (as distributed with rpi-rgb-led-matrix) |
| Permanent Marker by Font Diner | `fonts/PermanentMarker-Regular.ttf` | Apache License 2.0, see `fonts/PermanentMarker-LICENSE.txt` |
| **segno** 1.6.6 QR code encoder by Lars Heuer (for the watch-party predictor's code) | `scoreboard/vendor/segno/` | BSD 3-Clause licence, see `scoreboard/vendor/segno/LICENSE` |
| **Plus Jakarta Sans** (© 2020 The Plus Jakarta Sans Project Authors, github.com/tokotype/PlusJakartaSans), the control page's typeface, variable weight 200-800, Latin and Latin Extended, as packaged by Fontsource 5.3.0 | `scoreboard/static/fonts/plus-jakarta-sans-*.woff2` | SIL Open Font License 1.1, see `scoreboard/static/fonts/OFL-PlusJakartaSans.txt`. Unmodified; may not be sold on its own. |
| Pixel lettering converted from **Press Start 2P** (© 2012 The Press Start 2P Project Authors) and **Silkscreen** (© 2001 Jason Kottke) | `scoreboard/pixelfont_extra.py` (the "Arcade" and "Screen" lettering) | SIL Open Font License 1.1, see `fonts/OFL.txt`. These modified versions are distributed under the same licence and may not be sold on their own. |

Everything else in this package, including the boards, the control page, the guide, the retro
animations in `extras/retro/` and the icons, was written for this project.

## Installed separately by install.sh (not included in the zip)

| What | Licence |
|---|---|
| rpi-rgb-led-matrix by Henner Zeller, github.com/hzeller/rpi-rgb-led-matrix (the LED panel driver) | GNU General Public License v2.0 |
| Pillow | MIT-CMU (HPND) |
| PyYAML | MIT |
| Requests | Apache License 2.0 |

## Data used at run time

The board fetches these on your own Pi, for your own display:

- ESPN's public website feed (scores, fixtures, tables, news, team logos);
- MET Norway's Locationforecast (weather; data under CC BY 4.0, "Weather data from MET Norway",
  api.met.no; the Norwegian Meteorological Institute's terms of service apply);
- OpenStreetMap's Nominatim (place search in Setup and for the ground on match day; data © OpenStreetMap
  contributors under the ODbL, openstreetmap.org/copyright; used under the Nominatim usage policy:
  only on request, cached, at most one request a second);
- Yahoo Finance (stock prices);
- the Fantasy Premier League website (your FPL team);
- Spotify's Web API (now playing, with your own Spotify developer app);
- the Jolpica F1 API (api.jolpi.ca: F1 session times, qualifying grids, results and standings for the F1
  weekend card and Lights Out), a free community service that continues the Ergast API. Data provided by
  jolpica-f1 API (github.com/jolpica/jolpica-f1), under CC BY-NC-SA 4.0: non-commercial use only, which is
  why nothing in Premium uses it;
- the OpenF1 API (api.openf1.org: the tyre stints after a race), an unofficial, open-source project. Tyre data from
  OpenF1 (openf1.org), under CC BY-NC-SA 4.0: non-commercial use only, so nothing in Premium uses it either.

The outlines of the F1 circuits (scoreboard/art/circuits.json) are made from F1DB, github.com/f1db/f1db, under CC BY 4.0
(creativecommons.org/licenses/by/4.0): resampled, scaled and turned the way the cars go by tools/make_f1_circuits.py.

They are not official services for this product, and each has its own terms of use. Team and
competition logos and names are trademarks of their owners.
