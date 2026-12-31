import unittest,numpy as np
from train_scaled import feature,samples,overlap,wording,fit
from train_tsp_teacher import support,extract
class V17Tests(unittest.TestCase):
 def test_order_signal(self):
  v=np.eye(4,dtype=np.float32)
  x=feature(v);y=feature(v[::-1]);self.assertTrue(np.allclose(x[:4],y[:4]));self.assertTrue(np.allclose(x[4:],-y[4:]));self.assertTrue(np.isclose(np.linalg.norm(x),1))
 def test_no_invented_pts(self):
  x=np.array([0,.6,1.1,1.8,2.6,3.3]);i=samples(x,[.7,2.7]);self.assertEqual(x[i].tolist(),[1.1,1.8,2.6]);self.assertEqual(overlap((0,1),(1,2)),0)
 def test_grounding_is_undirected(self):
  self.assertEqual(wording({'label':'Opening something','objects':['book','person']}),'Opening something involving book')
 def test_tsp_exact_native_support(self):
  self.assertEqual(support(1),(32,63));a=np.ones((30,512),np.float32);m={'split':'train','num_frames':960,'frame_rate':30};r={'metadata':m,'action_localisation':[{'label':'Clapping hands','label_id':1,'frame_ids':[0,31]},{'label':'Opening something','label_id':2,'frame_ids':[32,46]},{'label':'Closing something','label_id':3,'frame_ids':[48,63]}]};self.assertEqual([(i,j) for i,j,_ in extract(r,a)],[(0,1)])
 def test_tsp_reject_split_shape(self):
  r={'metadata':{'split':'valid','num_frames':960,'frame_rate':30},'action_localisation':[]};self.assertIsNone(extract(r,np.ones((30,512))))
if __name__=='__main__':unittest.main()
