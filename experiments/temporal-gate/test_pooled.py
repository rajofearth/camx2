import unittest
import numpy as np
from movinet_pooled import unit
from pooled_alignment import projection,outer_features,RANK,DIM
class TestPooled(unittest.TestCase):
    def test_feature_shape(self):
        v=np.stack([np.arange(480)+1,np.arange(480)+2]).astype(np.float32);q=np.arange(512).astype(np.float32)+1
        f=outer_features(v,q,projection(480,20261231),projection(512,20261232))
        self.assertEqual(f.shape,(2,DIM));self.assertTrue(np.isfinite(f).all());self.assertTrue(np.allclose(np.linalg.norm(f,axis=1),1))
    def test_projection_reproducible(self):
        a=projection(480,20261231);b=projection(480,20261231)
        self.assertTrue(np.array_equal(a,b)); self.assertTrue(np.allclose(a.T@a,np.eye(RANK),atol=1e-5))
    def test_invalid_pool(self):
        with self.assertRaises(ValueError):unit(np.zeros(480))
    def test_range_complete_windows_only(self):
        from query_pooled import eligible
        spans=np.array([[0.,2.],[2.,4.],[4.,6.]])
        self.assertEqual(eligible(spans,6,[1,5]).tolist(),[1])
        with self.assertRaises(ValueError):eligible(spans,6,[-1,5])
if __name__=="__main__":unittest.main()
