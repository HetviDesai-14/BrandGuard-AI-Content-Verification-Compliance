"""Use the live local API and real JS view functions with a minimal DOM stub."""
import tempfile,threading,subprocess
from pathlib import Path
import app

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        app.DB=Path(tmp)/'demo.sqlite3'
        app.SYNC=''
        app.init()
        with app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler) as s:
            threading.Thread(target=s.serve_forever,daemon=True).start()
            try:
                subprocess.run(['node','tests/client.cjs',f'http://127.0.0.1:{s.server_port}'],cwd=app.HOME,check=True)
            finally:
                s.shutdown()
