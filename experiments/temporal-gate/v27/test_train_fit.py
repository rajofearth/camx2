import unittest
import numpy as np
from train_fit import tally, CLASSES
from targets import make_targets

class FitTallyTest(unittest.TestCase):
    def test_actual_anchor_and_absence_support(self):
        pts=np.arange(10.,dtype=np.float64); valid=np.ones(10,bool); valid[4]=False
        class_name=CLASSES[0]; events=[dict(label=class_name,span=[3.9,4.1]),dict(label=class_name,span=[6.,7.])]
        t=make_targets(pts,valid,events,[(0.,5.)]); a=dict(anchor_pts=pts,valid=valid)
        m=dict(group='fixture',events=events,decoded_native_frames=30,actual_sample_pts=10,valid_anchors=9,source_bytes=10,cache_bytes=5)
        out=tally([(m,a,t)])['per_class'][class_name]
        self.assertEqual(out['provider_intervals'],2); self.assertEqual(out['observed_intervals'],1)
        self.assertEqual(out['positive_anchors'],2); self.assertEqual(out['positive_groups'],1)
        self.assertGreater(out['reviewed_negative_anchors'],0); self.assertEqual(out['reviewed_negative_groups'],1)
        self.assertFalse(out['provisional_support'])

if __name__=='__main__':unittest.main()
