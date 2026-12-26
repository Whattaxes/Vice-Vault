# Vice Vault - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Compare two saves (Vice Vault 0.5.0): what changed from save A to save B, read only.

Made for finding what the game changes when it unlocks something: a save just before an unlock and one just after,
compared, show the few things that changed. Nothing is written.

What it lists, in this order:
  * missions passed in B and not in A (missions.read);
  * stats whose value changed, by name (savedit.stat_rows: base, qualifier, owner -> value);
  * unlock list states that changed (weaponunlocks._lists: item -> state), by item name;
  * items each inventory gained or lost (by item id, counted), by name;
  * every other change in every other section: a JSON walk. Objects by key; lists of records matched by an id field
    when every record has one; lists of plain values as a multiset (added / removed values); anything else by index.
    Section, key and value names come from savekeys / hashnames where the app knows them.
A few sections change on every save (time played, camera, the save's own header, positions): marked 'noisy', listed
last, and left out of the report's short version.
"""
import json
from collections import Counter

import featurelib as fl
import hashnames
import money
import savebrowse
import savekeys

MAX_CHANGES = 40000         # past this the list is cut (truncated: True); the counts stay right
MAX_PER_SECTION = 8000
# sections that change in every save the game writes, whatever was done (the clock, the camera, the save header):
# hex ids from the Save Hex names; matched by name too, so a later name database can add to them
NOISY_WORDS = ('time', 'clock', 'camera', 'header', 'position', 'weather', 'autosave', 'session', 'random', 'seed')


def _name(h):
    m = hashnames.lookup(h)
    return m['text'] if m else None


def _key(k):
    lab = savebrowse.label(k)
    return lab[2:] if lab.startswith('$0x') else lab


def _val(v):
    """A short text for a value, with its name when it is a known ID."""
    if isinstance(v, bool) or v is None:
        return json.dumps(v)
    if isinstance(v, int):
        n = _name(v)
        return '%d (%s)' % (v, n) if n else str(v)
    if isinstance(v, float):
        return ('%.4f' % v).rstrip('0').rstrip('.')
    if isinstance(v, str):
        if v.startswith('0x') and len(v) == 10:
            try:
                n = _name(int(v, 16))
            except ValueError:
                n = None
            return '%s (%s)' % (v, n) if n else v
        return json.dumps(v[:120])
    if isinstance(v, list):
        return '[%d values]' % len(v)
    if isinstance(v, dict):
        if set(v) == {'$data'}:
            return _val(v['$data'])
        return '{%d keys}' % len(v)
    return str(v)


def _hashable(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, sort_keys=True)
    return v


def _id_field(a, b):
    """The key that names each record of two lists of records (present in all, unique within each list), or None."""
    lst = a + b
    if len(lst) < 2 or not all(isinstance(x, dict) for x in lst):
        return None
    common = set(lst[0])
    for x in lst[1:]:
        common &= set(x)
        if not common:
            return None
    for k in sorted(common, key=lambda k: (len(json.dumps(lst[0][k])), k)):
        v0 = lst[0][k]
        if isinstance(v0, (dict, list)) and not (isinstance(v0, dict) and set(v0) == {'$data'}):
            continue
        if all(len({_hashable(x[k]) for x in side}) == len(side) for side in (a, b)):
            return k
    return None


class _Walk:
    def __init__(self, limit):
        self.out, self.count, self.limit = [], 0, limit

    def add(self, path, kind, a=None, b=None, text=None):
        self.count += 1
        if len(self.out) < self.limit:
            self.out.append({'path': path, 'kind': kind, 'from': a, 'to': b, 'text': text})

    def diff(self, a, b, path):
        if a == b:
            return
        if isinstance(a, dict) and isinstance(b, dict):
            if set(a) == {'$data'} and set(b) == {'$data'}:
                return self.diff(a['$data'], b['$data'], path)
            for k in a.keys() | b.keys():
                p = path + [_key(k)]
                if k not in a:
                    self.add(p, 'added', None, _val(b[k]))
                elif k not in b:
                    self.add(p, 'removed', _val(a[k]), None)
                else:
                    self.diff(a[k], b[k], p)
            return
        if isinstance(a, list) and isinstance(b, list):
            return self.diff_list(a, b, path)
        self.add(path, 'changed', _val(a), _val(b))

    def diff_list(self, a, b, path):
        idf = _id_field(a, b) if a and b else None
        if idf:
            ka = {_hashable(x[idf]): x for x in a}
            kb = {_hashable(x[idf]): x for x in b}
            for k in ka.keys() | kb.keys():
                v = _val(ka.get(k, kb.get(k))[idf])
                label = v if idf == '$data' else '%s=%s' % (_key(idf), v)
                if k not in ka:
                    self.add(path + [label], 'added', None, _rec(kb[k], idf) or 'added')
                elif k not in kb:
                    self.add(path + [label], 'removed', _rec(ka[k], idf) or 'removed', None)
                else:
                    self.diff(ka[k], kb[k], path + [label])
            return
        if all(not isinstance(x, (dict, list)) for x in a + b):
            ca, cb = Counter(a), Counter(b)
            plus, minus = cb - ca, ca - cb
            if not plus and not minus:
                if len(a) == len(b):
                    self.add(path, 'reordered', '%d values' % len(a), None)
                return
            for v, n in plus.items():
                self.add(path, 'added', None, _val(v) + (' ×%d' % n if n > 1 else ''))
            for v, n in minus.items():
                self.add(path, 'removed', _val(v) + (' ×%d' % n if n > 1 else ''), None)
            return
        for i in range(min(len(a), len(b))):
            self.diff(a[i], b[i], path + ['[%d]' % i])
        for i in range(len(a), len(b)):
            self.add(path + ['[%d]' % i], 'added', None, _val(b[i]))
        for i in range(len(b), len(a)):
            self.add(path + ['[%d]' % i], 'removed', _val(a[i]), None)


def _rec(x, idf):
    parts = ['%s: %s' % (_key(k), _val(v)) for k, v in list(x.items())[:6] if k != idf]
    return ', '.join(parts) + (', …' if len(x) > 7 else '')


def _sections(b):
    ents, secs, _, _, _ = money._load(b)
    out, seen = {}, Counter()
    for e, t in zip(ents, secs):
        seen[e[0]] += 1
        out[(e[0], seen[e[0]])] = t
    return out


def _sec_name(h, n):
    nm = savekeys.SECTION_NAMES.get(h)
    return (nm or '%08x' % h) + (' #%d' % n if n > 1 else '')


def _noisy(name):
    low = name.lower()
    return any(w in low for w in NOISY_WORDS)


# ---------------------------------------------------------------- named views
def _missions(a, b):
    import missions
    ra, rb = missions.read(a), missions.read(b)
    da = {m['id'] for m in ra['missions'] if m.get('done')}
    out = []
    for m in rb['missions']:
        if m.get('done') and m['id'] not in da:
            out.append({'path': ['Missions'], 'kind': 'added', 'from': None, 'to': '%s (%s, chapter %s)' % (m['title'], m['id'], m['chapter']), 'text': None})
    db = {m['id'] for m in rb['missions'] if m.get('done')}
    for m in ra['missions']:
        if m.get('done') and m['id'] not in db:
            out.append({'path': ['Missions'], 'kind': 'removed', 'from': '%s (%s)' % (m['title'], m['id']), 'to': None, 'text': None})
    return out


def _stat_map(b):
    import savedit
    groups, tables = savedit.stat_rows(fl.Save(b).text(money.SEC_STAT))
    names = savedit.table_names(tables)
    out = {}
    for g, G in groups.items():
        for r in range(len(G['value'])):
            bi, qi, oi = G['base'][r], G['qual'][r], G['owner'][r]
            key = (tables['base'][bi], tables['qual'][qi], tables['owner'][oi])
            label = '.'.join(x for x in (names['base'][bi] or '%08x' % key[0], names['qual'][qi] or ('%08x' % key[1] if key[1] else ''),
                                          ) if x) + (' [%s]' % names['owner'][oi] if names['owner'][oi] else ' [owner %08x]' % key[2])
            out[key] = (label, G['value'][r])
    return out


def _stats(a, b):
    ma, mb = _stat_map(a), _stat_map(b)
    out = []
    for k in ma.keys() | mb.keys():
        la, va = ma.get(k, (None, None))
        lb, vb = mb.get(k, (None, None))
        if va != vb:
            out.append({'path': ['Stats', lb or la], 'kind': 'added' if va is None else 'removed' if vb is None else 'changed',
                        'from': _val(va) if va is not None else None, 'to': _val(vb) if vb is not None else None, 'text': None})
    out.sort(key=lambda x: x['path'][1])
    return out


def _unlocks(a, b):
    import weaponunlocks
    fa, _ = weaponunlocks._lists(fl.Save(a))
    fb, _ = weaponunlocks._lists(fl.Save(b))
    out = []
    for k in fa.keys() | fb.keys():
        sa = fa[k][2] if k in fa else None
        sb = fb[k][2] if k in fb else None
        if sa != sb:
            out.append({'path': ['Unlocks', _name(k) or '%08x' % k], 'kind': 'added' if sa is None else 'removed' if sb is None else 'changed',
                        'from': None if sa is None else str(sa), 'to': None if sb is None else str(sb), 'text': None})
    out.sort(key=lambda x: x['path'][1])
    return out


def _items(a, b):
    txt_a, txt_b = fl.Save(a).text(money.SEC_INV), fl.Save(b).text(money.SEC_INV)
    n = min(len(json.loads(txt_a)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41']),
            len(json.loads(txt_b)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41']))
    who = {0: 'Lucia', 1: 'Jason'}
    out = []
    for nth in range(n):
        ca = Counter(money._inventory(txt_a, nth)['item'])
        cb = Counter(money._inventory(txt_b, nth)['item'])
        for item, k in (cb - ca).items():
            out.append({'path': ['Items', who.get(nth, 'Inventory %d' % nth)], 'kind': 'added', 'from': None,
                        'to': (_name(item) or '%08x' % item) + (' ×%d' % k if k > 1 else ''), 'text': None})
        for item, k in (ca - cb).items():
            out.append({'path': ['Items', who.get(nth, 'Inventory %d' % nth)], 'kind': 'removed',
                        'from': (_name(item) or '%08x' % item) + (' ×%d' % k if k > 1 else ''), 'to': None, 'text': None})
    return out


NAMED = (('missions', 'Missions passed', _missions), ('stats', 'Stats', _stats), ('unlocks', 'Unlock lists', _unlocks),
         ('items', 'Items', _items))
SKIP_RAW = {money.SEC_STAT, money.SEC_INV}       # shown by name above, not again as raw JSON


def compare(a, b):
    """a, b: decrypted saves (JSAV bytes). -> {groups: [...], total, truncated, sections}"""
    groups, total, truncated = [], 0, False
    for gid, title, fn in NAMED:
        try:
            items = fn(a, b)
            err = None
        except Exception as e:              # a save this view can't read: its changes still show in the raw sections
            items, err = [], type(e).__name__
        total += len(items)
        groups.append({'id': gid, 'title': title, 'items': items[:MAX_PER_SECTION], 'count': len(items), 'error': err, 'noisy': False})
    sa, sb = _sections(a), _sections(b)
    budget = MAX_CHANGES
    for key in sorted(sa.keys() | sb.keys(), key=lambda k: _sec_name(*k)):
        h, n = key
        if h in SKIP_RAW and n == 1:
            continue
        name = _sec_name(h, n)
        ta, tb = sa.get(key), sb.get(key)
        if ta == tb:
            continue
        w = _Walk(min(MAX_PER_SECTION, max(budget, 0)))
        if ta is None or tb is None:
            w.add([], 'added' if ta is None else 'removed', None if ta is None else '%d bytes' % len(ta), None if tb is None else '%d bytes' % len(tb))
        else:
            try:
                ja, jb = json.loads(ta), json.loads(tb)
            except ValueError:
                w.add([], 'changed', '%d bytes' % len(ta), '%d bytes' % len(tb), 'not JSON: compared as bytes')
            else:
                w.diff(ja, jb, [])
        if not w.count:
            continue
        # drop the path's top two levels where every change shares them (the section's own wrapper keys)
        items = w.out
        if items and all(len(x['path']) > 2 and x['path'][:2] == items[0]['path'][:2] for x in items):
            for x in items:
                x['path'] = x['path'][2:]
        budget -= len(items)
        truncated |= w.count > len(items)
        total += w.count
        groups.append({'id': '%08x' % h, 'title': name, 'items': items, 'count': w.count, 'error': None, 'noisy': _noisy(name)})
    groups = [g for g in groups if g['count'] or g['error']]
    groups.sort(key=lambda g: (g['noisy'], 0 if g['id'] in [x[0] for x in NAMED] else 1))
    return {'groups': groups, 'total': total, 'truncated': truncated}


def _line(x):
    p = ' › '.join(str(s) for s in x['path']) or '(whole section)'
    if x['kind'] == 'changed':
        return '%s: %s -> %s' % (p, x['from'], x['to'])
    if x['kind'] == 'added':
        return '%s: + %s' % (p, x['to'])
    if x['kind'] == 'removed':
        return '%s: - %s' % (p, x['from'])
    return '%s: %s' % (p, x['kind'])


SHORT_PER_GROUP = {'missions': 200, 'unlocks': 120, 'items': 80, 'stats': 120}
SHORT_DEFAULT = 25          # the short report (Copy report): this many lines a section, the full list in the file


def report(res, a_label, b_label, full=False):
    """Plain text of a comparison, to paste in a chat or an issue. The short one (full=False) keeps each section to a
    few lines, so it fits in a message; the full one has every line the comparison kept."""
    lines = ['Vice Vault save comparison', 'A: %s' % a_label, 'B: %s' % b_label, '%d changes%s' % (res['total'], ' (list cut short)' if res['truncated'] else ''), '']
    for g in res['groups']:
        if g['noisy'] and not full:
            lines.append('== %s: %d changes (changes in every save; left out)' % (g['title'], g['count']))
            continue
        lines.append('== %s (%d)%s' % (g['title'], g['count'], ' [could not read: %s]' % g['error'] if g['error'] else ''))
        keep = g['items'] if full else g['items'][:SHORT_PER_GROUP.get(g['id'], SHORT_DEFAULT)]
        lines += [_line(x) for x in keep]
        if g['count'] > len(keep):
            lines.append('… %d more%s' % (g['count'] - len(keep), '' if full else ' (in the saved report file)'))
        lines.append('')
    return '\n'.join(lines)
