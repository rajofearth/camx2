import unittest
import numpy as np
from temporal_gate import group_intervals, temporal_features, labels_at
from temporal_gate_v2 import expanded_features

class TemporalTests(unittest.TestCase):
    def test_split_gap_and_no_fabricated_outer_boundaries(self):
        self.assertEqual(group_intervals([0,1,2,7,8],[1,1,1,1,1],10),[[0.,2.],[7.,8.]])
    def test_no_single_frame_assertion(self):
        self.assertEqual(group_intervals([0,1,2],[0,1,0],3),[])
    def test_valid_constant_features(self):
        self.assertTrue(np.isfinite(expanded_features(np.arange(6),np.ones(6)*.2)).all())
    def test_bad_pts_rejected(self):
        with self.assertRaises(ValueError):temporal_features([0,0],[.1,.2])
    def test_labels_never_fill_gaps(self):
        self.assertEqual(labels_at(np.array([0,1,8,9]),[[2,7]]).sum(),0)

if __name__=="__main__":unittest.main()
