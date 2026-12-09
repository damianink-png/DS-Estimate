"""Loopback-only UI verification harness: actual Svelte build + actual Python bridge."""
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json,tempfile,threading,os
from pathlib import Path
from bridge import process
ROOT=Path(__file__).resolve().parent
cache=tempfile.TemporaryDirectory()
lock=threading.Lock()
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kw):super().__init__(*args,directory=str(ROOT/'dist'),**kw)
    def reply(self,obj,code=200):
        b=json.dumps(obj,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(code);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self):
        if self.path=='/api/startup':
            self.reply([str(ROOT/'przyklady'/n) for n in ('wektor_A.pdf','wektor_B.pdf')])
        else:super().do_GET()
    def do_POST(self):
        if self.path!='/api/engine':self.send_error(404);return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<2_000_000:raise ValueError('bad request')
            req=json.loads(self.rfile.read(n))
            with lock:data=process(req,Path(cache.name))
            self.reply({'ok':True,'data':data})
        except Exception as e:self.reply({'ok':False,'error':str(e)},400)
if __name__=='__main__':ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
