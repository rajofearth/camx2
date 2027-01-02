import unittest
import numpy as np
from query_span import range_proposals,head
class QuerySpanTests(unittest.TestCase):
    def test_no_range_outside_source(self):
        pts=np.arange(0,10,.25);vec=np.ones((len(pts),3));q,v,p=range_proposals(pts,vec,10.,(2.1,5.9))
        self.assertTrue(np.all(q>=2.1));self.assertTrue(np.all(q<5.9));self.assertTrue(np.all(p[:,2]>=2.1));self.assertTrue(np.all(p[:,3]<=5.9));self.assertEqual(len(q),len(v))
    def test_empty_range_abstains(self):
        q,v,p=range_proposals(np.array([0.,1.,2.]),np.ones((3,3)),3.,(2.1,2.2));self.assertEqual(len(p),0)
    def test_invalid_model_sd(self):
        with self.assertRaises(ValueError):head(dict(mean=[0],std=[0],coef=[1],intercept=0),1)
if __name__=='__main__':unittest.main()
