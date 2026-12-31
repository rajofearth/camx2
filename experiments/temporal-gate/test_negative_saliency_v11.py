import unittest
import numpy as np
import negative_saliency_v11 as n
class NegativeTests(unittest.TestCase):
    def sample(self):
        rng=np.random.default_rng(7)
        pts=np.arange(8,dtype=np.float32)*.25
        return [dict(x=rng.normal(size=(8,4)).astype(np.float32),y=n.targets(pts,g),query={'intervals':g},group=f'g{i}',file=f'f{i}') for i,g in enumerate(([[.25,1]],[]))]
    def test_absence_zero_saliency_foreground_and_boundary_mask(self):
        r=self.sample()
        self.assertTrue(np.all(r[1]['y']==0))
        z=n.pack(r)
        self.assertTrue(np.all(z['lw'][8:,2:]==0))
        self.assertTrue(np.all(z['lw'][8:,:2]>0))
    def test_group_balanced_presence(self):
        z=n.pack(self.sample())
        np.testing.assert_allclose(z['pw'],[.5,.5])
    def test_finite_difference_shared_parameters(self):
        z=n.pack(self.sample());m=n.init(4);g,_=n.grad(z,m)
        for key,index in [('w',(2,5)),('f',(3,1)),('a',(48,)),('ab',(0,))]:
            v=m[key][index];m[key][index]=v+.001;_,a=n.grad(z,m);m[key][index]=v-.001;_,b=n.grad(z,m);m[key][index]=v
            self.assertAlmostEqual(float(g[key][index]),(a-b)/.002,delta=.001)
    def test_absence_supervision_independent_of_boundary_head(self):
        z=n.pack(self.sample());self.assertEqual(float(z['lw'][8:,2:].sum()),0.)
if __name__=='__main__':unittest.main()
