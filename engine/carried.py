# Vice Vault (not part of Save Garage by NotHGM). GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The stash bag a character carries on their back: what is in it and how much (Vice Vault; EXPERIMENTAL, not tested
in game).

WHERE IT IS (inventory section d3f59a5e, Lucia's inventory 0 and Jason's inventory 1)
  Found on 16 Dec 2026 in the owner's Xbox manual save 7, made with Jason carrying a jewelry stash bag the game showed as
  worth $1,250: under Jason's `character` row (slotid_character_1) one main-list row at slotid_carried_commodity
  (item add53a2d, quantity 1); under it the bag (970d49ae, Jewelry Stash Bag (A), quantity 1); under the bag its loot at
  the stash-content slot e2f17c38, one row per commodity (there: 7 Marked Bills T5, faef2a6a). Both characters always
  have the slotid_carried_commodity row; with nothing carried it has no rows under it (every other save read). It is the same shape a bag has in a car's trunk
  (garage.py TRUNKS), so the loot is the trunk catalogue's (garage.TRUNK_COMMODITIES).

WHAT IT CHANGES
  The loot rows already in the bag, in place: each one's commodity (its ItemIds) and how many (its Quantities, 1 to
  99, the most a stash row the game writes holds). No row is added or taken out, the bag and its holder are left as
  they are, and nothing else in the section changes (checked after the edit). A character carrying no bag has nothing
  to edit.
"""
import featurelib as fl
import garage
import guns
import money

FEATURE = 'carried'
SEC = money.SEC_INV
J = money.joaat
M32 = fl.M32
CARRIED = J('slotid_carried_commodity') & M32
STASH = 0xe2f17c38
QTY_MAX = garage.TRUNK_QTY_MAX
QTY_EXP = garage.TRUNK_QTY_EXP                                   # OVERLOADED BAGS (garage.py), experimental
COMM = {int(c['id'], 16): c for c in garage.TRUNK_COMMODITIES}
BAGS = {int(b['id'], 16): b for b in garage.TRUNK_BAGS}


def _bag(inv, who):
    """(holder row, bag row, [loot rows]) of the bag a character carries, or None. Refuses a shape not seen."""
    v = guns._view(inv, who)
    kids = {}
    for r in v['rows']:
        kids.setdefault(r['parent_guid'], []).append(r)
    holders = [r for r in kids.get(v['root'], []) if r['slot'] == CARRIED]
    if not holders:
        return None
    if len(holders) != 1 or holders[0]['list'] != 1:
        raise fl.FeatureError('carried_layout')
    bags = kids.get(holders[0]['guid'], [])
    if not bags:
        return None                                              # the holder is always there; empty when nothing is carried
    if len(bags) != 1 or bags[0]['list'] != 1:
        raise fl.FeatureError('carried_layout')
    loot = kids.get(bags[0]['guid'], [])
    if not loot or any(r['list'] != 1 or r['slot'] != STASH or kids.get(r['guid']) for r in loot):
        raise fl.FeatureError('carried_layout')
    return holders[0], bags[0], sorted(loot, key=lambda r: r['pos'])


def read(b):
    t = fl.Save(b).text(SEC)
    _, invs = guns._inventories(t)
    out = []
    for who, name, nth in guns.CHARACTERS:
        c = {'key': who, 'name': name, 'problem': None, 'bag': None, 'contents': []}
        try:
            got = _bag(invs[nth], who)
        except fl.FeatureError as e:
            c['problem'] = str(e)
            out.append(c)
            continue
        if got:
            _, bag, loot = got
            qty = guns._column(invs[nth][money.K_MAIN][money.K_QTY], False)
            c['bag'] = {'id': fl.hexid(bag['item']), 'label': BAGS.get(bag['item'], {}).get('label', 'Stash bag')}
            for r in loot:
                cm = COMM.get(r['item'], {})
                c['contents'].append({'pos': r['pos'], 'item': fl.hexid(r['item']), 'qty': qty[r['pos']],
                                      'label': cm.get('label') or fl.hexid(r['item']), 'unitValue': cm.get('unitValue')})
        out.append(c)
    return {'feature': FEATURE, 'characters': out, 'qtyMax': QTY_MAX, 'qtyMaxExp': QTY_EXP,
            'commodities': list(garage.TRUNK_COMMODITIES), 'risk': 'experimental'}


def _set_tokens(t, nth, key, changes):
    """Set one column of the nth inventory's main list in place: changes {row: (old token, new token)}, old checked."""
    s0, _ = fl.walk(t, fl.CODE, fl.key(SEC), guns.K_INVS)
    a, _ = fl.elements(t, s0)[nth]
    ms, _ = fl.member(t, a, money.K_MAIN)
    qs, _ = fl.member(t, ms, key)
    span, toks = fl.typed_values(t, qs)
    if span is None:
        raise fl.FeatureError('carried_layout')
    for pos, (old, new) in changes.items():
        if not 0 <= pos < len(toks) or toks[pos] != old:
            raise fl.FeatureError('verify_failed')
        toks[pos] = new
    return t[:span[0]] + b','.join(toks) + t[span[1]:]


def apply(b, choice):
    """choice: {'lucia' | 'jason': [{'pos': row, 'item': 8 hex digits, 'qty': 1-99}, ...]} -> (new bytes, log). Each
    entry names one of the loot rows read() gave (its pos); the rest of the bag and the save is left as it is."""
    if not isinstance(choice, dict) or set(choice) - {'lucia', 'jason', 'experimental'}:
        raise fl.FeatureError('bad_request')
    choice = dict(choice)
    qtop = QTY_EXP if choice.pop('experimental', False) is True else QTY_MAX
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    plans, log = {}, []
    for who, wish in choice.items():
        if not wish:
            continue
        if not isinstance(wish, list):
            raise fl.FeatureError('bad_request')
        nth = guns.NTH[who]
        got = _bag(invs[nth], who)
        if not got:
            raise fl.FeatureError('carried_none')
        _, bag, loot = got
        rows = {r['pos']: r for r in loot}
        qty = guns._column(invs[nth][money.K_MAIN][money.K_QTY], False)
        items, qtys, seen = {}, {}, set()
        for w in wish:
            if not isinstance(w, dict) or w.get('pos') not in rows or w['pos'] in seen:
                raise fl.FeatureError('bad_request')
            seen.add(w['pos'])
            r = rows[w['pos']]
            try:
                item = int(str(w.get('item', fl.hexid(r['item']))), 16) & M32
            except ValueError:
                raise fl.FeatureError('bad_request')
            q = w.get('qty', qty[r['pos']])
            if item not in COMM or isinstance(q, bool) or not isinstance(q, int) or not 1 <= q <= qtop:
                raise fl.FeatureError('bad_request')
            if item != r['item']:
                items[r['pos']] = (b'%d' % r['item'], b'%d' % item)
            if q != qty[r['pos']]:
                qtys[r['pos']] = (b'%d' % qty[r['pos']], b'%d' % q)
            if item != r['item'] or q != qty[r['pos']]:
                log.append({'what': 'consumables', 'label': 'Carried %s (%s): %s' % (BAGS.get(bag['item'], {}).get('label', 'stash bag'),
                            guns.NAME[who], COMM[item]['label']), 'from': '%d %s' % (qty[r['pos']], COMM.get(r['item'], {}).get('label', fl.hexid(r['item']))),
                            'to': '%d %s' % (q, COMM[item]['label']), 'character': who, 'experimental': True})
        if items or qtys:
            plans[who] = (items, qtys)
    if not plans:
        return b, []
    t2 = t
    for who in sorted(plans, key=lambda w: -guns.NTH[w]):        # Jason's inventory comes later in the text: it goes first
        items, qtys = plans[who]
        if items:
            t2 = _set_tokens(t2, guns.NTH[who], money.K_ITEM, items)
        if qtys:
            t2 = _set_tokens(t2, guns.NTH[who], money.K_QTY, qtys)
    top2, invs2 = guns._inventories(t2)                            # read back: only those cells changed
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != guns.K_INVS} != {k: v for k, v in top.items() if k != guns.K_INVS}:
        raise fl.FeatureError('verify_failed')
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, _, n in guns.CHARACTERS if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        items, qtys = plans[who]
        if list(a) != list(z) or any(a[k] != z[k] for k in a if k != money.K_MAIN):
            raise fl.FeatureError('verify_failed')
        am, zm = a[money.K_MAIN], z[money.K_MAIN]
        if any(am[k] != zm[k] for k in am if k not in (money.K_ITEM, money.K_QTY)):
            raise fl.FeatureError('verify_failed')
        for key, ch in ((money.K_ITEM, items), (money.K_QTY, qtys)):
            ov, nv = guns._column(am[key], False), guns._column(zm[key], False)
            if len(ov) != len(nv) or any(nv[p] != (int(ch[p][1]) if p in ch else ov[p]) for p in range(len(ov))):
                raise fl.FeatureError('verify_failed')
        _bag(z, who)                                                # still the shape it was
    s.set_text(SEC, t2)
    return s.build(), log
