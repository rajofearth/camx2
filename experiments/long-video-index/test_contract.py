import unittest,numpy as np
from long_index import score,normalize
class Contract(unittest.TestCase):
 def test_union_not_double_counted(self):
  pred={'ranked_segments':[{'candidate_start_s':1,'candidate_end_s':5},{'candidate_start_s':3,'candidate_end_s':7}]}
  self.assertEqual(score(pred,[[0,10]],2)['mean_interval_coverage'],.6)
 def test_no_overlap(self):
  pred={'ranked_segments':[{'candidate_start_s':10,'candidate_end_s':20}]}
  self.assertEqual(score(pred,[[0,10]],1)['event_recall'],0)
 def test_negative_explicit_unknown(self):
  self.assertIsNone(score({'ranked_segments':[]},[],5)['event_recall'])
 def test_distinct_event_mean(self):
  pred={'ranked_segments':[{'candidate_start_s':1,'candidate_end_s':5}]}
  self.assertEqual(score(pred,[[0,10],[12,13]],1)['event_recall'],.5)
 def test_embedding_normalization(self):
  self.assertTrue(np.allclose(normalize([[3.,4.]]),[[.6,.8]]))
 def test_reject_nonfinite(self):
  with self.assertRaises(ValueError):normalize([[float('nan'),0]])
 def test_reject_zero(self):
  with self.assertRaises(ValueError):normalize([[0,0]])
if __name__=='__main__':unittest.main(verbosity=2)
