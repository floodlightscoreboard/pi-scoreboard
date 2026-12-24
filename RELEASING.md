# Releasing

How a version of the Pi Floodlight Scoreboard reaches boards. Boards install releases with
`sudo scoreboard update` or Health › Updates › Check for updates; new boards with `get.sh`.

## Once per clone

```bash
git config core.hooksPath tools/git-hooks     # stops commits that contain anything in .private-words
```

Keep `.private-words` (one word or phrase per line: your FPL ID, town, surname; a label in front, like `town: Ambridge`, is fine) in the folder. It is
never committed or packaged. The GitHub checks can't run this test, because they don't have the
file, so the hook is the guard.

## Day to day

- Work on a branch and open a pull request into `main`. The **checks** workflow runs everything
  (`tests/run_all.py`, including the golden pictures) on the Pi's own versions: Python 3.9,
  Pillow 8.1.2, PyYAML 5.3.1, requests 2.25.1.
- Run `python3 tests/run_all.py --pi` locally before a release too: it's the same set, plus this
  computer's Python.

## Making a release

1. Set `VERSION` (e.g. `2026.11.18.1`) and add its entry at the top of `NOTES` in
   `scoreboard/whatsnew.py`. Those lines are what owners see on Home after updating, and they become
   the release notes.
2. Merge into `main`.
3. Tag and push:

   ```bash
   git tag v2026.11.18.1
   git push origin v2026.11.18.1
   ```

   Or on GitHub with no tag: **Actions › release › Run workflow** on `main` (tick *beta* for a
   pre-release). It releases the version in `VERSION` and makes the tag itself.

4. The **release** workflow runs every check again, checks the tag matches `VERSION`, builds
   `pi-scoreboard-2026.11.18.1.zip` and `SHA256SUMS`, and publishes the release with notes from
   What's new (every version since the last release).

**A pre-release** (only boards on the beta channel get it): tag `v2026.11.18.1-beta`. When it's
proved, tag the same commit `v2026.11.18.1` for everyone.

**If a release is bad:** owners can run `sudo scoreboard rollback`, and the boot guard puts the
previous version back by itself if the new one can't start. Then delete the release on GitHub (so no
more boards take it) and publish a fixed version with a higher number. Never reuse a version number.

## Signing

An update runs with full control of the owner's Pi, so each release's zip carries a signature (`SIGNED` and
`SIGNED.sig`, made by `tools/sign_zip.py` in the release workflow). Boards check it against the public keys in
`scoreboard/signing.py` and refuse a zip without it, however it arrives. On since 2026.12.24.2. With no key in
`KEYS`, signing is off.

**How it was set up** (and how to make a new key). On a computer or Pi with openssl:

```bash
openssl genrsa -out signing.pem 3072
openssl rsa -in signing.pem -pubout          # the public key: goes in KEYS in scoreboard/signing.py
```

1. Put the whole of `signing.pem` in a repository secret called `SIGNING_KEY`, in this repository **and** in the
   pack's (Settings › Secrets and variables › Actions).
2. Keep `signing.pem` in a password manager, then delete the file. Without a copy, a lost key means every owner
   has to install the next version over SSH.
3. Add the public key to `KEYS` and release as usual. That release is the first signed one, and boards that
   install it refuse unsigned zips from then on. **Release the pack straight after**, or a board that
   unlocks Premium in between is refused the old, unsigned pack.

Never paste the private key anywhere but the secret and the password manager.

**Changing the key.** Add the new public key to `KEYS` beside the old one and release, signed with the old key.
Once boards have had time to update, change the secret to the new key, and later take the old one out of `KEYS`.
If the key may have leaked, do it the same day.

**What it protects against:** a zip sent from someone on an owner's Wi-Fi, a changed file on the Premium server or in
a GitHub release. **What it doesn't:** someone who gets into the GitHub account could run the release workflow
themselves. Keep two-factor sign-in on for GitHub, Cloudflare and Patreon.

Owners can still install their own changed version: `sudo scoreboard install my.zip` on the Pi.

## The premium pack

The pack is its own repository (Pi-Scoreboard-Premium), cloned into this one's `premium/` folder (which
this repository ignores). With it there, `python3 tests/run_all.py --both` runs everything with the pack
and again as the free board; the pack's golden pictures are `premium/tests/golden`, the free board's
`tests/golden`.

- A board release and a pack release go out together, with the same version number. The pack's
  `PACK.json` says the oldest board it needs (`requires`); boards only take a pack made for their
  version or an earlier one.
- Pack releases: tag `v<version>` in the pack's repository. Its checks test it against the board branch
  or tag in its `BOARD_REF` file, and need a `BOARD_REPO_TOKEN` secret (Contents: Read-only on this
  repository) while this one is private.
- On a board: `sudo scoreboard update --premium` the first time; then every update keeps it current.

## While the repository is private

Boards need a token to see releases:

1. GitHub › Settings › Developer settings › Fine-grained tokens › **Generate new token**.
2. Repository access: **Only select repositories** › this one. Permissions: **Contents: Read-only**.
   Nothing else. Pick an expiry date and note it.
3. On each board: `sudo scoreboard token <the token>`. It's kept in `data/github_token`, readable only
   by root, never in a backup, never shown on the control page.
4. A new board: see the top of `get.sh` for the same token on the install line.

When the repository goes public, boards stop needing it: `sudo scoreboard token --clear`.

## What a release must carry

- `pi-scoreboard-<version>.zip`: the package from `tools/make_package.py --release`, with
  `config.starter.yaml` as its `config.yaml` and no `data/`.
- `SHA256SUMS`: a line for the zip. Boards refuse a release without it, one whose zip doesn't
  match, and one whose `VERSION` inside the zip differs from the tag.
- The signature, inside the zip, once signing is set up (above).
