import unittest
import numpy as np
from atomic_supervision import normalize_source,teacher_candidate,marlin_candidates
from preference_training import mining
class AtomicTest(unittest.TestCase):
    def record(self):
        return dict(source_sha256='a'*64,indexed_sha256='b'*64,file='clip.mp4',group='script-a',publisher_split='train',duration_s=30.,license='CC BY 4.0',attribution='Publisher',annotation_origin='publisher',events=[dict(text='open carton',start_s=1,end_s=2,review='publisher_human'),dict(text='open carton',start_s=5,end_s=7,review='visual_review')],absent_queries=[dict(text='close suitcase',review='visual_review',scope='whole_source')])
    def test_repeated_spans(self):
        r=normalize_source(self.record());self.assertEqual(r['queries'][0]['intervals'],[[1,2],[5,7]])
    def test_pending_teacher_not_train(self):
        r=self.record();r['annotation_origin']='model';r['teacher']={'model_id':'teacher','revision':'pin','license':'Apache-2.0'};r['events']=[teacher_candidate('open carton',1,2)]
        with self.assertRaises(ValueError):normalize_source(r)
    def test_teacher_provenance_required(self):
        r=self.record();r['annotation_origin']='model'
        with self.assertRaises(ValueError):normalize_source(r)
    def test_out_of_bounds_and_empty(self):
        for value in [31.,float('nan'),1.]:
            r=self.record();r['events'][0]['end_s']=value
            with self.assertRaises(ValueError):normalize_source(r)
    def test_absence_review_and_conflict(self):
        for fields in [dict(scope='sample'),dict(text='open carton'),dict(review='pending_visual_review')]:
            r=self.record();r['absent_queries'][0].update(fields)
            with self.assertRaises(ValueError):normalize_source(r)
    def test_split_protection(self):
        r=self.record();r['publisher_split']='test'
        with self.assertRaises(ValueError):normalize_source(r)
    def test_marlin_chunk_offset_and_absence_unknown(self):
        q=marlin_candidates({"events":[{"description":"open box","start":1,"end":3}]},{"close box":{"format_ok":True,"span":[2,4]},"missing":{"format_ok":False,"span":None}},10,15,30)
        self.assertEqual([(r["start_s"],r["end_s"]) for r in q],[(11,13),(12,14)])
        self.assertTrue(all(r["review"]=="pending_visual_review" for r in q))
        with self.assertRaises(ValueError):marlin_candidates({},{"bad":{"format_ok":True,"span":[1,6]}},10,15,30)
    def test_hard_negatives_omit_overlap(self):
        r=dict(query={'intervals':[[1,3]]},target=np.array([True,True,False,False,False]),spans=np.array([[0,2],[2,4],[2.9,4],[4,6],[6,8]]),x=np.array([[0],[0],[.99],[.6],[.8]]))
        self.assertEqual(mining(r),[(0,4),(0,3),(1,4),(1,3)])
        r['query']['intervals']=[];self.assertEqual(mining(r),[])
if __name__=='__main__':unittest.main()
