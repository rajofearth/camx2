import unittest
import numpy as np
import distill_unified_v13 as m
class DistillTests(unittest.TestCase):
    def test_inner_partition_disjoint_and_complete(self):
        gs={f'g{i}' for i in range(14)}
        a,b=m.split_groups(gs);self.assertFalse(a&b);self.assertEqual(a|b,gs);self.assertEqual((len(a),len(b)),(7,7))
        self.assertEqual(m.split_groups(gs),[a,b])
    def test_pair_delta_features(self):
        r={'x':np.zeros((3,39),np.float32)}
        r['x'][:,16:32]=-2;r['x'][:,:16]=3
        x=m.student_features(r)['x'];self.assertEqual(x.shape,(3,71));np.testing.assert_equal(x[:,39:55],2);np.testing.assert_equal(x[:,55:],-6)
    def test_negative_span_target_rejected(self):
        r=dict(file='f',group='g',query=dict(text='q',intervals=[]),x=np.zeros((4,71),np.float32),y=np.zeros((4,4),np.float32))
        with self.assertRaisesRegex(ValueError,'negative span'):m.fit([r],{m.key(r):dict(shape=np.ones((4,4)),presence=.5)})
if __name__=='__main__':unittest.main()
