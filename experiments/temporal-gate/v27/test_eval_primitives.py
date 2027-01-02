import math, unittest
from eval_primitives import *
def pred(a,b,s=.8):return dict(span=[a,b],score=s,point=(a+b)/2)
class Tests(unittest.TestCase):
 def test_nms_and_clip(self):
  x=candidates([.9,.9,.4,.8],[[math.log1p(2),math.log1p(4)]]*4,[1,2,3,4],[1,1,1,0],0,10)
  self.assertEqual(len(x),1);self.assertEqual(x[0]['span'],[0,5])
 def test_monotonic(self):
  with self.assertRaises(ValueError):candidates([.8,.8],[[1,1],[1,1]],[2,1],[1,1],0,3)
 def test_coverage(self):
  self.assertEqual(covered_truth([[0,1],[2,3],[4,5]],[.5,2.5,4.5],[1,0,1]),([[0.,1.],[4.,5.]],[[2.,3.]]))
 def test_matching(self):
  q=[dict(clip='x',label='c',truth=[[0,2],[4,6]],predictions=[pred(0,2,.9),pred(0,2,.8),pred(4,6,.7)])]
  r=ranked_metrics(q,.5);self.assertEqual(r['true_positive'],2);self.assertAlmostEqual(r['ap'],(1+2/3)/2);self.assertAlmostEqual(r['precision'],2/3)
 def test_censor(self):
  q=[dict(clip='x',label='c',truth=[[0,2]],censored_truth=[[4,6]],predictions=[pred(4,6,.9),pred(0,2,.8)]),dict(clip='y',label='c',truth=[],predictions=[pred(0,2)])]
  r=ranked_metrics(q,.5);self.assertEqual(r['censored_predictions'],2);self.assertEqual(r['ap'],1)
 def test_empty(self):
  r=ranked_metrics([dict(clip='x',label='c',truth=[],predictions=[])],.5);self.assertIsNone(r['ap']);self.assertIsNone(r['recall'])
 def test_false_alarm_union(self):
  r=reviewed_false_alarm([pred(0,3),pred(2,4),pred(5,8)],[[1,3],[2,5],[7,9]])
  self.assertEqual(r['reviewed_seconds'],6);self.assertEqual(r['false_alarm_seconds'],4);self.assertEqual(r['fully_contained_false_alarm_events'],1);self.assertEqual(r['censored_crossing_events'],2)
 def test_false_alarm_no_review(self):
  self.assertIsNone(reviewed_false_alarm([pred(0,3)],[])['time_false_alarm_rate'])
 def test_summary(self):
  q=[dict(clip='x',label=SUPPORTED[0],truth=[[0,2]],predictions=[pred(0,2,.9)],reviewed=[[3,5]])]
  r=summarize_queries(q);self.assertEqual(r['micro']['top_iou50'],1);self.assertEqual(r['micro']['mean_fragment_count'],1);self.assertEqual(r['micro']['verified_absence_seconds'],2);self.assertEqual(r['per_class'][SUPPORTED[1]]['positive_queries'],0)
 def test_bootstrap(self):
  r=paired_group_bootstrap({'a':1,'b':1},{'a':0,'b':0});self.assertEqual(r['ci95'],[1,1])
  with self.assertRaises(ValueError):paired_group_bootstrap({'a':1},{'b':0})
if __name__=='__main__':unittest.main()
