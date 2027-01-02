"""Test sealed data and exact positive/negative pairing, no model download necessary."""
import pathlib, json, unittest
import smolvlm_verifier_v10 as m
class VerifierTests(unittest.TestCase):
    def test_metrics(self):
        rows=[dict(s=[.8,.1]),dict(s=[.4,.9])]
        self.assertEqual(m.metrics(rows,'s'),dict(pairs=2,pair_consistency=1,pos_correct=1,neg_correct=1))
    def test_exact_sha_failclosed(self):
        with self.assertRaises(FileNotFoundError):m.source_frames(pathlib.Path('/invalid'), 'bad',[0,1,2,3])
    def test_fixed_protocol(self):
        p=pathlib.Path(__file__).with_name('verifier-pairs.json')
        self.assertEqual(m.c.sha(p),m.PAIR_SHA)
        rows=json.loads(p.read_text())['rows']
        train={r['group'] for r in rows if r['split']=='development_train'}
        held={r['group'] for r in rows if r['split']=='heldout_development'}
        self.assertFalse(train & held)
        self.assertEqual((len(train),len(held),len(rows)),(10,5,30))
        for r in rows:
            self.assertEqual(len(r['pts']),len(set(r['pts'])))
            self.assertEqual(len(r['pts']),4)
            self.assertTrue(r['interval'][0]<=r['pts'][0]<r['pts'][-1]<r['interval'][1])
            self.assertNotEqual(r['positive'],r['negative'])
if __name__=='__main__':unittest.main()
