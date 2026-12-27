"""Constrained short answers. The caller never passes an answer key."""
import json
import re
import time

from core import MODEL, OPTIONS, api, retrieve

SYSTEM = """You extract short factual answers from research notes. Answer the question in JSON.
When a note is provided, select the exact value from the note that answers the question.
Match the entity, event and requested quantity. Without a note, use your knowledge.
Give a number without units, a family name in English, or an acronym.
Personal activity, local files and private events are never documented in public paper notes. Use null for these or unknown facts. For a count or year output a JSON integer.
提取问题所问的确切数值、英文姓氏或缩写。论文信息不能证明个人行为，私人信息和未知事实返回 null。"""
PATTERN = r'^(\?|[0-9]+|[A-Za-z][A-Za-z0-9.-]*)$'
SCHEMA = {'type':'object', 'properties':{'answer':{'anyOf':[{'type':'string','pattern':PATTERN},{'type':'null'}]}},
          'required':['answer'], 'additionalProperties':False}


def schema_for(question, text):
    """Number questions can only select a documented value or abstain."""
    numeric = re.search(
        r'多少|几(?:位|种|个|年|道|分钟)|哪(?:一)?年|年份|类别数|编号|百分之|'
        r'\b(?:how many|how much|year|when|number of|percentage)\b',
        question, re.I)
    if not numeric:
        return SCHEMA
    options = list(dict.fromkeys(re.findall(r'(?<![\w.])[0-9]+(?!\w|\.[0-9])',text)))
    if text and options:
        field = {'anyOf':[{'type':'integer','enum':[int(n) for n in options]}, {'type':'null'}]}
    else:
        field = {'type':['integer','null']}
    return dict(SCHEMA, properties={'answer':field})


def ask(q, rag):
    if not isinstance(q, str) or not 1 <= len(q.strip()) <= 500:
        raise ValueError('每种语言需填写 1 至 500 个字符')
    start = time.perf_counter()
    doc = retrieve(q) if rag else None
    text = doc['text'] if doc else ''
    messages = [dict(role='system', content=SYSTEM),
                dict(role='user', content=f'Note: {text}\nQuestion: {q}\nReturn the exact answer.')]
    reply = api('chat', dict(model=MODEL, options=OPTIONS, stream=False,
                             format=schema_for(q, text), messages=messages))
    raw = reply['message']['content']
    answer = json.loads(raw)['answer']
    value = '?' if answer is None else str(answer)
    if not re.fullmatch(PATTERN, value):
        raise ValueError('模型未遵守短答案格式，请检查本地 Ollama 版本')
    return dict(question=q, doc=doc, answer=value, raw=raw,
                tokens=reply['prompt_eval_count'] + reply['eval_count'],
                seconds=round(time.perf_counter() - start, 3), timestamp=reply['created_at'])
