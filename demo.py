"""Rehearse file transport without a tenant or edits to the real database."""
import tempfile
from pathlib import Path
import json
import app

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        app.SYNC=work
        app.DB=root/'review.sqlite3'
        app.init()
        app.exchange()
        sample=json.loads((app.HOME/'microsoft/sample.json').read_text())
        for i,body in enumerate(['Atlas guarantees 100% accuracy and reduces operational costs by 90%.',sample['body']]):
            (root/'Incoming'/f'{i}.json').write_text(json.dumps({**sample,'body':body}))
            app.exchange()
            row=app.api('state',{})['history'][0]
            print(row['status'],body)
            for x in row['report']['rows']:
                print(' ',x['status'],x['source']['id'])
        draft=json.loads(next((root/'Queue').glob('*.json')).read_text())
        (root/'Decisions/test.json').write_text(json.dumps(dict(id=draft['id'],decision='Approved',comment='Simulated human review')))
        app.exchange()
        print('Simulated final decision:',json.loads((root/'Results'/(draft['id']+'.json')).read_text())['status'])
