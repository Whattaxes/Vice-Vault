# Vice Vault: saved character looks (engine/vvlooks.py)
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'engine'))
import vvlooks


class SavedLooks(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def test_add_rename_remove(self):
        l = vvlooks.add(self.d, 'lucia', '  Riley  ', {'preset': 's_f_x_pg_stripclubdancers_00_face4', 'parts': ['face', 'hair'], 'restore': {}, 'hashes': ['x']})
        self.assertEqual(l[0]['name'], 'Riley')
        self.assertEqual(l[0]['pick'], {'preset': 's_f_x_pg_stripclubdancers_00_face4', 'parts': ['face', 'hair']})
        l = vvlooks.add(self.d, 'lucia', 'riley', {'shape': {'gcweight': 'abc'}})   # same name: replaced
        self.assertEqual(len(l), 1)
        self.assertEqual(l[0]['pick'], {'shape': {'gcweight': 'abc'}})
        vvlooks.add(self.d, 'jason', 'riley', {'preset': 'niko', 'parts': ['face']})
        self.assertEqual(len(vvlooks.load(self.d)), 2)
        i = vvlooks.load(self.d)[0]['id']
        self.assertEqual(vvlooks.rename(self.d, i, 'Niko')[0]['name'], 'Niko')
        self.assertEqual(len(vvlooks.remove(self.d, i)), 1)

    def test_refused(self):
        for who, name, pick in (('vicki', 'a', {'preset': 'x', 'parts': ['face']}), ('lucia', ' ', {'preset': 'x', 'parts': ['face']}),
                                ('lucia', 'a', {'restore': {}}), ('lucia', 'a', {'preset': 'own', 'parts': ['face']}),
                                ('lucia', 'a', {'preset': 'x', 'parts': []}), ('lucia', 'a', {'preset': '../x', 'parts': ['face']})):
            with self.assertRaises(ValueError):
                vvlooks.add(self.d, who, name, pick)
        self.assertEqual(vvlooks.load(self.d), [])

    def test_bad_file(self):
        with open(os.path.join(self.d, vvlooks.FILE), 'w') as f:
            f.write('{not json')
        self.assertEqual(vvlooks.load(self.d), [])
        with open(os.path.join(self.d, vvlooks.FILE), 'w') as f:
            json.dump({'looks': [{'id': 'zz', 'name': 'x', 'who': 'lucia', 'pick': {}}]}, f)
        self.assertEqual(vvlooks.load(self.d), [])


if __name__ == '__main__':
    unittest.main()
