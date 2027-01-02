import unittest, numpy as np,torch
from duration_head import *
class Regression(unittest.TestCase):
    def setUp(self):torch.set_num_threads(2);torch.manual_seed(2902)
    def grid(self,n=300):
        p=np.arange(n,dtype=float);v=np.ones(n,bool);return p,v
    def test_duration_assignment(self):
        self.assertEqual([assigned_stride(x) for x in (2,16,16.1,90,180,256,257)],[1,1,2,8,16,16,None])
    def test_relative_bins(self):
        for x,s in [(0,1),(.7,1),(15.5,2),(256,16)]:
            a=soft_bin(x,s);self.assertAlmostEqual(a.sum(),1.);self.assertAlmostEqual(float((a*np.arange(17)).sum()*s),x,places=5)
        with self.assertRaises(ValueError):soft_bin(257,16)
    def test_gap_mask(self):
        p,v=self.grid(32);v[5]=False;p[5]=np.nan;x=torch.randn(1,32,3)
        _,ok,r=pyramid_level(x,torch.from_numpy(v)[None],torch.from_numpy(p)[None],4)
        self.assertFalse(ok[0,1]);self.assertTrue(torch.isnan(r[0,1]));self.assertTrue(ok[0,0])
        b=LocalGapBlock(3);m=torch.from_numpy(v)[None];pts=torch.from_numpy(p)[None]
        x2=x.clone();x2[0,6]=100
        self.assertTrue(torch.equal(b(x,m,pts,1)[0,4],b(x2,m,pts,1)[0,4]))
    def test_actual_gap(self):
        p,v=self.grid(32);p[6:]+=3;x=torch.randn(1,32,3)
        _,ok,_=pyramid_level(x,torch.from_numpy(v)[None],torch.from_numpy(p)[None],4)
        self.assertFalse(ok[0,1])
    def test_unknown_no_negative(self):
        p,v=self.grid(20);t=level_targets(p,v,p,v,1,[],{},['x']);self.assertEqual(t['weights'].sum(),0.)
    def test_positive_on_other_level_not_negative(self):
        p,v=self.grid(100);e=[dict(label='x',span=[10.,70.])]
        t=level_targets(p,v,p,v,1,e,{'x':[(0.,99.)]},['x'])
        self.assertEqual(t['weights'][0,20],0.);self.assertEqual(t['weights'][0,6],1.)
    def test_boundary_censored_when_missing(self):
        p,v=self.grid(32);v[4]=False;p[4]=np.nan
        t=level_targets(p,v,p,v,1,[dict(label='x',span=[4.,10.])],{},['x'])
        self.assertGreater(t['y'].sum(),0.);self.assertEqual(t['boundary_weights'].sum(),0.)
    def test_event_balance(self):
        p,v=self.grid(50);e=[dict(label='x',span=[5.,7.]),dict(label='x',span=[12.,22.])]
        t=level_targets(p,v,p,v,1,e,{},['x'])
        self.assertAlmostEqual(t['weights'][0,5:8].sum(),1.,places=6);self.assertAlmostEqual(t['weights'][0,12:23].sum(),1.,places=6)
    def test_finite_backward_and_masks(self):
        p,v=self.grid();v[5]=False;p[5]=np.nan;x=torch.randn(1,300,960);net=DurationHead()
        result=net(x,torch.from_numpy(v)[None],torch.from_numpy(p)[None]);self.assertEqual([r['valid'].shape[1] for r in result],[300,150,75,37,18])
        e=[dict(label='a',span=[10.,12.]),dict(label='b',span=[40.,135.])]
        losses=[]
        for r in result:
            t=level_targets(p,v,r['pts'][0].numpy(),r['valid'][0].numpy(),r['stride'],e,{'a':[(150.,290.)],'b':[(150.,290.)]},['a','b'])
            losses.append(loss_level(r,{k:torch.from_numpy(z)[None] for k,z in t.items()}))
        loss=sum(losses);loss.backward()
        self.assertTrue(all(a.grad is not None and torch.isfinite(a.grad).all() for a in net.parameters()))
if __name__=='__main__':unittest.main()
