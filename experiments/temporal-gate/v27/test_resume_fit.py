import unittest
from resume_fit import select_fit_batch

C="person_enters_scene_through_structure"
def row(name,day,camera,size=10,empty=False,positive=False):
    return dict(clip=name,date=day,camera=camera,size=size,role="fit",explicit_empty=empty,good_counts={C:1} if positive else {})

class SelectionTest(unittest.TestCase):
    def test_negative_coverage_first_and_budget(self):
        fit=[row("old","d1","c1",positive=True),row("same-positive-group","d1","c1",empty=True),row("empty-new","d2","c2",empty=True),row("empty-duplicate","d2","c2",empty=True),row("pos-new","d3","c3",positive=True),row("other","d4","c4")]
        selected,budget,reviews=select_fit_batch(fit,[C],[dict(clip="old",group="d1/c1")],{},3,30,True,2)
        self.assertEqual(len(selected),3);self.assertEqual(budget,30);self.assertEqual(reviews,{"same-positive-group","empty-duplicate"});self.assertEqual(selected[-1]["clip"],"pos-new")
    def test_reviewed_groups_not_repeated_and_completion_fallback(self):
        fit=[row("reviewed","d1","c1",empty=True),row("another","d1","c1",empty=True),row("non-supported","d2","c2")]
        selected,budget,reviews=select_fit_batch(fit,[C],[dict(clip="reviewed",group="d1/c1")],{"reviewed":[[0,10]]},2,20,True,2)
        self.assertEqual({s["clip"] for s in selected},{"another","non-supported"});self.assertEqual(reviews,set());self.assertEqual(budget,20)
    def test_explicit_rare_class_priority(self):
        rare="vehicle_turns_right";fit=[row("unseen-common","d1","c1",positive=True),row("same-camera-rare","d2","c2"),row("small-rare","d3","c3")]
        fit[1]["good_counts"]={rare:11};fit[2]["good_counts"]={rare:1}
        selected,budget,reviews=select_fit_batch(fit,[C,rare],[],{},2,20,True,0,rare)
        self.assertEqual([s["clip"] for s in selected],["same-camera-rare","small-rare"]);self.assertEqual(budget,20)
    def test_held_forbidden(self):
        h=row("h","d1","c1");h["role"]="held"
        with self.assertRaises(AssertionError):select_fit_batch([h],[C],[],{},1,10,True,1)

if __name__=="__main__":unittest.main()
