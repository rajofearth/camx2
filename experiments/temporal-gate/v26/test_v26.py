import unittest,numpy as np,torch
from dataset import anchor_indices,labels,CLASSES,PLAN
from ingest import match_pts
from model import SpatialActionNet,loss
from evaluate import nms,iou
class Tests(unittest.TestCase):
 def test_actual_pts(self):
  native=np.arange(40)*.25;decoded=native.copy();decoded[-1]+=.03
  ids,pts,error,mask=match_pts(native,decoded)
  self.assertEqual(len(pts),39);self.assertEqual(error,0);self.assertFalse(mask[-1])
  self.assertTrue(np.array_equal(pts,native[ids]));self.assertIsNone(anchor_indices(native[:6],1))
  with self.assertRaises(ValueError):match_pts(native,decoded+.10)
 def test_model(self):
  torch.set_num_threads(2);net=SpatialActionNet(6)
  x=torch.randn(2,8,3,112,192);output=net(x)
  self.assertEqual([tuple(v.shape) for v in output],[(2,6),(2,6,2),(2,6,14,24)])
  y=torch.zeros(2,6);y[0,1]=1;w=torch.ones(2,6);h=torch.zeros(2,6,14,24);h[0,1,4:6,2:4]=1
  l,_=loss(output,y,w,torch.ones(2,6,2),h);l.backward()
  self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all() for p in net.parameters()))
 def test_reviewed_absence_context(self):
  m={'clip':'test','events':[]}
  _,w,_,aud=labels(m,6,{'test':[[3,9]]});self.assertTrue(aud);self.assertTrue(np.all(w==1))
  _,w,_,aud=labels(m,4,{'test':[[3,9]]});self.assertFalse(aud);self.assertTrue(np.all(w==PLAN['weak_empty_weight']))
 def test_nms(self):
  p=[dict(score=.1,span=[0,2]),dict(score=.9,span=[0,2]),dict(score=.4,span=[4,5])]
  self.assertEqual(len(nms(p)),2);self.assertAlmostEqual(iou([0,2],[1,3]),1/3)
if __name__=='__main__':unittest.main()
