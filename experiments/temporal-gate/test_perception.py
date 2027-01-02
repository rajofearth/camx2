import unittest, zipfile, io
import numpy as np
import perception_import as p
import perception_ablation as a
class TestPerception(unittest.TestCase):
    def example(self):
        return {"metadata":{"split":"train","video_id":"video_12","frame_rate":30,"num_frames":1000},"action_localisation":[{"label":"opening","timestamps":[1000000,2500000]},{"label":"opening","timestamps":[5000000,7000000]}]}
    def test_repeats(self):
        self.assertEqual(p.source_labels(self.example())["queries"],[{"text":"opening","intervals":[[1,2.5],[5,7]]}])
    def test_split(self):
        x=self.example();x["metadata"]["split"]="valid"
        with self.assertRaises(ValueError):p.source_labels(x)
    def test_invalid_id(self):
        x=self.example();x["metadata"]["video_id"]="../../escape"
        with self.assertRaises(ValueError):p.source_labels(x)
    def test_invalid_timestamps(self):
        x=self.example();x["action_localisation"][0]["timestamps"]=[-5,10000]
        with self.assertRaises(ValueError):p.source_labels(x)
    def test_duplicate_members(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:z.writestr("a/video_12.mp4",b"a");z.writestr("b/video_12.mp4",b"b")
        with zipfile.ZipFile(b) as z:
            with self.assertRaises(ValueError):p.selected_member(z,"video_12")
    def test_ablation_center_and_shuffle(self):
        x=np.arange(32).reshape(4,8)
        c=a.mode_windows(x,"center",0)
        self.assertTrue(np.array_equal(c[:,:2],x[:,2:4]))
        self.assertTrue(np.all(c[:,6:]==0))
        y=a.mode_windows(x,"shuffled",0)
        self.assertTrue(np.array_equal(y[:,2:4],x[:,2:4]))
if __name__=="__main__":unittest.main()
