import unittest
from score import score
GT={"benchmark_duration_s":50.033058,"events":[{"id":"a","start_s":5,"end_s":10},{"id":"b","start_s":20,"end_s":30}]}
class ScorerTests(unittest.TestCase):
    def test_quota_is_not_model_recall(self): self.assertEqual(score(GT,{"status":"quota_denied"}),{"scored":False,"status":"quota_denied"})
    def test_perfect_and_missing(self):
        s=score(GT,{"status":"completed","events":[{"match":"a","start_s":5,"end_s":10}]})
        self.assertEqual(s["semantic_recall"],.5);self.assertEqual(s["temporal_recall_iou_0_5"],.5);self.assertEqual(s["mean_iou_matched_only"],1)
    def test_duplicate_invalid_and_unsupported(self):
        e=[{"match":"a","start_s":5,"end_s":10},{"match":"a","start_s":4,"end_s":6},{"match":"b","start_s":20,"end_s":99},{"match":None,"start_s":1,"end_s":2}]
        s=score(GT,{"status":"completed","events":e})
        self.assertEqual(s["duplicate_prediction_indices"],[1]);self.assertEqual(s["invalid_span_indices"],[2]);self.assertEqual(s["unmatched_prediction_indices"],[3])
    def test_outside_time_does_not_match(self):
        s=score(GT,{"status":"completed","events":[{"match":"a","start_s":30,"end_s":40}]})
        self.assertEqual(s["mean_iou_matched_only"],0);self.assertEqual(s["temporal_recall_iou_0_5"],0)
if __name__=="__main__":unittest.main()
