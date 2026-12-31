import unittest,numpy as np
from localize_scaled import feats,project,scores
from train_scaled import feature
class V17Localization(unittest.TestCase):
 def test_actual_window_feature_parity(self):
  v=np.random.default_rng(2026).normal(size=(11,512)).astype(np.float32)
  p=np.array([[0,1,0,.2],[0,4,0,1],[2,7,.5,1.75],[5,11,1.25,2.75]])
  mean,desc,n=feats(v,p)
  for k,(i,j,_,_) in enumerate(p):
   if j-i>=2: self.assertTrue(np.allclose(desc[k],feature(v[int(i):int(j)]),atol=1e-6))
  w=np.random.default_rng(2).normal(size=(1024,512));z,norm=project(desc,w);q=np.eye(512,dtype=np.float32)[:3];raw,mix=scores(mean,z,n,norm,q)
  self.assertTrue(np.allclose(raw[0],mix[0]));self.assertEqual(raw.shape,(4,3))
if __name__=='__main__':unittest.main()
