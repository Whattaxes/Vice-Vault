#!/usr/bin/env python3
"""Build and (optionally) publish a Vice Vault release.

    python3 make_release.py 0.2.4 notes.md [--publish]

Sets the version everywhere (engine/vvupdate.py, the launcher, the installer), builds ViceVault.exe and
ViceVault-Setup-<v>.exe (mingw-w64, NSIS) and Vice-Vault-<v>.zip, writes SHA256SUMS.txt and signs it with the release
key (vicevault-release-key.txt, Ed25519 seed in hex) as SHA256SUMS.txt.sig. With --publish it makes the GitHub release
v<v> on vvupdate.VV_REPO with gh, and every Vice Vault that checks for updates offers it."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

VV = Path('/home/claude/vv')
SRC, WIN, PKG, OUT = VV / 'src', VV / 'winapp', VV / 'pkg' / 'ViceVault', VV / 'release' / 'out'
KEY = VV / 'release' / 'vicevault-release-key.txt'
sys.path.insert(0, str(SRC / 'engine'))
import ed25519  # noqa: E402


def sub(path, pattern, repl, count=1):
    s = path.read_text()
    s2, n = re.subn(pattern, repl, s, count=count)
    if n == 0:
        raise SystemExit('version not found in %s (%s)' % (path, pattern))
    path.write_text(s2)


def main():
    if len(sys.argv) < 3 or not re.fullmatch(r'\d+\.\d+\.\d+', sys.argv[1]):
        raise SystemExit(__doc__)
    v, notes, publish = sys.argv[1], Path(sys.argv[2]), '--publish' in sys.argv
    a, b, c = v.split('.')
    sub(SRC / 'engine' / 'vvupdate.py', r"VV_VERSION = '[0-9.]+'", "VV_VERSION = '%s'" % v)
    sub(WIN / 'launcher.c', r'L"windows-vv/[0-9.]+"', 'L"windows-vv/%s"' % v)
    sub(WIN / 'app.rc', r'FILEVERSION [0-9,]+', 'FILEVERSION %s,%s,%s,0' % (a, b, c))
    sub(WIN / 'app.rc', r'PRODUCTVERSION [0-9,]+', 'PRODUCTVERSION %s,%s,%s,0' % (a, b, c))
    sub(WIN / 'app.rc', r'"FileVersion", "[0-9.]+"', '"FileVersion", "%s"' % v)
    sub(WIN / 'app.rc', r'"ProductVersion", "[0-9.]+"', '"ProductVersion", "%s"' % v)
    sub(WIN / 'installer.nsi', r'!define VERSION "[0-9.]+"', '!define VERSION "%s"' % v)
    sub(WIN / 'installer.nsi', r'VIProductVersion "[0-9.]+"', 'VIProductVersion "%s.0"' % v)

    # the launcher
    run = lambda *cmd, **kw: subprocess.run(cmd, check=True, **kw)
    run('x86_64-w64-mingw32-windres', 'app.rc', '-O', 'coff', '-o', 'app.res', cwd=WIN)
    run('x86_64-w64-mingw32-gcc', '-O2', '-municode', '-mwindows', '-o', 'ViceVault.exe', 'launcher.c', 'app.res',
        '-lws2_32', '-lbcrypt', '-lshell32', '-ladvapi32', '-luser32', '-s', cwd=WIN)

    # the installed app's files
    stage = WIN / 'stage'
    shutil.copy(WIN / 'ViceVault.exe', stage / 'ViceVault.exe')
    for d in ('engine', 'ui'):
        shutil.rmtree(stage / 'app' / d, ignore_errors=True)
        shutil.copytree(SRC / d, stage / 'app' / d, ignore=shutil.ignore_patterns('__pycache__'))
    for f in ('README.md', 'NOTICE', 'CREDITS.md', 'LICENSE'):
        shutil.copy(SRC / f, stage / 'app' / f)
    for f in ('launcher.c', 'app.rc', 'app.manifest', 'installer.nsi'):
        shutil.copy(WIN / f, stage / 'source' / f)
    run('makensis', '-V2', 'installer.nsi', cwd=WIN)

    # the zip copy
    for d in ('engine', 'ui'):
        shutil.rmtree(PKG / 'app' / d, ignore_errors=True)
        shutil.copytree(SRC / d, PKG / 'app' / d, ignore=shutil.ignore_patterns('__pycache__'))
    for f in ('README.md', 'NOTICE', 'CREDITS.md', 'LICENSE'):
        shutil.copy(SRC / f, PKG / 'app' / f)
    shutil.copy(SRC / 'README.md', PKG / 'README.md')
    shutil.rmtree(PKG / 'app' / 'data', ignore_errors=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.iterdir():
        f.unlink()
    zpath = OUT / ('Vice-Vault-%s.zip' % v)
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(PKG):
            for f in files:
                p = Path(root) / f
                z.write(p, p.relative_to(PKG.parent))
    setup = OUT / ('ViceVault-Setup-%s.exe' % v)
    shutil.copy(WIN / ('ViceVault-Setup-%s.exe' % v), setup)
    # for people downloading from the chat (it refuses .exe files): the installer inside a zip
    with zipfile.ZipFile(OUT / 'ViceVault-Setup.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(setup, setup.name)

    # the signed list
    lines = ['%s  %s' % (hashlib.sha256(p.read_bytes()).hexdigest(), p.name) for p in (setup, zpath)]
    sums = ('\n'.join(lines) + '\n').encode()
    (OUT / 'SHA256SUMS.txt').write_bytes(sums)
    seed = bytes.fromhex([ln for ln in KEY.read_text().splitlines() if ln and not ln.startswith('#')][0].strip())
    sig = ed25519.sign(seed, sums)
    import vvupdate
    if ed25519.public_key(seed) != vvupdate.PUBLIC_KEY or not ed25519.verify(vvupdate.PUBLIC_KEY, sums, sig):
        raise SystemExit('the key does not match vvupdate.PUBLIC_KEY')
    (OUT / 'SHA256SUMS.txt.sig').write_text(sig.hex() + '\n')
    print('built', v, sorted(p.name for p in OUT.iterdir()))

    if publish:
        repo = vvupdate.VV_REPO
        if not repo:
            raise SystemExit('vvupdate.VV_REPO is not set')
        run('gh', 'release', 'create', 'v' + v, '--repo', repo, '--title', 'Vice Vault ' + v, '--notes-file', str(notes),
            str(setup), str(zpath), str(OUT / 'SHA256SUMS.txt'), str(OUT / 'SHA256SUMS.txt.sig'))
        print('published v%s on %s' % (v, repo))


if __name__ == '__main__':
    main()
