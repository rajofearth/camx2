import unittest
import numpy as np
import looping_latent_v14 as m
class LoopTests(unittest.TestCase):
    def data(self):
        rng=np.random.default_rng(7)
        rows=[dict(x=rng.normal(size=(4,5)).astype(np.float32),y=m.u.target_slices([[0,.25],[.5,.75],[1.,1.25],[1.5,1.75]],gt),query={'intervals':gt},group=f'g{i}') for i,gt in enumerate(([[.5,1.25]],[]))]
        return m.b.pack(rows)
    def test_same_parameters_single_and_tied(self):
        a=m.init(5,1,True);b=m.init(5,4,True);c=m.init(5,4,False)
        self.assertEqual(sum(v.size for v in a.values()),sum(v.size for v in b.values()))
        self.assertGreater(sum(v.size for v in c.values()),sum(v.size for v in b.values()))
        for k in a:np.testing.assert_array_equal(a[k],b[k])
    def test_cache_encode_once_and_group_attention(self):
        z=self.data();w=m.init(5,4,True);k,states,_,_=m.forward(z,w,4,True)
        for st in states:
            att=st[2];np.testing.assert_allclose(np.add.reduceat(att,z['starts'],axis=0),1,atol=1e-6)
        k2,st2,_,_=m.forward(z,w,1,True);np.testing.assert_array_equal(k,k2);np.testing.assert_array_equal(states[0][-1][1],st2[0][-1][1])
    def test_gradient_tied_multi_exit(self):
        z=self.data();w=m.init(5,4,True);g,_=m.grad(z,w,4,True)
        for key,idx in [('w',(2,3)),('m0',(0,4)),('tm0',(3,4)),('tv0',(7,8)),('ctx',(2,7)),('f',(3,2)),('a',(11,))]:
            old=w[key][idx];w[key][idx]=old+.001;_,a=m.grad(z,w,4,True);w[key][idx]=old-.001;_,b=m.grad(z,w,4,True);w[key][idx]=old
            self.assertAlmostEqual(float(g[key][idx]),(a-b)/.002,delta=.002,msg=key)
    def test_no_cross_group_attention(self):
        z=self.data();w=m.init(5,4,True);_,a,_,_=m.forward(z,w,4,True);z['x'][4:]+=17;_,b,_,_=m.forward(z,w,4,True)
        for i in range(4):np.testing.assert_allclose(a[i][-1][1][:4],b[i][-1][1][:4],atol=1e-6)
if __name__=='__main__':unittest.main()
