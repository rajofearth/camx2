import unittest
import numpy as np
from span_proposals import proposals,ious,nms,feature_rows
from habit_import import intervals
class SpanTests(unittest.TestCase):
    def test_source_supported_variable_proposals(self):
        pts=np.array([0.,.3,.57,.85,1.15,1.40,1.66,1.95]);p=proposals(pts,2.2)
        self.assertTrue(all(a in pts and (b in pts or b==2.2) and a<b for _,_,a,b in p))
        self.assertEqual(len(set((a,b) for _,_,a,b in p)),len(p))
    def test_nms_preserves_separate_repeated_events(self):
        s=np.array([[0,2],[.1,2.1],[4,6]])
        self.assertEqual(nms(np.array([.9,.8,.7]),s,3),[0,2])
        self.assertEqual(nms(np.array([.9,.8,.7]),s,3,.95),[])
    def test_absence_oracle_zero(self):
        self.assertTrue(np.array_equal(ious(np.array([[0.,1.],[1.,2.]]),[]),[0,0]))
    def test_habit_repeated_subtasks(self):
        steps=np.array([0,0,1,0]);pts=np.array([0,.1,.2,.3])
        out=intervals(steps,pts,.4,{0:'step a',1:'step b'},'Human')
        self.assertEqual([(x['start_s'],x['end_s']) for x in out],[(0,.2),(.2,.3),(.3,.4)])
        self.assertTrue(all(x['review']=='publisher_active_subtask_pending_visual_check' for x in out))
    def test_habit_unknown_label_reject(self):
        with self.assertRaises(ValueError):intervals(np.array([5]),np.array([0]),.1,{1:'a'},'Human')
if __name__=='__main__':unittest.main()
