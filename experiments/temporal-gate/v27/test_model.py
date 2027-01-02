import unittest, torch
from model import CachedMultiScale,masked_window_mean,loss
class ModelTests(unittest.TestCase):
 def setUp(self):torch.manual_seed(2701);torch.set_num_threads(2)
 def test_shape_gradient_long_event(self):
  net=CachedMultiScale(8,3,24);x=torch.randn(2,100,8,4,6);v=torch.ones(2,100,dtype=torch.bool);v[1,82:]=False;v[0,30]=False
  pts=torch.arange(100,dtype=torch.float32).repeat(2,1);y=torch.zeros(2,3,100);y[0,1,5:95]=1
  span=torch.zeros(2,3,100,2);s=torch.arange(90,dtype=torch.float32);span[0,1,5:95,0]=torch.log1p(s);span[0,1,5:95,1]=torch.log1p(90-s)
  on=torch.zeros_like(y);off=torch.zeros_like(y);on[0,1,5]=1;off[0,1,95]=1
  h=torch.zeros(2,3,100,4,6);h[0,1,5:95,1:3,2:4]=1
  out=net(x,v,pts);self.assertEqual(out['spatial'].shape,(2,3,100,4,6));self.assertEqual(out['span'].shape,(2,3,100,2));self.assertEqual(out['presence'].shape,(2,3,100));self.assertEqual(out['scale_weights'].shape,(2,3,100,3))
  val,_=loss(out,y,v[:,None,:].float().expand_as(y),span,on,off,v[:,None,:].float().expand_as(y),v,h,y.max(2).values,torch.ones(2,3));val.backward()
  self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all() for p in net.parameters()))
 def test_padding_and_mask(self):
  net=CachedMultiScale(8,3,24).eval();x=torch.randn(1,25,8,4,6);v=torch.ones(1,25,dtype=torch.bool);v[:,12]=False;p=torch.arange(25.).view(1,-1)
  a=net(x,v,p);x2=torch.cat([x,torch.randn(1,39,8,4,6)*100],1);x2[:,12]=500;v2=torch.cat([v,torch.zeros(1,39,dtype=torch.bool)],1);p2=torch.arange(64.).view(1,-1)
  b=net(x2,v2,p2)
  self.assertTrue(torch.allclose(a['presence'],b['presence'][:,:,:25],atol=2e-5));self.assertTrue(torch.allclose(a['span'],b['span'][:,:,:25],atol=2e-5))
 def test_window_context(self):
  x=torch.zeros(1,1,100,1);x[:,:,50]=8;v=torch.ones(1,100,dtype=torch.bool)
  self.assertEqual(masked_window_mean(x,v,4)[0,0,20,0],0);self.assertGreater(masked_window_mean(x,v,64)[0,0,20,0],0)
 def test_all_invalid_finite(self):
  net=CachedMultiScale(8,3,24);out=net(torch.zeros(1,20,8,4,6),torch.zeros(1,20,dtype=torch.bool),torch.full((1,20),float('nan')))
  self.assertTrue(all(torch.isfinite(v).all() for v in out.values()))
 def test_pts_reject(self):
  net=CachedMultiScale(8,3,24)
  with self.assertRaises(ValueError):net(torch.zeros(1,3,8,4,6),torch.ones(1,3,dtype=torch.bool),torch.tensor([[0.,1.,1.]]))
if __name__=='__main__':unittest.main()
