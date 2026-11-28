"""Render the 1200 × 630 public link previews using the original logo and design tokens."""
from html import escape
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'local'))
from smart_links import SERVICES

STATIC = ROOT / 'local' / 'static'
STYLES = """
body{margin:0;background:var(--op-bg);color:var(--op-text);font-family:var(--op-font)}
main{box-sizing:border-box;width:1104px;height:534px;margin:48px;padding:52px 64px;background:var(--op-panel);
     border:2px solid var(--op-line);border-radius:var(--op-radius);display:grid;grid-template-rows:92px 1fr auto}
header,footer{display:flex;align-items:center;gap:24px;color:var(--op-muted);font-size:27px}
header img{width:120px;height:90px;object-fit:contain}
section{align-self:center}
h1{margin:0 0 15px;color:var(--op-accent);font-size:60px;line-height:1.08}
p{margin:0;font-size:28px;line-height:1.35}
footer{padding-top:22px;border-top:1px solid var(--op-line)}
svg{width:32px;height:32px;color:var(--op-accent)}
"""
ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">'
        '<path d="M7 12h10m-9 4H6a4 4 0 0 1 0-8h2m8 0h2a4 4 0 0 1 0 8h-2"/></svg>')


def main():
    output = STATIC / 'link-previews'
    output.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={'width': 1200, 'height': 630})
        page.route('https://preview.invalid/logo.png', lambda route: route.fulfill(path=STATIC / 'logo-original.png'))
        for service, (label, description) in SERVICES.items():
            page.set_content(
                '<!doctype html><html lang="es"><meta charset="utf-8"><main><header>'
                '<img alt="PC-DOCTOR S.A." src="https://preview.invalid/logo.png">Órdenes Pro</header>'
                f'<section><h1>{escape(label)}</h1><p>{escape(description)}</p></section>'
                f'<footer>{ICON}ordenes-pro.ecuadorpcdoctor.com</footer></main></html>'
            )
            page.add_style_tag(path=STATIC / 'design-tokens.css')
            page.add_style_tag(content=STYLES)
            page.locator('img').evaluate('img=>img.decode()')
            assert page.locator('main').evaluate('el=>el.scrollHeight<=el.clientHeight')
            page.screenshot(path=output / f'{service}.png')
        browser.close()


if __name__ == '__main__':
    main()
