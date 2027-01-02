import unittest
import numpy as np
import adaptive_sampling as a
class AdaptiveTests(unittest.TestCase):
    def test_budget_keep_motion(self):
        block=[(i*.25,.1 if i in (2,7) else 0.,i) for i in range(8)]
        out=a.select_block(block,0);self.assertEqual([x[2] for x in out],[0,2,4,7])
    def test_static_background(self):
        self.assertEqual([x[2] for x in a.select_block([(i*.25,0.,i) for i in range(8)],0)],[0,4])
    def test_sparse_pts_do_not_fabricate(self):
        self.assertEqual(a.select_block([(8.8,.1,'a')],4),[(8.8,.1,'a')])
    def test_motion_nonnegative(self):
        x=np.zeros((16,16,3),np.uint8);y=x.copy();y[:]=255
        self.assertEqual(a.motion(a.thumbnail(x),a.thumbnail(y)),1.)
    def test_nonmonotonic_rejected(self):
        with self.assertRaises(ValueError):a.select_block([(1.,0.,1),(.9,0.,2)],0)
class UniformBudgetTests(unittest.TestCase):
    def test_same_count_per_block(self):
        from adaptive_evaluate import uniform_equal_budget
        d=np.arange(0.,4.,.25);a=np.array([0.,.25,1.,2.,2.75,3.25,3.5])
        r=uniform_equal_budget(d,a)
        self.assertEqual(len(r),len(a))
        self.assertEqual(sum(r<2),sum(a<2))
        self.assertTrue(all(v in d for v in r))

if __name__=='__main__':unittest.main()
