import unittest,tempfile,pathlib
import numpy as np
import verifier_cache_v11b as m
class CacheTests(unittest.TestCase):
    def test_different_pts_and_source(self):
        p=[0.,1.,2.,3.]
        a=m.identity('a',p);self.assertNotEqual(a,m.identity('b',p));self.assertNotEqual(a,m.identity('a',[0.,1.,2.,4.]))
    def test_exact_roundtrip_and_wrong_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'x.npz';x=np.ones((256,576),np.float32)
            m.write(p,'id1',x);np.testing.assert_array_equal(m.read(p,'id1'),x)
            with self.assertRaises(ValueError):m.read(p,'id2')
    def test_entry_cap(self):
        with tempfile.TemporaryDirectory() as d:
            r=pathlib.Path(d)
            for i in range(m.MAX_ENTRIES):(r/f'{i}.npz').touch()
            self.assertFalse(m.room(r))
    def test_bad_token_shape(self):
        with self.assertRaises(ValueError):m.valid(np.ones((2,3),np.float32))
    def test_unordered_and_duplicate_rejected(self):
        for p in [[1,0,2,3],[1,1,2,3]]:
            with self.assertRaises(ValueError):m.identity('a',p)
if __name__=='__main__':unittest.main()
