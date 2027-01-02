import unittest
import numpy as np
import adaptive_halting_v15 as m
class HaltTests(unittest.TestCase):
    def row(self,pos,hit,false):
        return dict(expected=[[0,1]] if pos else [],positive_query_hit=hit,negative_candidate=false)
    def test_absence_hard_cost(self):
        self.assertGreater(m.utility(self.row(False,False,False),4),m.utility(self.row(False,False,True),1))
    def test_oracle_target_stop_when_no_improvement(self):
        rr={d:self.row(True,True,False) for d in [1,2,4]};self.assertEqual(m.target(rr,1),0)
        rr[1]=self.row(True,False,False);self.assertEqual(m.target(rr,1),1)
    def test_constant_and_no_future_usage(self):
        fn,meta=m.fit_stop([(np.zeros(13),0)]*2);self.assertEqual(fn(np.ones(13)),(False,0.));self.assertEqual(meta['continue_count'],0)
    def test_deterministic_inner_groups(self):
        groups={f'g{i}' for i in range(14)};a,b=m.split_groups(groups);self.assertEqual(a|b,groups);self.assertFalse(a&b)
if __name__=='__main__':unittest.main()
