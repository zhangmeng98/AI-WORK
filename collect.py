from core import ROOT,api,ask,MODEL,OPTIONS,json
import hashlib,sys

def run(directory):
    folder=ROOT/directory
    folder.mkdir(exist_ok=True)
    meta=dict(model=next(m for m in api('tags')['models'] if m['name']==MODEL),
              ollama=api('version'),options=OPTIONS,
              inputs={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest()
                      for f in ['cases.json','papers.json','core.py']})
    env=folder/'meta.json'
    if env.exists() and json.loads(env.read_text())!=meta:
        raise ValueError('模型或输入已变，请选择新目录')
    env.write_text(json.dumps(meta,indent=2))
    for i,(key,_,zh,en,_) in enumerate(json.loads((ROOT/'cases.json').read_text(encoding='utf8'))):
        for mode in (['A','B'] if i%2==0 else ['B','A']):
            for lang,q in ([('zh',zh),('en',en)] if i%2==0 else [('en',en),('zh',zh)]):
                file=folder/f'{key}-{mode}-{lang}.json'
                if file.exists():
                    continue
                record=ask(q,mode=='B')
                tmp=file.with_suffix('.tmp')
                tmp.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
                tmp.replace(file)
                print(file.stem,record['answer'],flush=True)

if __name__=='__main__':
    run(sys.argv[1] if len(sys.argv)>1 else 'local')
