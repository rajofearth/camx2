import unittest
from fit_freeze import make_freeze
class FreezeTest(unittest.TestCase):
 def test_partial_refused(self):
  with self.assertRaisesRegex(ValueError,'exactly 96'):make_freeze({},[])
 def test_membership_refused(self):
  e={str(k):{} for k in range(96)}
  src=[(dict(clip='wrong',source_sha256='x'),{}, {})]*96
  with self.assertRaisesRegex(ValueError,'membership'):make_freeze(e,src)
 def test_duplicate_hash_refused(self):
  e={str(k):{} for k in range(96)}
  src=[(dict(clip=str(k),source_sha256='x'),{}, {}) for k in range(96)]
  with self.assertRaisesRegex(ValueError,'duplicate'):make_freeze(e,src)
if __name__=='__main__':unittest.main()
