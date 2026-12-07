#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""One-time Spotify connection for the now-playing board.

Before running this:
  1. Go to https://developer.spotify.com/dashboard and log in.
     (Spotify requires the app owner to have Spotify Premium.)
  2. Create an app. Any name/description. Tick "Web API".
     Redirect URI:  http://127.0.0.1:8888/callback
  3. Open the app's Settings and copy the Client ID and Client Secret.

Then run on the Pi:   python3 tools/spotify_auth.py
"""
import base64
import json
import os
import select
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN_FILE = os.path.join(ROOT, "data", "spotify_token.json")
REDIRECT = "http://127.0.0.1:8888/callback"
SCOPES = "user-read-currently-playing user-read-playback-state"

got = {}


class Catch(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "code" in q:
            got["code"] = q["code"][0]
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<h2>Done - you can close this tab and go back to the terminal.</h2>")


def main():
    print(__doc__)
    cid = input("Client ID: ").strip()
    secret = input("Client Secret: ").strip()
    url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
        "client_id": cid, "response_type": "code", "redirect_uri": REDIRECT, "scope": SCOPES})
    print("\nOpen this link in a browser and click Agree:\n\n  %s\n" % url)
    print("If you opened it in the Pi's own browser, this finishes by itself.")
    print("If you used another computer, the last page won't load - copy its full")
    print("address (starting http://127.0.0.1:8888/callback?code=...) and paste it here:\n")

    try:
        srv = HTTPServer(("127.0.0.1", 8888), Catch)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    except OSError:
        srv = None
    while "code" not in got:
        r, _, _ = select.select([sys.stdin], [], [], 0.5)
        if r:
            line = sys.stdin.readline().strip()
            q = urllib.parse.parse_qs(urllib.parse.urlparse(line).query)
            if "code" in q:
                got["code"] = q["code"][0]
            elif line:
                print("That doesn't look like the callback address - try again.")
    if srv:
        srv.shutdown()

    auth = base64.b64encode(("%s:%s" % (cid, secret)).encode()).decode()
    r = requests.post("https://accounts.spotify.com/api/token", timeout=15,
                      headers={"Authorization": "Basic " + auth},
                      data={"grant_type": "authorization_code", "code": got["code"], "redirect_uri": REDIRECT})
    if r.status_code != 200:
        sys.exit("Spotify said no (%s): %s" % (r.status_code, r.text))
    tok = r.json()
    os.makedirs(os.path.dirname(TOKEN_FILE), exist_ok=True)
    with open(TOKEN_FILE, "w") as f:
        json.dump({"client_id": cid, "client_secret": secret, "refresh_token": tok["refresh_token"]}, f)
    os.chmod(TOKEN_FILE, 0o600)
    print("\nConnected! Saved to %s. Play something on Spotify and it will appear on the board." % TOKEN_FILE)


if __name__ == "__main__":
    main()
