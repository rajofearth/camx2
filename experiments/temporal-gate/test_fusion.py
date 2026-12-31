import unittest
import numpy as np
from temporal_fusion_v3 import motion_pair, make_features, ACTION_ANCHORS
from fused_ingest import ingest

class MotionTests(unittest.TestCase):
    def test_camera_shift_residual_smaller_than_raw(self):
        rng=np.random.default_rng(12)
        original=rng.random((60,100),dtype=np.float32)
        moved=np.roll(original,(2,-3),axis=(0,1))
        values=motion_pair(original,moved)
        self.assertGreater(values[0],.1)
        self.assertLess(values[4],.001)
        self.assertGreater(values[3],0)
    def test_local_change_residual_nonzero(self):
        rng=np.random.default_rng(13)
        a=rng.random((60,100),dtype=np.float32);b=a.copy();b[20:40,30:60]=1-b[20:40,30:60]
        m=motion_pair(a,b)
        self.assertGreater(m[4],.01)
        self.assertEqual(len(m),10)
    def test_fusion_shapes_and_constant_finite(self):
        row=dict(pts=np.arange(10),scores=np.full(10,.2),motion=np.zeros((10,12)),action_affinity=np.zeros(len(ACTION_ANCHORS)))
        sizes=[]
        for variant in ["semantic","motion","fusion"]:
            x=make_features(row,variant);self.assertTrue(np.isfinite(x).all());self.assertEqual(len(x),10);sizes.append(x.shape[1])
        self.assertEqual(sizes,sorted(set(sizes)))
if __name__=="__main__":unittest.main()
