"""Optional Chromium walkthrough, launched by GitHub Actions."""
import tempfile
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright
import app

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work, sync_playwright() as pw:
        app.DB=Path(work)/'test.sqlite3'
        app.SYNC=''
        app.init()
        with app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler) as http:
            threading.Thread(target=http.serve_forever,daemon=True).start()
            try:
                b=pw.chromium.launch()
                p=b.new_page(viewport={'width':1400,'height':1000})
                p.set_default_timeout(6000)
                p.goto(f'http://127.0.0.1:{http.server_port}')
                def click(text):
                    p.get_by_role('button',name=text,exact=True).click()
                p.get_by_text('Unverified figure',exact=True).first.wait_for()
                p.screenshot(path='studio.png',full_page=True)
                click('Use wording & recheck')
                click('Submit for local review')
                click('Request changes')
                p.fill('#comment','Please focus on language support.')
                click('Record decision')
                click('Revise draft')
                p.fill('#body','Atlas classifies documents in English and German.')
                click('Check claims & language →')
                click('Submit for local review')
                click('Approve')
                p.fill('#comment','Checked against AT-04.')
                click('Record decision')
                p.get_by_text('Approved',exact=True).first.wait_for()
                p.screenshot(path='history.png',full_page=True)
                p.set_viewport_size({'width':390,'height':844})
                click('Review studio')
                p.wait_for_selector('#body')
                assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
                b.close()
            finally:
                http.shutdown()
