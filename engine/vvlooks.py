# Vice Vault - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Saved character looks (Vice Vault 0.3.0): a Body Swap pick kept by name on this PC, to put on Lucia or Jason again
in any save.

A saved look is the pick the page stages in d.charLooks[who] (charlooks.py's edit): the look (its preset id), the parts
taken (face, hair, body, outfit...), the own-skin and add-pieces switches, the body sliders (shape) and custom hashes.
Nothing save-specific is kept (no 'restore', 'size' or 'hashes': those belong to one save). Using a saved look stages it
the same way picking it by hand does, so every check of charlooks.py still runs when the edits are saved.

The file is <data>/vv-saved-looks.json: {"version": 1, "looks": [{id, name, who, pick, saved}]}. Written whole through a
temp file and a rename, so a crash never leaves half a file.
"""
import json
import os
import re
import secrets
import time

FILE = 'vv-saved-looks.json'
MAX_LOOKS = 200
NAME_MAX = 60
WHO = ('lucia', 'jason')
PICK_KEYS = ('preset', 'parts', 'ownSkin', 'addPieces', 'shape', 'custom')
_ID = re.compile(r'^[a-z0-9]{12}$')
_TOKEN = re.compile(r'^[A-Za-z0-9_.:\-]{1,80}$')


def _path(data):
    return os.path.join(str(data), FILE)


def load(data):
    try:
        with open(_path(data), encoding='utf-8') as f:
            j = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    for x in (j.get('looks') if isinstance(j, dict) else None) or []:
        try:
            out.append(_clean(x))
        except ValueError:
            continue
    return out[:MAX_LOOKS]


def _save(data, looks):
    os.makedirs(str(data), exist_ok=True)
    p = _path(data)
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'version': 1, 'looks': looks}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def clean_pick(pick):
    """The parts of a d.charLooks[who] pick worth keeping, checked for shape. ValueError when nothing is left."""
    if not isinstance(pick, dict):
        raise ValueError('bad_pick')
    out = {}
    pre = pick.get('preset')
    if pre is not None:
        if not isinstance(pre, str) or not _TOKEN.match(pre) or pre == 'own':
            raise ValueError('bad_pick')
        out['preset'] = pre
        parts = pick.get('parts')
        if not isinstance(parts, list) or not parts or len(parts) > 20 or not all(isinstance(p, str) and _TOKEN.match(p) for p in parts):
            raise ValueError('bad_pick')
        out['parts'] = list(dict.fromkeys(parts))
        for k in ('ownSkin', 'addPieces'):
            if pick.get(k) is True:
                out[k] = True
    shape = pick.get('shape')
    if shape is not None:
        if not isinstance(shape, dict) or len(shape) > 64:
            raise ValueError('bad_pick')
        sh = {}
        for k, v in shape.items():
            if not isinstance(k, str) or not _TOKEN.match(k) or not isinstance(v, str) or (v and not _TOKEN.match(v)):
                raise ValueError('bad_pick')
            sh[k] = v
        if sh:
            out['shape'] = sh
    custom = pick.get('custom')
    if custom is not None:
        if not isinstance(custom, list) or len(custom) > 64:
            raise ValueError('bad_pick')
        cu = [c for c in custom if isinstance(c, (dict, str))]
        if len(json.dumps(cu)) > 8000:
            raise ValueError('bad_pick')
        if cu:
            out['custom'] = cu
    if not (out.get('preset') or out.get('shape') or out.get('custom')):
        raise ValueError('empty_pick')
    return out


def _name(name):
    if not isinstance(name, str):
        raise ValueError('bad_name')
    n = ' '.join(name.split())[:NAME_MAX]
    if not n:
        raise ValueError('bad_name')
    return n


def _clean(x):
    if not isinstance(x, dict) or x.get('who') not in WHO or not isinstance(x.get('id'), str) or not _ID.match(x['id']):
        raise ValueError('bad_look')
    return {'id': x['id'], 'name': _name(x.get('name')), 'who': x['who'], 'pick': clean_pick(x.get('pick')),
            'saved': int(x['saved']) if isinstance(x.get('saved'), (int, float)) else 0}


def add(data, who, name, pick):
    """Keep a pick by name. Same name and character: the old one is replaced. Returns the list."""
    if who not in WHO:
        raise ValueError('bad_who')
    n, p = _name(name), clean_pick(pick)
    looks = [x for x in load(data) if not (x['who'] == who and x['name'].casefold() == n.casefold())]
    if len(looks) >= MAX_LOOKS:
        raise ValueError('too_many')
    looks.insert(0, {'id': secrets.token_hex(6), 'name': n, 'who': who, 'pick': p, 'saved': int(time.time())})
    _save(data, looks)
    return looks


def remove(data, look_id):
    looks = load(data)
    keep = [x for x in looks if x['id'] != look_id]
    if len(keep) != len(looks):
        _save(data, keep)
    return keep


def rename(data, look_id, name):
    n = _name(name)
    looks = load(data)
    x = next((x for x in looks if x['id'] == look_id), None)
    if not x:
        raise ValueError('not_found')
    others = [y for y in looks if y is not x and not (y['who'] == x['who'] and y['name'].casefold() == n.casefold())]
    x['name'] = n
    looks = [y for y in looks if y is x or y in others]
    _save(data, looks)
    return looks
