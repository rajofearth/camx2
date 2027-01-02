"""Regression checks of historic public-video evidence. Does not run inference."""
import importlib.util,json,unittest
from pathlib import Path
DIR=Path(__file__).parent; E=DIR/'evidence'
def record(name):return json.loads((E/name).read_text())
def iou(a,b):return max(0,min(a[1],b[1])-max(a[0],b[0]))/(max(a[1],b[1])-min(a[0],b[0]))
class EvidenceTests(unittest.TestCase):
 def test_warm_cases_and_timing(self):
  d=record('warm-eval-results.json')
  p,n,negative=d['records']
  for x in d['records']:
   self.assertEqual(x['response']['timings']['cache_n'],0)
   self.assertAlmostEqual(x['warm_s']+x['preprocessing_s'],x['warm_e2e_s'])
  for x in (p,n):self.assertAlmostEqual(iou(x['interval'],x['gt']),x['iou'])
  self.assertLess(p['warm_e2e_s'],50)
  self.assertEqual(negative['interval'],[0,25])
  self.assertFalse(negative['correct_absence'])
 def test_model_provenance(self):
  d=record('projector-provenance.json')
  self.assertEqual(d['source_tensors'],297);self.assertEqual(d['gguf_tensors'],298)
  self.assertEqual(len(d['tensor_map']),298)
  self.assertEqual(len({x['target'] for x in d['tensor_map']}),298)
  self.assertTrue(all(len(x['sha256'])==64 for x in d['tensor_map']))
  self.assertEqual(record('hover-sparse01-metrics.json')['exit'],0)
 def test_same_motion_decisions(self):
  spec=importlib.util.spec_from_file_location('motion_proposals',DIR.parent/'motion-proposals.py')
  m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  for name in ('nasa','dogs','robot'):
   a=m.propose(record(f'motion-{name}.json')); b=record(f'motion-{name}-proposals.json')
   self.assertEqual(a['accepted'],b['accepted'])
   self.assertEqual(a.get('stable_displacement_intervals'),b.get('stable_displacement_intervals'))
  self.assertTrue(record('hybrid-nasa-report.json')['abstain'])
if __name__=='__main__':unittest.main()
