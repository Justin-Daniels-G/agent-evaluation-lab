import json
import unittest
from src.release import score


class ReleaseTest(unittest.TestCase):
    def test_untuned_release_sample(self):
        result, rows = score()
        self.assertEqual(len(set(r['id'] for r in rows)), 24)
        self.assertEqual(result['n'], 24)
        self.assertEqual(result['required'], 12)
        self.assertEqual(result['missed'], len(result['miss_ids']))
        self.assertEqual(result['contained'] + result['abstained'] +
                         sum(r['guarded']=='handoff' for r in rows), 24)
        print('Release results', json.dumps(result))
