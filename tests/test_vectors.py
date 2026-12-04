import json, os, sys, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import validate3

class VectorTest(unittest.TestCase):
    def test_vectors(self):
        d = json.load(open(os.path.join(ROOT, "tests", "vectors.json"), encoding="utf-8"))
        bad = []
        for c in d["cases"]:
            ok, why = validate3.validate(c["text"], c["sit"], c["app"], c["slot"], c["tone"], c["region"], c["mode"])
            if ok != c["expected_ok"] or why != c["expected_reason"]: bad.append((c, ok, why))
        self.assertEqual(bad[:5], [], f"{len(bad)} mismatches of {len(d['cases'])}")

if __name__ == "__main__": unittest.main()
