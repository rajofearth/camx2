import unittest
import numpy as np
from movinet_windows import groups,pixels
from movinet_retrieval import softmax,overlap_target,merge
class TestVideoBackbone(unittest.TestCase):
    def test_window_exact_grid_partial(self):
        p=np.array([0,.3,.6,.9,1.2,1.5,1.8,2.1,2.4])
        g=groups(p,2.5);self.assertEqual([len(i) for i,_ in g],[7,2]);self.assertEqual(g[0][1][0],0);self.assertLessEqual(g[-1][1][-1],2.5)
    def test_nonmonotonic_rejected(self):
        with self.assertRaises(ValueError):groups([0,0],1)
    def test_pixels_no_distortion_shape(self):
        x=pixels(np.zeros((180,320,3),np.uint8));self.assertEqual(x.shape,(1,1,172,172,3));self.assertEqual(x.dtype,np.float32)
    def test_softmax(self):
        self.assertTrue(np.allclose(softmax(np.array([[1.,2.,3.]] )).sum(1),1))
    def test_short_event_target(self):
        self.assertTrue(overlap_target([0,2],[[.4,.5]]));self.assertFalse(overlap_target([0,2],[[3,4]]))
    def test_merge_no_gap_bridge(self):
        self.assertEqual(merge([[0,1],[1.1,2],[6,7]],[True,True,True]),[[0.,2.],[6.,7.]])
if __name__=="__main__":unittest.main()
