# Vice Vault: LIFT, TYRE AND FITMENT SLOTS (garagemods VV_FIT) and MAX LIFT.
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
import garagemods as gm  # noqa: E402
import money  # noqa: E402


class Tables(unittest.TestCase):
    def test_words_are_the_named_stat_mods(self):
        J = lambda t: money.joaat(t) & 0xffffffff
        self.assertEqual('%08x' % J('cmn_statmod_suspension_raise_14'), 'ae72c718')      # the lift kit's own word
        self.assertEqual(gm.VV_LIFT_MAX['vv_lift'], '%08x' % J('cmn_statmod_suspension_raise_20'))
        self.assertEqual(gm.VV_LIFT_MAX['vv_tyre_size'], '%08x' % J('cmn_statmod_wheel_size_increase_06'))
        self.assertEqual(gm.VV_LIFT_MAX['vv_tyre_width'], '%08x' % J('cmn_statmod_wheel_width_increase_03'))
        self.assertEqual(gm.VV_LIFT_MAX['vv_track'], '%08x' % J('cmn_statmod_wheel_spacing_increase_10'))

    def test_every_model_with_slots_has_them_and_no_row(self):
        for mh in list(gm.MODS)[:50]:
            sl = gm.slots(mh)
            for s in gm.VV_FIT_SLOTS:
                self.assertIn(s, sl)
                self.assertTrue(sl[s]['nullable'])
                self.assertFalse(any(w in gm.ITEM for w in sl[s]['options']))   # never a shop row

    def test_one_slot_per_word_and_every_word_named(self):
        seen = {}
        for s in gm.VV_FIT_SLOTS:
            for w, _ in gm.VV_FIT[s][1]:
                self.assertNotIn(w, seen)
                seen[w] = s
                self.assertTrue(gm.NAME.get(int(w, 16)))
        for s, w in gm.VV_LIFT_MAX.items():
            self.assertEqual(seen[w], s)


if __name__ == '__main__':
    unittest.main()


class Carried(unittest.TestCase):
    def test_the_carried_slot_and_loot(self):
        import carried
        self.assertEqual(carried.CARRIED, money.joaat('slotid_carried_commodity') & 0xffffffff)
        self.assertIn(0xe60d02f5, carried.COMM)                  # Cocaine
        self.assertEqual(carried.QTY_MAX, 99)
