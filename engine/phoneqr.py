# Vice Vault (not part of Save Garage by NotHGM). GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""PHONE MODE's page on the PC: a QR code of the phone link (app.py phone_announce). Drawn with vendor/segno."""
import html

import segno


def page(links):
    """A small self-contained page: the QR code of the first link, every link as text, and how to use it."""
    qr = segno.make(links[0], error='m').svg_inline(scale=8, dark='#0b1030', light='#ffffff', border=3)
    rows = ''.join('<p class="u">%s</p>' % html.escape(u) for u in links)
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Vice Vault on your phone</title>'
            '<style>body{background:#070d24;color:#f3ecff;font:16px system-ui,sans-serif;margin:0;display:grid;place-items:center;min-height:100vh}'
            'main{max-width:560px;padding:24px;text-align:center}h1{color:#ff2e97;letter-spacing:.06em}'
            '.qr{background:#fff;display:inline-block;padding:8px;border:3px solid #27c4ff;box-shadow:0 0 24px #c45cff}'
            '.u{font:13px ui-monospace,monospace;word-break:break-all;color:#9fe6ff}.w{color:#ffd27a;font-size:14px}</style>'
            '<main><h1>VICE VAULT · PHONE</h1><p>Scan this with your phone’s camera. Your phone must be on the same Wi-Fi as this PC.</p>'
            '<div class="qr">%s</div>%s'
            '<p>Then pull your Xbox save, edit it and push it back, all from the phone. This PC does the work: keep the Vice Vault window open.</p>'
            '<p class="w">Anyone with this link on your Wi-Fi can use Vice Vault while it’s running, so don’t share it. A new link is made each time you start phone mode.</p>'
            '</main>') % (qr, rows)
