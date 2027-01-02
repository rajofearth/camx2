"""CPU regression without private data or pretrained artifact required."""
import unittest,numpy as np,torch
from v28_extract import cohort,prep,GROUPS
from v28_fit import Head,objective
from targets import make_targets
from eval_primitives import SUPPORTED
class Regression(unittest.TestCase):
    def setUp(self):torch.set_num_threads(2)
    def test_cohort(self):
        a,b=cohort();self.assertEqual((len(a),len(b)),(12,8));self.assertEqual(len(set(a+b)),20)
        self.assertTrue(all('2018-03-05' in n or '2018-03-11' in n for n in a))
        self.assertTrue(all('2018-03-12' in n for n in b));self.assertEqual(sum(GROUPS),28)
    def test_prep(self):
        x=prep(np.full((112,192,3),255,np.uint8));self.assertEqual(x.shape,(1,3,172,172))
        self.assertEqual(x[0,0,0,86],0);self.assertEqual(x[0,0,86,86],1)
    def test_common_initialization(self):
        torch.manual_seed(2702);a=Head(64)
        torch.manual_seed(2702);b=Head(960)
        self.assertTrue(all(torch.equal(v,b.state_dict()[k]) for k,v in a.state_dict().items() if not k.startswith('project.')))
    def test_mask(self):
        torch.manual_seed(2702);a=Head(64).eval()
        x=torch.randn(1,20,64);v=torch.ones(1,20,dtype=torch.bool);v[0,3]=False;xa=x.clone();xa[0,3]=1000
        self.assertTrue(torch.equal(a(x,v)['presence'],a(xa,v)['presence']))
        self.assertEqual(a(x,v)['presence'][0,0,3],-1e4)
    def test_backward(self):
        a=Head(64);valid=np.ones(20,dtype=bool);valid[3]=False;pts=np.arange(20,dtype=float);pts[3]=np.nan
        t=make_targets(pts,valid,[dict(label=SUPPORTED[0],span=[4.,7.])],class_names=list(SUPPORTED))
        v=torch.from_numpy(valid)[None];x=torch.randn(1,20,64);loss=objective(a(x,v),{k:torch.from_numpy(b)[None] for k,b in t.items()},v);loss.backward()
        self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all() for p in a.parameters()))
if __name__=='__main__':unittest.main()
