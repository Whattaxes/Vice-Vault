# Vice Vault: PHONE MODE (app.py PHONE, main.py --phone).
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROBE = r'''
import ipaddress, sys, types
sys.path[:0] = [sys.argv[1] + '/engine', sys.argv[1] + '/vendor']
import app
assert app.PHONE and app.TOKEN and app.BIND == '0.0.0.0'
ip = app.PHONE_IPS[0] if app.PHONE_IPS else None
if ip is None:
    print('SKIP'); raise SystemExit
def req(client, host, tok):
    h = {'Host': host + ':%d' % app.PORT}
    if tok is not None:
        h['X-SaveGarage-Token'] = tok
    r = types.SimpleNamespace(client_address=(client, 5), headers=h, path='/api/xbox-cloud/status', command='GET',
                              server=types.SimpleNamespace(server_address=('0.0.0.0', app.PORT)))
    r._has_token = lambda: app.H._has_token(r)
    r._port = lambda: app.PORT
    return r
r = req(ip, ip, app.TOKEN)
print('token', app.H._local_only(r), app.REQUEST.loopback)
r = req(ip, ip, 'x' * 43)
print('wrong', app.H._local_only(r))
r = req(ip, ip, None)
print('none', app.H._local_only(r))
r = req('8.8.8.8', ip, app.TOKEN)
print('outside', app.H._local_only(r))
'''


class PhoneMode(unittest.TestCase):
    def test_token_holders_on_the_home_network_only(self):
        env = dict(os.environ, VICEVAULT_PHONE='1', SAVEGARAGE_NO_BROWSER='1')
        for k in ('SAVEGARAGE_HOST', 'SAVEGARAGE_ALLOW', 'SAVEGARAGE_TOKEN'):
            env.pop(k, None)
        out = subprocess.run([sys.executable, '-c', PROBE, str(ROOT)], env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        if out.stdout.strip() == 'SKIP':
            self.skipTest('no private address on this machine')
        self.assertIn('token True True', out.stdout)
        self.assertIn('wrong False', out.stdout)
        self.assertIn('none False', out.stdout)
        self.assertIn('outside False', out.stdout)

    def test_qr_page(self):
        sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'vendor')]
        import phoneqr
        page = phoneqr.page(['http://192.168.1.20:8423/?sg_token=abc'])
        self.assertIn('<svg', page)
        self.assertIn('192.168.1.20', page)


if __name__ == '__main__':
    unittest.main()
