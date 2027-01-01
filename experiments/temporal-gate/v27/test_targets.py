import unittest,numpy as np
from targets import make_targets,CLASSES
class TargetsTests(unittest.TestCase):
 def test_long_true_interval(self):
  p=np.arange(100,dtype=float);v=np.ones(100,bool);v[50]=False;p[50]=np.nan
  r=make_targets(p,v,[dict(label=CLASSES[4],span=[3.2,93.3])])
  self.assertEqual(r['weights'][4,50],0);self.assertEqual(r['y'][4,20],1)
  self.assertAlmostEqual(float(np.expm1(r['span_target'][4,20,1])),73.3,places=3)
  self.assertEqual(r['on'][4,3],1);self.assertEqual(r['off'][4,93],1)
  self.assertEqual(r['clip_weights'][0],0)
 def test_negative_provenance(self):
  p=np.arange(20,dtype=float);v=np.ones(20,bool)
  r=make_targets(p,v,[],[(4.,16.)])
  self.assertEqual(r['weights'][0,4],.25);self.assertEqual(r['weights'][0,8],1)
  self.assertEqual(r['clip_weights'][0],.25)
if __name__=='__main__':unittest.main()
