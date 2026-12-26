# Vice Vault - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""BuckMe limit (Vice Vault 0.4.2, experimental): raise the bank's tier before the story does, by adding the checking
boxes the game adds at each tier.

The game's BuckMe limit is the capacity of checking's own boxes (money.py: CHECKING_BOXES), one added per tier:
STANDARD $15,000, SILVER $100,000, GOLD $500,000, BLACK (Premium) $2,000,000, the game's own top limit. In saves the game
wrote (an Xbox player's saves at STANDARD, GOLD and BLACK) a box is one row under the checking account: item = the box,
slot = slotid_currency_cash_container, quantity 1, not equipped, with its money row under it only once money comes in
(the GOLD save has its emptied STANDARD box with no money row). This adds the missing boxes up to the chosen tier exactly
that way, empty, in the game's order; the balance and every other row stay as they are. The money edit (money.patch)
then sees the higher limit, so a balance up to it can be set in the same save.

Not known: whether the story adds a second box when it reaches a tier the save already has, or whether anything else
(BuckMe's app texts, contacts) follows the tier. Experimental for that reason.
"""
import json

import money
import featurelib as fl

FEATURE = 'bankTier'
LIMITS = {'standard': 15000, 'silver': 100000, 'gold': 500000, 'black': 2000000}


def _bank_invs(s):
    """[(nth, view, boxes)] of the inventories with a checking account (the game keeps one, shared by both)."""
    txt = s.text(money.SEC_INV)
    out = []
    n = len(json.loads(txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41'])
    for nth in range(n):
        v = money._inventory(txt, nth)
        boxes = money._account(v, 'bank')
        if boxes is not None:
            out.append((nth, v, boxes))
    return out


def _tier(boxes):
    have = [i for i, (box, _, _) in enumerate(money.CHECKING_BOXES) if any(x['box'] == box for x in boxes)]
    return money.TIERS[max(have)] if have else None


def read(b):
    base = {'feature': FEATURE, 'risk': 'experimental', 'tiers': list(money.TIERS), 'limits': LIMITS}
    try:
        invs = _bank_invs(fl.Save(b))
    except (money.SaveError, fl.FeatureError, KeyError, ValueError, TypeError, IndexError):
        return dict(base, tier=None, problem='bank_layout')
    if len(invs) != 1:
        return dict(base, tier=None, problem='no_bank' if not invs else 'two_banks')
    return dict(base, tier=_tier(invs[0][2]), problem=None)


def apply(b, choice):
    if not isinstance(choice, dict) or set(choice) - {'experimental', 'tier'} or choice.get('tier') not in money.TIERS:
        raise fl.FeatureError('bad_request')
    if choice.get('experimental') is not True:
        raise fl.FeatureError('experimental_off', 'raising the BuckMe tier is experimental')
    want = money.TIERS.index(choice['tier'])
    s = fl.Save(b)
    invs = _bank_invs(s)
    if len(invs) != 1:
        raise fl.FeatureError('bank_layout', 'checking accounts: %d' % len(invs))
    nth, v, boxes = invs[0]
    have = {x['box'] for x in boxes}
    add = [box for box, _, _ in money.CHECKING_BOXES[:want + 1] if box not in have]
    if not add:
        return b, []
    root = v['item'].index(money.ACCOUNTS['bank'][0])
    batch = money.RowBatch(s.text(money.SEC_INV), nth)
    pidx = batch.parent_index(v['guid'][root])
    for box in add:
        batch.add_row(pidx, box, money.BOX_SLOT, 1)
    s.set_text(money.SEC_INV, batch.flush())
    out = s.build()
    after = _bank_invs(fl.Save(out))
    if len(after) != 1 or money.TIERS.index(_tier(after[0][2]) or 'standard') < want:
        raise fl.FeatureError('verify_failed')
    old = money._own_limit(boxes)
    new = money._own_limit(after[0][2])
    return out, [{'what': 'money', 'step': FEATURE, 'label': 'BuckMe limit (experimental)', 'from': old, 'to': new,
                  'tier': choice['tier'], 'boxes': [fl.hexid(x) for x in add], 'experimental': True}]
