import unittest
import numpy as np
import unified_causal_v12 as m
class UnifiedTests(unittest.TestCase):
    def samples(self):
        rng=np.random.default_rng(77)
        return [dict(x=rng.normal(size=(4,5)).astype(np.float32),y=m.target_slices([[0,.25],[.5,.75],[1.,1.25],[1.5,1.75]],gt),query={'intervals':gt},group=f'g{i}') for i,gt in enumerate(([[.5,1.25]],[]))]
    def test_pairs_preserve_native_and_odd_tail(self):
        pts=np.array([0.,.25,.5,.75,1.0])
        vec=np.ones((5,512),np.float32)/np.sqrt(512)
        x,n=m.slice_features(pts,vec,vec[0])
        self.assertEqual(n,[[0.,.25],[.5,.75],[1.]])
        self.assertEqual(len(x),3);np.testing.assert_array_equal(x[-1,16:32],np.zeros(16))
        self.assertEqual(x[-1,-1],1)
    def test_causal_features_and_hidden(self):
        z=m.base.pack(self.samples());h=m.init(5)
        a=m.forward(z,h)[0].copy();z['x'][2:4]+=17
        b=m.forward(z,h)[0];np.testing.assert_allclose(a[:2],b[:2],atol=1e-6)
        np.testing.assert_allclose(a[4:],b[4:],atol=1e-6)
    def test_gradient(self):
        z=m.base.pack(self.samples());h=m.init(5);g,_=m.grad(z,h)
        for key,idx in [('w',(2,3)),('c0',(4,5)),('c1',(7,6)),('c2',(1,3)),('local',(5,7)),('glob',(2,4)),('gate',(1,1)),('a',(28,)),('f',(3,2))]:
            old=h[key][idx];h[key][idx]=old+.001;_,a=m.grad(z,h);h[key][idx]=old-.001;_,b=m.grad(z,h);h[key][idx]=old
            self.assertAlmostEqual(float(g[key][idx]),(a-b)/.002,delta=.0015,msg=key)
    def test_absent_boundary_mask(self):
        z=m.base.pack(self.samples());self.assertFalse(z['lw'][4:,2:].any())
if __name__=='__main__':unittest.main()
