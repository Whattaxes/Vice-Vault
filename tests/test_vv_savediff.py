# Vice Vault: Compare Saves (engine/savediff.py), the JSON walk
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'engine'))
import savediff


class Walk(unittest.TestCase):
    def run_walk(self, a, b):
        w = savediff._Walk(1000)
        w.diff(a, b, [])
        return w

    def test_records_matched_by_id(self):
        a = [{'Name': {'$data': '0x00000001'}, 'StateFlags': 1}, {'Name': {'$data': '0x00000002'}, 'StateFlags': 5}]
        b = [{'Name': {'$data': '0x00000002'}, 'StateFlags': 7}, {'Name': {'$data': '0x00000003'}, 'StateFlags': 1}, {'Name': {'$data': '0x00000001'}, 'StateFlags': 1}]
        w = self.run_walk({'L': a}, {'L': b})
        kinds = sorted(x['kind'] for x in w.out)
        self.assertEqual(kinds, ['added', 'changed'])
        ch = next(x for x in w.out if x['kind'] == 'changed')
        self.assertEqual((ch['from'], ch['to']), ('5', '7'))

    def test_plain_lists_as_multisets(self):
        w = self.run_walk({'ids': [1, 2, 3]}, {'ids': [3, 2, 4]})
        self.assertEqual(sorted((x['kind'], x['from'], x['to']) for x in w.out), [('added', None, '4'), ('removed', '1', None)])

    def test_same_is_empty(self):
        self.assertEqual(self.run_walk({'a': [1, {'b': 2}]}, {'a': [1, {'b': 2}]}).count, 0)

    def test_report_lines(self):
        res = {'total': 1, 'truncated': False, 'groups': [{'id': 'x', 'title': 'X', 'count': 1, 'error': None, 'noisy': False,
                                                            'items': [{'path': ['a', 'b'], 'kind': 'changed', 'from': '1', 'to': '2', 'text': None}]}]}
        t = savediff.report(res, 'A', 'B')
        self.assertIn('a › b: 1 -> 2', t)


if __name__ == '__main__':
    unittest.main()
