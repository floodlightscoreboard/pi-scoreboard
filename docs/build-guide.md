# Build and install guide

From a box of parts to live scores on your wall, in about an afternoon. There's no soldering if you
buy the assembled bonnet. The software part takes about 30 minutes, most of it waiting.

If you get stuck at any step, ask in **#help** on the
[Discord](https://discord.gg/sXbhstNmtv). Say which step, which Pi and which panels, and add a photo
if you can.

**Contents**

- [Already have the panels?](#already-have-the-panels)

1. [What you need](#1-what-you-need)
2. [Prepare the memory card](#2-prepare-the-memory-card)
3. [Put the hardware together](#3-put-the-hardware-together)
4. [Switch on and connect to the Pi](#4-switch-on-and-connect-to-the-pi)
5. [Install the scoreboard](#5-install-the-scoreboard)
6. [Set it up from your phone](#6-set-it-up-from-your-phone)
7. [If something's not right](#7-if-somethings-not-right)

---

## Already have the panels?

If you already run a scoreboard, ticker or sign on LED panels, you may not need to buy anything. This
board works with the same parts many of those projects use:

- a **Raspberry Pi 4 or 5**;
- an **Adafruit RGB Matrix Bonnet or HAT**;
- **two 64x32 HUB75 panels**, side by side.

You can try it without touching what you have now. All you need is a **second microSD card**:

1. Shut the Pi down, unplug it and take out the card you use now. Your current setup lives on that
   card, so put it somewhere safe.
2. [Prepare the second card](#2-prepare-the-memory-card) and put it in the Pi.
3. Leave the panels and cables as they are, skip step 3, and carry on from
   [step 4](#4-switch-on-and-connect-to-the-pi).

To go back, shut the Pi down, unplug it and swap the cards over.

**Panels arranged another way?** Setup's *Your panel* step has other layouts, such as two stacked, four
in a square, or 64x64 panels. Two 64x32 panels side by side is the one it's designed for and tested
on. If you try another, tell us how it looks on the [Discord](https://discord.gg/sXbhstNmtv).

---

## 1. What you need

| Part | Notes |
|---|---|
| Raspberry Pi 4 or 5 | The smallest memory is plenty: 2 GB for the Pi 4, 1 GB for the Pi 5. |
| A USB-C power supply for the Pi (optional with a Pi 4) | The bonnet can power a Pi 4 from the panel supply instead. A Pi 5 uses more power, so give it its own. See step 3. |
| Adafruit RGB Matrix Bonnet | Buy it **assembled**, so there's nothing to solder. The Adafruit RGB Matrix HAT works too. |
| Two 64x32 RGB LED panels (HUB75) | They sit side by side to make 128x32. P3 or P4 pitch both work. Most come with a ribbon cable and a power cable each. |
| A 5 V power supply, 4 A or more, with a 2.1 mm barrel plug | This powers the panels, through the bonnet. |
| microSD card, 16 GB or more | Any decent brand. |
| A small flat screwdriver | For the bonnet's power terminal. |

You'll also need a computer with a card reader for one step, and your phone on the same Wi-Fi as the
Pi.

### Shopping list

Prices are roughly what these cost in December 2026. Raspberry Pi prices have gone up several
times this year, so check before you buy. Any shop is fine; these are just examples.

| Part | UK | US |
|---|---|---|
| Raspberry Pi 4, 2 GB | about £54, [The Pi Hut](https://thepihut.com/products/raspberry-pi-4-model-b) | about $68, [Raspberry Pi resellers](https://www.raspberrypi.com/products/raspberry-pi-4-model-b/) |
| Adafruit RGB Matrix Bonnet (3211) | about £15, [The Pi Hut](https://thepihut.com/products/adafruit-rgb-matrix-bonnet-for-raspberry-pi-ada3211) | $14.95, [Adafruit](https://www.adafruit.com/product/3211) |
| Two 64x32 P4 panels | about £36 for two Waveshare panels, [The Pi Hut](https://thepihut.com/products/rgb-full-colour-led-matrix-panel-4mm-pitch-64x32-pixels) | about $36 for two, [Waveshare](https://www.waveshare.com/product/rgb-matrix-p4-64x32.htm) |
| 5 V 4 A supply, 2.1 mm plug | about £22.50, Mean Well GST25A05-P1J, [The Pi Hut](https://thepihut.com) | $14.95, [Adafruit 1466](https://www.adafruit.com/product/1466) |
| microSD card, 16 GB or more | about £6 | about $8 |
| **Total** | **about £135** | **about $140** |

Adafruit's own panels cost about twice as much as Waveshare's and work just as well. Panels sell
out often, so if one shop is out of stock, try another; most 64x32 HUB75 panels with a 3 mm or 4 mm
pitch work. Buy both panels from the same place, so they match.

## 2. Prepare the memory card

1. On your computer, install **Raspberry Pi Imager** from
   [raspberrypi.com/software](https://www.raspberrypi.com/software/).
2. Put the microSD card in the computer and open Imager.
3. Choose:
   - **Device:** the Pi you have (Raspberry Pi 4 or 5).
   - **Operating system:** *Raspberry Pi OS (other)* › **Raspberry Pi OS Lite (64-bit)**. The Lite
     version has no desktop, which leaves more of the Pi for the panels.
   - **Storage:** your microSD card.
4. When Imager offers to **customise the settings**, say yes and fill in:
   - a **hostname**, the Pi's name on your network: something like `scoreboard`;
   - a **username and password**: write them down with the hostname, you'll need all three in step 4;
   - your **Wi-Fi** name and password, and your country;
   - under Services, **enable SSH** with password login.
5. Write the card. It takes a few minutes. When Imager says it's done, take the card out.

## 3. Put the hardware together

Do all of this with **everything unplugged**.

![How the parts connect: the bonnet on the Pi, ribbon 1 from the bonnet to panel 1's IN, ribbon 2 from panel 1's OUT to panel 2's IN, the panel power cable from the bonnet's + and − terminal to both panels, the 5 V supply into the bonnet's jack, and, optionally, the Pi on its own USB-C supply](images/wiring.svg)

1. **Card into the Pi.** Push the microSD card into the slot on the underside of the Pi.
2. **Bonnet onto the Pi.** Line the bonnet's 2x20 socket up over the Pi's 40 pins and press it down
   evenly, so every pin goes in. It sits over the whole of the Pi.
3. **Panel power cable to the bonnet.** Loosen the two screws on the bonnet's terminal block. Push the
   **red** fork under the **+** screw and the **black** fork under the **−** screw, then tighten them.
   The cable's other end has a plug for each panel: push one into each panel's power socket.
4. **Ribbon 1: bonnet to panel 1.** Each panel has two ribbon sockets and printed arrows that point
   from **IN** to **OUT**. Plug a ribbon from the bonnet into panel 1's **IN** socket. The plugs only
   fit one way round. A ribbon in an OUT socket won't harm anything, but the panel will stay dark.
5. **Ribbon 2: panel 1 to panel 2.** Plug a second ribbon from panel 1's **OUT** to panel 2's **IN**.
6. **Lay the panels side by side**, face down, and fix them together the way your frame or case
   allows. Make sure the printed arrows on both panels point the same way.
7. **Power.** Plug the 5 V 4 A supply into the bonnet's round jack. The bonnet's green light next to
   the jack should come on: that means the panel power is good. The bonnet also powers the Pi from
   the same supply, so the Pi starts too. If you have a USB-C supply for the Pi, you can plug that in
   as well.

The panels stay dark for now. That's normal: nothing is driving them yet.

> **One supply or two?** Either works. One 5 V supply into the bonnet runs the panels and the Pi. A
> second supply for the Pi gives it its own power, which Adafruit suggests and which helps if the
> board restarts during big, bright celebrations. If yours does, add the Pi's own supply or use a
> bigger panel supply. With a **Pi 5**, always use the Pi's own supply: it needs more than a Pi 4.

## 4. Switch on and connect to the Pi

Give the Pi two or three minutes on its first start: it sets itself up and joins your Wi-Fi.

Then open a terminal on your computer:

- **Windows:** press Start, type **PowerShell** and open it.
- **Mac:** open **Terminal** (in Applications › Utilities).
- **Linux:** open your terminal.

Type `ssh`, a space, your username, `@`, your hostname and `.local`, then press Enter. Use the
username and hostname you chose in Imager. For example, with the username `jo` and the hostname
`scoreboard`:

```bash
ssh jo@scoreboard.local
```

In general, it's `ssh <username>@<hostname>.local`, with your own names and without the `< >`.

The first time, it asks whether to trust the Pi: type `yes`. Then type your password. Nothing
appears as you type it; that's normal. When the line starts with your username and hostname
(`jo@scoreboard`), you're on the Pi.

> **Can't find the Pi?** Wait another minute and try again. If it still fails, find the Pi's address
> in your router's list of devices (it looks like `192.168.1.20`) and use that:
> `ssh jo@192.168.1.20` (with your own username).

## 5. Install the scoreboard

**First, turn off the Pi's sound.** The Pi's sound chip clashes with the panels and causes flicker.
Copy this whole line, paste it in (right-click pastes in PowerShell) and press Enter:

```bash
echo "dtparam=audio=off" | sudo tee -a /boot/firmware/config.txt && sudo reboot
```

> **"No such file or directory"?** An older Raspberry Pi OS keeps that file in `/boot`. Use
> `/boot/config.txt` in the line instead of `/boot/firmware/config.txt`.

The Pi restarts and your terminal disconnects. Wait a minute, then connect again with the same
`ssh` line as before.

**Now install the scoreboard** with this one line:

```bash
curl -fsSL https://raw.githubusercontent.com/FloodlightScoreboard/pi-scoreboard/main/get.sh | sudo bash
```

It downloads the latest release, checks the whole file arrived, and installs everything,
including the LED panel library. (Every update after that has to be signed by us, or the board refuses it.) It takes **5 to 10 minutes**. Leave it until it finishes and prints
the board's address.

When it's done, the panels light up and say **SET ME UP**. That's the end of the typing: you can close
the terminal.

## 6. Set it up from your phone

1. With your phone on the same Wi-Fi, **scan the QR code** on the panel. If your camera doesn't open
   it, type the address shown on the panel into your phone's browser.
2. Setup walks you through five short steps:
   1. **Your panel:** pick *Two side by side*, the Adafruit bonnet, your Pi and your panels' pitch.
      The **panel test** numbers each panel and draws an arrow pointing up. If they read **2 1**,
      swap the panels over (or the ribbons). If the arrows point down, tick *upside down*.
   2. **Your teams**, and any rivals you love to see lose.
   3. **Where you are:** your town, for the weather and the time zone.
   4. **What to show:** tick the leagues and boards you want. Your teams' are ticked for you.
   5. **Extras:** a welcome message, and your Fantasy Premier League team ID if you play.
3. Tap **Save and finish**. The phone says *You're all set*, the panel shows your welcome message,
   and your boards start.

Add the control page to your phone's home screen so it's one tap away. On an iPhone use Share ›
*Add to Home Screen*; on Android use ⋮ › *Add to Home screen*. The **Guide** tab in the control page
explains every setting.

**Premium:** if you've joined on [Patreon](https://www.patreon.com/FloodlightScoreboard), go to
**Health › Premium › Unlock Premium** and follow the steps. The board installs it by itself.

## 7. If something's not right

| What you see | What to try |
|---|---|
| The bonnet's green light is off | The panel supply isn't reaching the bonnet. Check the plug in the round jack and the wall socket. |
| The panels stay dark after the install | Check the ribbon goes into panel 1's **IN**, not OUT, and the panel power plugs are pushed fully home. Then on the Pi run `sudo systemctl restart scoreboard`. |
| One panel works, the other is dark | Check ribbon 2 runs from panel 1's **OUT** to panel 2's **IN**, and panel 2's power plug. |
| The two halves are the wrong way round | Swap the two panels over, or see *Halves of the panel swapped* in the Guide's Troubleshooting section. |
| The picture is upside down | Setup › Run setup again › *Your panel* › tick *upside down*. |
| Flicker | Check the sound is off (step 5), then the Health page's *Smooth & flicker-free* check. |
| A garbled or glitchy picture | Setup › Advanced › *GPIO slowdown*: try one higher, then one lower. On a Pi 5, then try the other *Pi 5 only: panel driver*. |
| Random restarts, or panels that dim when bright | Power. Use a 5 V supply of 4 A or more for the panels, or give the Pi its own USB-C supply too. |
| `ssh` says it can't find `<hostname>.local` | Check the hostname matches the one you set in Imager, or use the Pi's number address from your router, as in step 4. |
| Setup won't open on the phone | Make sure the phone is on the same Wi-Fi as the Pi (not mobile data). |

The **Health** page in the control page shows the temperature, power and data sources. Its **Get
support info** button makes one paste with everything a helper needs, with personal details taken
out. Paste it in **#help** on the [Discord](https://discord.gg/sXbhstNmtv).

---

Adafruit's own [RGB Matrix Bonnet guide](https://learn.adafruit.com/adafruit-rgb-matrix-bonnet-for-raspberry-pi)
has close-up photos of the bonnet, the terminal block and the ribbon sockets.
