import unittest
import numpy as np
import temporal_representation_v4 as v4

class RepresentationTests(unittest.TestCase):
    def test_projection_is_deterministic_and_orthonormal(self):
        a=v4.projection(32,8);b=v4.projection(32,8)
        self.assertTrue(np.array_equal(a,b));self.assertTrue(np.allclose(a.T@a,np.eye(8),atol=1e-6))
    def test_time_windows_preserve_order_and_do_not_cross_large_gaps(self):
        p=np.array([0.,1.,10.]);v=np.array([[1.,0.],[0.,1.],[-1.,0.]])
        w=v4.temporal_windows(p,v,np.eye(2))
        self.assertTrue(np.array_equal(w[0],np.array([1,0,1,0,0,1,-1,1])))
        self.assertTrue(np.array_equal(w[2],np.array([-1,0,-1,0,-1,0,0,0])))
    def test_manual_gradient_matches_finite_difference(self):
        rng=np.random.default_rng(99);x=rng.normal(size=(5,4));q=rng.normal(size=(5,3))
        W=rng.normal(size=(4,3))*.1;b=np.zeros(3);base=np.arange(5)*.1;y=np.array([0,1,0,1,0]);weights=np.ones(5)/5
        loss,g,bg=v4.loss_gradient(x,q,base,y,weights,W,b,.01);epsilon=1e-5
        W2=W.copy();W2[1,2]+=epsilon;hi=v4.loss_gradient(x,q,base,y,weights,W2,b,.01)[0]
        W2[1,2]-=2*epsilon;lo=v4.loss_gradient(x,q,base,y,weights,W2,b,.01)[0]
        self.assertAlmostEqual((hi-lo)/(2*epsilon),g[1,2],places=6)
        self.assertTrue(np.isfinite(loss) and np.isfinite(bg).all())
if __name__=="__main__":unittest.main()
