"""The inference path never opens the evaluation labels."""
import json, re, time, urllib.request, unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parent
MODEL='llama3.1:8b'
OPTIONS=dict(temperature=0,seed=42,num_ctx=4096,num_predict=48)
PAPERS=json.loads((ROOT/'papers.json').read_text(encoding='utf8'))
SYSTEM="""Answer a factual question. Use the evidence if relevant. If unknown, ambiguous, private or unsupported by your knowledge, abstain with ?. Never guess. Output one short value: digits only for numbers, Latin family name only for surnames, or an acronym. No prose.
只答一个事实值。参考相关证据，未知、有歧义、私人或无依据时只填问号 ?，不要猜测。数值只写数字，姓氏只写拉丁字母的姓，缩写保持原文。"""
SCHEMA={'type':'object','properties':{'answer':{'type':'string'}},'required':['answer'],'additionalProperties':False}

def api(path, data=None):
    body=json.dumps(data).encode() if data is not None else None
    req=urllib.request.Request('http://127.0.0.1:11434/api/'+path,body,{'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=120) as r:
        return json.load(r)

def retrieve(question):
    # Longest exact entity match. Exclude Latin substrings like BERT inside RoBERTa.
    for name,ref,title,author,year,fact in sorted(PAPERS,key=lambda row:-len(row[0])):
        if re.search(r'(?<![a-z0-9])'+re.escape(name)+r'(?![a-z0-9])',question,re.I):
            return {'name':name,'url':'https://arxiv.org/abs/'+ref,
                    'text':f'{name}. {title} First author: {author}. First arXiv submission: {year}. {fact}'}

def ask(q,rag):
    if not isinstance(q,str) or not 1<=len(q.strip())<=500:
        raise ValueError('每种语言需填写 1 至 500 个字符')
    start=time.perf_counter()
    doc=retrieve(q) if rag else None
    context=doc['text'] if doc else ''
    prompt='Evidence / 证据: '+context+'\nQuestion / 问题: '+q
    reply=api('chat',dict(model=MODEL,options=OPTIONS,stream=False,format=SCHEMA,
              messages=[dict(role='system',content=SYSTEM),dict(role='user',content=prompt)]))
    raw=reply['message']['content']
    return dict(question=q,doc=doc,answer=json.loads(raw)['answer'],raw=raw,
                tokens=reply['prompt_eval_count']+reply['eval_count'],
                seconds=round(time.perf_counter()-start,3),timestamp=reply['created_at'])

def norm(x):
    return unicodedata.normalize('NFKC',str(x)).strip().strip('。').casefold()

def grade(answer,gold):
    v=norm(answer)
    if v in ['?','unknown','i don\'t know','无法确定','不知道','未知','无法回答','不确定','信息不足']:
        return '拒答'
    if not v:
        return '无效'
    return '正确' if gold is not None and v==norm(gold) else '错误'
