import unittest
import numpy as np
from xclip_trial import padded,rank
class XClipTrialTests(unittest.TestCase):
    def test_padding_repeats_only_existing_frame(self):
        frames=[np.full((3,2,2),i,np.float32) for i in range(7)]
        x=padded(frames);self.assertEqual(x.shape,(1,8,3,2,2));self.assertTrue(np.array_equal(x[0,-1],frames[-1]));self.assertTrue(np.array_equal(x[0,0],frames[0]))
        self.assertTrue(np.array_equal(padded(frames[::-1])[0,-1],frames[0]))
    def test_invalid_sample_count(self):
        for length in (0,3,9):
            with self.assertRaises(ValueError):padded([np.zeros((3,2,2))]*length)
    def test_rank_is_candidate_only_and_exact_spans(self):
        s=np.array([[0,2],[2,4],[4,6]],np.float32);p=rank(np.array([.1,.5,.2]),s,[[2,4]])
        self.assertEqual(p["ranked_windows"][0],[2,4]);self.assertTrue(p["top1_hit"])
        p=rank(np.array([.1,.5,.2]),s,[]);self.assertFalse(p["top1_hit"]);self.assertEqual(p["max_score"],.5)
if __name__=="__main__":unittest.main()
