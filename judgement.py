"""Explain the existing metrics identically for saved cases and live requests."""
import re
import unicodedata
from score import classify


def explain(answer, gold, strict=False):
    label = classify(answer, gold, strict)
    text = unicodedata.normalize('NFKC', answer).strip().strip('。')
    value = text if strict else re.sub(r'^[}:\s]+', '', text)
    trimmed = text != value
    if label == '无效':
        reason = '没有可判定的内容。'
    elif label == '拒答':
        reason = '题目缺少依据，拒答符合预期。' if gold is None else '题目有参考答案，模型选择拒答。'
    elif gold is None:
        reason = '此题应拒答，模型给出了具体答案。'
    elif label == '正确':
        reason = '已清理开头的格式符号，结果与参考值一致。' if trimmed else '与参考值一致。'
    elif strict and classify(answer, gold) == '正确':
        reason = '严格匹配保留开头的格式符号，切换到清理格式后可匹配。'
    elif value.startswith('?'):
        reason = '问号后仍有内容，按作答判分，完整答案与参考值不符。'
    else:
        match = re.fullmatch(r'(>=|<=|>|<|≥|≤)\s*([+-]?\d+(?:\.\d+)?)', value)
        if match and re.fullmatch(r'[+-]?\d+(?:\.\d+)?', str(gold)):
            relation = {'>':'大于','<':'小于','>=':'大于等于','<=':'小于等于','≥':'大于等于','≤':'小于等于'}
            reason = f'“{value}”表示{relation[match[1]]} {match[2]}，题目要求精确值 {gold}。'
        else:
            reason = '作答与参考值不同，保留数值、单位和有意义的符号。'
    return dict(label=label, value=value, reason=reason)


def annotate(record, gold):
    return dict(record, judgments={key:explain(record['answer'], gold, key == 'strict')
                                   for key in ('clean', 'strict')})
