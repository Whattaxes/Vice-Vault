# Vice Vault

**A retro arcade GTA VI story-save editor, built for Xbox (PS5 and the PC ports work too).**

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)

> Vice Vault is a **modified version of Save Garage**, not the official one. It is not made, checked or supported by
> NotHGM. Please don't report Vice Vault's problems to Save Garage. Official Save Garage releases come only from
> https://github.com/NotHGM/save-garage/releases. If you like the original, you can support it at
> https://savegarage.dev/support.

## Install

Download **ViceVault-Setup-<version>.exe** from [Releases](https://github.com/Whattaxes/Vice-Vault/releases/latest)
and run it. It installs for your Windows account only (no administrator needed) and adds Vice Vault to the Start
menu and desktop. Windows SmartScreen warns about it because it isn't signed with a paid certificate: choose
**More info → Run anyway**. Prefer no installer? Download **Vice-Vault-<version>.zip**, unzip it and run
`Start Vice Vault.bat`.

## Updates

Vice Vault checks this repository's latest release when it opens (and every 6 hours) and shows a bar when a newer
version is out, with its notes. Nothing is downloaded until you press **Update now**. Every release's file list is
signed with the Vice Vault release key (Ed25519, public key `9f9f6e620c8f97471b7172808f85c23a48f28c949fb2ca5261fd8e39011a543c`)
and each file's SHA-256 is checked against it, so a changed or fake download is refused. The installed app then
installs the update and opens again; your saves and settings are kept. The zip copy shows a Download link instead.

## Building

`release/make_release.py <version> <notes.md> [--publish]` builds the launcher (mingw-w64), the installer (NSIS)
and the zip, writes and signs SHA256SUMS.txt, and with `--publish` makes the GitHub release. The Windows runtime is
Python 3.12 from conda-forge with cryptography and psutil (windows/THIRD-PARTY.txt).

## What Vice Vault changes

Everything Save Garage 1.63.1 does is still here: money, guns and ammo, cars and garages, clothes and looks, stats,
the 100% checklist, the PS5 transfer through GarlicSaves, and Xbox saves. On top of that, Vice Vault adds:

- **Americas Launcher support.** Vice Vault reads Americas Launcher's `config.json` and finds the save folder of every
  runner it installs: Vodka (`%LOCALAPPDATA%\larp\data`), Darner (`%LOCALAPPDATA%\darner\data`), the VIctory forks
  (`%LOCALAPPDATA%\victory\data`), CNF-Larp and CNF-Larp Community, the folders `config.json` names, and any custom
  runner folder in `%LOCALAPPDATA%` that holds GTA VI saves. The runner the launcher starts is listed first and
  marked. On Linux it looks inside the launcher's Wine prefix.
- **Americas Launcher backups.** The launcher's ten-slot save backups (`%LOCALAPPDATA%\AmericasLauncher\save-backups`)
  are listed with their title, date and progress. Open a save from any backup to edit it or put it back into a
  runner's saves. Vice Vault never changes the launcher's own files or its backups.
- **Safer writes for every runner.** A save goes into a runner's folder only while that runner's own game program
  (`vodka.exe`, `larp.exe`, `darner.exe`, `victory.exe`, …) is closed. It is written as a new version beside the old one,
  the way the runners commit saves, after a copy of the save it replaces is kept in Vice Vault's data folder.
- **VODKA support, tested on a real save.** Opening, editing and writing back a VODKA save was checked end to end on a
  real autosave.
- **Phone mode.** Start `Start Vice Vault (phone).bat` and scan the QR code it shows with your phone (on the same
  Wi-Fi as the PC). Your phone then drives Vice Vault: pull the Xbox save, edit it, push it back. The PC does the work,
  so keep its window open. Only devices on your home network with the code's one-time link can use it; a new link is
  made each start. The first time, Windows asks whether Python may use the network: allow Private networks only.
- **Lift, tyres and fitment.** Max lift, and ride height, tyre size and width, track width, camber and rim offset for
  any parked car, from the game's own stat-mod words (higher experimental lifts and tyre sizes too).
- **Bag on your back.** Change what is in the stash bag Jason or Lucia carries, and how much.
- **Its own look.** Hot pink and electric blue on a Miami night, a new logo and icon.
- **Runs beside Save Garage.** Its own port (8423, which spells VICE on a phone keypad) and its own data folder, so the
  two never share settings, keys or backups.

### What's off in Vice Vault

Some of Save Garage's online extras come from savegarage.dev and work only for official Save Garage releases: the 3D
models (View in 3D, the 3D outfit and car editors), the backup decryption service used when GarlicSaves is slow, and the
Save Garage line. They are off in Vice Vault. Editing, the PS5 transfer through GarlicSaves, Xbox saves and the PC ports
don't need them. Automatic updates are off too, so Save Garage's releases never replace Vice Vault.

## Start it (Windows)

1. Unzip Vice Vault into a folder you keep, such as `%LOCALAPPDATA%\Programs\Vice Vault`.
2. Double-click **Start Vice Vault.bat**. Your browser opens Vice Vault at http://127.0.0.1:8423. Keep the black window
   open while you use it.

On the first start, Vice Vault copies a Python runtime from your Save Garage install into its own `app\python` folder.
Without Save Garage, it uses Python 3.11 or newer from python.org and sets itself up once.

## Use it with Americas Launcher

1. Play once with your runner and save, then close the game.
2. In Vice Vault, on Connect, choose **PC ports on this PC**. Your runner's saves are listed, the one Americas Launcher
   starts first.
3. Opening an Xbox-format save needs the key file once: click **Download the key file** in that panel.
4. Open a save, edit it, and save your edits.
5. Under **Where you'll play it**, choose **PC port** and click **Put it in the PC port's saves**.
6. Start the game from Americas Launcher and load the save. An edited save is dated now, so it is the newest save.

To restore an older save, open **Americas Launcher backups** in the same panel, click **Show saves** on a backup,
open the save, then put it into the runner's saves the same way.

PC-port support is **experimental**. Keep Americas Launcher's automatic save backup on.

## Licence

Vice Vault is free software under the GNU General Public License version 3, with the additional terms in
[NOTICE](NOTICE), which stay with every copy. It comes with no warranty. The source code is in this folder (`app`).

- Save Garage © 2026 NotHGM, and the projects credited in [CREDITS.md](CREDITS.md). Their copyright stays with them.
- Vice Vault's changes (Americas Launcher support in `engine/americas.py`, the runner-aware writes, the theme, logo and
  icon) are under the same licence.
- GTA VI artwork is © Rockstar Games / Take-Two Interactive and is not covered by the GPL. Vice Vault is not made,
  approved or endorsed by Rockstar Games, Take-Two Interactive, NotHGM or the makers of Americas Launcher or its
  runners.

The full README of the Save Garage version Vice Vault is based on is in `docs/SAVE_GARAGE_README.md`.
