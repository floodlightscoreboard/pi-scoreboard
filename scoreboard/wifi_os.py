# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The Pi's own Wi-Fi, on both kinds of Raspberry Pi OS (W165). wifi.py decides what to do; this does it.

Raspberry Pi OS changed how it looks after Wi-Fi, so there are two ways of doing the same six things:

- **Wpa** (Bullseye and before): wpa_supplicant looks after the networks and dhcpcd gets the address. The board
  talks to wpa_supplicant down its own control socket, as wpa_cli and raspi-config do. The networks are kept in
  /etc/wpa_supplicant/wpa_supplicant.conf.
- **Nm** (Bookworm and later): NetworkManager looks after both. The board asks it through nmcli, and hands it a new
  network as a file only root can read, so that a password is never on a command line.

Both give: status(), scan(), saved(), join(), add(), forget(), hotspot_up(), hotspot_down().

WPA2 only needs a key worked out from the password and the network's name, so where that will do it's what's saved
(psk() below), and not the password. WPA3 needs the password itself. Either way it's in a file only root can read.

Nothing here is ever logged with a password in it, or a network's name.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import socket
import subprocess
import time
import uuid as _uuid
from typing import Dict, List, Optional, Tuple

log = logging.getLogger(__name__)

HOT_ADDRESS, HOT_BITS = "10.42.0.1", 24
HOT_NAME = "Floodlight-"
HOT_CHANNEL, HOT_FREQ = 6, 2437                      # allowed everywhere, and every phone can hear it
WPA_DIRS = ("/run/wpa_supplicant", "/var/run/wpa_supplicant")
NM_DIR, NM_RUN = "/etc/NetworkManager/system-connections", "/run/NetworkManager/system-connections"
NOT_LAN = ("lo", "tailscale", "docker", "veth", "br-", "wg", "tun", "tap", "virbr")


class WifiError(Exception):
    """why: password, refused (it won't have us, and didn't say it was the password), gone, address, or failed - the same
    words as wificard.PROBLEMS."""

    def __init__(self, why: str, detail: str = ""):
        super().__init__(detail or why)
        self.why = why


# ================================================================== small things both need
def psk(password: str, ssid: bytes) -> str:
    """The WPA2 key for this password on this network, as 64 hex digits."""
    return hashlib.pbkdf2_hmac("sha1", password.encode("utf-8"), ssid, 4096, 32).hex()


def check(ssid: str, password: str) -> Tuple[bytes, str]:
    """The name as bytes, and the password, if they could be a real network's. ValueError says what's wrong."""
    name = str(ssid or "").encode("utf-8")
    if not name.strip():
        raise ValueError("Which Wi-Fi? It needs a name.")
    if len(name) > 32:
        raise ValueError("That name is too long for a Wi-Fi network.")
    if "\x00" in ssid or "\n" in ssid or "\r" in ssid:
        raise ValueError("That name has something in it a network can't have.")
    pw = str(password or "")
    if pw and not 8 <= len(pw.encode("utf-8")) <= 63:
        raise ValueError("A Wi-Fi password has 8 to 63 characters.")
    if any(ord(ch) < 32 for ch in pw):
        raise ValueError("That password has something in it a Wi-Fi password can't have.")
    return name, pw


def run(cmd: List[str], timeout: float = 20.0) -> Tuple[int, str]:
    """A command's exit code and everything it said, in English whatever the Pi is set to."""
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                           env=dict(os.environ, LC_ALL="C", LANG="C"))
        return p.returncode, p.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    except OSError as e:
        return 127, str(e)


def addresses() -> List[Tuple[str, str]]:
    """[(wlan0, 192.168.1.50)]: this Pi's addresses on a home network, not one it gave itself for want of an answer."""
    out = []
    code, text = run(["ip", "-4", "-o", "addr", "show"], 5)
    for line in text.splitlines() if code == 0 else []:
        m = re.match(r"\d+:\s+(\S+)\s+inet\s+([\d.]+)", line)
        if m and not m.group(1).startswith(NOT_LAN) and not m.group(2).startswith(("169.254.", "127.")) \
                and m.group(2) != HOT_ADDRESS:
            out.append((m.group(1), m.group(2)))
    return out


def wireless() -> str:
    """The Wi-Fi's name to Linux (wlan0), or ''."""
    try:
        names = sorted(n for n in os.listdir("/sys/class/net") if os.path.isdir("/sys/class/net/%s/wireless" % n)
                       or os.path.exists("/sys/class/net/%s/phy80211" % n))
    except OSError:
        return ""
    return next((n for n in names if not n.startswith("p2p")), "")


def tidy(found: List[dict], saved=()) -> List[dict]:
    """One line for each name, the strongest, best first. (A house's router and its boosters all share one name.)"""
    best: Dict[str, dict] = {}
    for n in found:
        if n["ssid"].strip("\x00 ") and (n["ssid"] not in best or n["signal"] > best[n["ssid"]]["signal"]):
            best[n["ssid"]] = n
    for n in best.values():
        n["saved"] = n["ssid"] in saved
    return sorted(best.values(), key=lambda n: (-n["signal"], n["ssid"].lower()))


def strength(dbm: float) -> int:
    """0 to 100 from a signal in dBm, the way NetworkManager counts it."""
    return max(0, min(100, int(round(2 * (dbm + 100)))))


def wait_address(iface: str, secs: float) -> str:
    """The address this Wi-Fi gets from its router, or '' if none comes in time."""
    end = time.monotonic() + secs
    while True:
        a = next((a for i, a in addresses() if i == iface), "")
        if a or time.monotonic() >= end:
            return a
        time.sleep(0.5)


def _security(flags: str) -> str:
    """'open', 'wpa' (WPA2 and before), 'both' (WPA2 and WPA3), 'wpa3' (WPA3 alone), or 'other' (it wants a username
    too, or it's ancient WEP)."""
    f = flags.upper()
    if "EAP" in f or "802.1X" in f or "WEP" in f:
        return "other"
    two = "PSK" in f if "PSK" in f or "SAE" in f else "WPA1" in f or "WPA2" in f     # (wpa_supplicant writes WPA3 as WPA2-SAE)
    three = "SAE" in f or "WPA3" in f
    if two or three:
        return "both" if two and three else "wpa" if two else "wpa3"
    return "open"


# ================================================================== Bullseye: wpa_supplicant and dhcpcd
def _unescape(s: str) -> bytes:
    """wpa_supplicant prints a name with \\xNN, \\", \\\\, \\e, \\n, \\r and \\t in place of anything odd."""
    out, i, raw = bytearray(), 0, s.encode("utf-8", "surrogateescape")
    plain = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("e"): 27, ord("\\"): 92, ord('"'): 34}
    while i < len(raw):
        if raw[i] == 92 and i + 1 < len(raw):
            if raw[i + 1] == ord("x") and i + 3 < len(raw):
                try:
                    out.append(int(raw[i + 2:i + 4], 16))
                    i += 4
                    continue
                except ValueError:
                    pass
            if raw[i + 1] in plain:
                out.append(plain[raw[i + 1]])
                i += 2
                continue
        out.append(raw[i])
        i += 1
    return bytes(out)


def _name(s: str) -> str:
    return _unescape(s).decode("utf-8", "replace")


class _Control:
    """One end of wpa_supplicant's control socket."""
    _n = 0

    def __init__(self, path: str):
        _Control._n += 1
        self.mine = "/tmp/scoreboard_wpa_%d_%d" % (os.getpid(), _Control._n)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            if os.path.exists(self.mine):
                os.unlink(self.mine)
            self.sock.bind(self.mine)
            self.sock.connect(path)
        except OSError:
            self.close()
            raise

    def ask(self, cmd: str, timeout: float = 5.0) -> str:
        """The answer to a command. Anything it says of its own accord meanwhile (<3>...) isn't the answer."""
        self.sock.settimeout(timeout)
        self.sock.send(cmd.encode("utf-8"))
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            d = self.sock.recv(65536)
            if not d.startswith(b"<"):
                return d.decode("utf-8", "surrogateescape")
        raise socket.timeout("no answer")

    def heard(self, secs: float) -> str:
        """The next thing it says of its own accord, or '' if it stays quiet for that long."""
        self.sock.settimeout(max(0.05, secs))
        try:
            return self.sock.recv(65536).decode("utf-8", "surrogateescape")
        except (socket.timeout, OSError):
            return ""

    def close(self):
        try:
            self.sock.close()
        finally:
            try:
                os.unlink(self.mine)
            except OSError:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class Wpa:
    kind = "wpa"

    def __init__(self, iface: str, path: str = ""):
        self.iface = iface
        self.path = path or next((os.path.join(d, iface) for d in WPA_DIRS if os.path.exists(os.path.join(d, iface))), "")
        self._hot: Optional[str] = None                 # the hotspot's number in wpa_supplicant's list, while it's up

    def ok(self) -> bool:
        try:
            return bool(self.path) and self._ask("PING").startswith("PONG")
        except OSError:
            return False

    def _ask(self, cmd: str) -> str:
        with _Control(self.path) as c:
            return c.ask(cmd)

    def _do(self, *cmds: str):
        """Commands that must each say OK. (The command isn't in the message: it may have a key in it.)"""
        with _Control(self.path) as c:
            for cmd in cmds:
                if not c.ask(cmd).startswith("OK"):
                    raise WifiError("failed", "wpa_supplicant wouldn't %s" % " ".join(cmd.split(" ")[:1]).lower())

    def _status(self) -> Dict[str, str]:
        out = {}
        for line in self._ask("STATUS").splitlines():
            k, _, v = line.partition("=")
            out[k] = v
        return out

    def _list(self) -> List[Tuple[str, str, str]]:
        """[(number, name, flags)] of the networks it has."""
        out = []
        for line in self._ask("LIST_NETWORKS").splitlines()[1:]:
            part = line.split("\t")
            if len(part) >= 2:
                out.append((part[0], _name(part[1]), part[3] if len(part) > 3 else ""))
        return out

    # ---- what's going on
    def status(self) -> dict:
        st = self._status()
        on = st.get("wpa_state") == "COMPLETED" and st.get("mode") != "AP"
        sig = None
        if on:
            m = re.search(r"RSSI=(-?\d+)", self._ask("SIGNAL_POLL"))
            sig = strength(int(m.group(1))) if m else None
        return {"ssid": _name(st.get("ssid", "")) if on else "", "signal": sig}

    def scan(self, secs: float = 10.0) -> List[dict]:
        with _Control(self.path) as c:
            c.ask("ATTACH")
            for _ in range(4):                         # it may be scanning already
                if c.ask("SCAN").startswith("OK"):
                    break
                time.sleep(1.0)
            end = time.monotonic() + secs
            while time.monotonic() < end:
                said = c.heard(end - time.monotonic())
                if "CTRL-EVENT-SCAN-RESULTS" in said or "CTRL-EVENT-SCAN-FAILED" in said:
                    break
            found = []
            for line in c.ask("SCAN_RESULTS").splitlines()[1:]:
                part = line.split("\t")
                if len(part) >= 5:
                    found.append({"ssid": _name(part[4]), "signal": strength(int(part[2])), "security": _security(part[3])})
        return tidy(found, self.saved())

    def saved(self) -> List[str]:
        return list(dict.fromkeys(name for i, name, _f in self._list() if i != self._hot))

    # ---- changing it
    def _define(self, name: bytes, password: str, hidden: bool) -> str:
        n = self._ask("ADD_NETWORK").strip()
        if not n.isdigit():
            raise WifiError("failed", "wpa_supplicant wouldn't take another network")
        self._do("SET_NETWORK %s ssid %s" % (n, name.hex()),
                 "SET_NETWORK %s psk %s" % (n, psk(password, name)) if password else "SET_NETWORK %s key_mgmt NONE" % n,
                 *(["SET_NETWORK %s scan_ssid 1" % n] if hidden else []))
        return n

    def _enable_all(self):
        for i, _name_, _f in self._list():
            if i != self._hot:
                self._ask("ENABLE_NETWORK " + i)

    def _save(self):
        if not self._ask("SAVE_CONFIG").startswith("OK"):
            raise WifiError("failed", "the Pi's Wi-Fi settings can't be saved: wpa_supplicant.conf needs update_config=1")

    def add(self, ssid: str, password: str, security: str = "") -> None:
        """Remember a network that needn't be in range."""
        name, password = check(ssid, password)
        if security == "wpa3":
            raise WifiError("failed", "it only speaks WPA3, which this Pi's system can't")
        old = [i for i, n, _f in self._list() if n == ssid]
        n = self._define(name, password, hidden=True)   # (it may be a hidden one: nobody can tell from here)
        self._do(*("REMOVE_NETWORK " + i for i in old))
        self._ask("ENABLE_NETWORK %s" % n)
        self._save()

    def forget(self, ssid: str) -> bool:
        mine = [i for i, n, _f in self._list() if n == ssid]
        if mine:
            self._do(*("REMOVE_NETWORK " + i for i in mine))
            self._save()
            self._ask("REASSOCIATE")
        return bool(mine)

    def join(self, ssid: str, password: Optional[str] = None, hidden: bool = False, security: str = "") -> str:
        """On to this network now, and remember it. The address it gives. password None: the one that's saved.
        If it doesn't work the Pi's list is put back as it was."""
        if security == "wpa3":
            raise WifiError("failed", "it only speaks WPA3, which this Pi's system can't")
        name, password_ = check(ssid, password or "")
        try:
            with _Control(self.path) as c:
                c.ask("ATTACH")
                if password is None:
                    n = next((i for i, nm, _f in self._list() if nm == ssid), "")
                    if not n:
                        raise WifiError("gone", "it isn't saved")
                else:
                    old = [i for i, nm, _f in self._list() if nm == ssid]
                    n = self._define(name, password_, hidden)
                    self._do(*("REMOVE_NETWORK " + i for i in old))
                self._do("SELECT_NETWORK " + n)
                self._wait_joined(c, n)
            addr = wait_address(self.iface, 30.0)
            if not addr:
                raise WifiError("address")
            self._enable_all()                          # (picking one had switched the others off)
            if password is not None:
                self._save()
            return addr
        except (WifiError, OSError):
            try:
                self._ask("RECONFIGURE")                # back to what's in the file
            except OSError:
                pass
            raise

    def _wait_joined(self, c: _Control, n: str, secs: float = 25.0):
        end, missing, refused, said_no = time.monotonic() + secs, 0, 0, ""
        while time.monotonic() < end:
            said = c.heard(end - time.monotonic())
            if "CTRL-EVENT-CONNECTED" in said:
                return
            if "SSID-TEMP-DISABLED" in said and "WRONG_KEY" in said:
                raise WifiError("password")
            if "CTRL-EVENT-NETWORK-NOT-FOUND" in said:
                missing += 1
                if missing >= 3:
                    raise WifiError("gone")
            if "CTRL-EVENT-ASSOC-REJECT" in said or "CTRL-EVENT-AUTH-REJECT" in said:
                refused += 1
                m = re.search(r"status_code=(\d+)", said)     # (the number only: the rest has names in it)
                said_no = "it was turned away, status %s" % m.group(1) if m else said_no
        st = self._status()
        if st.get("wpa_state") == "COMPLETED" and st.get("id") == n:
            return
        if refused or st.get("wpa_state") == "4WAY_HANDSHAKE":
            raise WifiError("refused", said_no)
        raise WifiError("gone")

    # ---- the board's own hotspot
    def clear_up(self) -> None:
        """One left behind when the board stopped without a chance to turn it off."""
        left = [i for i, n, _f in self._list() if n.startswith(HOT_NAME)
                and self._ask("GET_NETWORK %s mode" % i).strip() == "2"]
        for i in left:
            self._ask("REMOVE_NETWORK " + i)
        if left:
            self.hotspot_down()

    def hotspot_up(self, ssid: str, password: str) -> None:
        self.hotspot_down(again=False)
        name = ssid.encode()
        n = self._ask("ADD_NETWORK").strip()
        if not n.isdigit():
            raise WifiError("failed", "wpa_supplicant wouldn't take the hotspot")
        self._hot = n
        try:
            with _Control(self.path) as c:
                c.ask("ATTACH")
                self._do(*("SET_NETWORK %s %s" % (n, x) for x in (
                    "ssid " + name.hex(), "mode 2", "frequency %d" % HOT_FREQ, "key_mgmt WPA-PSK", "proto RSN",
                    "pairwise CCMP", "group CCMP", "psk " + psk(password, name))))
                self._do("SELECT_NETWORK " + n)
                end = time.monotonic() + 15
                while time.monotonic() < end:
                    if "AP-ENABLED" in c.heard(1.0) or self._status().get("mode") == "AP" \
                            and self._status().get("wpa_state") == "COMPLETED":
                        break
                else:
                    raise WifiError("failed", "the hotspot didn't start")
            self.hotspot_keep()
        except (WifiError, OSError):
            self.hotspot_down()
            raise

    def hotspot_keep(self):
        """The hotspot's address. Asked again now and then: dhcpcd looks after this Wi-Fi too, and may tidy it away."""
        if not any(a == HOT_ADDRESS for a in _all_addresses(self.iface)):
            run(["ip", "addr", "add", "%s/%d" % (HOT_ADDRESS, HOT_BITS), "broadcast", "+", "dev", self.iface], 5)

    def hotspot_down(self, again: bool = True) -> None:
        """Off the air. again: and back to looking for the networks it knows."""
        hot, self._hot = self._hot, None
        run(["ip", "addr", "del", "%s/%d" % (HOT_ADDRESS, HOT_BITS), "dev", self.iface], 5)
        try:
            if hot is not None:
                self._ask("REMOVE_NETWORK " + hot)
            if again:
                self._enable_all()
                self._ask("REASSOCIATE")
        except OSError as e:
            log.warning("Wi-Fi: the hotspot may still be up (%s)", e)


def _all_addresses(iface: str) -> List[str]:
    code, text = run(["ip", "-4", "-o", "addr", "show", "dev", iface], 5)
    return re.findall(r"inet\s+([\d.]+)", text) if code == 0 else []


# ================================================================== Bookworm and Trixie: NetworkManager
def _fields(line: str) -> List[str]:
    """nmcli -t puts colons between the fields, and a backslash before a colon that's part of one."""
    out, cur, i = [], "", 0
    while i < len(line):
        if line[i] == "\\" and i + 1 < len(line):
            cur += line[i + 1]
            i += 2
            continue
        if line[i] == ":":
            out.append(cur)
            cur = ""
        else:
            cur += line[i]
        i += 1
    return out + [cur]


class Nm:
    kind = "nm"

    def __init__(self, iface: str, etc: str = NM_DIR, volatile: str = NM_RUN):
        self.iface, self.etc, self.volatile = iface, etc, volatile
        self._hot = ""                                  # the hotspot's uuid while it's up

    def _nm(self, *args: str, timeout: float = 20.0) -> Tuple[int, str]:
        return run(["nmcli", *args], timeout)

    def _rows(self, *args: str, timeout: float = 20.0) -> List[List[str]]:
        code, text = self._nm("-t", "-e", "yes", *args, timeout=timeout)
        return [_fields(line) for line in text.splitlines() if line] if code == 0 else []

    def ok(self) -> bool:
        return any(r[0] == self.iface and r[1] == "wifi" and r[2] != "unmanaged"
                   for r in self._rows("-f", "DEVICE,TYPE,STATE", "device") if len(r) >= 3)

    # ---- what's going on
    def status(self) -> dict:
        for r in self._rows("-f", "IN-USE,SSID,SIGNAL", "device", "wifi", "list", "ifname", self.iface, "--rescan", "no"):
            if len(r) >= 3 and r[0].strip() == "*" and not self._hot:
                return {"ssid": r[1], "signal": int(r[2] or 0)}
        return {"ssid": "", "signal": None}

    def scan(self, secs: float = 15.0) -> List[dict]:
        found = [{"ssid": r[0], "signal": int(r[1] or 0), "security": _security(r[2])}
                 for r in self._rows("-f", "SSID,SIGNAL,SECURITY", "device", "wifi", "list", "ifname", self.iface,
                                     "--rescan", "yes", timeout=secs + 5) if len(r) >= 3]
        return tidy(found, self.saved())

    def _saved(self) -> List[Tuple[str, str]]:
        """[(uuid, name)] of the networks it has, the board's hotspot left out."""
        out = []
        for r in self._rows("-f", "UUID,TYPE", "connection", "show"):
            if len(r) >= 2 and r[1] in ("802-11-wireless", "wifi") and r[0] != self._hot:
                code, text = self._nm("-g", "802-11-wireless.mode,802-11-wireless.ssid", "connection", "show", r[0])
                part = text.split("\n")
                if code == 0 and len(part) >= 2 and part[0].strip() in ("infrastructure", "") and part[1]:
                    out.append((r[0], _fields(part[1])[0] if "\\" in part[1] else part[1]))
        return out

    def saved(self) -> List[str]:
        return list(dict.fromkeys(name for _u, name in self._saved()))

    # ---- changing it
    def _file(self, folder: str, uid: str, text: str) -> str:
        """A connection for NetworkManager, in a file only root can read."""
        os.makedirs(folder, mode=0o700, exist_ok=True)
        path = os.path.join(folder, "floodlight-%s.nmconnection" % uid)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        code, said = self._nm("connection", "load", path)
        if code != 0 or "could not" in said.lower():
            os.unlink(path)
            raise WifiError("failed", "NetworkManager wouldn't take it")
        return path

    @staticmethod
    def _text(uid: str, name: bytes, password: str, security: str, extra: str, mode: str = "infrastructure",
              hidden: bool = False, ip: str = "[ipv4]\nmethod=auto\n\n[ipv6]\nmethod=auto\n") -> str:
        shown = "".join(ch for ch in name.decode("utf-8", "replace") if ch >= " " and ch not in "\\;") or "Wi-Fi"
        out = "[connection]\nid=%s\nuuid=%s\ntype=wifi\n%s\n[wifi]\nmode=%s\nssid=%s\n%s" % (
            shown.strip() or "Wi-Fi", uid, extra, mode, "".join("%d;" % b for b in name), "hidden=true\n" if hidden else "")
        if password and mode == "ap":
            out += "\n[wifi-security]\nkey-mgmt=wpa-psk\nproto=rsn;\npairwise=ccmp;\ngroup=ccmp;\npsk=%s\n" % psk(password, name)
        elif password:
            # WPA3 needs the password itself. So does a router with both, or one nobody has seen yet: NetworkManager
            # tries WPA3 first if the Pi's radio can, and given only the key it gives up without trying WPA2
            out += "\n[wifi-security]\nkey-mgmt=%s\npsk=%s\n" % (
                "sae" if security == "wpa3" else "wpa-psk", psk(password, name) if security == "wpa" else _keyfile(password))
        return out + "\n" + ip

    def _drop(self, uid: str):
        self._nm("connection", "delete", "uuid", uid)
        for folder in (self.etc, self.volatile):
            try:
                os.unlink(os.path.join(folder, "floodlight-%s.nmconnection" % uid))
            except OSError:
                pass

    def add(self, ssid: str, password: str, security: str = "") -> None:
        """Remember a network that needn't be in range."""
        name, password = check(ssid, password)
        old = [u for u, n in self._saved() if n == ssid]
        uid = str(_uuid.uuid4())
        self._file(self.etc, uid, self._text(uid, name, password, security, "", hidden=True))
        for u in old:
            self._drop(u)

    def forget(self, ssid: str) -> bool:
        mine = [u for u, n in self._saved() if n == ssid]
        for u in mine:
            self._drop(u)
        return bool(mine)

    def join(self, ssid: str, password: Optional[str] = None, hidden: bool = False, security: str = "") -> str:
        """On to this network now, and remember it. The address it gives. password None: the one that's saved.
        If it doesn't work what was saved before is still there."""
        name, password_ = check(ssid, password or "")
        old = [u for u, n in self._saved() if n == ssid]
        if password is None:
            if not old:
                raise WifiError("gone", "it isn't saved")
            uid = old[0]
        else:
            uid = str(_uuid.uuid4())
            self._file(self.etc, uid, self._text(uid, name, password_, security, "", hidden=hidden))
        code, said = self._nm("--wait", "60", "connection", "up", "uuid", uid, "ifname", self.iface, timeout=75)
        addr = wait_address(self.iface, 5.0) if code == 0 else ""
        if addr:
            if password is not None:
                for u in old:
                    self._drop(u)
            return addr
        if password is not None:
            self._drop(uid)
        low = said.lower()
        num = re.search(r"activation failed: \((\d+)\)", said)
        num = "NetworkManager's reason %s" % num.group(1) if num else ""    # (its words can have the name in them)
        if "secrets were required" in low or "no secrets" in low or "802-11-wireless-security" in low:
            raise WifiError("password", num)
        if "could not be found" in low or "no suitable device" in low or "no network with ssid" in low:
            raise WifiError("gone", num)
        if "ip configuration" in low or "ip address" in low or "dhcp" in low or code == 0:
            raise WifiError("address", num)
        if "supplicant" in low:                         # (it disconnected, or took too long to authenticate)
            raise WifiError("refused", num)
        raise WifiError("failed", num)

    # ---- the board's own hotspot
    def clear_up(self) -> None:
        """One left behind when the board stopped without a chance to turn it off."""
        try:
            left = [f[11:-13] for f in os.listdir(self.volatile) if f.startswith("floodlight-") and f.endswith(".nmconnection")]
        except OSError:
            left = []
        for uid in left:
            self._drop(uid)

    def hotspot_up(self, ssid: str, password: str) -> None:
        """It's written where it's gone when the Pi restarts, so it can never come back by itself."""
        self.hotspot_down(again=False)
        uid = str(_uuid.uuid4())
        ip = ("[ipv4]\nmethod=manual\naddress1=%s/%d\nnever-default=true\n\n[ipv6]\nmethod=disabled\n" % (HOT_ADDRESS, HOT_BITS))
        text = self._text(uid, ssid.encode(), password, "wpa", "autoconnect=false\n", mode="ap", ip=ip)
        text = text.replace("mode=ap\n", "mode=ap\nband=bg\nchannel=%d\n" % HOT_CHANNEL, 1)
        self._file(self.volatile, uid, text)
        self._hot = uid
        code, _said = self._nm("--wait", "30", "connection", "up", "uuid", uid, "ifname", self.iface, timeout=40)
        if code != 0:
            self.hotspot_down()
            raise WifiError("failed", "the hotspot didn't start")

    def hotspot_keep(self):
        pass                                            # (NetworkManager keeps its address)

    def hotspot_down(self, again: bool = True) -> None:
        hot, self._hot = self._hot, ""
        if hot:
            self._drop(hot)                             # NetworkManager goes back to the networks it knows by itself


def _keyfile(s: str) -> str:
    """A value in a NetworkManager key file: a backslash doubled, and a space at the start written as \\s."""
    s = s.replace("\\", "\\\\")
    return "\\s" + s[1:] if s.startswith(" ") else s


# ================================================================== which one
def find():
    """What looks after this Pi's Wi-Fi, or None: no Wi-Fi, not a Pi, or not allowed to change it."""
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return None
    iface = wireless()
    if not iface:
        return None
    for cls in (Nm, Wpa):
        try:
            be = cls(iface)
            if be.ok():
                return be
        except (OSError, WifiError) as e:
            log.info("Wi-Fi: %s isn't looking after it (%s)", cls.kind, e)
    return None
