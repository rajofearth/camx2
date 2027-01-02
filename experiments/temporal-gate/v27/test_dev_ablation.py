import unittest, numpy as np, torch, math
from targets import make_targets,CLASSES
from dev_objective import event_balance,balanced_loss
from dev_decoders import contiguous,quality_candidates
from model import CachedMultiScale
class Tests(unittest.TestCase):
 def test_event_balance(self):
  pts=np.arange(10,dtype=float);valid=np.ones(10,bool);events=[dict(label=CLASSES[0],span=[0.,2.]),dict(label=CLASSES[0],span=[4.,9.])]
  t=make_targets(pts,valid,events);w,d=event_balance(dict(events=events),dict(anchor_pts=pts,valid=valid),t)
  self.assertAlmostEqual(w[0,:3].sum(),1);self.assertAlmostEqual(w[0,4:].sum(),1);self.assertEqual(d['assigned'],2)
 def test_equal_initialization(self):
  torch.manual_seed(2702);base=CachedMultiScale()
  torch.manual_seed(2702);q=CachedMultiScale(quality=True)
  self.assertTrue(all(torch.equal(v,q.state_dict()[k]) for k,v in base.state_dict().items()));self.assertEqual(sum(p.numel() for p in q.parameters())-sum(p.numel() for p in base.parameters()),49)
 def test_quality_presence_eligibility(self):
  x=quality_candidates([.9,.4],[.01,1.],[[math.log1p(.5),math.log1p(.5)]]*2,[1.,2.],[True,True],0,3)
  self.assertEqual(len(x),1);self.assertAlmostEqual(x[0]['score'],.09)
 def test_contiguous_gap(self):
  x=contiguous([.8,.9,.9,.8],[0.,1.,float('nan'),3.],[1,1,0,1],0,3)
  self.assertEqual(len(x),2);self.assertEqual(x[0]['span'],[0,1.5]);self.assertEqual(x[1]['span'],[2.5,3])
 def test_unknown_no_gradient(self):
  pts=np.arange(8,dtype=float);v=np.ones(8,bool);events=[dict(label=CLASSES[0],span=[0.,2.])]
  t=make_targets(pts,v,events);weights,_=event_balance(dict(events=events),dict(anchor_pts=pts,valid=v),t)
  torch.manual_seed(23);q=CachedMultiScale(quality=True);x=torch.randn(1,8,32,3,4);valid=torch.from_numpy(v)[None];p=torch.from_numpy(pts)[None];out=q(x,valid,p);out['presence'].retain_grad();out['quality'].retain_grad()
  z={k:torch.from_numpy(a)[None] for k,a in t.items()};loss,_=balanced_loss(out,**z,valid=valid,event_weights=torch.from_numpy(weights)[None],spatial_targets=torch.zeros(1,6,8,3,4));loss.backward()
  self.assertTrue(torch.isfinite(loss));self.assertEqual(float(out['presence'].grad[0,0,7]),0.);self.assertEqual(float(out['quality'].grad[0,0,7]),0.)
if __name__=='__main__':unittest.main()
