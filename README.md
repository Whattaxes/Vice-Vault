# Vice Vault

**A retro arcade GTA VI story-save editor, built for Xbox (PS5 and the PC ports work too).**

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)

> Vice Vault is a modified version of Save Garage, not the official one. It is not made, checked or supported by
> NotHGM. Report Vice Vault problems here, under [Issues](https://github.com/Whattaxes/Vice-Vault/issues).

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

## What it does

Money, guns and ammo, cars and garages, clothes and looks, stats, the 100% checklist, the PS5 transfer through
GarlicSaves, and Xbox saves. Vice Vault also has:

- **Xbox first.** Pull your GTA VI saves from the Xbox cloud on Windows, edit them, and push them back.
- **PC ports.** Saves of the Americas Launcher runners (Vodka, Darner, the VIctory forks, CNF-Larp and custom runner
  folders) and the launcher's ten-slot backups. A save goes into a runner's folder only while that runner is closed,
  as a new version beside the old one, after a copy of the save it replaces is kept. PC saves don't need GarlicSaves.
- **Phone mode.** Start **Vice Vault (phone mode)** from the Start menu (or `Start Vice Vault (phone).bat` in the zip copy) and scan the QR code with your phone
  on the same Wi-Fi. Your phone then drives Vice Vault while the PC does the work. Only devices on your home network
  with the code's one-time link can use it.
- **Lift, tyres and fitment.** Max lift, and ride height, tyre size and width, track width, camber and rim offset for
  any parked car, from the game's own stat-mod words, with higher experimental lifts and tyre sizes.
- **Bags and trunks.** Change what is in the stash bag Jason or Lucia carries, swap it to another commodity, set its
  value, and fill trunks with cocaine. Overloaded bags (up to 9,999) are experimental.
- **Its own look.** Hot pink and electric blue on a Miami night, in a retro arcade layout.
- **Its own port and data folder** (8423, which spells VICE on a phone keypad).

Experimental options are marked in the app. Keep a backup of your save.

## Use it with Americas Launcher

1. Play once with your runner and save, then close the game.
2. In Vice Vault, on Plug In, choose **PC (Americas Launcher)**. Your runner's saves are listed, the one Americas
   Launcher starts first.
3. Open a save, edit it, and save your edits.
4. Under **Where you'll play it**, choose **PC port** and click **Put it in the PC port's saves**.
5. Start the game from Americas Launcher and load the save.

## Building

`release/make_release.py <version> <notes.md>` builds the launcher (mingw-w64), the installer (NSIS) and the zip,
and writes and signs SHA256SUMS.txt. The Windows runtime is Python 3.12 from conda-forge with cryptography and psutil
(windows/THIRD-PARTY.txt).

## Licence

Vice Vault is free software under the GNU General Public License version 3, with the additional terms in
[NOTICE](NOTICE), which stay with every copy. It comes with no warranty.

- Save Garage © 2026 NotHGM, and the projects credited in [CREDITS.md](CREDITS.md). Their copyright stays with them.
- Vice Vault's changes are under the same licence.
- GTA VI artwork is © Rockstar Games / Take-Two Interactive and is not covered by the GPL. Vice Vault is not made,
  approved or endorsed by Rockstar Games, Take-Two Interactive, NotHGM or the makers of Americas Launcher or its
  runners.
