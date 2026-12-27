import unittest
from unittest.mock import patch
from core import ROOT, retrieve
from judgement import explain
from score import pairs, summary, CASES
from structured import ask, schema_for


class StructuredTest(unittest.TestCase):
    def test_explanation(self):
        self.assertEqual(explain('} 250', '250')['value'], '250')
        self.assertEqual(explain('} 250', '250', True)['label'], '错误')
        for symbol in ('>', '<', '>=', '<=', '≥', '≤', '＞'):
            result = explain(symbol+'250', '250')
            self.assertEqual(result['label'], '错误')
            self.assertIn('精确值', result['reason'])
        self.assertEqual(explain('? 250', '250')['label'], '错误')
        self.assertEqual(explain('？',None)['label'],'拒答')
        self.assertEqual(explain('} ',None)['label'],'无效')

    def test_candidates_come_from_notes(self):
        note='Study used 17 groups of 30 cases in 2040.'
        schema=schema_for('How many groups were there?', note)
        field=schema['properties']['answer']['anyOf']
        self.assertEqual(field[0]['enum'], [17,30,2040])
        self.assertEqual(field[1], {'type':'null'})
        for _,_,zh,en,_ in CASES:
            doc=retrieve(zh)['text']
            self.assertEqual(schema_for(zh,doc),schema_for(en,doc),zh)

    def test_null_and_integer(self):
        for raw,expected in [('{"answer":null}','?'),('{"answer":17}','17')]:
            response=dict(message=dict(content=raw),prompt_eval_count=10,eval_count=4,created_at='t')
            with patch('structured.api',return_value=response):
                result=ask('How many?',False)
            self.assertEqual(result['raw'], raw)
            self.assertEqual(result['answer'],expected)

    def test_replay(self):
        for source in ['measured','optimized']:
            for strict in [True,False]:
                rows=pairs(ROOT/source,strict)
                self.assertEqual(len(rows),48)
                for row in rows:
                    for lang in ('zh','en'):
                        t=row[lang]
                        self.assertEqual(explain(t['answer'],row['gold'],strict)['label'],t['label'])
