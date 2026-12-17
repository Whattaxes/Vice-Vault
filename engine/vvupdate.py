# Vice Vault (not part of Save Garage by NotHGM). GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Vice Vault's own updates (Save Garage's updater stays off: updater.VICE_VAULT_NO_UPDATES).

WHERE A NEW VERSION COMES FROM
  The latest release of VV_REPO on GitHub: one plain GET of https://api.github.com/repos/<VV_REPO>/releases/latest (no
  token, nothing about the user or their saves), with curl (updater.Fetcher, the proxy the rest of the app uses).
  Drafts, prereleases and any version not newer than VV_VERSION are ignored, so nothing is ever downgraded.

WHAT IS CHECKED BEFORE ANYTHING RUNS
  A release carries ViceVault-Setup-<version>.exe (the Windows installer), Vice-Vault-<version>.zip, SHA256SUMS.txt and
  SHA256SUMS.txt.sig. The list's Ed25519 signature must check out with PUBLIC_KEY (the owner's release key, made on
  16 Dec 2026, held only by the owner), every name in the list must carry the new version, and the downloaded
  installer's SHA-256 must be the listed one. Anything else is refused, so a changed or fake file never runs.

HOW IT IS INSTALLED (ask first: nothing happens until the user presses Update)
  Only the installed Windows app (ViceVault.exe sets SAVEGARAGE_SHELL=windows-vv/...) installs updates: the checked
  installer runs silently with /S /UPDATE, waits for Vice Vault to close, installs over it (the user's data in
  %LOCALAPPDATA%\\ViceVault stays) and opens the new version. The zip copy is only told a new version is out, with
  the link to download it.
"""
import hashlib
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import ed25519
import updater

VV_VERSION = '0.2.7'
# owner/repo of Vice Vault's public GitHub repository; '' keeps update checks off
VV_REPO = os.environ.get('VICEVAULT_REPO_TEST', 'Whattaxes/Vice-Vault') if os.environ.get('VICEVAULT_UPDATE_SERVER') else 'Whattaxes/Vice-Vault'
PUBLIC_KEY = bytes.fromhex('9f9f6e620c8f97471b7172808f85c23a48f28c949fb2ca5261fd8e39011a543c')
API_LIMIT, SUMS_LIMIT, SETUP_LIMIT = 1 << 20, 1 << 16, 200 << 20
NOTES_LIMIT = 4000
VER_RE = re.compile(r'v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})')
CHECK_EVERY = 6 * 3600
# tests only: VICEVAULT_UPDATE_SERVER=http://127.0.0.1:<port> stands in for api.github.com and github.com
_TEST = os.environ.get('VICEVAULT_UPDATE_SERVER', '')
API_BASE, WEB_BASE = (_TEST, _TEST) if re.fullmatch(r'http://127\.0\.0\.1:[0-9]{2,5}', _TEST) else ('https://api.github.com', 'https://github.com')

_lock = threading.Lock()
_state = {'status': 'idle', 'latest': None, 'notes': '', 'page': None, 'error': None, 'checked': 0, 'progress': 0}


def parse(v):
    m = VER_RE.fullmatch(str(v or '').strip())
    return tuple(int(x) for x in m.groups()) if m else None


def installed_app():
    """The Windows app (ViceVault.exe) installs updates; the zip copy only says one is out."""
    return os.name == 'nt' and os.environ.get('SAVEGARAGE_SHELL', '').startswith('windows-vv/')


def _clean(text):
    text = re.sub(r'[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]', '', str(text or ''))
    return text[:NOTES_LIMIT]


def public():
    with _lock:
        s = dict(_state)
    s.update(current=VV_VERSION, enabled=bool(VV_REPO), canInstall=installed_app())
    return s


def check(fetch, force=False):
    """Ask GitHub for the latest release; keeps the answer in _state. Never raises."""
    if not VV_REPO:
        return public()
    with _lock:
        if not force and time.time() - _state['checked'] < CHECK_EVERY and _state['status'] in ('current', 'available'):
            return public()
    try:
        import json
        raw = fetch.get('%s/repos/%s/releases/latest' % (API_BASE, VV_REPO), API_LIMIT, 20, accept='application/vnd.github+json')
        rel = json.loads(raw)
        ver = parse(rel.get('tag_name'))
        if rel.get('draft') or rel.get('prerelease') or not ver:
            raise ValueError('no usable release')
        latest = '%d.%d.%d' % ver
        with _lock:
            _state.update(checked=time.time(), error=None, latest=latest, notes=_clean(rel.get('body')),
                          page=str(rel.get('html_url') or '') if str(rel.get('html_url') or '').startswith(WEB_BASE + '/') else None,
                          status='available' if ver > parse(VV_VERSION) else 'current',
                          assets={a.get('name'): a.get('browser_download_url') for a in rel.get('assets') or [] if isinstance(a, dict)})
    except Exception as e:
        with _lock:
            _state.update(checked=time.time(), status='error', error=str(e)[:200])
    return public()


def _asset(name):
    url = (_state.get('assets') or {}).get(name)
    if not url or not str(url).lower().startswith(('%s/%s/releases/download/' % (WEB_BASE, VV_REPO)).lower()):   # GitHub names are case-blind
        raise updater.UpdateError('bad_release', 'missing ' + name)
    return url


def _launch(cmd):
    """Start the checked installer on its own, so it outlives Vice Vault (which it waits to close)."""
    # ViceVault.exe keeps the engine in a job that is killed when the window closes; the installer leaves that job
    # (CREATE_BREAKAWAY_FROM_JOB, which the launcher allows since 0.2.5), or it would be killed with the engine
    base = 0x00000008 | 0x00000200 | 0x08000000 if os.name == 'nt' else 0   # DETACHED, NEW_PROCESS_GROUP, NO_WINDOW
    for flags in ((base | 0x01000000, base) if os.name == 'nt' else (0,)):
        try:
            subprocess.Popen(cmd, close_fds=True, creationflags=flags,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except OSError:
            if flags == base:
                raise


def install(fetch, data_dir, quit_app):
    """Download, check and run the installer of the newer version, then quit so it can replace this one."""
    if not installed_app():
        raise updater.UpdateError('not_installed', 'only the installed app updates itself')
    with _lock:
        if _state['status'] != 'available':
            raise updater.UpdateError('nothing', 'no newer version')
        latest = _state['latest']
        _state.update(status='downloading', progress=0, error=None)
    try:
        sums = fetch.get(_asset('SHA256SUMS.txt'), SUMS_LIMIT, 30)
        sig = fetch.get(_asset('SHA256SUMS.txt.sig'), 1024, 30).strip()
        if re.fullmatch(rb'[0-9a-fA-F]{128}', sig):
            sig = bytes.fromhex(sig.decode())
        if len(sig) != 64 or not ed25519.verify(PUBLIC_KEY, sums, sig):
            raise updater.UpdateError('bad_signature', 'the release is not signed with the Vice Vault key')
        listed = {}
        for line in sums.decode('utf-8', 'replace').splitlines():
            m = re.fullmatch(r'([0-9a-f]{64}) [ *]?([A-Za-z0-9._-]+)', line.strip())
            if m:
                listed[m.group(2)] = m.group(1)
        if not listed or any(latest not in n for n in listed):
            raise updater.UpdateError('bad_release', 'signed list is not for ' + latest)
        name = 'ViceVault-Setup-%s.exe' % latest
        if name not in listed:
            raise updater.UpdateError('bad_release', 'no installer in the release')
        out = Path(data_dir) / 'update'
        out.mkdir(parents=True, exist_ok=True)
        dest = out / name
        h = hashlib.sha256()
        with open(dest, 'wb') as f:
            def sink(b):
                h.update(b)
                f.write(b)
            fetch.get(_asset(name), SETUP_LIMIT, 900, sink=sink,
                      progress=lambda n: _state.__setitem__('progress', n))
        if h.hexdigest() != listed[name]:
            dest.unlink(missing_ok=True)
            raise updater.UpdateError('bad_hash', 'the installer is not the signed one')
    except Exception as e:
        with _lock:
            _state.update(status='available', error=str(e)[:200])
        raise
    with _lock:
        _state.update(status='installing')
    # the launcher (ViceVault.exe) runs the installer once the engine has ended and its window is closed: it reads
    # this file, so nothing the engine starts has to outlive the engine (0.2.7; before, the engine started it itself)
    import json
    (out / 'pending.json').write_text(json.dumps({'installer': str(dest), 'version': latest}, ensure_ascii=False), 'utf-8')
    print('update: %s checked and ready; Vice Vault closes so the launcher can install it' % name, flush=True)
    threading.Timer(2.5, quit_app).start()      # the page gets its answer first
    return public()


def install_async(fetch, data_dir, quit_app):
    """install() on its own thread: the page's request returns at once and the bar follows the status."""
    def run():
        try:
            install(fetch, data_dir, quit_app)
        except Exception as e:
            print('update: failed: %s' % e, flush=True)
            with _lock:
                _state.update(status='available', error=str(e)[:200])
    with _lock:
        if _state['status'] != 'available':
            raise updater.UpdateError('nothing', 'no newer version, or one is already downloading')
    if not installed_app():
        raise updater.UpdateError('not_installed', 'only the installed app updates itself')
    threading.Thread(target=run, daemon=True).start()
    return public()
