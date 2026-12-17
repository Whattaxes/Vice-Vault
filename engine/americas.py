# Vice Vault - a modified version of Save Garage. Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# This file is new in Vice Vault. GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
#
# The folder names and config.json keys below follow how Americas Launcher (isaac-btw/AmericasLauncher) and the runners
# it installs keep their files, read from a real install and the launcher's README only. No launcher or runner code is
# used or run.
"""Americas Launcher and its runners on this computer. EXPERIMENTAL.

Americas Launcher installs and starts "runners" that play the Xbox Series build of GTA VI on a PC. Every runner keeps
the game's saves in VIctory's XGameSave layout (see platforms.py and vodka.py):

    <data>/7952987A/saves/<user>/<config>/<container>~<hash>/v<N>/{0, 1, blobs, manifest}

only <data> differs from runner to runner:

    Vodka            %LOCALAPPDATA%\\larp\\data (or config.json's VodkaRoot, or %APPDATA%\\app.skuza.vodka\\data)
    Darner           %LOCALAPPDATA%\\darner\\data, before 2.0.7 %LOCALAPPDATA%\\victory\\data
    VIctory forks    %LOCALAPPDATA%\\victory\\data (Belobug, Dexnom, KLBF-LAB, hyphenn, AvatarManz, CGBJ, the original)
    CNF-Larp         %LOCALAPPDATA%\\CNF-Larp\\data, CNF-Larp-Community\\data, or the folder config.json names
    anything else    any folder in %LOCALAPPDATA% that holds data\\7952987A\\saves (a custom runner)

On Linux the launcher keeps a Wine prefix: ~/.local/share/AmericasLauncher/prefix/drive_c/users/steamuser/AppData/Local
stands in for %LOCALAPPDATA%.

The launcher itself lives in %LOCALAPPDATA%\\AmericasLauncher: config.json (SelectedRunnerId, VodkaRoot, the runners'
folders, PlayTime with each runner's display name) and save-backups\\ (zips of a runner's saves\\ folder, with
index.json describing each one). Vice Vault only reads the launcher's files; it never writes to them. It writes into a
runner's save folder the way vodka.write_slot does (a new version beside the old one), only while none of the game
programs that could use that folder runs.
"""
import json
import os
import re
import shutil
import zipfile
from pathlib import Path

import vodka

TITLE = '7952987A'
LAUNCHER_DIR = 'AmericasLauncher'
MAX_CONFIG = 512 * 1024
MAX_INDEX = 2 * 1024 * 1024
MAX_BACKUP = 256 * 1024 * 1024
BACKUP_RE = re.compile(r'[A-Za-z0-9._ -]{1,120}\.zip')

# Every game program a runner may start. A write waits until none of the ones for its folder runs.
ALL_EXES = ('vodka.exe', 'larp.exe', 'darner.exe', 'victory.exe', 'xcl.exe', 'leila.exe', 'whiplash.exe')

# (runner id as config.json names it, display name, folders under LOCALAPPDATA, config.json keys with a folder, exes)
RUNNERS = (
    ('vodka', 'Vodka', ('larp',), ('VodkaRoot',), ('vodka.exe', 'larp.exe')),
    ('nvidia', 'Darner', ('darner', 'victory'), ('NvidiaDataFolder',), ('darner.exe', 'victory.exe')),
    ('victory', 'VIctory', ('victory',), ('ReVIctoryFolder', 'FoxHoundFolder', 'MiniXsFolder'), ('victory.exe',)),
    ('cnf', 'CNF-Larp', ('CNF-Larp',), ('CnfFolder', 'CnfAmdFolder'), ('larp.exe',)),
    ('cnf-community', 'CNF-Larp Community', ('CNF-Larp-Community',), ('CnfCommunityFolder',), ('larp.exe',)),
)


class AmericasError(vodka.VodkaError):
    pass


def local_appdata(env=None, system=None):
    """%LOCALAPPDATA% (Windows) or the launcher's Wine prefix's stand-in for it (Linux), or None."""
    env = os.environ if env is None else env
    system = system or vodka.system_name()
    if system == 'windows':
        p = (env.get('LOCALAPPDATA') or '').strip()
        return Path(p) if p else None
    if system == 'linux':
        home = (env.get('HOME') or '').strip()
        if home.startswith('/'):
            return Path(home) / '.local' / 'share' / LAUNCHER_DIR / 'prefix' / 'drive_c' / 'users' / 'steamuser' / \
                'AppData' / 'Local'
    return None


def launcher_home(env=None, system=None):
    """The launcher's own folder (config.json, save-backups), or None when it isn't installed."""
    env = os.environ if env is None else env
    system = system or vodka.system_name()
    if system == 'windows':
        base = local_appdata(env, system)
        d = base / LAUNCHER_DIR if base else None
    elif system == 'linux':
        home = (env.get('HOME') or '').strip()
        d = Path(home) / '.local' / 'share' / LAUNCHER_DIR if home.startswith('/') else None
    else:
        d = None
    return d if d is not None and d.is_dir() else None


def read_config(home):
    """config.json as a dict ({} when it's missing or doesn't read). Values are only ever read."""
    if home is None:
        return {}
    for name in ('config.json', 'config.json.bak'):
        p = Path(home) / name
        try:
            if p.is_file() and p.stat().st_size <= MAX_CONFIG:
                got = json.loads(p.read_text('utf-8-sig'))
                if isinstance(got, dict):
                    return got
        except (OSError, ValueError):
            continue
    return {}


def _text(v):
    return v.strip() if isinstance(v, str) and v.strip() and len(v) < 1024 and '\0' not in v else None


def _name_of(cfg, rid, fallback):
    pt = cfg.get('PlayTime')
    if isinstance(pt, dict) and isinstance(pt.get(rid), dict) and _text(pt[rid].get('Name')):
        return pt[rid]['Name'].strip()
    return fallback


def runner_folders(env=None, system=None, cfg=None):
    """Every folder that may hold a runner's saves, best first: [{'path', 'runner', 'name', 'exes', 'selected'}].
    Only candidates: data_root() decides which really hold saves."""
    env = os.environ if env is None else env
    system = system or vodka.system_name()
    home = launcher_home(env, system)
    cfg = read_config(home) if cfg is None else cfg
    base = local_appdata(env, system)
    selected = _text(cfg.get('SelectedRunnerId'))
    out = []

    def add(path, rid, name, exes):
        if path:
            out.append({'path': str(path), 'runner': rid, 'name': name, 'exes': list(exes), 'selected': rid == selected})

    for rid, name, folders, keys, exes in RUNNERS:
        shown = _name_of(cfg, rid, name)
        for k in keys:
            got = _text(cfg.get(k))
            if got:
                add(got, rid, shown, exes)
                add(str(Path(got) / 'data'), rid, shown, exes)
        if base is not None:
            for f in folders:
                add(base / f / 'data', rid, shown, exes)
        if rid == 'vodka':                              # Vodka's own launcher, and every place vodka.py knows
            for p, _how in vodka.candidates(env, system):
                add(p, rid, shown, exes)
    # a custom runner, or one this list doesn't know yet: any LOCALAPPDATA folder with GTA VI's saves in it
    if base is not None:
        known = {f.lower() for _r, _n, fs, _k, _e in RUNNERS for f in fs} | {LAUNCHER_DIR.lower()}
        try:
            with os.scandir(base) as it:
                kids = sorted((d.name for d in it if d.is_dir(follow_symlinks=False)), key=str.lower)
        except OSError:
            kids = []
        for name in kids:
            if name.lower() in known:
                continue
            if (base / name / 'data' / TITLE / 'saves').is_dir():
                add(base / name / 'data', 'custom:' + name.lower(), name, ALL_EXES)
    out.sort(key=lambda f: not f['selected'])           # the runner the launcher starts comes first (stable sort)
    return out


def roots(env=None, system=None, cfg=None):
    """The runner folders that really hold GTA VI saves: [(root Path, info)], one per folder, best first. Two runners
    sharing a folder (Darner and a VIctory fork in %LOCALAPPDATA%\\victory) give one entry with both names and exes."""
    seen = {}
    order = []
    for f in runner_folders(env, system, cfg):
        root = vodka.data_root(f['path'])
        if root is None:
            continue
        key = os.path.normcase(os.path.abspath(str(root)))
        if key in seen:
            info = seen[key]
            if f['name'] not in info['names']:
                info['names'].append(f['name'])
            info['exes'] = sorted(set(info['exes']) | set(f['exes']))
            info['selected'] = info['selected'] or f['selected']
            continue
        info = {'runner': f['runner'], 'names': [f['name']], 'exes': sorted(set(f['exes'])), 'selected': f['selected']}
        seen[key] = info
        order.append((root, info))
    return order


def running(exes, system=None, proc='/proc'):
    """True while any of these programs runs, False when none does, None when that can't be told (as vodka.running)."""
    return vodka.running(system=system, proc=proc, exes=exes)


def exes_for(root, env=None, system=None, cfg=None):
    """The game programs that may use this data folder: the runners' own, or all of them for a folder no runner
    names (one the player chose)."""
    key = os.path.normcase(os.path.abspath(str(root)))
    for r, info in roots(env, system, cfg):
        if os.path.normcase(os.path.abspath(str(r))) == key:
            return info['exes']
    return list(ALL_EXES)


# ---------------------------------------------------------------- the launcher's save backups (read only)
def backups(home):
    """The launcher's save backups, newest first: [{'file', 'created', 'source', 'title', 'progress', 'locked',
    'manual', 'note', 'bytes', 'there'}]. Only zips inside save-backups/ are ever named."""
    if home is None:
        return []
    d = Path(home) / 'save-backups'
    out = []
    try:
        idx = d / 'index.json'
        items = json.loads(idx.read_text('utf-8-sig')) if idx.is_file() and idx.stat().st_size <= MAX_INDEX else []
    except (OSError, ValueError):
        items = []
    listed = set()
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        name = _text(it.get('File'))
        if not name or not BACKUP_RE.fullmatch(name) or name in listed:
            continue
        listed.add(name)
        prog = it.get('Progress')
        out.append({'file': name, 'created': _text(it.get('CreatedUtc')), 'source': _text(it.get('Source')),
                    'title': _text(it.get('Title')), 'savedAt': _text(it.get('SavedAtUtc')),
                    'progress': round(prog * 100, 2) if isinstance(prog, (int, float)) and 0 <= prog <= 1 else None,
                    'locked': it.get('Locked') is True, 'manual': it.get('Manual') is True, 'note': _text(it.get('Note')),
                    'bytes': it.get('Bytes') if isinstance(it.get('Bytes'), int) else None, 'there': (d / name).is_file()})
    try:                                                 # a zip the index doesn't list (written by hand, or an old one)
        for p in d.glob('*.zip'):
            if p.name not in listed and BACKUP_RE.fullmatch(p.name):
                out.append({'file': p.name, 'created': None, 'source': None, 'title': None, 'savedAt': None,
                            'progress': None, 'locked': False, 'manual': False, 'note': None,
                            'bytes': p.stat().st_size, 'there': True})
    except OSError:
        pass
    # the newest first by when the launcher made them; zips it never dated go last, by name
    out.sort(key=lambda b: (b['created'] is not None, b['created'] or '', b['file']), reverse=True)
    return out


def unpack_backup(home, name, dest):
    """Unpack one launcher backup's saves into dest/data/7952987A/saves (a fresh folder of Vice Vault's own) and return
    dest/data, a data folder vodka.list_saves and vodka.read_slot read. Nothing outside saves/ is unpacked, and no
    entry may leave that folder."""
    if not isinstance(name, str) or not BACKUP_RE.fullmatch(name):
        raise AmericasError('americas_no_backup', 'not a backup name')
    src = Path(home) / 'save-backups' / name
    if not src.is_file():
        raise AmericasError('americas_no_backup', name)
    if src.stat().st_size > MAX_BACKUP:
        raise AmericasError('vodka_too_big', '%d bytes' % src.stat().st_size)
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    saves = dest / 'data' / TITLE / 'saves'
    saves.mkdir(parents=True)
    total = files = 0
    try:
        with zipfile.ZipFile(src) as z:
            for info in z.infolist():
                parts = [p for p in info.filename.replace('\\', '/').split('/') if p]
                if TITLE in parts[:2]:                   # a zip of the title folder: 7952987A/saves/...
                    parts = parts[parts.index(TITLE) + 1:]
                if len(parts) < 2 or parts[0] != 'saves' or info.is_dir():
                    continue
                rel = parts[1:]
                if any(p in ('.', '..') or ':' in p or len(p) > 200 for p in rel):
                    raise AmericasError('platform_bad_zip', 'an entry Vice Vault does not open: %r' % info.filename[:120])
                total += info.file_size
                if total > MAX_BACKUP:
                    raise AmericasError('vodka_too_big', 'the backup unpacks to more than %d bytes' % MAX_BACKUP)
                out = saves.joinpath(*rel)
                out.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as fh, open(out, 'wb') as w:
                    shutil.copyfileobj(fh, w)
                files += 1
    except zipfile.BadZipFile as e:
        raise AmericasError('platform_bad_zip', str(e)[:120]) from e
    root = vodka.data_root(str(dest / 'data')) if files else None
    if root is None:
        raise AmericasError('platform_no_saves', 'no saves/ folder of GTA VI in the backup')
    return root


def status(env=None, system=None):
    """What the page shows of the launcher: installed or not, the runner it starts, its backups."""
    system = system or vodka.system_name()
    home = launcher_home(env, system)
    cfg = read_config(home)
    sel = _text(cfg.get('SelectedRunnerId'))
    names = {rid: _name_of(cfg, rid, name) for rid, name, *_ in RUNNERS}
    ver = cfg.get('InstalledVersions') if isinstance(cfg.get('InstalledVersions'), dict) else {}
    return {'installed': home is not None, 'home': str(home) if home else None,
            'selected': sel, 'selectedName': names.get(sel) or (_name_of(cfg, sel, sel) if sel else None),
            'selectedVersion': _text(ver.get(sel)) if sel else None,
            'backups': backups(home) if home else []}
