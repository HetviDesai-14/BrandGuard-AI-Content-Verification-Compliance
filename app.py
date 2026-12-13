"""Loopback-only BrandGuard workspace."""
from contextlib import closing,contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
import threading
import time
import uuid
import webbrowser
import engine

HOME=engine.HOME
DB=HOME/'reviews.sqlite3'
CONFIG=HOME/'local.json'
SYNC=os.getenv('BG_SYNC',json.loads(CONFIG.read_text(encoding='utf8'))['folder'] if CONFIG.exists() else '')
LAST_ERROR=''


@contextmanager
def tx():
    with closing(sqlite3.connect(DB,timeout=10)) as db,db:
        db.row_factory=sqlite3.Row
        db.execute('BEGIN IMMEDIATE')
        yield db


def init():
    with tx() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS reviews(
          id TEXT PRIMARY KEY, parent TEXT UNIQUE, product TEXT, title TEXT, body TEXT,
          report TEXT, status TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP,
          comment TEXT DEFAULT '', decided TEXT, route TEXT, exported INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS receipts(name TEXT PRIMARY KEY, result TEXT);
        """)


def field(data,key,limit=120):
    value=data.get(key)
    if not isinstance(value,str) or not value.strip() or len(value)>limit:
        raise ValueError(f'Check {key} (1–{limit} characters).')
    return value.strip()


def record(db,rid):
    row=db.execute('SELECT * FROM reviews WHERE id=?',(rid,)).fetchone()
    if not row:
        raise ValueError('Unknown review.')
    row=dict(row)
    row['report']=json.loads(row['report'])
    return row


def submit(db,d,products,remote=False):
    key=field(d,'product')
    title=field(d,'title')
    body=field(d,'body',4000)
    if key not in products or engine.flags(title):
        raise ValueError('Use a known product and a neutral internal title.')
    parent=d.get('parent') or None
    if parent:
        prev=record(db,parent)
        if prev['product']!=key or prev['status']!='Changes requested':
            raise ValueError('Only returned reviews can be revised.')
        if db.execute('SELECT 1 FROM reviews WHERE parent=?',(parent,)).fetchone():
            raise ValueError('A newer revision already exists.')
    report=engine.screen(products[key],body)
    if 'P2' in report['policy']:
        raise ValueError('Remove restricted information before saving.')
    status='Pending' if report['eligible'] else 'Changes requested'
    rid=uuid.uuid4().hex
    db.execute('INSERT INTO reviews(id,parent,product,title,body,report,status,route) VALUES(?,?,?,?,?,?,?,?)',
               (rid,parent,key,title,body,json.dumps(report),status,'Microsoft' if remote else 'Local'))
    return record(db,rid)


def decide(db,d,products,remote=False):
    row=record(db,field(d,'id'))
    if row['status']!='Pending' or (row['route']=='Microsoft')!=remote:
        raise ValueError('Wrong review channel or decision already recorded.')
    decision=field(d,'decision')
    if decision not in ('Approved','Changes requested'):
        raise ValueError('Unknown decision.')
    note=field(d,'comment',650)
    if decision=='Approved':
        current=engine.screen(products[row['product']],row['body'])
        if current['hash']!=row['report']['hash'] or not current['eligible']:
            decision='Changes requested'
            note='Knowledge changed. Recheck against the current source.'
    db.execute('UPDATE reviews SET status=?,comment=?,decided=CURRENT_TIMESTAMP WHERE id=?',(decision,note,row['id']))
    return record(db,row['id'])


def api(op,d):
    products=engine.library()
    if op=='state':
        with tx() as db:
            rows=[record(db,x['id']) for x in db.execute('SELECT id FROM reviews ORDER BY rowid DESC LIMIT 100')]
            logs=[dict(x) for x in db.execute('SELECT * FROM receipts ORDER BY rowid DESC LIMIT 8')]
        return dict(products=products,policies=engine.POLICIES,history=rows,sync=bool(SYNC),logs=logs,error=LAST_ERROR,
                    semantic=os.getenv('BG_CHROMA')=='1')
    if op in ('screen','agent'):
        product=products[field(d,'product')]
        body=field(d,'body',4000)
        report=engine.screen(product,body)
        return report if op=='screen' else engine.advise(product,body,report)
    with tx() as db:
        if op=='submit':
            if d.get('cloud') and not SYNC:
                raise ValueError('Sync is not configured.')
            return submit(db,d,products,bool(d.get('cloud')))
        if op=='decide':
            return decide(db,d,products)
    raise ValueError('Unsupported action.')


def exchange():
    root=Path(SYNC)
    for name in ('Incoming','Queue','Results','Decisions'):
        (root/name).mkdir(exist_ok=True,parents=True)
    products=engine.library()
    for name in ('Incoming','Decisions'):
        for p in (root/name).glob('*.json'):
            label=name+'/'+p.name
            with tx() as db:
                if db.execute('SELECT 1 FROM receipts WHERE name=?',(label,)).fetchone():
                    continue
                try:
                    if p.stat().st_size>50000:
                        raise ValueError('File too large.')
                    data=json.loads(p.read_text(encoding='utf-8-sig'))
                    if not isinstance(data,dict):
                        raise ValueError('JSON object required.')
                    if name=='Incoming':
                        data.pop('parent',None)
                        row=submit(db,data,products,True)
                    else:
                        row=decide(db,data,products,True)
                        db.execute('UPDATE reviews SET exported=0 WHERE id=?',(row['id'],))
                    msg=row['status']+' · '+row['id'][:8]
                except (ValueError,TypeError,KeyError,sqlite3.ProgrammingError) as ex:
                    msg='Rejected file. Check fields and submit with a new filename.'
                db.execute('INSERT INTO receipts VALUES(?,?)',(label,msg))
    with tx() as db:
        for x in db.execute("SELECT id FROM reviews WHERE route='Microsoft' AND exported=0").fetchall():
            row=record(db,x['id'])
            pending=row['status']=='Pending'
            target=root/('Queue' if pending else 'Results')/(row['id']+'.json')
            payload={k:row[k] for k in ('id','title','product','status','comment')}
            if pending:
                payload['body']=row['body']
                payload['evidence']=', '.join(sorted(set(i['source']['id'] for i in row['report']['rows'])))
            else:
                payload['issues']=[i['status'] for i in row['report']['rows'] if i['status']!='Supported']
            tmp=target.with_suffix('.partial')
            tmp.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf8')
            tmp.replace(target)
            db.execute('UPDATE reviews SET exported=1 WHERE id=?',(row['id'],))


def worker():
    global LAST_ERROR
    while True:
        try:
            exchange()
            LAST_ERROR=''
        except Exception as exc:
            LAST_ERROR='Sync paused. Check folder permissions, files and configuration. '+type(exc).__name__
        time.sleep(8)


class Handler(BaseHTTPRequestHandler):
    def send(self,value,code=200,mime='application/json'):
        out=value if isinstance(value,bytes) else json.dumps(value).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def valid(self):
        host=self.headers.get('Host','')
        return host in [f'{h}:{self.server.server_port}' for h in ('localhost','127.0.0.1')] and self.headers.get('Origin','http://'+host)=='http://'+host

    def do_GET(self):
        files={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css')}
        if not self.valid() or self.path not in files:
            return self.send({},404)
        path,mime=files[self.path]
        self.send((HOME/'web'/path).read_bytes(),mime=mime)

    def do_POST(self):
        if not self.valid() or self.headers.get_content_type()!='application/json' or not self.path.startswith('/api/'):
            return self.send({},403)
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=50000:
                raise ValueError('Invalid request length.')
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):
                raise TypeError
            self.send(api(self.path[5:],data))
        except (ValueError,KeyError,TypeError,sqlite3.ProgrammingError) as ex:
            self.send({'error':str(ex) or 'Invalid fields.'},400)
        except Exception as exc:
            self.send({'error':'Check the optional Ollama model or Chroma installation. '+type(exc).__name__},503)


if __name__=='__main__':
    init()
    http=ThreadingHTTPServer(('127.0.0.1',int(os.getenv('PORT','8787'))),Handler)
    if SYNC:
        threading.Thread(target=worker,daemon=True).start()
    url='http://127.0.0.1:'+str(http.server_port)+'/'
    print('BrandGuard is ready at',url,flush=True)
    if not os.getenv('NO_BROWSER'):
        threading.Timer(.5,webbrowser.open,args=[url]).start()
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        http.server_close()
