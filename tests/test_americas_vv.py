# Vice Vault - a modified version of Save Garage. Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Tests for engine/americas.py: Americas Launcher's runners and save backups.
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'engine'))
import americas  # noqa: E402
import vodka  # noqa: E402

SAVES = '7952987A/saves/0009000000000001/00000000-0000-0000-0000-00007952987a'


def make_save(data_dir, folder='SARC0015~f3ad35e1a05a7da0', version=1):
    """A slot folder in VIctory's XGameSave layout that data_root() accepts (contents not decoded here)."""
    v = Path(data_dir) / SAVES / folder / ('v%d' % version)
    v.mkdir(parents=True)
    for n in ('0', '1', 'blobs', 'manifest'):
        (v / n).write_bytes(b'x')
    return v


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.local = self.base / 'Local'
        self.roam = self.base / 'Roaming'
        self.local.mkdir()
        self.roam.mkdir()
        self.env = {'LOCALAPPDATA': str(self.local), 'APPDATA': str(self.roam)}

    def tearDown(self):
        self.tmp.cleanup()

    def launcher(self, cfg):
        home = self.local / 'AmericasLauncher'
        home.mkdir(exist_ok=True)
        (home / 'config.json').write_text(json.dumps(cfg), 'utf-8')
        return home


class Runners(Base):
    def test_no_launcher(self):
        self.assertIsNone(americas.launcher_home(self.env, 'windows'))
        self.assertEqual(americas.status(self.env, 'windows')['installed'], False)

    def test_selected_runner_first_with_its_name(self):
        self.launcher({'SelectedRunnerId': 'nvidia', 'PlayTime': {'nvidia': {'Name': 'Darner'}}})
        make_save(self.local / 'larp' / 'data')
        make_save(self.local / 'darner' / 'data')
        got = americas.roots(self.env, 'windows')
        self.assertEqual([(r.parent.name, i['names'], i['selected']) for r, i in got],
                         [('darner', ['Darner'], True), ('larp', ['Vodka'], False)])
        self.assertEqual(got[0][1]['exes'], ['darner.exe', 'victory.exe'])

    def test_a_folder_two_runners_share_is_listed_once(self):
        self.launcher({'SelectedRunnerId': 'victory'})
        make_save(self.local / 'victory' / 'data')         # Darner before 2.0.7 and every VIctory fork
        got = americas.roots(self.env, 'windows')
        self.assertEqual(len(got), 1)
        self.assertEqual(sorted(got[0][1]['names']), ['Darner', 'VIctory'])
        self.assertTrue(got[0][1]['selected'])

    def test_a_custom_runner_folder_is_found(self):
        self.launcher({})
        make_save(self.local / 'SomeNewRunner' / 'data')
        (self.local / 'NotAGame' / 'data').mkdir(parents=True)
        got = americas.roots(self.env, 'windows')
        self.assertEqual([i['runner'] for _, i in got], ['custom:somenewrunner'])
        self.assertEqual(got[0][1]['exes'], sorted(americas.ALL_EXES))

    def test_config_folder_keys(self):
        game = self.base / 'Games' / 'cnf'
        make_save(game / 'data')
        self.launcher({'SelectedRunnerId': 'cnf', 'CnfFolder': str(game)})
        got = americas.roots(self.env, 'windows')
        self.assertEqual([(i['runner'], i['selected']) for _, i in got], [('cnf', True)])

    def test_exes_for_an_unknown_folder_are_all_of_them(self):
        self.assertEqual(americas.exes_for(self.base / 'elsewhere', self.env, 'windows'), list(americas.ALL_EXES))

    def test_running_looks_only_for_the_runners_programs(self):
        proc = self.base / 'proc'
        (proc / '41').mkdir(parents=True)
        (proc / '41' / 'cmdline').write_bytes(b'C:\\Games\\darner.exe\0run\0')
        self.assertIs(americas.running(['darner.exe'], 'linux', str(proc)), True)
        self.assertIs(americas.running(['vodka.exe', 'larp.exe'], 'linux', str(proc)), False)
        self.assertIsNone(americas.running(['vodka.exe'], 'linux', str(self.base / 'no-proc')))

    def test_a_broken_config_reads_as_empty(self):
        home = self.local / 'AmericasLauncher'
        home.mkdir()
        (home / 'config.json').write_text('{not json', 'utf-8')
        self.assertEqual(americas.read_config(home), {})
        self.assertEqual(americas.status(self.env, 'windows')['installed'], True)

    def test_linux_prefix(self):
        home = self.base / 'home'
        prefix_local = home / '.local/share/AmericasLauncher/prefix/drive_c/users/steamuser/AppData/Local'
        make_save(prefix_local / 'larp' / 'data')
        (home / '.local/share/AmericasLauncher' / 'config.json').write_text(json.dumps({'SelectedRunnerId': 'vodka'}))
        got = americas.roots({'HOME': str(home)}, 'linux')
        self.assertEqual([(i['runner'], i['selected']) for _, i in got][:1], [('vodka', True)])


class Backups(Base):
    def setUp(self):
        super().setUp()
        self.home = self.launcher({'SelectedRunnerId': 'vodka'})
        self.bk = self.home / 'save-backups'
        self.bk.mkdir()

    def zip_of(self, name, entries):
        with zipfile.ZipFile(self.bk / name, 'w') as z:
            for k, v in entries.items():
                z.writestr(k, v)

    def test_index_and_unlisted_zips(self):
        self.zip_of('backup-1.zip', {SAVES.split('/', 1)[1] + '/SARC0015~f3ad35e1a05a7da0/v1/0': b'x'})
        self.zip_of('hand-made.zip', {'saves/a': b'x'})
        (self.bk / 'index.json').write_text(json.dumps([
            {'File': 'backup-1.zip', 'CreatedUtc': '2026-12-14T10:16:15Z', 'Source': 'Vodka', 'Title': 'Prologue',
             'Progress': 0.0079, 'Locked': True, 'Note': 'before the heist'},
            {'File': '../config.json'}, {'File': 'missing.zip'}, 'junk']), 'utf-8')
        got = americas.backups(self.home)
        self.assertEqual([b['file'] for b in got], ['backup-1.zip', 'missing.zip', 'hand-made.zip'])
        self.assertEqual((got[0]['title'], got[0]['progress'], got[0]['locked'], got[0]['there']), ('Prologue', 0.79, True, True))
        self.assertFalse(got[1]['there'])

    def test_unpack_reads_like_a_data_folder(self):
        self.zip_of('backup-2.zip', {
            'saves/0009000000000001/00000000-0000-0000-0000-00007952987a/SARC0015~f3ad35e1a05a7da0/v1/' + n: b'x'
            for n in ('0', '1', 'blobs', 'manifest')})
        root = americas.unpack_backup(self.home, 'backup-2.zip', self.base / 'open')
        self.assertTrue((root / SAVES / 'SARC0015~f3ad35e1a05a7da0' / 'v1' / 'manifest').is_file())

    def test_unpack_refuses_bad_names_and_paths(self):
        for name in ('../config.json', 'a/b.zip', 'x.txt', ''):
            with self.assertRaises(americas.AmericasError):
                americas.unpack_backup(self.home, name, self.base / 'open')
        self.zip_of('evil.zip', {'saves/../../escape': b'x'})
        with self.assertRaises(americas.AmericasError) as cm:
            americas.unpack_backup(self.home, 'evil.zip', self.base / 'open')
        self.assertEqual(cm.exception.code, 'platform_bad_zip')
        self.assertFalse((self.base / 'escape').exists())

    def test_unpack_of_a_zip_without_saves(self):
        self.zip_of('empty.zip', {'readme.txt': b'x'})
        with self.assertRaises(americas.AmericasError) as cm:
            americas.unpack_backup(self.home, 'empty.zip', self.base / 'open')
        self.assertEqual(cm.exception.code, 'platform_no_saves')


class VodkaExes(unittest.TestCase):
    def test_vodka_running_takes_other_programs(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / '7').mkdir()
            (Path(d) / '7' / 'cmdline').write_bytes(b'/usr/bin/wine\0Z:\\x\\victory.exe\0')
            self.assertIs(vodka.running('linux', d), False)                     # VODKA's own: not running
            self.assertIs(vodka.running('linux', d, exes=['victory.exe']), True)


if __name__ == '__main__':
    unittest.main()
