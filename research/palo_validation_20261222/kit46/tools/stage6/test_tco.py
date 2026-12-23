"""Synthetic unit checks only, amounts carry no price information."""
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
import tco as t

class Tests(unittest.TestCase):
    def setUp(self):
        self.layouts=[['p',role,name,'s','m','spec',12,2,'XXX',3,'PASS',a]
                      for role,name,a in [('reference','r',3),('proposed','z',1)]]
        self.costs=[[name,k,*[str((5 if f=='anchor_hw' else (2 if name=='z' and f=='robot_premium' else 0))*i)
                           for f in t.FIELDS],'synthetic'] for name in ('r','z') for i,k in enumerate(t.LEVELS)]
    def run_case(self):
        with TemporaryDirectory() as d:
            a,b=Path(d)/'a',Path(d)/'b'
            t.write(a,t.LAY,self.layouts);t.write(b,t.COST,self.costs)
            return t.assess(a,b)
    def test_nine(self):
        rows=self.run_case();self.assertEqual(len(rows),9)
        self.assertTrue(all(len(r)==len(t.OUT) for r in rows))
        self.assertEqual(rows[4][-5:],['4','proposed','5','YES','1..4'])
    def test_years(self):
        self.costs[4][t.COST.index('robot_operation_yr')]='0.5'
        self.costs[5][t.COST.index('robot_operation_yr')]='0.5'
        self.assertEqual(self.run_case()[4][-5:],['1','proposed','10/3','YES','1..3'])
    def test_root(self):
        for f in (-30,-6,-5,0,4,5,32):
            for v in [-3,-2,0,2,3]:
                expect=[i for i in range(1,11) if f+v*i>0]
                self.assertEqual(t.interval(t.Q(f),t.Q(v),10)[-1],f'{min(expect)}..{max(expect)}' if expect else 'NONE')
    def test_exclude(self):
        self.layouts[1][-2]='UNPROVEN';self.costs=[]
        self.assertEqual(self.run_case()[0][10],'EXCLUDED_PASS_UNPROVEN')
    def test_nan(self):
        self.costs[0][3]='NaN'
        with self.assertRaises(ValueError):self.run_case()
    def test_cannot_compare(self):
        self.layouts[1][4]='another mission'
        with self.assertRaises(ValueError):self.run_case()
    def test_duplicate(self):
        self.costs.append(self.costs[0])
        with self.assertRaises(ValueError):self.run_case()
    def test_missing(self):
        self.costs.pop()
        with self.assertRaises(ValueError):self.run_case()
if __name__=='__main__':unittest.main()
