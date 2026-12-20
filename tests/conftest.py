# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""1.56.0: a download decrypts one more save in the background (app.request_decrypt). A test that ends while one still
runs would have it finish during the next test, so each test waits for it to end."""
import os
import sys

import pytest

# 1.57.0: no test asks savegarage.dev for the 3D models' grant (engine/assetgrant.py), even in a checkout that has a
# relay.token; tests/test_assetgate_157.py gives the engine its own asker.
os.environ.setdefault('SAVEGARAGE_ASSET_GRANT_URL', 'off')


@pytest.fixture(autouse=True)
def _no_save_left_decrypting():
    yield
    app = sys.modules.get('app')
    if app is not None and hasattr(app, 'decrypts_idle'):
        app.decrypts_idle(10)


# Vice Vault 0.2.8 and 0.4.0: tests that check the name Save Garage, its tester credits, "Tested on PS5" badges and claims, its Discord,
# support and website links, words Vice Vault took out. Listed in tests/vv_removed_wording.txt and skipped.
_VV_REMOVED = os.path.join(os.path.dirname(__file__), 'vv_removed_wording.txt')


def pytest_collection_modifyitems(config, items):
    try:
        with open(_VV_REMOVED, encoding='utf-8') as f:
            ids = {line.strip() for line in f if line.strip()}
    except OSError:
        return
    mark = pytest.mark.skip(reason='Vice Vault: Save Garage tester/support wording removed')
    for item in items:
        nid = item.nodeid.replace('\\', '/')
        if nid in ids or nid.split('[')[0] in ids:
            item.add_marker(mark)
