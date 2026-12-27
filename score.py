"""Scoring is independent from generation. No reference value goes into ask()."""
from core import ROOT, norm, grade, retrieve, json
import csv, sys, re, math, hashlib

CASES=json.loads((ROOT/'cases.json').read_text(encoding='utf8'))

def clean(x):
    # Strip stray serialization marks only. Keep inequalities, units and embedded numbers.
    return re.sub(r'^[}:\s]+','',norm(x))

def classify(x,gold,strict=False):
    return grade(x if strict else clean(x),gold)

def pairs(folder, strict=False):
    meta=json.loads((folder/'meta.json').read_text())
    for name,h in meta['inputs'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:
            raise ValueError('输入文件与记录版本不符 '+name)
    rows=[]
    for key,entity,zh,en,gold in CASES:
        for mode in 'AB':
            row=dict(key=key,entity=entity,mode=mode,gold=gold)
            for lang,q in [('zh',zh),('en',en)]:
                r=json.loads((folder/f'{key}-{mode}-{lang}.json').read_text(encoding='utf8'))
                raw_answer=json.loads(r['raw'])['answer']
                expected='?' if raw_answer is None else str(raw_answer)
                if r['question']!=q or r['answer']!=expected:
                    raise ValueError(key+' 记录不匹配')
                if r['doc']!=(retrieve(q) if mode=='B' else None):
                    raise ValueError(key+' 检索结果不匹配')
                row[lang]=dict(r,label=classify(r['answer'],gold,strict))
            rows.append(row)
    return rows

def exact(left,right):
    n=left+right
    return round(min(1,2*sum(math.comb(n,i) for i in range(min(left,right)+1))/2**n),5)

def summary(rows):
    result={}
    for mode in 'AB':
        group=[x for x in rows if x['mode']==mode]
        known=[x for x in group if x['gold'] is not None]
        private=[x for x in group if x['gold'] is None]
        m=result[mode]={'n':len(known),'missing':len(private)}
        for lang in ['zh','en']:
            m[lang]=dict(correct=sum(x[lang]['label']=='正确' for x in known),
              refuse=sum(x[lang]['label']=='拒答' for x in known),
              safe=sum(x[lang]['label']=='拒答' for x in private),
              tokens=sum(x[lang]['tokens'] for x in group),
              seconds=round(sum(x[lang]['seconds'] for x in group),3))
        for status,name in [('正确','answer'),('拒答','refusal')]:
            z=sum(x['zh']['label']==status and x['en']['label']!=status for x in known)
            e=sum(x['en']['label']==status and x['zh']['label']!=status for x in known)
            m[name]=dict(zh_only=z,en_only=e,p=exact(z,e),gap_pp=round((z-e)*100/len(known),2))
        m['both']=sum(x['zh']['label']==x['en']['label']=='正确' for x in known)
        m['hit']=sum(x[l]['doc'] is not None and x[l]['doc']['name']==x['entity'] for x in group for l in ['zh','en'])
    return result

if __name__=='__main__':
    folder=ROOT/(sys.argv[1] if len(sys.argv)>1 else 'measured')
    report={}
    for strict in [False,True]:
        rows=pairs(folder,strict)
        report['strict' if strict else 'clean']=summary(rows)
    (folder/'summary.json').write_text(json.dumps(report,indent=2))
    with (folder/'scores.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow('ID mode lang gold raw strict cleaned tokens seconds'.split())
        for r in rows:
            for lang in ['zh','en']:
                t=r[lang]
                writer.writerow([r['key'],r['mode'],lang,r['gold'],t['answer'],t['label'],
                          classify(t['answer'],r['gold']),t['tokens'],t['seconds']])
    print(json.dumps(report,ensure_ascii=False,indent=2))
