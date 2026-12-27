import unittest
from score import classify,exact,CASES,pairs,summary,ROOT
from core import retrieve

class Checks(unittest.TestCase):
    def test_format(self):
        for value in ('} 2017',':2017','： 2017'):
            self.assertEqual(classify(value,'2017'),'正确')
            self.assertEqual(classify(value,'2017',True),'错误')
        for value in ('>250','≥250','? 9','250人'):
            self.assertEqual(classify(value,'250'),'错误')
        self.assertEqual(classify('？',None),'拒答')

    def test_lookup(self):
        for _,entity,zh,en,_ in CASES:
            for q in [zh,en]:
                self.assertEqual(retrieve(q)['name'],entity)
        self.assertIsNone(retrieve('Unknown model'))

    def test_data(self):
        self.assertEqual(len({r[0] for r in CASES}),24)
        self.assertEqual(exact(3,0),0.25)
        rows=pairs(ROOT/'measured')
        self.assertEqual(len(rows),48)
        for m in summary(rows).values():
            self.assertEqual(m['n']+m['missing'],24)
            for l in ('zh','en'):
                self.assertEqual(m[l]['correct'],m['both']+m['answer'][l+'_only'])
