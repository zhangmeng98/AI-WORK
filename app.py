from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from score import CASES,pairs,summary
from judgement import annotate
from structured import ask as structured_ask
from core import ROOT,ask,json,PAPERS
from urllib.parse import urlparse,parse_qs
import os

PORT=int(os.getenv('PORT','8765'))
class Handler(BaseHTTPRequestHandler):
    def send(self,obj,code=200,mime='application/json'):
        data=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/':
            return self.send((ROOT/'index.html').read_bytes(),mime='text/html')
        version=parse_qs(urlparse(self.path).query).get('version',['optimized'])[0]
        if version not in ('measured','optimized'):
            return self.send_error(400)
        folder=ROOT/version
        if path=='/data':
            payload={'cases':CASES,'papers':PAPERS}
            for key in ('clean','strict'):
                rows=pairs(folder,key=='strict')
                for row in rows:
                    for lang in ('zh','en'):
                        row[lang]=annotate(row[lang],row['gold'])
                payload[key]=dict(rows=rows,summary=summary(rows))
            return self.send(payload)
        if path=='/export':
            return self.send((folder/'scores.csv').read_bytes(),mime='text/csv')
        self.send_error(404)

    def do_POST(self):
        if self.path!='/ask' or self.headers.get('Content-Type')!='application/json':
            return self.send_error(400)
        if self.headers.get('Origin') not in (None,f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'):
            return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 1<=size<=12000:
                raise ValueError('请求大小不合规')
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict) or data.get('mode') not in ('A','B'):
                raise ValueError('请选择直接回答或检索增强')
            version=data.get('version','optimized')
            if version not in ('measured','optimized'):
                raise ValueError('未知实验版本')
            generator=structured_ask if version=='optimized' else ask
            qs=[data['zh'],data['en']]
            if not all(isinstance(q,str) and 1<=len(q.strip())<=500 for q in qs):
                raise ValueError('请分别填写中英文问题')
            # Never feed the reference or the other answer to the model.
            out={lang:generator(q,data['mode']=='B') for lang,q in zip(('zh','en'),qs)}
            for lang,r in out.items():
                out[lang]=annotate(r,data.get('gold'))
                key='strict' if data.get('strict') else 'clean'
                out[lang]['label']=out[lang]['judgments'][key]['label']
            self.send(out)
        except (OSError,TimeoutError):
            self.send({'error':'无法连接本机 Ollama，请启动服务并检查 llama3.1:8b。'},503)
        except (ValueError,TypeError,KeyError) as error:
            self.send({'error':str(error)},400)

if __name__=='__main__':
    print(f'http://127.0.0.1:{PORT}',flush=True)
    ThreadingHTTPServer(('127.0.0.1',PORT),Handler).serve_forever()
