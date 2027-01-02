import unittest,math,numpy as np
from nested_decoder import proposals
class Tests(unittest.TestCase):
 def test_tie_earliest_peak(self):
  p=[.8,.8,.8,.8];s=[[math.log1p(.25)]*2]*4;t=[0.,1.,2.,3.];v=[1,1,1,1]
  a=proposals(p,s,t,v,.5,peak=True,on=[1.]*4,off=[1.]*4)
  self.assertEqual(len(a),1);self.assertEqual(a[0]['point'],0.)
 def test_gap_not_bridged(self):
  p=[.8,.8,0.,.9,.9];s=[[math.log1p(.25)]*2]*5;t=[0.,1.,float('nan'),3.,4.];v=[1,1,0,1,1]
  a=proposals(p,s,t,v,.5,peak=True,on=[1.]*5,off=[1.]*5)
  self.assertEqual({q['point'] for q in a},{0.,3.})
 def test_boundary_score_not_eligibility(self):
  a=proposals([.8,.4],[[.1,.1],[.1,.1]],[0.,1.],[1,1],.5,peak=True,on=[0.,0.],off=[0.,0.])
  self.assertEqual(len(a),1);self.assertAlmostEqual(a[0]['score'],.4)
 def test_grid_refuses_unregistered(self):
  with self.assertRaises(ValueError):proposals([.8,.4],[[.1,.1]]*2,[0.,1.],[1,1],.55)
if __name__=='__main__':unittest.main()
