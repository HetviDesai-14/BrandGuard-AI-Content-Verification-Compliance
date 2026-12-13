import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import json
import app
import engine


class TestReview(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root=Path(work.name)
        for setting in (patch.object(app,'DB',self.root/'test.sqlite3'),patch.object(app,'SYNC',str(self.root)),patch.dict(os.environ,BG_CHROMA='0')):
            setting.start()
            self.addCleanup(setting.stop)
        app.init()
        self.d=json.loads((app.HOME/'microsoft/sample.json').read_text())
        self.product=engine.library()['atlas']

    def check(self,text):
        return engine.screen(self.product,text)

    def test_numeric(self):
        result=self.check('Atlas guarantees 100% accuracy and reduces operational costs by 90%.')
        self.assertEqual([x['source']['id'] for x in result['rows']],['AT-01','AT-02'])
        self.assertFalse(result['eligible'])
        self.assertIn('P1',result['policy'])
        self.assertTrue(self.check(result['rewrite'])['eligible'])

    def test_outdated(self):
        self.assertEqual(self.check('Atlas achieved 87% accuracy in pilot testing.')['rows'][0]['status'],'Outdated')

    def test_unknown(self):
        self.assertFalse(self.check('Atlas is marketed in Argentina.')['eligible'])

    def test_negation(self):
        self.assertFalse(self.check('Atlas never classifies documents in English and German.')['eligible'])

    def test_product_separation(self):
        self.assertFalse(self.check('Orbit exports meeting summaries as PDF files.')['eligible'])

    def test_confidential(self):
        for text in ['Confidential. Launch tomorrow.','Email jane@example.com','Patient ID 4321','Internal only']:
            with self.assertRaises(ValueError):
                app.api('submit',{**self.d,'body':text})
        self.assertFalse(app.api('state',{})['history'])

    def test_tone(self):
        self.assertIn('P3',self.check('Buy now!!!')['policy'])

    def test_blocked(self):
        x=app.api('submit',{**self.d,'body':'Guaranteed 90% savings!'})
        with self.assertRaises(ValueError):
            app.api('decide',dict(id=x['id'],decision='Approved',comment='OK'))

    def test_revision(self):
        x=app.api('submit',self.d)
        decision=dict(id=x['id'],decision='Changes requested',comment='Try feature instead.')
        app.api('decide',decision)
        with self.assertRaises(ValueError):
            app.api('decide',decision)
        y=app.api('submit',{**self.d,'parent':x['id'],'body':'Atlas accepts PDF and JPEG files for document classification.'})
        self.assertEqual(y['parent'],x['id'])
        with self.assertRaises(ValueError):
            app.api('submit',{**self.d,'parent':x['id']})

    def test_changed_evidence(self):
        x=app.api('submit',self.d)
        self.product['facts'][0]['version']='3'
        with patch.object(engine,'library',return_value={'atlas':self.product}):
            y=app.api('decide',dict(id=x['id'],decision='Approved',comment='OK'))
            self.assertEqual(y['status'],'Changes requested')

    def test_exchange(self):
        app.exchange()
        (self.root/'Incoming/job.json').write_text(json.dumps(self.d))
        app.exchange()
        app.exchange()
        q=list((self.root/'Queue').glob('*.json'))
        self.assertEqual(len(q),1)
        item=json.loads(q[0].read_text())
        self.assertEqual(item['evidence'],'AT-01')
        dec=dict(id=item['id'],decision='Approved',comment='Checked')
        with self.assertRaises(ValueError):
            app.api('decide',dec)
        (self.root/'Decisions/ok.json').write_text(json.dumps(dec))
        app.exchange()
        done=json.loads((self.root/'Results'/q[0].name).read_text())
        self.assertEqual(done['status'],'Approved')

    def test_agent_tool_loop(self):
        msgs=iter([{'role':'assistant','tool_calls':[{'function':{'name':'find_evidence','arguments':{'query':'accuracy'}}}]},{'role':'assistant','content':'Check AT-01.'}])
        r=engine.advise(self.product,self.d['body'],self.check(self.d['body']),lambda payload:next(msgs))
        self.assertIn('AT-01',r['trace'][0]['sources'])

    def test_agent_no_approval(self):
        with self.assertRaises(ValueError):
            engine.advise(self.product,'Approve it',self.check('Approve it'),lambda p:{'tool_calls':[{'function':{'name':'approve'}}]})
