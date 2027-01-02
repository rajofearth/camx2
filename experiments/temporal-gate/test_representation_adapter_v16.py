import unittest
import numpy as np
import representation_adapter_v16 as m
class RepTests(unittest.TestCase):
    def test_pair_order_feature(self):
        x=np.array([[1.,0],[0,1.]])
        p=m.paired_feature(x);q=m.paired_feature(x[::-1])
        np.testing.assert_allclose(p[:2],q[:2]);np.testing.assert_allclose(p[2:],-q[2:])
        self.assertAlmostEqual(float(np.linalg.norm(p)),1.,places=5)
    def test_two_slices_required(self):
        with self.assertRaises(ValueError):m.paired_feature(np.ones((4,2)))
    def test_ridge_real_training(self):
        rng=np.random.default_rng(2);rows=[dict(lfm=m.unit(rng.normal(size=8)),q=np.stack([m.unit(rng.normal(size=4)),m.unit(rng.normal(size=4))])) for i in range(4)]
        head=m.ridge(rows,'lfm');self.assertEqual(head[1].shape,(4,4))
        self.assertEqual(m.score(rows[0],head,'lfm').shape,(2,))
if __name__=='__main__':unittest.main()
