import unittest,torch,numpy as np
from cache_encoder import mod,encode
class CacheTests(unittest.TestCase):
 def test_unique_and_parity(self):
  torch.manual_seed(2701);torch.set_num_threads(2)
  net=mod.SpatialActionNet(6).eval();f=np.random.default_rng(2701).integers(0,255,(48,112,192,3),dtype=np.uint8);p=np.arange(48)*.25;h=np.zeros((48,6,14,24),np.uint8)
  cache,stat=encode(net,f,p,h)
  self.assertLess(stat['unique_encoded_frames'],stat['window_frame_references']);self.assertEqual(cache['maps'].shape[1:],(32,14,24));self.assertEqual(int(cache['valid'].sum()),stat['valid_anchors'])
  self.assertTrue(np.isfinite(cache['maps']).all());self.assertTrue(np.isnan(cache['anchor_pts'][~cache['valid']]).all());self.assertTrue(np.all(np.diff(cache['anchor_pts'][cache['valid']])>0))
  from cache_encoder import anchor_indices
  j=np.flatnonzero(cache['valid'])[0];ids=anchor_indices(p,cache['grid_s'][j]);x=torch.from_numpy(f[ids].copy().transpose(0,3,1,2)).float()/127.5-1
  with torch.inference_mode():
   a=net.frame(torch.nn.functional.avg_pool2d(x,2));b=net.time(a.unsqueeze(0).transpose(1,2));u=net.context(torch.cat(((b[:,:,3]+b[:,:,4])*.5,b.mean(2)),1))[0].numpy()
  self.assertTrue(np.allclose(u,cache['maps'][j],atol=.001,rtol=.001))
if __name__=='__main__':unittest.main()
